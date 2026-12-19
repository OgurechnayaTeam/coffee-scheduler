from datetime import datetime, time, timedelta
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from rest_framework import status
from rest_framework.test import APITestCase

from .models import (
    AdminUser,
    Attestation,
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
from .serializers import ShiftSerializer, UserRegistrationSerializer
from .views import UserViewSet


class AdminAccountTests(TestCase):
    def test_superuser_command_and_admin_form(self):
        call_command("createsuperuser", login="root", interactive=False, verbosity=0)
        root = AdminUser.objects.get(login="root")
        root.set_password("admin-pass-123")
        root.save()
        self.assertTrue(self.client.login(username="root", password="admin-pass-123"))
        response = self.client.post(
            reverse("admin:scheduling_adminuser_add"),
            {
                "login": "staff",
                "password1": "staff-pass-123",
                "password2": "staff-pass-123",
            },
        )
        self.assertEqual(response.status_code, 302)
        staff = AdminUser.objects.get(login="staff")
        self.assertTrue(staff.is_staff)
        self.assertTrue(staff.check_password("staff-pass-123"))
        self.assertFalse(UserViewSet.queryset.exists())

    def test_scheduler_registration_requires_employee_fields(self):
        serializer = UserRegistrationSerializer(
            data={"login": "employee", "password": "coffee"}
        )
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
        from django.core.exceptions import ValidationError

        employee = User.objects.create_user("employee", "Last", "First")
        start = timezone.now()
        shift = Shift.objects.create(
            user=employee,
            date_shift=start.date(),
            dbegin=start,
            dend=start + timedelta(hours=1),
        )
        data = {
            "user": employee.pk,
            "date_shift": start.date(),
            "dbegin": start,
            "dend": start + timedelta(hours=2),
        }
        self.assertFalse(ShiftSerializer(data=data).is_valid())
        self.assertTrue(
            ShiftSerializer(shift, data={"check_user": True}, partial=True).is_valid()
        )
        with self.assertRaises(ValidationError):
            Shift().full_clean()


class BaseApiTests(APITestCase):
    def setUp(self):
        self.branch = Branch.objects.create(name="B1", address="A")
        self.branch2 = Branch.objects.create(name="B2", address="B")
        self.manager = User.objects.create_user(
            "manager", "M", "M", password="p",
            role=User.Role.MANAGER, branch=self.branch,
        )
        self.anna = User.objects.create_user(
            "anna", "A", "A", password="p",
            role=User.Role.BARISTA, branch=self.branch,
        )
        self.ivan = User.objects.create_user(
            "ivan", "I", "I", password="p",
            role=User.Role.INTERN, branch=self.branch,
        )
        self.olga = User.objects.create_user(
            "olga", "O", "O", password="p",
            role=User.Role.BARISTA, branch=self.branch2,
        )

    def auth(self, user):
        self.client.force_authenticate(user=user)

    def make_shift(self, user, date_shift=None, hour=12, duration=2, published=True):
        target = date_shift or timezone.localdate()
        tz = timezone.get_current_timezone()
        dbegin = timezone.make_aware(
            datetime.combine(target, time(hour, 0)), tz
        )
        return Shift.objects.create(
            user=user,
            branch=user.branch,
            date_shift=target,
            dbegin=dbegin,
            dend=dbegin + timedelta(hours=duration),
            is_published=published,
            create_user=self.manager,
        )


class AccessAndPublicationTests(BaseApiTests):
    def test_guest_cannot_read_shifts_and_users(self):
        self.auth(None)
        for url in ("/api/shifts/", "/api/users/"):
            r = self.client.get(url)
            self.assertIn(r.status_code, (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))

    def test_employee_cannot_create_or_update_shift(self):
        shift = self.make_shift(self.anna)
        self.auth(self.anna)
        r = self.client.post(
            "/api/shifts/",
            {
                "user": self.anna.id,
                "date_shift": str(timezone.localdate()),
                "dbegin": shift.dbegin.isoformat(),
                "dend": shift.dend.isoformat(),
            },
            format="json",
        )
        self.assertEqual(r.status_code, status.HTTP_403_FORBIDDEN)

        r = self.client.patch(
            f"/api/shifts/{shift.id}/",
            {"dend": (shift.dend + timedelta(hours=1)).isoformat()},
            format="json",
        )
        self.assertEqual(r.status_code, status.HTTP_403_FORBIDDEN)

    def test_draft_hidden_from_employee(self):
        draft = self.make_shift(self.anna, published=False)
        self.auth(self.anna)
        r = self.client.get("/api/shifts/")
        self.assertEqual(r.status_code, 200)
        ids = [s["id"] for s in r.data]
        self.assertNotIn(draft.id, ids)

        r = self.client.get(f"/api/shifts/{draft.id}/")
        self.assertEqual(r.status_code, status.HTTP_404_NOT_FOUND)

        self.auth(self.manager)
        r = self.client.get(f"/api/shifts/{draft.id}/")
        self.assertEqual(r.status_code, 200)

    def test_register_manager_forbidden(self):
        self.auth(None)
        r = self.client.post(
            "/api/register/",
            {
                "login": "hacker",
                "fam": "H",
                "name": "H",
                "password": "12345678",
                "role": User.Role.MANAGER,
            },
            format="json",
        )
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)


