from rest_framework import viewsets, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly, AllowAny
from django.utils.dateparse import parse_date
from django.utils import timezone
from django.contrib.auth import authenticate
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    Attestation, MedicalCheckup, Notice, Shift,
    ShiftHistory, ShiftSwapRequest, ShiftVisit, ShiftWish, User,
)
from .serializers import (
    AttestationSerializer, MedicalCheckupSerializer, NoticeSerializer,
    ShiftHistorySerializer, ShiftSerializer, ShiftSwapRequestSerializer,
    ShiftVisitSerializer, ShiftWishSerializer, UserSerializer,
    UserRegistrationSerializer, LoginSerializer, RegistrationResponseSerializer,
    LoginResponseSerializer, AuthenticationErrorSerializer,
)
from .authentication import generate_token


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.filter(role__isnull=False)
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]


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
            return Response({
                "token": user.token, "user_id": user.id, "message": "Пользователь создан"
            }, status=status.HTTP_201_CREATED)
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
            login = serializer.validated_data['login']
            password = serializer.validated_data['password']

            user = authenticate(request, login=login, password=password)

            if user is not None and user.role is not None:
                if not user.token:
                    user.token = generate_token()
                    user.save()
                return Response({"token": user.token, "role": user.role, "user_id": user.id})
            return Response({"error": "Неверный логин или пароль"}, status=status.HTTP_401_UNAUTHORIZED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ShiftViewSet(viewsets.ModelViewSet):
    queryset = Shift.objects.select_related("user", "create_user").all()
    serializer_class = ShiftSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        queryset = super().get_queryset()
        from_date = self.request.query_params.get("from_date")
        to_date = self.request.query_params.get("to_date")

        if from_date:
            parsed_from = parse_date(from_date)
            if parsed_from:
                queryset = queryset.filter(date_shift__gte=parsed_from)
        if to_date:
            parsed_to = parse_date(to_date)
            if parsed_to:
                queryset = queryset.filter(date_shift__lte=parsed_to)
        return queryset

    def perform_create(self, serializer):
        try:
            serializer.save()
        except Exception as e:
            raise ValidationError({"error": "Ошибка при создании смены", "details": str(e)})

    def perform_update(self, serializer):
        try:
            serializer.save()
        except Exception as e:
            raise ValidationError({"error": "Ошибка при обновлении смены", "details": str(e)})

    @action(detail=False, methods=['post'])
    def publish_all(self, request):
        drafts = Shift.objects.filter(is_published=False)
        drafts.update(is_published=True)
        return Response({"message": f"Опубликовано {drafts.count()} смен"})

    # ========================================================================
    # НОВЫЙ ФУНКЦИОНАЛ: Принятие смены сотрудником
    # ========================================================================
    @extend_schema(
        summary="Принять смену",
        description="Сотрудник подтверждает, что принял назначенную ему смену.",
        responses={200: None, 403: None, 404: None}
    )
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def accept(self, request, pk=None):
        """
        Эндпоинт: POST /api/shifts/{id}/accept/
        Позволяет сотруднику принять свою смену.
        """
        shift = self.get_object()
        user = request.user

        # 1. Проверка безопасности: сотрудник может принять только свою смену
        if shift.user != user:
            return Response(
                {"error": "Вы можете принять только свою собственную смену."},
                status=status.HTTP_403_FORBIDDEN
            )

        # 2. Проверка на повторное действие (идемпотентность)
        if shift.check_user:
            return Response(
                {"message": "Эта смена уже была принята ранее."},
                status=status.HTTP_200_OK
            )

        # 3. Сохраняем старое состояние для истории
        old_data = {"check_user": shift.check_user}

        # 4. Обновляем поле
        shift.check_user = True
        shift.save()

        # 5. Фиксируем действие в истории изменений (аудит)
        ShiftHistory.objects.create(
            shift=shift,
            action=ShiftHistory.ActionType.UPDATED,
            changed_by=user,
            old_data=old_data,
            new_data={"check_user": True}
        )

        return Response(
            {
                "message": "Смена успешно принята",
                "shift_id": shift.id,
                "check_user": shift.check_user
            },
            status=status.HTTP_200_OK
        )
    # ========================================================================


class ShiftVisitViewSet(viewsets.ModelViewSet):
    queryset = ShiftVisit.objects.select_related("user", "shift").all()
    serializer_class = ShiftVisitSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    @action(detail=False, methods=['post'], permission_classes=[IsAuthenticated])
    def check_in(self, request):
        user = request.user
        today = timezone.now().date()

        has_visit_today = ShiftVisit.objects.filter(user=user, shift__date_shift=today).exists()
        if has_visit_today:
            return Response({"error": "Вы уже отметились на смене сегодня."}, status=status.HTTP_400_BAD_REQUEST)

        shift = Shift.objects.filter(user=user, date_shift=today).first()
        if not shift:
            return Response({"error": "У вас нет запланированной смены на сегодня."},
                            status=status.HTTP_400_BAD_REQUEST)

        visit = ShiftVisit.objects.create(shift=shift, user=user)
        return Response({"message": "Успешный вход на смену", "visit_id": visit.id}, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def check_out(self, request, pk=None):
        visit = self.get_object()

        if visit.user != request.user:
            return Response({"error": "Вы не можете завершить чужую смену"}, status=status.HTTP_403_FORBIDDEN)

        if visit.dend is not None:
            return Response({"error": "Смена уже завершена"}, status=status.HTTP_400_BAD_REQUEST)

        visit.dend = timezone.now()
        visit.save()

        return Response({
            "message": "Смена завершена",
            "worked_hours": visit.worked_hours
        }, status=status.HTTP_200_OK)


class ShiftSwapRequestViewSet(viewsets.ModelViewSet):
    queryset = ShiftSwapRequest.objects.select_related("shift", "requested_by", "offered_to").all()
    serializer_class = ShiftSwapRequestSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def approve(self, request, pk=None):
        swap_req = self.get_object()
        user = request.user

        if user.role != User.Role.MANAGER:
            return Response({"error": "Только управляющий может одобрять замены"}, status=status.HTTP_403_FORBIDDEN)

        if swap_req.status != ShiftSwapRequest.Status.PENDING:
            return Response({"error": "Запрос уже обработан"}, status=status.HTTP_400_BAD_REQUEST)

        swap_req.status = ShiftSwapRequest.Status.APPROVED
        swap_req.save()

        shift_a = swap_req.shift
        shift_b = Shift.objects.filter(user=swap_req.offered_to, date_shift=shift_a.date_shift).first()

        if shift_b:
            shift_a.user = swap_req.offered_to
            shift_b.user = swap_req.requested_by
            shift_a.save()
            shift_b.save()
            return Response({"message": "Смены успешно обменены"})
        else:
            shift_a.user = swap_req.offered_to
            shift_a.save()
            return Response({"message": "Смена успешно передана сотруднику"})


class MedicalCheckupViewSet(viewsets.ModelViewSet):
    queryset = MedicalCheckup.objects.select_related("user").all()
    serializer_class = MedicalCheckupSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]


class AttestationViewSet(viewsets.ModelViewSet):
    queryset = Attestation.objects.select_related("user").all()
    serializer_class = AttestationSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]


class ShiftWishViewSet(viewsets.ModelViewSet):
    queryset = ShiftWish.objects.select_related("user").all()
    serializer_class = ShiftWishSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]


class NoticeViewSet(viewsets.ModelViewSet):
    queryset = Notice.objects.select_related("user", "create_user", "shift").all()
    serializer_class = NoticeSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]


class ShiftHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ShiftHistory.objects.select_related("shift", "changed_by").all()
    serializer_class = ShiftHistorySerializer
    permission_classes = [IsAuthenticatedOrReadOnly]