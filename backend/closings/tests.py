from datetime import date
from decimal import Decimal
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.test import TestCase
from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from accounts.models import User
from contacts.models import Contact
from properties.models import Property

from .models import Closing, CommissionEstimate
from .services import register_closing, void_closing


class ClosingServiceTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(username="gerencia", role=User.Role.MANAGER)
        self.advisor = User.objects.create_user(username="asesor", role=User.Role.ADVISOR)
        self.contact = Contact.objects.create(name="Andrea", phone="5550000000", advisor=self.advisor)
        self.property = Property.objects.create(title="Casa", type=Property.Type.HOUSE, operation=Property.Operation.SALE, status=Property.Status.ACTIVE, price=Decimal("100.00"), city="Tijuana", advisor=self.advisor, is_public=True)

    def test_agent_can_close_own_property_for_own_contact(self):
        other = User.objects.create_user(username="otro", role=User.Role.ADVISOR)
        client = APIClient()
        client.force_authenticate(self.advisor)
        payload = {"property": str(self.property.id), "contact": str(self.contact.id), "advisor_id": str(other.public_id), "operation": "venta", "closed_on": date.today().isoformat(), "amount": "100.00", "currency": "MXN"}
        response = client.post("/api/v1/closings/", payload, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(Closing.objects.get(id=response.data["id"]).advisor, self.advisor)

    def test_agent_cannot_close_another_agents_property_or_contact(self):
        other = User.objects.create_user(username="otro", role=User.Role.ADVISOR)
        other_contact = Contact.objects.create(name="Otro", phone="5550000001", advisor=other)
        other_property = Property.objects.create(title="Otra", type=Property.Type.HOUSE, operation=Property.Operation.SALE, status=Property.Status.ACTIVE, price=100, city="Tijuana", advisor=other)
        client = APIClient()
        client.force_authenticate(self.advisor)
        payload = {"property": str(self.property.id), "contact": str(other_contact.id), "operation": "venta", "closed_on": date.today().isoformat(), "amount": "100.00"}
        self.assertEqual(client.post("/api/v1/closings/", payload, format="json").status_code, 403)
        payload.update(property=str(other_property.id), contact=str(self.contact.id))
        self.assertEqual(client.post("/api/v1/closings/", payload, format="json").status_code, 403)
        self.assertFalse(Closing.objects.exists())

    def test_closing_withdraws_property(self):
        closing = register_closing(data={"property": self.property, "contact": self.contact, "advisor": self.advisor, "operation": "venta", "closed_on": date.today(), "amount": Decimal("100.00"), "currency": "MXN", "commission": {"percentage": Decimal("5.00")}}, actor=self.manager)

        self.property.refresh_from_db()
        self.assertEqual(self.property.status, Property.Status.CLOSED)
        self.assertFalse(self.property.is_public)
        self.assertEqual(closing.commission.amount, Decimal("5.00"))

    def test_void_does_not_reactivate(self):
        closing = register_closing(data={"property": self.property, "contact": self.contact, "advisor": self.advisor, "operation": "venta", "closed_on": date.today(), "amount": Decimal("100.00"), "currency": "MXN", "commission": {}}, actor=self.manager)
        void_closing(closing=closing, actor=self.manager)

        self.property.refresh_from_db()
        closing.refresh_from_db()
        self.assertEqual(closing.status, Closing.Status.VOID)
        self.assertEqual(self.property.status, Property.Status.CLOSED)

    def test_update_saves_commission(self):
        closing = register_closing(data={"property": self.property, "contact": self.contact, "advisor": self.advisor, "operation": "venta", "closed_on": date.today(), "amount": Decimal("100.00"), "currency": "MXN", "commission": {"percentage": Decimal("5.00")}}, actor=self.manager)
        client = APIClient()
        client.force_authenticate(self.manager)
        response = client.patch(f"/api/v1/closings/{closing.id}/", {"amount": "200.00", "commission": {"percentage": "8.00", "status": "reportada_pagada"}}, format="json")
        self.assertEqual(response.status_code, 200)
        closing.refresh_from_db()
        closing.commission.refresh_from_db()
        self.assertEqual(closing.commission.amount, Decimal("16.00"))
        self.assertEqual(closing.commission.status, "reportada_pagada")

    def test_trash_and_restore_void_closing(self):
        closing = register_closing(data={"property": self.property, "contact": self.contact, "advisor": self.advisor, "operation": "venta", "closed_on": date.today(), "amount": Decimal("100.00"), "currency": "MXN", "commission": {}}, actor=self.manager)
        client = APIClient()
        client.force_authenticate(self.manager)
        self.assertEqual(client.delete(f"/api/v1/closings/{closing.id}/").status_code, 400)
        void_closing(closing=closing, actor=self.manager)
        client.force_authenticate(self.advisor)
        self.assertEqual(client.delete(f"/api/v1/closings/{closing.id}/").status_code, 403)
        self.assertEqual(client.get("/api/v1/closings/?trash=1").status_code, 403)
        client.force_authenticate(self.manager)
        self.assertEqual(client.delete(f"/api/v1/closings/{closing.id}/").status_code, 204)
        self.assertEqual(client.get("/api/v1/closings/").json()["count"], 0)
        self.assertEqual(client.get("/api/v1/closings/?trash=1").json()["count"], 1)
        self.assertEqual(client.post(f"/api/v1/closings/{closing.id}/restore/").status_code, 200)
        closing.refresh_from_db()
        self.assertIsNone(closing.trashed_at)
        self.assertEqual(closing.status, Closing.Status.VOID)
        self.property.refresh_from_db()
        self.assertEqual(self.property.status, Property.Status.CLOSED)

    def test_void_commission_cannot_be_modified(self):
        closing = register_closing(data={"property": self.property, "contact": self.contact, "advisor": self.advisor, "operation": "venta", "closed_on": date.today(), "amount": Decimal("100.00"), "currency": "MXN", "commission": {}}, actor=self.manager)
        void_closing(closing=closing, actor=self.manager)
        client = APIClient()
        client.force_authenticate(self.manager)
        self.assertEqual(client.patch(f"/api/v1/closings/{closing.id}/commission/", {"percentage": "5"}, format="json").status_code, 400)

    def test_split_and_payment_confirmation(self):
        closing = register_closing(data={"property": self.property, "contact": self.contact, "advisor": self.advisor, "operation": "venta", "closed_on": date.today(), "amount": Decimal("101.00"), "currency": "MXN", "commission": {"percentage": Decimal("5"), "agent_share_percentage": Decimal("60")}}, actor=self.manager)
        client = APIClient()
        client.force_authenticate(self.manager)
        url = f"/api/v1/closings/{closing.id}/"
        data = client.get(url).json()["commission"]
        self.assertEqual(data["amount"], "5.05")
        self.assertEqual(data["agent_amount"], "3.03")
        self.assertEqual(data["business_amount"], "2.02")
        self.assertEqual(client.post(url + "confirm-payment/", {"confirmed": True}, format="json").status_code, 200)
        closing.commission.refresh_from_db()
        self.assertEqual(closing.commission.payment_confirmed_by, self.manager)
        self.assertEqual(closing.commission.status, CommissionEstimate.Status.REPORTED_PAID)
        self.assertEqual(client.patch(url, {"amount": "500.00"}, format="json").status_code, 400)
        self.assertEqual(client.patch(url + "commission/", {"agent_share_percentage": "80"}, format="json").status_code, 400)
        self.assertEqual(client.post(url + "confirm-payment/", {"confirmed": False}, format="json").status_code, 200)
        self.assertEqual(client.patch(url, {"amount": "500.00"}, format="json").status_code, 200)
        closing.commission.refresh_from_db()
        self.assertEqual(closing.commission.amount, Decimal("25.00"))
        client.force_authenticate(self.advisor)
        self.assertEqual(client.post(url + "confirm-payment/", {"confirmed": True}, format="json").status_code, 403)

    def test_proof_access_upload_validation_and_lock(self):
        closing = register_closing(data={"property": self.property, "contact": self.contact, "advisor": self.advisor, "operation": "venta", "closed_on": date.today(), "amount": Decimal("100.00"), "currency": "MXN", "commission": {"percentage": Decimal("5")}}, actor=self.manager)
        other = User.objects.create_user(username="other", role=User.Role.ADVISOR)
        field = CommissionEstimate._meta.get_field("payment_proof")
        url = f"/api/v1/closings/{closing.id}/payment-proof/"
        client = APIClient()
        with TemporaryDirectory() as directory, patch.object(field, "storage", FileSystemStorage(location=directory)):
            client.force_authenticate(self.manager)
            bad = SimpleUploadedFile("fake.pdf", b"not a pdf", content_type="application/pdf")
            self.assertEqual(client.post(url, {"file": bad}, format="multipart").status_code, 400)
            proof = SimpleUploadedFile("payment.pdf", b"%PDF-1.4\nexample", content_type="application/pdf")
            self.assertEqual(client.post(url, {"file": proof}, format="multipart").status_code, 200)
            self.assertTrue(client.get(f"/api/v1/closings/{closing.id}/").json()["commission"]["proof_available"])
            client.force_authenticate(other)
            self.assertEqual(client.get(url).status_code, 404)
            client.force_authenticate(self.advisor)
            response = client.get(url)
            self.assertEqual(response.status_code, 200)
            response._resource_closers[0]()
            self.assertEqual(client.delete(url).status_code, 403)
            client.force_authenticate(self.manager)
            client.post(f"/api/v1/closings/{closing.id}/confirm-payment/", {"confirmed": True}, format="json")
            self.assertEqual(client.delete(url).status_code, 400)
