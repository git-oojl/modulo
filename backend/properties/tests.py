from decimal import Decimal
from tempfile import TemporaryDirectory

from django.test import TestCase
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from accounts.models import User
from organizations.models import Organization

from .models import Property


class PublicCatalogueTests(TestCase):
    def setUp(self):
        Organization.objects.create(name="Modulo", public_catalogue_enabled=True)
        self.advisor = User.objects.create_user(username="asesor", role=User.Role.ADVISOR)
        self.property = Property.objects.create(title="Casa visible", type=Property.Type.HOUSE, operation=Property.Operation.SALE, status=Property.Status.ACTIVE, price=Decimal("1200000"), city="Tijuana", address="Privada 123", public_location="Centro, Tijuana", advisor=self.advisor, is_public=True)

    def test_catalogue_hides_private_fields(self):
        response = APIClient().get("/api/v1/public/properties/")

        self.assertEqual(response.status_code, 200)
        data = response.json()["results"][0]
        self.assertEqual(data["public_location"], "Centro, Tijuana")
        self.assertNotIn("address", data)
        self.assertNotIn("advisor", data)

    def test_catalogue_status_is_public(self):
        response = APIClient().get("/api/v1/public/catalogue-status/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"enabled": True})

    def test_public_inquiry_creates_contact(self):
        response = APIClient().post("/api/v1/public/inquiries/", {"property": str(self.property.id), "name": "Interesada", "phone": "5550000001", "email": "interesada@example.test", "message": "Quiero conocerla.", "privacy_accepted": True}, format="json")

        self.assertEqual(response.status_code, 201)
        from contacts.models import Contact, PropertyInterest

        contact = Contact.objects.get(id=response.json()["id"])
        self.assertIsNone(contact.advisor)
        self.assertEqual(contact.source.name, "sitio_web")
        self.assertTrue(PropertyInterest.objects.filter(contact=contact, property=self.property).exists())

    def test_property_cannot_close_directly(self):
        manager = User.objects.create_user(username="gerencia", role=User.Role.MANAGER)
        client = APIClient()
        client.force_authenticate(manager)

        response = client.patch(f"/api/v1/properties/{self.property.id}/", {"status": "cerrada"}, format="json")

        self.assertEqual(response.status_code, 400)
        self.property.refresh_from_db()
        self.assertEqual(self.property.status, Property.Status.ACTIVE)

    def test_agent_cannot_reassign_property(self):
        other = User.objects.create_user(username="otro", role=User.Role.ADVISOR)
        client = APIClient()
        client.force_authenticate(self.advisor)
        response = client.patch(f"/api/v1/properties/{self.property.id}/", {"advisor_id": str(other.public_id)}, format="json")
        self.assertEqual(response.status_code, 403)
        self.property.refresh_from_db()
        self.assertEqual(self.property.advisor, self.advisor)

    def test_media_cover_can_be_changed_by_owner(self):
        client = APIClient()
        client.force_authenticate(self.advisor)
        with TemporaryDirectory() as directory, self.settings(MEDIA_ROOT=directory):
            url = f"/api/v1/properties/{self.property.id}/media/"
            first = client.post(url, {"file": SimpleUploadedFile("first.jpg", b"image", content_type="image/jpeg"), "is_cover": True}, format="multipart")
            second = client.post(url, {"file": SimpleUploadedFile("second.jpg", b"image", content_type="image/jpeg")}, format="multipart")
            self.assertEqual(first.status_code, 201)
            self.assertEqual(second.status_code, 201)
            self.assertEqual(client.patch(f"{url}{second.json()['id']}/", {"is_cover": True}, format="json").status_code, 200)
            self.assertEqual(list(self.property.media.filter(is_cover=True).values_list("id", flat=True)), [self.property.media.get(id=second.json()["id"]).id])
            pdf = client.post(url, {"file": SimpleUploadedFile("document.pdf", b"pdf", content_type="application/pdf"), "is_cover": True}, format="multipart")
            self.assertEqual(pdf.status_code, 400)
