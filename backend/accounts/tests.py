from django.test import TestCase
from rest_framework.test import APIClient

from .models import AccessRequest, AdvisorProfile, User


class SessionAuthenticationTests(TestCase):
    def test_login_acepta_correo_y_retorna_usuario_publico(self):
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


class AccessRequestTests(TestCase):
    def test_solicitud_publica_exige_aviso_y_administrador_puede_aprobarla(self):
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
        approved = client.post(f"/api/v1/users/access-requests/{request.public_id}/approve/", format="json")
        self.assertEqual(approved.status_code, 200)
        request.refresh_from_db()
        self.assertEqual(request.status, AccessRequest.Status.APPROVED)
        self.assertEqual(request.reviewed_by, admin)


class OwnProfileTests(TestCase):
    def test_asesor_actualiza_solo_su_perfil_sin_cambiar_rol(self):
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

    def test_perfil_requiere_sesion_y_rechaza_correo_duplicado(self):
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