class WishAndVisitTests(BaseApiTests):
    def test_wish_author_filtering_and_toggle_check(self):
        self.auth(self.anna)
        r = self.client.post(
            "/api/shift-wishes/",
            {"leave_date": str(timezone.localdate()), "comment": "Могу после 12"},
            format="json",
        )
        self.assertEqual(r.status_code, status.HTTP_201_CREATED)
        wish_id = r.data["id"]

        r = self.client.get("/api/shift-wishes/")
        self.assertEqual(len(r.data), 1)

        r = self.client.post(
            f"/api/shift-wishes/{wish_id}/toggle_check/",
            {},
            format="json",
        )
        self.assertEqual(r.status_code, status.HTTP_403_FORBIDDEN)

        self.auth(self.manager)
        r = self.client.get("/api/shift-wishes/")
        self.assertEqual(len(r.data), 1)
        r = self.client.post(
            f"/api/shift-wishes/{wish_id}/toggle_check/",
            {},
            format="json",
        )
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.data["check_manager"])

    def test_check_in_late_and_check_out(self):
        now = timezone.now()
        shift = Shift.objects.create(
            user=self.anna,
            branch=self.branch,
            date_shift=timezone.localdate(),
            dbegin=now - timedelta(minutes=10),
            dend=now + timedelta(hours=2),
            is_published=True,
            create_user=self.manager,
        )
        self.auth(self.anna)
        r = self.client.post("/api/shift-visits/check_in/", {}, format="json")
        self.assertEqual(r.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r.data["status"], ShiftVisit.Status.LATE)
        self.assertGreaterEqual(r.data["late_minutes"], 10)
        visit_id = r.data["visit_id"]

        r = self.client.post(
            f"/api/shift-visits/{visit_id}/check_out/", {}, format="json"
        )
        self.assertEqual(r.status_code, 200)
        self.assertIn("worked_hours", r.data)

    def test_mark_absent(self):
        shift = self.make_shift(self.ivan, date_shift=timezone.localdate() - timedelta(days=1))
        self.auth(self.manager)
        r = self.client.post(
            f"/api/shifts/{shift.id}/mark_absent/", {}, format="json"
        )
        self.assertEqual(r.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r.data["status"], ShiftVisit.Status.ABSENT)


class SwapTests(BaseApiTests):
    def test_swap_flow(self):
        target = timezone.localdate() + timedelta(days=5)
        shift_a = self.make_shift(self.anna, date_shift=target, hour=12, duration=6)
        shift_i = self.make_shift(self.ivan, date_shift=target, hour=15, duration=5)

        self.auth(self.anna)
        r = self.client.post(
            "/api/shift-swap-requests/",
            {"shift": shift_a.id, "offered_to": self.ivan.id, "reason": "Учёба"},
            format="json",
        )
        self.assertEqual(r.status_code, status.HTTP_201_CREATED)
        swap_id = r.data["id"]
        self.assertEqual(r.data["status"], ShiftSwapRequest.Status.PENDING_COLLEAGUE)

        self.auth(self.ivan)
        r = self.client.post(
            f"/api/shift-swap-requests/{swap_id}/accept/", {}, format="json"
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["status"], ShiftSwapRequest.Status.PENDING_MANAGER)

        self.auth(self.manager)
        r = self.client.post(
            f"/api/shift-swap-requests/{swap_id}/approve/", {}, format="json"
        )
        self.assertEqual(r.status_code, 200)

        shift_a.refresh_from_db()
        shift_i.refresh_from_db()
        self.assertEqual(shift_a.user_id, self.ivan.id)
        self.assertEqual(shift_i.user_id, self.anna.id)
        self.assertTrue(
            ShiftHistory.objects.filter(
                action=ShiftHistory.ActionType.SWAPPED
            ).exists()
        )

    def test_swap_rejects_overlap_after_exchange(self):
        target = timezone.localdate() + timedelta(days=6)
        shift_a = self.make_shift(self.anna, date_shift=target, hour=12, duration=6)
        shift_i = self.make_shift(self.ivan, date_shift=target, hour=15, duration=5)
        self.make_shift(self.ivan, date_shift=target, hour=12, duration=1)

        self.auth(self.anna)
        r = self.client.post(
            "/api/shift-swap-requests/",
            {"shift": shift_a.id, "offered_to": self.ivan.id, "reason": "x"},
            format="json",
        )
        swap_id = r.data["id"]

        self.auth(self.ivan)
        self.client.post(f"/api/shift-swap-requests/{swap_id}/accept/", {}, format="json")

        self.auth(self.manager)
        r = self.client.post(
            f"/api/shift-swap-requests/{swap_id}/approve/", {}, format="json"
        )
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)


