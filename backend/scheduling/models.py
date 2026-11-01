from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

class Branch(models.Model):
    name = models.CharField(max_length=120)
    address = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)
    def __str__(self): return self.name

class Employee(models.Model):
    class Role(models.TextChoices):
        MANAGER = "manager", "Manager"
        EMPLOYEE = "employee", "Employee"
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="employee_profile")
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT, related_name="employees")
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.EMPLOYEE)
    phone = models.CharField(max_length=30, blank=True)
    def __str__(self): return self.user.get_full_name() or self.user.username

class Shift(models.Model):
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT, related_name="shifts")
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="shifts")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    notes = models.CharField(max_length=255, blank=True)
    is_published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["starts_at"]
        indexes = [models.Index(fields=["branch","starts_at"])]
    def clean(self):
        if self.ends_at <= self.starts_at: raise ValidationError("Shift end must be after its start.")
        if self.employee_id and Shift.objects.filter(employee=self.employee,starts_at__lt=self.ends_at,ends_at__gt=self.starts_at).exclude(pk=self.pk).exists():
            raise ValidationError("This employee already has an overlapping shift.")
    def __str__(self): return f"{self.employee} — {self.starts_at:%Y-%m-%d %H:%M}"

class AvailabilityRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
    employee = models.ForeignKey(Employee,on_delete=models.CASCADE,related_name="availability_requests")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    note = models.CharField(max_length=255,blank=True)
    status = models.CharField(max_length=20,choices=Status.choices,default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

class ShiftSwapRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
    shift = models.ForeignKey(Shift,on_delete=models.CASCADE,related_name="swap_requests")
    requested_by = models.ForeignKey(Employee,on_delete=models.CASCADE,related_name="swap_requests")
    offered_to = models.ForeignKey(Employee,on_delete=models.CASCADE,related_name="offered_swaps")
    status = models.CharField(max_length=20,choices=Status.choices,default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
