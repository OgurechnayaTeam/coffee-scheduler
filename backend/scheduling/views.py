import csv
from copy import copy

from django.contrib.auth import authenticate
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from drf_spectacular.utils import extend_schema

from .authentication import generate_token
from .models import (
    Attestation,
    AuditLog,
    Branch,
    MedicalCheckup,
    Notice,
    Shift,
    ShiftHistory,
    ShiftSwapRequest,
    ShiftVisit,
    ShiftWish,
    User,
)
from .permissions import IsAuthenticatedOnly, IsManager, IsManagerOrReadOnly
from .serializers import (
    AttestationSerializer,
    AuditLogSerializer,
    AuthenticationErrorSerializer,
    BranchSerializer,
    DirectoryUserSerializer,
    LoginResponseSerializer,
    LoginSerializer,
    MedicalCheckupSerializer,
    NoticeSerializer,
    RegistrationResponseSerializer,
    ShiftHistorySerializer,
    ShiftSerializer,
    ShiftSwapRequestSerializer,
    ShiftVisitSerializer,
    ShiftWishSerializer,
    UserRegistrationSerializer,
    UserSerializer,
)


def notify(user, heading, text, shift=None, create_user=None):
    if not user:
        return
    Notice.objects.create(
        heading=heading,
        text=text,
        shift=shift,
        user=user,
        create_user=create_user,
    )


def shift_snapshot(shift):
    return {
        "id": shift.pk,
        "user": shift.user_id,
        "branch": shift.branch_id,
        "date_shift": str(shift.date_shift),
        "dbegin": shift.dbegin.isoformat() if shift.dbegin else None,
        "dend": shift.dend.isoformat() if shift.dend else None,
        "is_published": shift.is_published,
        "version": shift.version,
    }


def has_overlap(user_id, dbegin, dend, exclude_ids):
    return Shift.objects.filter(
        user_id=user_id,
        dbegin__lt=dend,
        dend__gt=dbegin,
    ).exclude(pk__in=exclude_ids).exists()


class BranchViewSet(viewsets.ModelViewSet):
    queryset = Branch.objects.all()
    serializer_class = BranchSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticatedOnly()]
        return [IsManager()]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("active") == "1":
            qs = qs.filter(is_active=True)
        return qs


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.filter(role__isnull=False).select_related("branch")
    serializer_class = UserSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve", "me"):
            return [IsAuthenticatedOnly()]
        return [IsManager()]

    def get_serializer_class(self):
        if self.action in ("list", "retrieve") and getattr(self.request.user, "role", None) != User.Role.MANAGER:
            return DirectoryUserSerializer
        return UserSerializer

    def get_object(self):
        user = super().get_object()
        if self.action in ("update", "partial_update", "destroy") and (user.is_staff or user.is_superuser):
            raise PermissionDenied("Учётные записи с доступом в панель Django изменяются только в этой панели.")
        return user

    def get_queryset(self):
        qs = super().get_queryset()
        branch_id = self.request.query_params.get("branch")
        if branch_id:
            qs = qs.filter(branch_id=branch_id)
        return qs

    @action(detail=False, methods=["get"], permission_classes=[IsAuthenticatedOnly])
    def me(self, request):
        serializer = self.get_serializer(request.user)
        data = serializer.data
        data["unread_notices"] = Notice.objects.filter(user=request.user, status=False).count()
        return Response(data)