class StatsAndProfileTests(BaseApiTests):
    def test_stats_and_notices(self):
        shift = self.make_shift(self.anna, published=False)
        self.auth(self.manager)
        response = self.client.patch(f"/api/shifts/{shift.pk}/", {"is_published": True}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Notice.objects.filter(user=self.anna, shift=shift).exists())

        self.auth(self.anna)
        r = self.client.get("/api/notices/unread_count/")
        self.assertGreaterEqual(r.data["unread"], 1)

        r = self.client.get("/api/notices/")
        notice_id = r.data[0]["id"]
        r = self.client.post(f"/api/notices/{notice_id}/mark_read/", {}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.data["status"])

        self.auth(self.manager)
        r = self.client.get(
            f"/api/stats/hours/?from_date={timezone.localdate()}&to_date={timezone.localdate()}"
        )
        self.assertEqual(r.status_code, 200)
        self.assertIn("rows", r.data)
        self.assertIn("totals", r.data)

        self.auth(self.anna)
        r = self.client.get(f"/api/stats/hours/?user={self.ivan.id}")
        self.assertEqual(r.status_code, status.HTTP_403_FORBIDDEN)

    def test_profile_and_medical_permissions(self):
        MedicalCheckup.objects.create(
            user=self.anna,
            date_med=timezone.localdate(),
            status=MedicalCheckup.Status.PASSED,
        )
        MedicalCheckup.objects.create(
            user=self.ivan,
            date_med=timezone.localdate(),
            status=MedicalCheckup.Status.PASSED,
        )

        self.auth(self.anna)
        r = self.client.get("/api/users/me/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Пройден", r.data["medical_status"])

        r = self.client.get("/api/medical-checkups/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data), 1)

        r = self.client.post(
            "/api/medical-checkups/",
            {
                "user": self.anna.id,
                "date_med": str(timezone.localdate()),
                "status": MedicalCheckup.Status.PASSED,
            },
            format="json",
        )
        self.assertEqual(r.status_code, status.HTTP_403_FORBIDDEN)

        self.auth(self.manager)
        r = self.client.post(
            "/api/medical-checkups/",
            {
                "user": self.ivan.id,
                "date_med": str(timezone.localdate()),
                "status": MedicalCheckup.Status.SCHEDULED,
            },
            format="json",
        )
        self.assertEqual(r.status_code, status.HTTP_201_CREATED)


class BranchAndRoleTests(BaseApiTests):
    def test_branch_filter_and_roles(self):
        self.assertEqual(self.anna.role, User.Role.BARISTA)
        self.assertEqual(self.ivan.role, User.Role.INTERN)

        self.auth(self.manager)
        r = self.client.get(f"/api/users/?branch={self.branch.id}")
        logins = {u["login"] for u in r.data}
        self.assertIn("anna", logins)
        self.assertNotIn("olga", logins)

        shift_b2 = self.make_shift(self.olga)
        r = self.client.get(f"/api/shifts/?branch={self.branch.id}")
        ids = {s["id"] for s in r.data}
        self.assertNotIn(shift_b2.id, ids)


class CompatibilityTests(BaseApiTests):
    def test_shift_acceptance_is_owner_only_and_idempotent(self):
        shift = self.make_shift(self.anna)
        path = f"/api/shifts/{shift.pk}/accept/"
        self.auth(self.ivan)
        self.assertEqual(self.client.post(path, {"version": shift.version}).status_code, 403)
        self.auth(self.anna)
        self.assertTrue(self.client.post(path, {"version": shift.version}).data["check_user"])
        self.assertEqual(self.client.post(path, {"version": shift.version}).status_code, 200)
        shift.refresh_from_db()
        self.assertTrue(shift.check_user)
        self.assertEqual(shift.history.filter(changed_by=self.anna).count(), 1)

    def test_draft_does_not_affect_check_in_hours_or_history(self):
        draft = self.make_shift(self.anna, hour=8, published=False)
        ShiftHistory.objects.create(shift=draft, action="created", changed_by=self.manager)
        shift = self.make_shift(self.anna, hour=12)
        self.auth(self.anna)
        path = "/api/shift-visits/check_in/"
        self.assertEqual(self.client.post(path, {"shift": draft.pk}).status_code, 400)
        self.assertEqual(self.client.post(path).status_code, 201)
        self.assertEqual(ShiftVisit.objects.get().shift, shift)
        self.assertEqual(self.client.get("/api/shift-history/").data, [])
        self.assertEqual(self.client.get("/api/stats/hours/").data["totals"]["planned_minutes"], 120)

    def test_check_in_selected_shift_and_reject_absence_checkout(self):
        first = self.make_shift(self.anna, hour=8)
        second = self.make_shift(self.anna, hour=14)
        self.auth(self.manager)
        with patch("django.utils.timezone.now", return_value=first.dend):
            visit = self.client.post(f"/api/shifts/{first.pk}/mark_absent/").data
        self.auth(self.anna)
        self.assertEqual(self.client.post(f"/api/shift-visits/{visit['id']}/check_out/").status_code, 400)
        result = self.client.post("/api/shift-visits/check_in/", {"shift": second.pk})
        self.assertEqual(ShiftVisit.objects.get(pk=result.data["visit_id"]).shift, second)

    def test_directory_hides_coworker_results(self):
        MedicalCheckup.objects.create(user=self.ivan, date_med=timezone.localdate())
        self.auth(self.anna)
        users = self.client.get("/api/users/").data
        coworker = next(row for row in users if row["id"] == self.ivan.pk)
        self.assertNotIn("medical_status", coworker)
        self.assertNotIn("attestation_status", coworker)
        self.assertIn("medical_status", self.client.get("/api/users/me/").data)

    def test_only_one_offer_can_transfer_a_shift(self):
        shift = self.make_shift(self.anna)
        paths = []
        for employee in (self.ivan, self.olga):
            self.auth(self.anna)
            result = self.client.post("/api/shift-swap-requests/", {
                "shift": shift.pk, "offered_to": employee.pk, "requested_by": self.manager.pk,
            })
            self.assertEqual(result.data["requested_by"], self.anna.pk)
            path = f"/api/shift-swap-requests/{result.data['id']}/"
            paths.append(path)
            self.auth(employee)
            self.assertEqual(self.client.post(path + "accept/").status_code, 200)
        self.auth(self.manager)
        self.assertEqual(self.client.post(paths[0] + "approve/").status_code, 200)
        self.assertEqual(self.client.post(paths[1] + "approve/").status_code, 400)
        shift.refresh_from_db()
        self.assertEqual(shift.user, self.ivan)
        self.assertEqual(self.client.get(paths[1]).data["status"], "rejected")

    def test_approved_offer_cannot_overwrite_a_reassignment(self):
        shift = self.make_shift(self.anna)
        offer = ShiftSwapRequest.objects.create(
            shift=shift, requested_by=self.anna, offered_to=self.ivan,
            status=ShiftSwapRequest.Status.PENDING_MANAGER, colleague_accepted=True,
        )
        self.auth(self.manager)
        result = self.client.patch(f"/api/shifts/{shift.pk}/", {"user": self.olga.pk}, format="json")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(self.client.post(f"/api/shift-swap-requests/{offer.pk}/approve/").status_code, 400)
        shift.refresh_from_db()
        self.assertEqual(shift.user, self.olga)

    def test_report_uses_shift_location(self):
        shift = self.make_shift(self.anna)
        shift.branch = self.branch2
        shift.save()
        self.auth(self.anna)
        result = self.client.get("/api/stats/hours/")
        self.assertEqual(result.data["rows"][0]["branch"], self.branch2.name)
