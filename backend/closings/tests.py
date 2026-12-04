from datetime import date
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from contacts.models import Contact
from properties.models import Property

from .models import Closing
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
