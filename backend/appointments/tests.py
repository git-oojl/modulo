from datetime import timedelta

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from contacts.models import Contact, ContactActivity, FollowUp

from .models import Appointment
from .services import complete_appointment


class AppointmentServiceTests(TestCase):
    def setUp(self):
        self.advisor = User.objects.create_user(username="asesor", role=User.Role.ADVISOR)
        self.contact = Contact.objects.create(name="Andrea", phone="5550000000", advisor=self.advisor)
        self.appointment = Appointment.objects.create(contact=self.contact, advisor=self.advisor, starts_at=timezone.now() + timedelta(days=1))

    def test_complete_creates_followup(self):
        complete_appointment(appointment=self.appointment, actor=self.advisor, result="Visita realizada.", next_follow_up_at=timezone.now() + timedelta(days=2), follow_up_note="Enviar propuesta.")

        self.appointment.refresh_from_db()
        self.assertEqual(self.appointment.status, Appointment.Status.COMPLETED)
        self.assertTrue(ContactActivity.objects.filter(contact=self.contact, content="Visita realizada.").exists())
        self.assertTrue(FollowUp.objects.filter(contact=self.contact, note="Enviar propuesta.").exists())

    def test_manager_default_advisor(self):
        manager = User.objects.create_user(username="gerencia", role=User.Role.MANAGER)
        client = APIClient()
        client.force_authenticate(manager)

        response = client.post(
            "/api/v1/appointments/",
            {"contact": str(self.contact.id), "purpose": Appointment.Purpose.VISIT, "starts_at": (timezone.now() + timedelta(days=3)).isoformat()},
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(Appointment.objects.get(id=response.json()["id"]).advisor, manager)

    def test_list_query_count(self):
        client = APIClient()
        client.force_authenticate(self.advisor)
        with CaptureQueriesContext(connection) as initial_queries:
            self.assertEqual(client.get("/api/v1/appointments/").status_code, 200)

        for _ in range(4):
            Appointment.objects.create(contact=self.contact, advisor=self.advisor, starts_at=timezone.now())

        with CaptureQueriesContext(connection) as multiple_queries:
            self.assertEqual(client.get("/api/v1/appointments/").status_code, 200)
        self.assertEqual(len(multiple_queries), len(initial_queries))

    def test_terminal_status_guards(self):
        client = APIClient()
        client.force_authenticate(self.advisor)
        self.appointment.status = Appointment.Status.CANCELLED
        self.appointment.save(update_fields=("status",))
        self.assertEqual(client.post(f"/api/v1/appointments/{self.appointment.id}/complete/", {"result": "Visita"}, format="json").status_code, 400)
        self.appointment.status = Appointment.Status.COMPLETED
        self.appointment.result = "Visita realizada"
        self.appointment.save(update_fields=("status", "result"))
        self.assertEqual(client.delete(f"/api/v1/appointments/{self.appointment.id}/").status_code, 400)
        self.assertEqual(client.patch(f"/api/v1/appointments/{self.appointment.id}/", {"status": "programada"}, format="json").status_code, 400)

    def test_correct_result_preserves_history(self):
        complete_appointment(appointment=self.appointment, actor=self.advisor, result="Visita inicial")
        client = APIClient()
        client.force_authenticate(self.advisor)
        response = client.post(f"/api/v1/appointments/{self.appointment.id}/correct-result/", {"result": "Visita corregida"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.appointment.refresh_from_db()
        self.assertEqual(self.appointment.result, "Visita corregida")
        self.assertTrue(ContactActivity.objects.filter(contact=self.contact, content="Visita inicial").exists())
        self.assertTrue(ContactActivity.objects.filter(contact=self.contact, content="Detalle de la cita actualizado: Visita corregida").exists())

    def test_complete_without_details_and_edit_them_later(self):
        client = APIClient()
        client.force_authenticate(self.advisor)
        url = f"/api/v1/appointments/{self.appointment.id}/"
        response = client.post(url + "complete/", {}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["result"], "")
        self.assertTrue(ContactActivity.objects.filter(contact=self.contact, content="Cita completada.").exists())
        self.assertEqual(client.patch(url, {"notes": "Nota general"}, format="json").status_code, 200)
        self.assertEqual(client.post(url + "correct-result/", {"result": "Visita con familia"}, format="json").status_code, 200)
        self.assertEqual(client.post(url + "correct-result/", {"result": ""}, format="json").status_code, 200)
        self.appointment.refresh_from_db()
        self.assertEqual(self.appointment.result, "")
        self.assertTrue(ContactActivity.objects.filter(contact=self.contact, content="Detalle de la cita eliminado.").exists())

    def test_details_can_be_set_before_completing_and_are_retained(self):
        client = APIClient()
        client.force_authenticate(self.advisor)
        url = f"/api/v1/appointments/{self.appointment.id}/"
        self.assertEqual(client.post(url + "correct-result/", {"result": "Llevar planos"}, format="json").status_code, 200)
        response = client.post(url + "complete/", {}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["result"], "Llevar planos")

    def test_agent_cannot_reassign_appointment_to_other_contact_or_agent(self):
        other = User.objects.create_user(username="other", role=User.Role.ADVISOR)
        other_contact = Contact.objects.create(name="Other", phone="5550000001", advisor=other)
        client = APIClient()
        client.force_authenticate(self.advisor)
        url = f"/api/v1/appointments/{self.appointment.id}/"
        self.assertEqual(client.patch(url, {"advisor_id": str(other.public_id)}, format="json").status_code, 403)
        self.assertEqual(client.patch(url, {"contact": str(other_contact.id)}, format="json").status_code, 403)
