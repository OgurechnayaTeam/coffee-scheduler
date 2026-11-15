from rest_framework import serializers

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
        exclude = ["password"]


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
        start = attrs.get("dbegin", getattr(self.instance, "dbegin", None))
        end = attrs.get("dend", getattr(self.instance, "dend", None))
        if start and end and end <= start:
            raise serializers.ValidationError(
                "Конец смены должен быть позже начала."
            )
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
    class Meta:
        model = ShiftSwapRequest
        fields = "__all__"
