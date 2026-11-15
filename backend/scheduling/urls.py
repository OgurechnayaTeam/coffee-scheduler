from rest_framework.routers import DefaultRouter

from .views import (
    AttestationViewSet,
    MedicalCheckupViewSet,
    NoticeViewSet,
    ShiftHistoryViewSet,
    ShiftSwapRequestViewSet,
    ShiftViewSet,
    ShiftVisitViewSet,
    ShiftWishViewSet,
    UserViewSet,
)

router = DefaultRouter()
router.register("users", UserViewSet)
router.register("medical-checkups", MedicalCheckupViewSet)
router.register("attestations", AttestationViewSet)
router.register("shift-wishes", ShiftWishViewSet)
router.register("shifts", ShiftViewSet)
router.register("notices", NoticeViewSet)
router.register("shift-visits", ShiftVisitViewSet)
router.register("shift-history", ShiftHistoryViewSet)
router.register("shift-swap-requests", ShiftSwapRequestViewSet)

urlpatterns = router.urls
