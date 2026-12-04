from django.test import TestCase
from rest_framework.test import APIClient

from .models import AccessRequest, AdvisorProfile, User


class SessionAuthenticationTests(TestCase):
    def test_email_login(self):
        user = User.objects.create_user(
            username="asesora",
            email="asesora@example.test",
            password="DemoPassword123!",
            role=User.Role.ADVISOR,
        )

        response = APIClient().post(
            "/api/v1/auth/login/",
            {"username": "asesora@example.test", "password": "DemoPassword123!"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["id"], str(user.public_id))
        self.assertNotIn("password", response.json())

    def test_admin_user_list_returns_users(self):
        admin = User.objects.create_user(username="admin", role=User.Role.ADMIN)
        User.objects.create_user(username="advisor", role=User.Role.ADVISOR)
        client = APIClient()
        client.force_authenticate(admin)
        response = client.get("/api/v1/users/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual({user["username"] for user in response.json()["results"]}, {"admin", "advisor"})

    def test_admin_password_update_is_hashed(self):
        admin = User.objects.create_user(username="admin", role=User.Role.ADMIN)
        user = User.objects.create_user(username="advisor", role=User.Role.ADVISOR)
        client = APIClient()
        client.force_authenticate(admin)
        self.assertEqual(client.patch(f"/api/v1/users/{user.public_id}/", {"password": "TemporaryPassword123!"}, format="json").status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.check_password("TemporaryPassword123!"))
        self.assertNotEqual(user.password, "TemporaryPassword123!")


class AccessRequestTests(TestCase):
    def test_access_request_approval(self):
        client = APIClient()
        rejected = client.post(
            "/api/v1/auth/access-requests/",
            {"name": "María López", "email": "maria@example.test", "requested_role": "asesor", "privacy_accepted": False},
            format="json",
        )
        self.assertEqual(rejected.status_code, 400)

        created = client.post(
            "/api/v1/auth/access-requests/",
            {"name": "María López", "email": "maria@example.test", "phone": "6641234567", "requested_role": "asesor", "privacy_accepted": True},
            format="json",
        )
        self.assertEqual(created.status_code, 201)
        request = AccessRequest.objects.get(public_id=created.json()["id"])
        self.assertEqual(request.status, AccessRequest.Status.PENDING)

        admin = User.objects.create_superuser(username="admin", email="admin@example.test", password="DemoPassword123!")
        client.force_authenticate(admin)
        self.assertEqual(client.post(f"/api/v1/users/access-requests/{request.public_id}/approve/", {"username": "maria", "password": "short"}, format="json").status_code, 400)
        request.refresh_from_db()
        self.assertEqual(request.status, AccessRequest.Status.PENDING)
        approved = client.post(f"/api/v1/users/access-requests/{request.public_id}/approve/", {"username": "maria", "password": "TemporaryPassword123!", "role": "asesor"}, format="json")
        self.assertEqual(approved.status_code, 200)
        request.refresh_from_db()
        self.assertEqual(request.status, AccessRequest.Status.APPROVED)
        self.assertEqual(request.reviewed_by, admin)
        created_user = User.objects.get(username="maria")
        self.assertTrue(created_user.check_password("TemporaryPassword123!"))
        self.assertEqual(created_user.advisor_profile.phone, "6641234567")
        self.assertEqual(client.post(f"/api/v1/users/access-requests/{request.public_id}/approve/", {"username": "maria2", "password": "TemporaryPassword123!"}, format="json").status_code, 400)
        detail = client.get(f"/api/v1/agents/{created_user.public_id}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["phone"], "6641234567")


class OwnProfileTests(TestCase):
    def test_profile_update_is_scoped(self):
        advisor = User.objects.create_user(username="asesor", role=User.Role.ADVISOR, email="asesor@example.test")
        other = User.objects.create_user(username="otra", role=User.Role.ADVISOR)
        client = APIClient()
        client.force_authenticate(advisor)

        response = client.patch("/api/v1/auth/profile/", {
            "first_name": "Camila", "phone": "6641234567", "license_number": "BC-123", "role": "administrador", "id": str(other.public_id),
        }, format="json")

        self.assertEqual(response.status_code, 200)
        advisor.refresh_from_db()
        other.refresh_from_db()
        self.assertEqual(advisor.first_name, "Camila")
        self.assertEqual(advisor.role, User.Role.ADVISOR)
        self.assertEqual(other.first_name, "")
        self.assertEqual(AdvisorProfile.objects.get(user=advisor).phone, "6641234567")
        self.assertEqual(response.json()["license_number"], "BC-123")

    def test_profile_auth_and_unique_email(self):
        user = User.objects.create_user(username="uno", email="uno@example.test")
        User.objects.create_user(username="dos", email="dos@example.test")
        client = APIClient()
        self.assertIn(client.get("/api/v1/auth/profile/").status_code, (401, 403))
        client.force_authenticate(user)
        profile = client.get("/api/v1/auth/profile/")
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.json()["phone"], "")
        self.assertEqual(profile.json()["license_number"], "")
        self.assertEqual(client.patch("/api/v1/auth/profile/", {"email": "DOS@example.test"}, format="json").status_code, 400)
