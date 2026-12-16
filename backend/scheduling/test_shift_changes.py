from datetime import timedelta
from unittest.mock import patch

from django.db.models import ProtectedError
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Notice, Shift, ShiftHistory, ShiftSwapRequest, ShiftVisit, User
from .tests import BaseApiTests


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class ShiftChangeTests(BaseApiTests):
    def setUp(self):
        super().setUp()
        self.auth(self.manager)
        self.tomorrow = timezone.localdate() + timedelta(days=1)

    def test_completed_shift_keeps_recorded_hours_and_lateness(self):
        shift = self.make_shift(self.anna, timezone.localdate() - timedelta(days=1), duration=6)
        visit = ShiftVisit.objects.create(
            shift=shift, user=self.anna, dbegin=shift.dbegin + timedelta(minutes=10),
            dend=shift.dend, late_minutes=10, status=ShiftVisit.Status.LATE,
        )
        path = f"/api/shifts/{shift.pk}/"
        self.assertTrue(self.client.get(path).data["has_attendance"])
        for change in ({"user": self.ivan.pk}, {"is_published": False},
                       {"dend": shift.dend + timedelta(hours=1)}, {"branch": self.branch2.pk}):
            with self.subTest(change=change):
                self.assertEqual(self.client.patch(path, change, format="json").status_code, 400)
        self.assertEqual(self.client.delete(path).status_code, 400)
        self.assertEqual(self.client.delete(f"/api/users/{self.anna.pk}/").status_code, 400)
        with self.assertRaises(ProtectedError):
            shift.delete()
        self.assertTrue(ShiftVisit.objects.filter(pk=visit.pk, shift=shift).exists())
        self.assertFalse(ShiftHistory.objects.exists())
        self.assertFalse(Notice.objects.exists())

        self.auth(self.anna)
        self.assertNotIn("has_attendance", self.client.get(path).data)
        totals = self.client.get("/api/stats/hours/").data["totals"]
        self.assertEqual((totals["actual_minutes"], totals["late_minutes"]), (350, 10))

    def test_open_visit_and_absence_also_protect_shifts(self):
        for employee, state in ((self.anna, ShiftVisit.Status.ON_TIME), (self.ivan, ShiftVisit.Status.ABSENT)):
            shift = self.make_shift(employee)
            ShiftVisit.objects.create(shift=shift, user=employee, status=state)
            self.assertEqual(self.client.delete(f"/api/shifts/{shift.pk}/").status_code, 400)
        untouched = self.make_shift(self.olga)
        self.assertEqual(self.client.delete(f"/api/shifts/{untouched.pk}/").status_code, 204)
        self.assertTrue(ShiftHistory.objects.filter(action="deleted", old_data__id=untouched.pk).exists())

    def test_confirmation_requires_the_version_the_employee_saw(self):
        shift = self.make_shift(self.anna, self.tomorrow, duration=5)
        path = f"/api/shifts/{shift.pk}/"
        self.auth(self.anna)
        original = self.client.get(path).data["version"]
        self.auth(self.manager)
        edit = self.client.patch(path, {"dend": shift.dend + timedelta(hours=2), "check_user": True})
        self.assertEqual(edit.status_code, 200)
        self.assertGreater(edit.data["version"], original)
        self.auth(self.anna)
        confirm = path + "accept/"
        self.assertEqual(self.client.post(confirm).status_code, 400)
        self.assertEqual(self.client.post(confirm, {"version": original}).status_code, 409)
        shift.refresh_from_db()
        self.assertFalse(shift.check_user)
        self.assertFalse(shift.history.filter(changed_by=self.anna).exists())
        self.assertEqual(self.client.post(confirm, {"version": edit.data["version"]}).status_code, 200)
        shift.refresh_from_db()
        self.assertTrue(shift.check_user)
        self.auth(self.manager)
        self.client.patch(path, {"branch": self.branch2.pk})
        shift.refresh_from_db()
        self.assertFalse(shift.check_user)

    def test_reassignment_notifies_both_people_using_their_own_times(self):
        shift = self.make_shift(self.anna, self.tomorrow, duration=5)
        path = f"/api/shifts/{shift.pk}/"
        result = self.client.patch(path, {"user": self.ivan.pk, "dend": shift.dend + timedelta(hours=1)})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(shift.notices.count(), 2)
        removed = shift.notices.get(user=self.anna)
        self.assertIn("отменена", removed.text)
        self.assertIn("12:00–17:00", removed.text)
        self.assertIn("12:00–18:00", shift.notices.get(user=self.ivan).text)
        self.assertEqual(shift.history.get().old_data["user"], self.anna.pk)
        self.client.patch(path, {"dend": shift.dend})
        self.assertEqual(shift.notices.filter(user=self.ivan).count(), 2)
        self.assertEqual(shift.notices.filter(user=self.anna).count(), 1)

    def test_draft_reassignment_stays_private(self):
        shift = self.make_shift(self.anna, self.tomorrow, published=False)
        path = f"/api/shifts/{shift.pk}/"
        self.assertEqual(self.client.patch(path, {"user": self.ivan.pk}).status_code, 200)
        self.assertFalse(Notice.objects.exists())
        self.assertEqual(self.client.post("/api/shifts/publish_all/").status_code, 200)
        self.assertEqual(Notice.objects.get().user, self.ivan)
        self.assertEqual(shift.history.count(), 2)

    def test_admin_edits_invalidate_confirmations_and_respect_attendance(self):
        admin = User.objects.create_superuser("root", "admin-password")
        self.client.force_login(admin)
        shift = self.make_shift(self.anna, date_shift=timezone.localdate() - timedelta(days=1))
        shift.check_user = True
        shift.save()
        path = reverse("admin:scheduling_shift_change", args=[shift.pk])
        data = {
            "user": self.ivan.pk, "branch": self.branch.pk, "is_published": "on",
            "date_shift": shift.date_shift, "dbegin_0": shift.date_shift, "dbegin_1": "12:00",
            "dend_0": shift.date_shift, "dend_1": "14:00", "create_user": self.manager.pk,
        }
        result = self.client.post(path, data)
        self.assertEqual(result.status_code, 302)
        shift.refresh_from_db()
        self.assertEqual(shift.version, 2)
        self.assertFalse(shift.check_user)
        self.assertEqual(shift.notices.count(), 2)
        ShiftVisit.objects.create(shift=shift, user=self.ivan)
        self.assertEqual(self.client.post(path, {**data, "user": self.anna.pk}).status_code, 403)
        shift.refresh_from_db()
        self.assertEqual(shift.user, self.ivan)

    def test_unavailable_employees_cannot_be_assigned_or_published(self):
        shift = self.make_shift(self.anna, self.tomorrow)
        draft = self.make_shift(self.ivan, self.tomorrow, hour=9, published=False)
        other = self.make_shift(self.olga, self.tomorrow, published=False)
        for active, vacation in ((False, False), (True, True)):
            with self.subTest(active=active, vacation=vacation):
                self.ivan.is_active, self.ivan.on_vacation = active, vacation
                self.ivan.save()
                creation = self.client.post("/api/shifts/", {
                    "date_shift": self.tomorrow, "dbegin": shift.dbegin, "dend": shift.dend,
                    "user": self.ivan.pk,
                }, format="json")
                self.assertEqual(creation.status_code, 400)
                self.assertEqual(self.client.patch(f"/api/shifts/{shift.pk}/", {"user": self.ivan.pk}).status_code, 400)
                publish = self.client.patch(f"/api/shifts/{draft.pk}/", {"is_published": True}, format="json")
                self.assertEqual(publish.status_code, 400)
                self.assertEqual(self.client.post("/api/shifts/publish_all/").status_code, 400)
        self.assertEqual(Shift.objects.count(), 3)
        self.assertFalse(Shift.objects.filter(pk__in=[draft.pk, other.pk], is_published=True).exists())
        self.assertFalse(Notice.objects.exists())
        # A manager can move the unavailable employee's draft to an available colleague.
        self.assertEqual(self.client.patch(f"/api/shifts/{draft.pk}/", {"user": self.anna.pk}).status_code, 200)

    def test_swap_rechecks_both_recipients_after_agreement(self):
        first = self.make_shift(self.anna, self.tomorrow)
        second = self.make_shift(self.ivan, self.tomorrow, hour=15)
        offer = ShiftSwapRequest.objects.create(
            shift=first, requested_by=self.anna, offered_to=self.ivan,
            status=ShiftSwapRequest.Status.PENDING_MANAGER, colleague_accepted=True,
        )
        for user in (self.anna, self.ivan):
            user.on_vacation = True
            user.save()
            response = self.client.post(f"/api/shift-swap-requests/{offer.pk}/approve/")
            self.assertEqual(response.status_code, 400)
            user.on_vacation = False
            user.save()
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual((first.user, second.user), (self.anna, self.ivan))
        self.assertFalse(Notice.objects.exists())
        self.ivan.is_active = False
        self.ivan.save()
        self.auth(self.anna)
        response = self.client.post("/api/shift-swap-requests/", {"shift": first.pk, "offered_to": self.ivan.pk})
        self.assertEqual(response.status_code, 400)

    def test_absence_is_allowed_only_from_the_scheduled_start(self):
        shift = self.make_shift(self.anna, self.tomorrow)
        path = f"/api/shifts/{shift.pk}/mark_absent/"
        self.assertEqual(self.client.post(path).status_code, 400)
        with patch("django.utils.timezone.now", return_value=shift.dbegin - timedelta(seconds=1)):
            self.assertEqual(self.client.post(path).status_code, 400)
        self.assertFalse(Notice.objects.exists())
        self.assertFalse(ShiftVisit.objects.exists())
        with patch("django.utils.timezone.now", return_value=shift.dbegin):
            self.assertEqual(self.client.post(path).status_code, 201)
        self.assertEqual(ShiftVisit.objects.get().status, ShiftVisit.Status.ABSENT)
