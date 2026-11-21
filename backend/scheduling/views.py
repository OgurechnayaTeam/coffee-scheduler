from rest_framework import viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from django.utils.dateparse import parse_date
from drf_spectacular.utils import OpenApiParameter, extend_schema

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from django.contrib.auth import authenticate
from .authentication import generate_token
from .serializers import UserRegistrationSerializer, LoginSerializer

from .models import (
    Attestation,
    MedicalCheckup,
    Notice,
    Shift,
    ShiftHistory,
    ShiftSwapRequest,
    ShiftVisit,
    ShiftWish,
    User,
)
from .serializers import (
    AttestationSerializer,
    MedicalCheckupSerializer,
    NoticeSerializer,
    ShiftHistorySerializer,
    ShiftSerializer,
    ShiftSwapRequestSerializer,
    ShiftVisitSerializer,
    ShiftWishSerializer,
    UserSerializer,
)


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]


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


class ShiftViewSet(viewsets.ModelViewSet):
    queryset = Shift.objects.select_related("user", "create_user").all()
    serializer_class = ShiftSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="from_date",
                type=str,
                location=OpenApiParameter.QUERY,
                description="Include shifts on or after this date (YYYY-MM-DD).",
            ),
            OpenApiParameter(
                name="to_date",
                type=str,
                location=OpenApiParameter.QUERY,
                description="Include shifts on or before this date (YYYY-MM-DD).",
            ),
        ]
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    def get_queryset(self):
        queryset = super().get_queryset()
        from_date = self.request.query_params.get("from_date")
        to_date = self.request.query_params.get("to_date")
        if from_date:
            parsed_from = parse_date(from_date)
            if parsed_from is None:
                raise ValidationError({"from_date": "Use YYYY-MM-DD format."})
            queryset = queryset.filter(date_shift__gte=parsed_from)
        if to_date:
            parsed_to = parse_date(to_date)
            if parsed_to is None:
                raise ValidationError({"to_date": "Use YYYY-MM-DD format."})
            queryset = queryset.filter(date_shift__lte=parsed_to)
        if from_date and to_date and parsed_from > parsed_to:
            raise ValidationError({"from_date": "Must be on or before to_date."})
        return queryset

    def perform_create(self, serializer):
        shift = serializer.save()
        shift.full_clean()

    def perform_update(self, serializer):
        shift = serializer.save()
        shift.full_clean()


class NoticeViewSet(viewsets.ModelViewSet):
    queryset = Notice.objects.select_related("user", "create_user", "shift").all()
    serializer_class = NoticeSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]


class ShiftVisitViewSet(viewsets.ModelViewSet):
    queryset = ShiftVisit.objects.select_related("user", "shift").all()
    serializer_class = ShiftVisitSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]


class ShiftHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ShiftHistory.objects.select_related("shift", "changed_by").all()
    serializer_class = ShiftHistorySerializer


class ShiftSwapRequestViewSet(viewsets.ModelViewSet):
    queryset = ShiftSwapRequest.objects.select_related(
        "shift", "requested_by", "offered_to"
    ).all()
    serializer_class = ShiftSwapRequestSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = UserRegistrationSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            user.token = generate_token()
            user.save()
            return Response({
                "token": user.token,
                "user_id": user.id,
                "message": "Пользователь успешно создан"
            }, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if serializer.is_valid():
            login = serializer.validated_data['login']
            password = serializer.validated_data['password']

            user = authenticate(request, username=login, password=password)

            if user is not None:
                if not user.token:
                    user.token = generate_token()
                    user.save()

                return Response({
                    "token": user.token,
                    "role": user.role,
                    "user_id": user.id
                })
            else:
                return Response({"error": "Неверный логин или пароль"}, status=status.HTTP_401_UNAUTHORIZED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
