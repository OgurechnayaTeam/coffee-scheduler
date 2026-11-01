from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from .models import Branch, Employee, Shift
from .serializers import BranchSerializer, EmployeeSerializer, ShiftSerializer

class BranchViewSet(viewsets.ModelViewSet):
    queryset=Branch.objects.all()
    serializer_class=BranchSerializer
    permission_classes=[IsAuthenticatedOrReadOnly]

class EmployeeViewSet(viewsets.ReadOnlyModelViewSet):
    queryset=Employee.objects.select_related("user","branch").all()
    serializer_class=EmployeeSerializer

class ShiftViewSet(viewsets.ModelViewSet):
    queryset=Shift.objects.select_related("employee__user","branch").all()
    serializer_class=ShiftSerializer
    permission_classes=[IsAuthenticatedOrReadOnly]
    def perform_create(self,serializer):
        obj=serializer.save()
        obj.full_clean()
    def perform_update(self,serializer):
        obj=serializer.save()
        obj.full_clean()
