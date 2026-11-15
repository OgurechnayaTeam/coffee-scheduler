from django.contrib import admin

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

admin.site.register(
    [
        User,
        MedicalCheckup,
        Attestation,
        ShiftWish,
        Shift,
        Notice,
        ShiftVisit,
        ShiftHistory,
        ShiftSwapRequest,
    ]
)
