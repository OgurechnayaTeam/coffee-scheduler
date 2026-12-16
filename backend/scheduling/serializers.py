from copy import copy

from django.core.exceptions import ValidationError as ModelValidationError
from rest_framework import serializers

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


class BranchSerializer(serializers.ModelSerializer):
    class Meta:
        model = Branch
        fields = "__all__"


class UserSerializer(serializers.ModelSerializer):
    branch_name = serializers.CharField(source="branch.name", read_only=True)

    class Meta:
        model = User
        exclude = ["password", "token"]
        read_only_fields = [
            "is_staff", "is_superuser", "groups", "user_permissions",
            "branch_name",
        ]
        extra_kwargs = {"role": {"allow_null": False}}

    def to_representation(self, instance):
        data = super().to_representation(instance)
        viewer = getattr(self.context.get("request"), "user", None)
        if viewer and (viewer.pk == instance.pk or getattr(viewer, "role", None) == User.Role.MANAGER):
            data["medical_status"] = self.get_medical_status(instance)
            data["attestation_status"] = self.get_attestation_status(instance)
        return data

    def get_medical_status(self, obj):
        latest = obj.medical_checkups.order_by("-date_med").first()
        if not latest:
            return "нет данных"
        return f"{latest.get_status_display()} ({latest.date_med})"

    def get_attestation_status(self, obj):
        latest = obj.attestations.order_by("-date_attest").first()
        if not latest:
            return "нет данных"
        return f"{latest.get_status_display()} ({latest.date_attest})"

    def validate_role(self, value):
        request = self.context.get("request")
        if request and getattr(request.user, "role", None) != User.Role.MANAGER:
            if value == User.Role.MANAGER:
                raise serializers.ValidationError("Нельзя назначить роль управляющего")
        return value


class MedicalCheckupSerializer(serializers.ModelSerializer):
    class Meta:
        model = MedicalCheckup
        fields = "__all__"


class AttestationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attestation
        fields = "__all__"


class ShiftWishSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShiftWish
        fields = "__all__"
        read_only_fields = ["created_at", "user"]

    def validate_comment(self, value):
        if value and len(value) > 100:
            raise serializers.ValidationError("Комментарий до 100 символов")
        return value

    def validate_check_manager(self, value):
        request = self.context.get("request")
        if request and getattr(request.user, "role", None) != User.Role.MANAGER and value:
            raise serializers.ValidationError("Только управляющий может согласовать пожелание")
        return value


class ShiftSerializer(serializers.ModelSerializer):
    class Meta:
        model = Shift
        fields = "__all__"
        read_only_fields = [
            "created_at", "create_user", "updated_at",
            "version", "published_at", "modified_after_publish",
        ]

    def validate(self, attrs):
        shift = copy(self.instance) if self.instance is not None else Shift()
        for field, value in attrs.items():
            setattr(shift, field, value)
        try:
            shift.clean()
        except ModelValidationError as error:
            raise serializers.ValidationError(error.messages) from error
        return attrs


class NoticeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notice
        fields = "__all__"
        read_only_fields = ["created_at", "create_user"]


class ShiftVisitSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShiftVisit
        fields = "__all__"
        read_only_fields = ["dbegin", "status", "late_minutes"]


class ShiftHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ShiftHistory
        fields = "__all__"


class ShiftSwapRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShiftSwapRequest
        fields = "__all__"
        read_only_fields = ["status", "colleague_accepted", "created_at", "requested_by"]

    def validate(self, attrs):
        request = self.context.get("request")
        shift = attrs.get("shift") or getattr(self.instance, "shift", None)
        offered_to = attrs.get("offered_to") or getattr(self.instance, "offered_to", None)

        if shift and not shift.is_published:
            raise serializers.ValidationError("Обмен доступен только для опубликованных смен")
        if request and shift and shift.user_id != request.user.id:
            raise serializers.ValidationError("Можно предложить обмен только своей смены")
        if request and offered_to and offered_to.id == request.user.id:
            raise serializers.ValidationError("Нельзя предложить обмен самому себе")
        return attrs


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = "__all__"


class UserRegistrationSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["login", "fam", "name", "password", "role", "branch"]
        extra_kwargs = {"password": {"write_only": True}, "role": {"allow_null": False}}

    def validate_role(self, value):
        if value == User.Role.MANAGER:
            raise serializers.ValidationError("Регистрация управляющего недоступна")
        return value

    def create(self, validated_data):
        return User.objects.create_user(
            login=validated_data["login"],
            fam=validated_data["fam"],
            name=validated_data["name"],
            password=validated_data["password"],
            role=validated_data.get("role", User.Role.EMPLOYEE),
            branch=validated_data.get("branch"),
        )


class LoginSerializer(serializers.Serializer):
    login = serializers.CharField()
    password = serializers.CharField()


class RegistrationResponseSerializer(serializers.Serializer):
    token = serializers.CharField()
    user_id = serializers.IntegerField()
    message = serializers.CharField()


class LoginResponseSerializer(serializers.Serializer):
    token = serializers.CharField()
    role = serializers.CharField()
    user_id = serializers.IntegerField()


class AuthenticationErrorSerializer(serializers.Serializer):
    error = serializers.CharField()