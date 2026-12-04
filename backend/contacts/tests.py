from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from .models import Contact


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
