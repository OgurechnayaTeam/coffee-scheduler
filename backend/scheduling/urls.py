from rest_framework.routers import DefaultRouter
from .views import BranchViewSet, EmployeeViewSet, ShiftViewSet
router=DefaultRouter()
router.register("branches",BranchViewSet)
router.register("employees",EmployeeViewSet)
router.register("shifts",ShiftViewSet)
urlpatterns=router.urls
