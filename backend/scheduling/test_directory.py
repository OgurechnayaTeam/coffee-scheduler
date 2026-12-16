from django.urls import reverse
from rest_framework.test import APITestCase

from .models import Branch, User


class DirectoryTests(APITestCase):
    def setUp(self):
        self.branch = Branch.objects.create(name="Центр")
        self.manager = User.objects.create_user("manager", "Громова", "Мария", role=User.Role.MANAGER)
        self.employee = User.objects.create_user(
            "employee", "Петрова", "Анна", password="before-test", token="original",
        )
        self.client.force_authenticate(self.manager)
        self.url = reverse("user-detail", args=[self.employee.pk])
        self.directory = reverse("user-list")

    def test_manager_creates_employee_and_new_login_works(self):
        payload = {
            "fam": "Орлова", "name": "Ольга", "otch": "Ивановна", "role": User.Role.BARISTA,
            "position": User.Position.SENIOR_BARISTA, "branch": self.branch.pk,
            "login": "olga", "password": "new-account-123", "is_staff": True, "is_superuser": True,
        }
        response = self.client.post(self.directory, payload, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertNotIn("password", response.data)
        self.assertNotIn("token", response.data)
        saved = User.objects.get(pk=response.data["id"])
        self.assertTrue(saved.check_password(payload["password"]))
        self.assertFalse(saved.is_staff or saved.is_superuser)
        self.assertEqual(saved.branch, self.branch)
        self.assertEqual(saved.otch, "Ивановна")
        self.assertEqual(saved.position, User.Position.SENIOR_BARISTA)
        self.client.force_authenticate(None)
        login = self.client.post("/api/login/", {"login": "olga", "password": payload["password"]})
        self.assertEqual(login.status_code, 200)
        self.assertEqual(login.data["role"], User.Role.BARISTA)

    def test_title_and_vacation_are_independent_of_permissions(self):
        response = self.client.patch(self.url, {
            "on_vacation": True, "position": User.Position.MANAGER, "fam": "Орлова",
        }, format="json")
        self.assertEqual(response.status_code, 200)
        self.employee.refresh_from_db()
        self.assertEqual(self.employee.fam, "Орлова")
        self.assertTrue(self.employee.on_vacation and self.employee.is_active)
        self.assertEqual(self.employee.role, User.Role.EMPLOYEE)
        self.assertTrue(self.employee.check_password("before-test"))
        self.assertEqual(self.employee.token, "original")
        row = self.client.get(self.url).data
        self.assertTrue(row["on_vacation"])
        self.assertEqual(row["position"], User.Position.MANAGER)

    def test_role_change_revokes_previous_session(self):
        response = self.client.patch(self.url, {"role": User.Role.COOK}, format="json")
        self.assertEqual(response.status_code, 200)
        self.employee.refresh_from_db()
        self.assertEqual(self.employee.role, User.Role.COOK)
        self.assertIsNone(self.employee.token)
        self.assertTrue(self.employee.check_password("before-test"))

    def test_change_password_and_disable_account(self):
        response = self.client.patch(self.url, {"password": "changed-test-123"})
        self.assertEqual(response.status_code, 200)
        self.employee.refresh_from_db()
        self.assertIsNone(self.employee.token)
        self.assertTrue(self.employee.check_password("changed-test-123"))
        self.assertNotIn("password", response.data)
        self.client.patch(self.url, {"is_active": False}, format="json")
        self.client.force_authenticate(None)
        login = self.client.post("/api/login/", {"login": "employee", "password": "changed-test-123"})
        self.assertEqual(login.status_code, 401)

    def test_invalid_data_leaves_account_unchanged(self):
        for invalid in ({"login": "manager"}, {"password": "short"}, {"role": None}):
            r = self.client.patch(self.url, {"fam": "Другая", **invalid}, format="json")
            self.assertEqual(r.status_code, 400)
        self.employee.refresh_from_db()
        self.assertEqual(self.employee.fam, "Петрова")
        self.assertEqual(self.employee.token, "original")

    def test_employees_have_read_only_directory_and_private_profile(self):
        self.client.force_authenticate(self.employee)
        for result in (self.client.get(self.directory).data[0], self.client.get(self.url).data):
            for private in ("login", "token", "password", "birthday", "phonenumber", "medical_status"):
                self.assertNotIn(private, result)
        self.assertEqual(self.client.get("/api/users/me/").data["login"], "employee")
        self.assertEqual(self.client.post(self.directory, {}).status_code, 403)
        self.assertEqual(self.client.patch(self.url, {"role": User.Role.MANAGER}).status_code, 403)

    def test_protect_admin_accounts_and_manager_access(self):
        admin = User.objects.create_superuser("admin", password="test-admin-password")
        self.assertNotIn(admin.pk, [u["id"] for u in self.client.get(self.directory).data])
        self.employee.is_staff = True
        self.employee.save()
        self.assertEqual(self.client.patch(self.url, {"password": "test-password"}).status_code, 403)
        own = reverse("user-detail", args=[self.manager.pk])
        for data in ({"role": User.Role.EMPLOYEE}, {"is_active": False}):
            self.assertEqual(self.client.patch(own, data, format="json").status_code, 400)
