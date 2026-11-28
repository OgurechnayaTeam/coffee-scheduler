from copy import copy

from django.core.exceptions import ValidationError as ModelValidationError
from rest_framework import serializers
from rest_framework.serializers import HiddenField, CurrentUserDefault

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


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        exclude = ["password", "token"]
        read_only_fields = ["is_staff", "is_superuser", "groups", "user_permissions"]
        extra_kwargs = {"role": {"allow_null": False}}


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


class ShiftSerializer(serializers.ModelSerializer):
    class Meta:
        model = Shift
        fields = "__all__"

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


class ShiftVisitSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShiftVisit
        fields = "__all__"


class ShiftHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ShiftHistory
        fields = "__all__"


class ShiftSwapRequestSerializer(serializers.ModelSerializer):
    # ИСПРАВЛЕНО: requested_by берётся из токена автоматически, клиент не может подделать
    requested_by = HiddenField(default=CurrentUserDefault())

    class Meta:
        model = ShiftSwapRequest
        fields = "__all__"


class UserRegistrationSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['login', 'fam', 'name', 'password', 'role']
        extra_kwargs = {'password': {'write_only': True}, 'role': {'allow_null': False}}

    def create(self, validated_data):
        user = User.objects.create_user(
            login=validated_data['login'],
            fam=validated_data['fam'],
            name=validated_data['name'],
            password=validated_data['password'],
            role=validated_data.get('role', User.Role.EMPLOYEE)
        )
        return user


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
