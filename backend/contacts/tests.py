from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from properties.models import Property
from .models import Contact, PropertyInterest


class ContactPermissionsTests(TestCase):
    def test_advisor_cannot_reassign_contact(self):
        advisor = User.objects.create_user(username="advisor", role=User.Role.ADVISOR)
        other = User.objects.create_user(username="other", role=User.Role.ADVISOR)
        contact = Contact.objects.create(name="Client", phone="5550000000", advisor=advisor)
        client = APIClient()
        client.force_authenticate(advisor)
        response = client.patch(f"/api/v1/contacts/{contact.id}/", {"advisor_id": str(other.public_id)}, format="json")
        self.assertEqual(response.status_code, 403)
        contact.refresh_from_db()
        self.assertEqual(contact.advisor, advisor)

    def test_manage_interests_and_respect_access(self):
        advisor = User.objects.create_user(username="advisor", role=User.Role.ADVISOR)
        other = User.objects.create_user(username="other", role=User.Role.ADVISOR)
        contact = Contact.objects.create(name="Client", phone="5550000000", advisor=advisor)
        other_contact = Contact.objects.create(name="Other", phone="5550000001", advisor=other)
        visible = Property.objects.create(title="Casa", type=Property.Type.HOUSE, operation=Property.Operation.SALE, status=Property.Status.ACTIVE, price=100, city="Tijuana", advisor=other)
        private = Property.objects.create(title="Borrador", type=Property.Type.HOUSE, operation=Property.Operation.SALE, status=Property.Status.DRAFT, price=100, city="Tijuana", advisor=other)
        client = APIClient()
        client.force_authenticate(advisor)
        url = f"/api/v1/contacts/{contact.id}/interests/"
        self.assertEqual(client.post(url, {"property_id": str(private.id)}, format="json").status_code, 403)
        response = client.post(url, {"property_id": str(visible.id), "note": "Visita"}, format="json")
        self.assertEqual(response.status_code, 201)
        interest_id = response.json()["id"]
        self.assertEqual(client.post(url, {"property_id": str(visible.id)}, format="json").status_code, 400)
        self.assertEqual(client.delete(f"/api/v1/contacts/{other_contact.id}/interests/{interest_id}/").status_code, 404)
        self.assertEqual(client.delete(f"{url}{interest_id}/").status_code, 204)
        self.assertFalse(PropertyInterest.objects.filter(id=interest_id).exists())

    def test_follow_up_can_be_rescheduled_only_while_pending(self):
        advisor = User.objects.create_user(username="advisor", role=User.Role.ADVISOR)
        other = User.objects.create_user(username="other", role=User.Role.ADVISOR)
        contact = Contact.objects.create(name="Client", phone="5550000000", advisor=advisor)
        client = APIClient()
        client.force_authenticate(advisor)
        url = f"/api/v1/contacts/{contact.id}/follow-ups/"
        data = {"due_at": timezone.now().isoformat(), "note": "Llamar"}
        self.assertEqual(client.post(url, {**data, "assigned_to_id": str(other.public_id)}, format="json").status_code, 403)
        response = client.post(url, data, format="json")
        self.assertEqual(response.status_code, 201)
        item = response.json()["id"]
        self.assertEqual(client.patch(f"{url}{item}/", {"note": "Enviar oferta"}, format="json").status_code, 200)
        self.assertEqual(client.post(f"{url}{item}/complete/").status_code, 200)
        self.assertEqual(client.patch(f"{url}{item}/", {"note": "Cambio"}, format="json").status_code, 400)
