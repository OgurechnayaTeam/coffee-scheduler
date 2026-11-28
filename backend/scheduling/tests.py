from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import AdminUser, User
from .serializers import UserRegistrationSerializer
from .views import UserViewSet


class AdminAccountTests(TestCase):
    def test_superuser_command_and_admin_form(self):
        call_command("createsuperuser", login="root", interactive=False, verbosity=0)
        root = AdminUser.objects.get(login="root")
        root.set_password("admin-pass-123")
        root.save()
        self.assertTrue(self.client.login(username="root", password="admin-pass-123"))
        response = self.client.post(reverse("admin:scheduling_adminuser_add"), {
            "login": "staff", "password1": "staff-pass-123", "password2": "staff-pass-123",
        })
        self.assertEqual(response.status_code, 302)
        staff = AdminUser.objects.get(login="staff")
        self.assertTrue(staff.is_staff)
        self.assertTrue(staff.check_password("staff-pass-123"))
        self.assertFalse(UserViewSet.queryset.exists())

    def test_scheduler_registration_requires_employee_fields(self):
        serializer = UserRegistrationSerializer(data={"login": "employee", "password": "coffee"})
        self.assertFalse(serializer.is_valid())
        self.assertIn("fam", serializer.errors)
        self.assertIn("name", serializer.errors)
        employee = User.objects.create_user("employee", "Last", "First")
        self.assertTrue(UserViewSet.queryset.filter(pk=employee.pk).exists())

    def test_admin_validates_through_auth_model(self):
        admin = AdminUser(login="administrator")
        admin.set_unusable_password()
        admin.full_clean()
        admin.save()
        account = User.objects.get(pk=admin.pk)
        account.full_clean()
        self.assertIsNone(account.dbegin)

    def test_shift_validation_on_create_and_partial_update(self):
        from datetime import timedelta
        from django.core.exceptions import ValidationError
        from django.utils import timezone
        from .models import Shift
        from .serializers import ShiftSerializer

        employee = User.objects.create_user("employee", "Last", "First")
        start = timezone.now()
        shift = Shift.objects.create(user=employee, date_shift=start.date(), dbegin=start,
                                     dend=start + timedelta(hours=1))
        data = {"user": employee.pk, "date_shift": start.date(), "dbegin": start,
                "dend": start + timedelta(hours=2)}
        self.assertFalse(ShiftSerializer(data=data).is_valid())
        self.assertTrue(ShiftSerializer(shift, data={"check_user": True}, partial=True).is_valid())
        with self.assertRaises(ValidationError):
            Shift().full_clean()