class RegisterView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        request=UserRegistrationSerializer,
        responses={201: RegistrationResponseSerializer, 400: None},
    )
    def post(self, request):
        serializer = UserRegistrationSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            user.token = generate_token()
            user.save()
            return Response(
                {"token": user.token, "user_id": user.id, "message": "Пользователь создан"},
                status=status.HTTP_201_CREATED,
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LoginView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        request=LoginSerializer,
        responses={200: LoginResponseSerializer, 401: AuthenticationErrorSerializer, 400: None},
    )
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if serializer.is_valid():
            login = serializer.validated_data["login"]
            password = serializer.validated_data["password"]
            user = authenticate(request, login=login, password=password)
            if user is not None and user.role is not None:
                if not user.token:
                    user.token = generate_token()
                    user.save()
                return Response({"token": user.token, "role": user.role, "user_id": user.id})
            return Response({"error": "Неверный логин или пароль"}, status=status.HTTP_401_UNAUTHORIZED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


def visible_shifts(user):
    qs = Shift.objects.all()
    return qs if getattr(user, "role", None) == User.Role.MANAGER else qs.filter(is_published=True)


def cancel_pending_swaps(shift_ids):
    ShiftSwapRequest.objects.filter(
        shift_id__in=shift_ids,
        status__in=[
            ShiftSwapRequest.Status.PENDING, ShiftSwapRequest.Status.PENDING_COLLEAGUE,
            ShiftSwapRequest.Status.PENDING_MANAGER,
        ],
    ).update(status=ShiftSwapRequest.Status.REJECTED)


class ShiftViewSet(viewsets.ModelViewSet):
    queryset = Shift.objects.select_related("user", "create_user", "branch").all()
    serializer_class = ShiftSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve", "accept"):
            return [IsAuthenticatedOnly()]
        return [IsManager()]

    def get_queryset(self):
        qs = visible_shifts(self.request.user).select_related("user", "create_user", "branch")
        branch_id = self.request.query_params.get("branch")
        if branch_id:
            qs = qs.filter(branch_id=branch_id)

        from_date = self.request.query_params.get("from_date")
        to_date = self.request.query_params.get("to_date")
        if from_date:
            parsed = parse_date(from_date)
            if parsed:
                qs = qs.filter(date_shift__gte=parsed)
        if to_date:
            parsed = parse_date(to_date)
            if parsed:
                qs = qs.filter(date_shift__lte=parsed)
        return qs

    @transaction.atomic
    def perform_create(self, serializer):
        try:
            published = serializer.validated_data.get("is_published", False)
            shift = serializer.save(
                create_user=self.request.user,
                published_at=timezone.now() if published else None,
            )
            if not shift.branch_id and shift.user.branch_id:
                shift.branch_id = shift.user.branch_id
                shift.save(update_fields=["branch"])
            ShiftHistory.objects.create(
                shift=shift,
                action=ShiftHistory.ActionType.CREATED,
                changed_by=self.request.user,
                new_data=shift_snapshot(shift),
            )
            if shift.is_published:
                notify(
                    shift.user,
                    "Новая смена",
                    f"Вам назначена смена {shift.date_shift} "
                    f"{timezone.localtime(shift.dbegin):%H:%M}–{timezone.localtime(shift.dend):%H:%M}",
                    shift=shift,
                    create_user=self.request.user,
                )
        except Exception as e:
            raise ValidationError({"error": "Ошибка при создании смены", "details": str(e)})

    @transaction.atomic
    def perform_update(self, serializer):
        old = Shift.objects.select_for_update().get(pk=serializer.instance.pk)
        serializer.instance = copy(old)
        old_data = shift_snapshot(old)
        try:
            shift = serializer.save()
            changed = any([
                old.user_id != shift.user_id,
                old.branch_id != shift.branch_id,
                old.date_shift != shift.date_shift,
                old.dbegin != shift.dbegin,
                old.dend != shift.dend,
            ])
            if changed or not shift.is_published:
                cancel_pending_swaps([shift.pk])
                shift.check_user = False
            shift.version = old.version + 1
            if shift.is_published and not old.is_published:
                shift.published_at = timezone.now()
                shift.modified_after_publish = False
            elif old.is_published and changed:
                shift.modified_after_publish = True
            shift.save(update_fields=["version", "published_at", "modified_after_publish", "check_user"])

            ShiftHistory.objects.create(
                shift=shift,
                action=ShiftHistory.ActionType.UPDATED,
                changed_by=self.request.user,
                old_data=old_data,
                new_data=shift_snapshot(shift),
            )

            if shift.is_published and (changed or not old.is_published):
                notify(
                    shift.user,
                    "Изменение смены" if old.is_published else "Новая смена",
                    f"Смена {shift.date_shift} теперь "
                    f"{timezone.localtime(shift.dbegin):%H:%M}–{timezone.localtime(shift.dend):%H:%M}",
                    shift=shift,
                    create_user=self.request.user,
                )
        except Exception as e:
            raise ValidationError({"error": "Ошибка при обновлении смены", "details": str(e)})

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        shift = self.get_object()
        old_data = shift_snapshot(shift)
        ShiftHistory.objects.create(
            shift=shift,
            action=ShiftHistory.ActionType.DELETED,
            changed_by=request.user,
            old_data=old_data,
        )
        if shift.is_published:
            notify(
                shift.user,
                "Смена удалена",
                f"Смена {shift.date_shift} была удалена",
                shift=None,
                create_user=request.user,
            )
        shift.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def accept(self, request, pk=None):
        shift = get_object_or_404(Shift.objects.select_for_update(), pk=pk, is_published=True)
        if shift.user_id != request.user.pk:
            return Response({"error": "Можно принять только свою смену"}, status=403)
        if shift.check_user:
            return Response({"message": "Эта смена уже была принята ранее."})
        shift.check_user = True
        shift.save(update_fields=["check_user"])
        ShiftHistory.objects.create(
            shift=shift, changed_by=request.user, action=ShiftHistory.ActionType.UPDATED,
            old_data={"check_user": False}, new_data={"check_user": True},
        )
        return Response({"message": "Смена успешно принята", "shift_id": shift.pk, "check_user": True})

    @action(detail=False, methods=["post"], permission_classes=[IsManager])
    def publish_all(self, request):
        drafts = Shift.objects.filter(is_published=False)
        count = 0
        now = timezone.now()
        for shift in drafts.select_related("user"):
            shift.is_published = True
            shift.published_at = now
            shift.modified_after_publish = False
            shift.save(update_fields=["is_published", "published_at", "modified_after_publish"])
            notify(
                shift.user,
                "Новая смена",
                f"Опубликована смена {shift.date_shift}",
                shift=shift,
                create_user=request.user,
            )
            count += 1
        return Response({"message": f"Опубликовано {count} смен"})

    @action(detail=True, methods=["post"], permission_classes=[IsManager])
    @transaction.atomic
    def mark_absent(self, request, pk=None):
        shift = get_object_or_404(Shift.objects.select_for_update(), pk=pk, is_published=True)
        if ShiftVisit.objects.filter(shift=shift, user=shift.user).exclude(
            status=ShiftVisit.Status.ABSENT
        ).exists():
            return Response(
                {"error": "По смене уже есть отметка"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        visit, _ = ShiftVisit.objects.update_or_create(
            shift=shift,
            user=shift.user,
            defaults={
                "dbegin": shift.dbegin,
                "dend": None,
                "status": ShiftVisit.Status.ABSENT,
                "late_minutes": 0,
            },
        )
        notify(
            shift.user,
            "Отметка отсутствия",
            f"Смена {shift.date_shift} отмечена как неявка",
            shift=shift,
            create_user=request.user,
        )
        return Response(ShiftVisitSerializer(visit).data, status=status.HTTP_201_CREATED)


class ShiftVisitViewSet(viewsets.ModelViewSet):
    queryset = ShiftVisit.objects.select_related("user", "shift").all()
    serializer_class = ShiftVisitSerializer
    permission_classes = [IsAuthenticatedOnly]

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsManager()]
        return super().get_permissions()

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if getattr(user, "role", None) != User.Role.MANAGER:
            qs = qs.filter(user=user, shift__is_published=True)
        return qs

    @action(detail=False, methods=["post"], permission_classes=[IsAuthenticated])
    @transaction.atomic
    def check_in(self, request):
        user = request.user
        now = timezone.now()
        today = timezone.localdate()

        shifts = Shift.objects.select_for_update().filter(
            user=user, date_shift=today, is_published=True,
        )
        if "shift" in request.data:
            try:
                shift_id = int(request.data["shift"])
            except (TypeError, ValueError):
                raise ValidationError({"shift": "Укажите номер смены"})
            shifts = shifts.filter(pk=shift_id)
        shift = shifts.first()
        if not shift:
            return Response(
                {"error": "У вас нет запланированной смены на сегодня."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if ShiftVisit.objects.filter(shift=shift, user=user).exists():
            return Response(
                {"error": "Вы уже отметились на смене сегодня."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        late_minutes = 0
        if now > shift.dbegin:
            late_minutes = int((now - shift.dbegin).total_seconds() // 60)

        visit_status = (
            ShiftVisit.Status.LATE if late_minutes > 0 else ShiftVisit.Status.ON_TIME
        )
        visit = ShiftVisit.objects.create(
            shift=shift,
            user=user,
            dbegin=now,
            status=visit_status,
            late_minutes=late_minutes,
        )
        return Response(
            {
                "message": "Успешный вход на смену",
                "visit_id": visit.id,
                "status": visit.status,
                "late_minutes": visit.late_minutes,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    def check_out(self, request, pk=None):
        visit = self.get_object()
        if visit.user != request.user:
            return Response(
                {"error": "Вы не можете завершить чужую смену"},
                status=status.HTTP_403_FORBIDDEN,
            )
        if visit.status == ShiftVisit.Status.ABSENT:
            return Response({"error": "Отмечена неявка"}, status=400)
        if visit.dend is not None:
            return Response(
                {"error": "Смена уже завершена"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        visit.dend = timezone.now()
        visit.save()
        return Response(
            {"message": "Смена завершена", "worked_hours": visit.worked_hours},
            status=status.HTTP_200_OK,
        )


class ShiftSwapRequestViewSet(viewsets.ModelViewSet):
    queryset = ShiftSwapRequest.objects.select_related(
        "shift", "requested_by", "offered_to"
    ).all()
    serializer_class = ShiftSwapRequestSerializer
    permission_classes = [IsAuthenticatedOnly]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if getattr(user, "role", None) != User.Role.MANAGER:
            qs = qs.filter(Q(requested_by=user) | Q(offered_to=user))
        return qs

    def editable_offer(self, pk):
        offer = get_object_or_404(ShiftSwapRequest.objects.select_for_update(), pk=pk)
        if offer.requested_by_id != self.request.user.pk:
            raise PermissionDenied("Изменять запрос может только автор")
        if offer.status not in (ShiftSwapRequest.Status.PENDING, ShiftSwapRequest.Status.PENDING_COLLEAGUE):
            raise ValidationError("Запрос уже обработан")
        return offer

    @transaction.atomic
    def perform_update(self, serializer):
        serializer.instance = self.editable_offer(serializer.instance.pk)
        serializer.save(status=ShiftSwapRequest.Status.PENDING_COLLEAGUE, colleague_accepted=False)

    @transaction.atomic
    def perform_destroy(self, instance):
        self.editable_offer(instance.pk).delete()

    @transaction.atomic
    def perform_create(self, serializer):
        shift = get_object_or_404(
            Shift.objects.select_for_update(), pk=serializer.validated_data["shift"].pk,
            user=self.request.user, is_published=True,
        )
        swap = serializer.save(
            requested_by=self.request.user, shift=shift,
            status=ShiftSwapRequest.Status.PENDING_COLLEAGUE,
            colleague_accepted=False,
        )
        notify(
            swap.offered_to,
            "Запрос на обмен смены",
            f"{swap.requested_by} предлагает обмен смены {swap.shift.date_shift}. "
            f"Причина: {swap.reason or 'не указана'}",
            shift=swap.shift,
            create_user=self.request.user,
        )
        AuditLog.objects.create(
            user=self.request.user,
            action="swap_request_created",
            entity_type="ShiftSwapRequest",
            entity_id=swap.id,
            payload={"shift": swap.shift_id, "offered_to": swap.offered_to_id},
        )

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    @transaction.atomic
    def accept(self, request, pk=None):
        swap = get_object_or_404(self.get_queryset().select_for_update(of=("self",)), pk=pk)
        if swap.offered_to_id != request.user.id:
            return Response(
                {"error": "Только приглашённый сотрудник может согласиться"},
                status=status.HTTP_403_FORBIDDEN,
            )
        if swap.status != ShiftSwapRequest.Status.PENDING_COLLEAGUE:
            return Response(
                {"error": "Запрос уже обработан"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        swap.colleague_accepted = True
        swap.status = ShiftSwapRequest.Status.PENDING_MANAGER
        swap.save()
        notify(
            swap.requested_by,
            "Коллега согласился на обмен",
            f"{swap.offered_to} согласился на обмен смены {swap.shift.date_shift}",
            shift=swap.shift,
            create_user=request.user,
        )
        return Response(ShiftSwapRequestSerializer(swap).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    @transaction.atomic
    def reject(self, request, pk=None):
        swap = get_object_or_404(self.get_queryset().select_for_update(of=("self",)), pk=pk)
        user = request.user
        if user.id not in (swap.offered_to_id, swap.requested_by_id) and getattr(
            user, "role", None
        ) != User.Role.MANAGER:
            return Response(
                {"error": "Нет прав отклонить запрос"},
                status=status.HTTP_403_FORBIDDEN,
            )
        if swap.status in (
            ShiftSwapRequest.Status.APPROVED,
            ShiftSwapRequest.Status.REJECTED,
        ):
            return Response(
                {"error": "Запрос уже обработан"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        swap.status = ShiftSwapRequest.Status.REJECTED
        swap.save()
        notify(
            swap.requested_by,
            "Запрос на обмен отклонён",
            f"Запрос на обмен смены {swap.shift.date_shift} отклонён",
            shift=swap.shift,
            create_user=request.user,
        )
        return Response(ShiftSwapRequestSerializer(swap).data)

    @action(detail=True, methods=["post"], permission_classes=[IsManager])
    @transaction.atomic
    def approve(self, request, pk=None):
        # Lock shifts in a consistent order before locking any competing offers.
        offer = self.get_object()
        candidates = list(Shift.objects.select_for_update().filter(
            Q(pk=offer.shift_id) |
            Q(user_id=offer.offered_to_id, date_shift=offer.shift.date_shift, is_published=True)
        ).order_by("pk"))
        swap = get_object_or_404(ShiftSwapRequest.objects.select_for_update(), pk=pk)
        shift_a = next((s for s in candidates if s.pk == swap.shift_id), None)
        if (not shift_a or shift_a.user_id != swap.requested_by_id or not shift_a.is_published
                or swap.offered_to_id != offer.offered_to_id):
            return Response({"error": "Смена уже изменена"}, status=400)
        if swap.status not in (
            ShiftSwapRequest.Status.PENDING_MANAGER,
            ShiftSwapRequest.Status.PENDING,
        ):
            return Response(
                {"error": "Запрос ещё не согласован коллегой или уже обработан"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        shift_b = min((s for s in candidates if s.pk != shift_a.pk),
                      key=lambda s: s.dbegin, default=None)
        exclude_ids = [shift_a.pk]
        if shift_b:
            exclude_ids.append(shift_b.pk)

        if has_overlap(swap.offered_to_id, shift_a.dbegin, shift_a.dend, exclude_ids):
            return Response(
                {"error": "После обмена у сотрудника возникнет пересечение смен"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if shift_b and has_overlap(
            swap.requested_by_id, shift_b.dbegin, shift_b.dend, exclude_ids
        ):
            return Response(
                {"error": "После обмена у инициатора возникнет пересечение смен"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        changes = [(shift_a, swap.offered_to_id)]
        if shift_b:
            changes.append((shift_b, swap.requested_by_id))
        if ShiftVisit.objects.filter(shift_id__in=exclude_ids).exists():
            return Response({"error": "По смене уже есть отметка"}, status=400)
        for shift, user_id in changes:
            before = shift_snapshot(shift)
            shift.user_id = user_id
            shift.check_user = False
            shift.version += 1
            shift.modified_after_publish = True
            shift.save()
            ShiftHistory.objects.create(
                shift=shift, action=ShiftHistory.ActionType.SWAPPED,
                changed_by=request.user, old_data=before, new_data=shift_snapshot(shift),
            )
        swap.status = ShiftSwapRequest.Status.APPROVED
        swap.save(update_fields=["status"])
        cancel_pending_swaps(exclude_ids)

        notify(
            swap.requested_by,
            "Обмен смен одобрен",
            f"Обмен смены {shift_a.date_shift} одобрен управляющим",
            shift=shift_a,
            create_user=request.user,
        )
        notify(
            swap.offered_to,
            "Обмен смен одобрен",
            f"Обмен смены {shift_a.date_shift} одобрен управляющим",
            shift=shift_a,
            create_user=request.user,
        )
        AuditLog.objects.create(
            user=request.user,
            action="swap_request_approved",
            entity_type="ShiftSwapRequest",
            entity_id=swap.id,
            payload={"shift_a": shift_a.id, "shift_b": shift_b.id if shift_b else None},
        )
        return Response({"message": "Обмен одобрен"})


class MedicalCheckupViewSet(viewsets.ModelViewSet):
    queryset = MedicalCheckup.objects.select_related("user").all()
    serializer_class = MedicalCheckupSerializer
    permission_classes = [IsManagerOrReadOnly]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if getattr(user, "role", None) != User.Role.MANAGER:
            qs = qs.filter(user=user)
        else:
            user_id = self.request.query_params.get("user")
            if user_id:
                qs = qs.filter(user_id=user_id)
        return qs


class AttestationViewSet(viewsets.ModelViewSet):
    queryset = Attestation.objects.select_related("user").all()
    serializer_class = AttestationSerializer
    permission_classes = [IsManagerOrReadOnly]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if getattr(user, "role", None) != User.Role.MANAGER:
            qs = qs.filter(user=user)
        else:
            user_id = self.request.query_params.get("user")
            if user_id:
                qs = qs.filter(user_id=user_id)
        return qs


class ShiftWishViewSet(viewsets.ModelViewSet):
    queryset = ShiftWish.objects.select_related("user").all()
    serializer_class = ShiftWishSerializer
    permission_classes = [IsAuthenticatedOnly]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if getattr(user, "role", None) != User.Role.MANAGER:
            qs = qs.filter(user=user)
        else:
            user_id = self.request.query_params.get("user")
            if user_id:
                qs = qs.filter(user_id=user_id)
            branch_id = self.request.query_params.get("branch")
            if branch_id:
                qs = qs.filter(user__branch_id=branch_id)
        leave_date = self.request.query_params.get("leave_date")
        if leave_date:
            qs = qs.filter(leave_date=leave_date)
        period = self.request.query_params.get("period")
        if period:
            parsed = parse_date(period)
            if parsed:
                qs = qs.filter(period__year=parsed.year, period__month=parsed.month)
        return qs

    def perform_create(self, serializer):
        wish = serializer.save(user=self.request.user)
        AuditLog.objects.create(
            user=self.request.user,
            action="wish_created",
            entity_type="ShiftWish",
            entity_id=wish.id,
            payload={"leave_date": str(wish.leave_date), "comment": wish.comment},
        )

    @action(detail=True, methods=["post"], permission_classes=[IsManager])
    def toggle_check(self, request, pk=None):
        wish = self.get_object()
        wish.check_manager = not wish.check_manager
        wish.save(update_fields=["check_manager"])
        AuditLog.objects.create(
            user=request.user,
            action="wish_checked" if wish.check_manager else "wish_unchecked",
            entity_type="ShiftWish",
            entity_id=wish.id,
        )
        if wish.check_manager:
            notify(
                wish.user,
                "Пожелание согласовано",
                f"Пожелание на {wish.leave_date} согласовано управляющим",
                create_user=request.user,
            )
        return Response(ShiftWishSerializer(wish).data)


class NoticeViewSet(viewsets.ModelViewSet):
    queryset = Notice.objects.select_related("user", "create_user", "shift").all()
    serializer_class = NoticeSerializer

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsManager()]
        return [IsAuthenticatedOnly()]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if getattr(user, "role", None) != User.Role.MANAGER:
            qs = qs.filter(user=user)
        else:
            user_id = self.request.query_params.get("user")
            if user_id:
                qs = qs.filter(user_id=user_id)
        return qs

    def perform_create(self, serializer):
        serializer.save(create_user=self.request.user)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticatedOnly])
    def mark_read(self, request, pk=None):
        notice = self.get_object()
        if getattr(request.user, "role", None) != User.Role.MANAGER and notice.user_id != request.user.id:
            return Response({"error": "Нет доступа"}, status=status.HTTP_403_FORBIDDEN)
        notice.status = True
        notice.save(update_fields=["status"])
        return Response(NoticeSerializer(notice).data)

    @action(detail=False, methods=["post"], permission_classes=[IsAuthenticatedOnly])
    def mark_all_read(self, request):
        updated = Notice.objects.filter(user=request.user, status=False).update(status=True)
        return Response({"updated": updated})

    @action(detail=False, methods=["get"], permission_classes=[IsAuthenticatedOnly])
    def unread_count(self, request):
        count = Notice.objects.filter(user=request.user, status=False).count()
        return Response({"unread": count})


class ShiftHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ShiftHistory.objects.select_related("shift", "changed_by").all()
    serializer_class = ShiftHistorySerializer
    permission_classes = [IsAuthenticatedOnly]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if getattr(user, "role", None) != User.Role.MANAGER:
            qs = qs.filter(Q(shift__user=user) | Q(changed_by=user), shift__is_published=True)
        return qs


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.select_related("user").all()
    serializer_class = AuditLogSerializer
    permission_classes = [IsManager]


class HoursStatsView(APIView):
    permission_classes = [IsAuthenticatedOnly]

    def get(self, request):
        user = request.user
        is_manager = getattr(user, "role", None) == User.Role.MANAGER

        from_date = parse_date(request.query_params.get("from_date", ""))
        to_date = parse_date(request.query_params.get("to_date", ""))
        branch_id = request.query_params.get("branch")
        user_id = request.query_params.get("user")

        if not is_manager:
            if user_id and int(user_id) != user.id:
                return Response({"error": "Нет доступа"}, status=status.HTTP_403_FORBIDDEN)
            user_id = user.id

        shifts = visible_shifts(user).select_related("user")
        if from_date:
            shifts = shifts.filter(date_shift__gte=from_date)
        if to_date:
            shifts = shifts.filter(date_shift__lte=to_date)
        if branch_id:
            shifts = shifts.filter(branch_id=branch_id)
        if user_id:
            shifts = shifts.filter(user_id=user_id)

        visits = ShiftVisit.objects.select_related("user", "shift").filter(shift__in=shifts)

        if not is_manager:
            visits = visits.filter(user=user)

        user_ids = set(shifts.values_list("user_id", flat=True)) | set(
            visits.values_list("user_id", flat=True)
        )

        rows = []
        totals = {
            "planned_minutes": 0,
            "actual_minutes": 0,
            "late_minutes": 0,
            "overtime_minutes": 0,
            "absences": 0,
        }

        for uid in sorted(user_ids):
            employee = User.objects.filter(pk=uid).first()
            if not employee:
                continue
            u_shifts = shifts.filter(user_id=uid)
            branch_names = u_shifts.exclude(branch=None).order_by("branch__name").values_list(
                "branch__name", flat=True
            ).distinct()
            planned = sum(
                (s.dend - s.dbegin).total_seconds() / 60 for s in u_shifts
            )
            u_visits = visits.filter(user_id=uid)
            actual = sum(
                (v.dend - v.dbegin).total_seconds() / 60
                for v in u_visits
                if v.dend and v.status != ShiftVisit.Status.ABSENT
            )
            late = sum(v.late_minutes for v in u_visits)
            absences = u_visits.filter(status=ShiftVisit.Status.ABSENT).count()
            overtime = max(0, actual - planned)

            row = {
                "user_id": uid,
                "user": str(employee),
                "branch": ", ".join(branch_names) or None,
                "planned_minutes": round(planned),
                "actual_minutes": round(actual),
                "late_minutes": late,
                "overtime_minutes": round(overtime),
                "absences": absences,
            }
            rows.append(row)
            for key in totals:
                totals[key] += row[key]

        if request.query_params.get("export") == "csv":
            response = HttpResponse(content_type="text/csv; charset=utf-8")
            response["Content-Disposition"] = 'attachment; filename="hours_stats.csv"'
            writer = csv.writer(response)
            writer.writerow([
                "user_id", "user", "branch", "planned_minutes", "actual_minutes",
                "late_minutes", "overtime_minutes", "absences",
            ])
            for r in rows:
                writer.writerow([
                    r["user_id"], r["user"], r["branch"] or "",
                    r["planned_minutes"], r["actual_minutes"],
                    r["late_minutes"], r["overtime_minutes"], r["absences"],
                ])
            writer.writerow([
                "ИТОГО", "", "", totals["planned_minutes"], totals["actual_minutes"],
                totals["late_minutes"], totals["overtime_minutes"], totals["absences"],
            ])
            return response

        return Response({"rows": rows, "totals": totals})