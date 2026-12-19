import os
from datetime import date, timedelta
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command, CommandError
from django.test import TestCase
from django.utils import timezone

from .models import Branch, Shift, ShiftSwapRequest, ShiftVisit, User


class SeedDemoTests(TestCase):
    def seed(self, *args, password=""):
        output = StringIO()
        with patch.dict(os.environ, DEMO_PASSWORD=password):
            call_command("seed_demo", *args, stdout=output)
        return output.getvalue()

    def test_generated_password_and_schedule(self):
        day = timezone.localdate()
        output = self.seed()
        password = output.split("Generated demo password for these accounts: ")[1].strip()
        self.assertCountEqual(Branch.objects.values_list("name", flat=True), ["Центр", "Парк"])
        self.assertEqual(User.objects.count(), 6)
        self.assertFalse(User.objects.filter(is_staff=True).exists())
        self.assertEqual(Shift.objects.count(), 24)
        self.assertEqual(ShiftVisit.objects.count(), 4)
        self.assertEqual(ShiftSwapRequest.objects.count(), 2)
        for shift in Shift.objects.all():
            shift.full_clean()
        sessions = {}
        for login in ("demo_manager", "demo_anna", "demo_ivan"):
            response = self.client.post("/api/login/", {"login": login, "password": password})
            self.assertEqual(response.status_code, 200)
            headers = {"Authorization": f"Token {response.json()['token']}"}
            sessions[login] = headers
            schedule = self.client.get("/api/shifts/", headers=headers).json()
            self.assertEqual(any(not row["is_published"] for row in schedule), login == "demo_manager")
        manager = User.objects.get(login="demo_manager")
        self.assertEqual(manager.shifts.filter(is_published=True).count(), 3)
        self.assertEqual(manager.wishes.get().leave_date, day + timedelta(days=3))
        anna = User.objects.get(login="demo_anna")
        self.assertTrue(anna.shifts.filter(date_shift=day, is_published=True).exists())
        self.assertEqual(anna.wishes.get().leave_date, day + timedelta(days=1))
        check_in = self.client.post("/api/shift-visits/check_in/", headers=sessions["demo_anna"])
        self.assertEqual(check_in.status_code, 201)

        for swap in ShiftSwapRequest.objects.all():
            path = f"/api/shift-swap-requests/{swap.pk}/"
            if swap.status == ShiftSwapRequest.Status.PENDING_COLLEAGUE:
                accepted = self.client.post(path + "accept/", headers=sessions["demo_ivan"])
                self.assertEqual(accepted.status_code, 200)
            approved = self.client.post(path + "approve/", headers=sessions["demo_manager"])
            self.assertEqual(approved.status_code, 200)
            swap.shift.refresh_from_db()
            self.assertEqual(swap.shift.user, swap.offered_to)

    def test_repeat_run_preserves_credentials_and_edits(self):
        other = User.objects.create_user("anna", "А", "Б")
        output = self.seed("--date", "2027-01-03", password="fixture-password")
        self.assertNotIn("fixture-password", output)
        shift = Shift.objects.get(user__login="demo_anna", date_shift=date(2027, 1, 3))
        shift.check_user = True
        shift.save()
        self.assertIn("No changes", self.seed(password="new-password"))
        shift.refresh_from_db()
        self.assertTrue(shift.check_user)
        self.assertTrue(shift.user.check_password("fixture-password"))
        self.assertEqual(User.objects.count(), 7)
        self.assertCountEqual(Branch.objects.values_list("name", flat=True), ["Центр", "Парк"])
        self.assertEqual(Shift.objects.count(), 24)
        self.assertFalse(other.shifts.exists())

    def test_login_collision_and_custom_prefix(self):
        User.objects.create_superuser("demo_manager", password="admin-password")
        with self.assertRaises(CommandError):
            self.seed()
        self.assertFalse(Branch.objects.exists())
        self.seed("--prefix", "training")
        self.assertTrue(User.objects.get(login="demo_manager").check_password("admin-password"))
        self.assertTrue(User.objects.filter(login="training_manager", role=User.Role.MANAGER).exists())

    def test_failed_schedule_rolls_back_accounts(self):
        with patch("scheduling.management.commands.seed_demo.seed_schedule", side_effect=ValueError):
            with self.assertRaises(ValueError):
                self.seed()
        self.assertFalse(User.objects.exists())
        self.assertFalse(Branch.objects.exists())
