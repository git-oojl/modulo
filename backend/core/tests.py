from tempfile import TemporaryDirectory
from datetime import timedelta

from django.core.management import call_command
from django.core.files.base import ContentFile
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from appointments.models import Appointment
from organizations.models import Organization
from closings.models import Closing
from contacts.models import Contact, ContactActivity
from properties.models import Property, PropertyMedia


class DemoSeedTests(TestCase):
    def setUp(self):
        self.media_directory = TemporaryDirectory()
        self.settings_override = self.settings(MEDIA_ROOT=self.media_directory.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.addCleanup(self.media_directory.cleanup)

    def test_seed_is_idempotent(self):
        call_command("seed_demo", verbosity=0)
        admin = User.objects.get(username="admin.demo")
        self.assertEqual(admin.display_name, "Admin")
        admin.first_name = "María"
        admin.last_name = "Pérez"
        admin.save(update_fields=("first_name", "last_name"))
        photographed = Property.objects.get(title="Casa en Caborca, Chapultepec, Tijuana")
        photographed.price = 1234567
        photographed.save(update_fields=("price",))
        call_command("seed_demo", verbosity=0)

        admin.refresh_from_db()
        self.assertEqual(admin.display_name, "María Pérez")
        photographed.refresh_from_db()
        self.assertEqual(photographed.price, 1234567)
        self.assertEqual(Property.objects.count(), 46)
        self.assertFalse(Property.objects.filter(title__icontains="operación histórica").exists())
        self.assertFalse(Closing.objects.filter(notes="Operación histórica de muestra.").exists())
        self.assertFalse(Property.objects.filter(title__startswith="DEMO · ").exists())
        self.assertEqual(Contact.objects.count(), 12)
        self.assertEqual(PropertyMedia.objects.filter(is_cover=True).count(), 28)
        self.assertEqual(PropertyMedia.objects.count(), 148)
        self.assertEqual(Property.objects.filter(media__isnull=False).distinct().count(), 28)
        self.assertFalse(PropertyMedia.objects.filter(file__endswith=".svg").exists())
        self.assertEqual(Closing.objects.count(), 8)
        self.assertEqual(Closing.objects.filter(status=Closing.Status.CURRENT).count(), 7)
        self.assertEqual(Property.objects.filter(status=Property.Status.CLOSED).count(), 8)
        self.assertGreater(Property.objects.filter(city="Tijuana").count(), 12)
        self.assertEqual(Property.objects.filter(city="Mexicali").count(), 5)
        self.assertEqual(Property.objects.filter(city="Playas de Rosarito").count(), 2)

    def test_seed_updates_legacy_titles(self):
        call_command("seed_demo", verbosity=0)
        property = Property.objects.get(title="Casa contemporánea en Cacho, Tijuana")
        property.title = "DEMO · Casa contemporánea en Cacho"
        property.save(update_fields=("title",))

        call_command("seed_demo", verbosity=0)

        property.refresh_from_db()
        self.assertEqual(property.title, "Casa contemporánea en Cacho, Tijuana")
        self.assertEqual(Property.objects.count(), 46)

    def test_archive_title_update_preserves_listing(self):
        call_command("seed_demo", verbosity=0)
        property = Property.objects.get(title="Casa en Bulevar Valparaíso, Santa Fe, Tijuana")
        property.title = "Casa en blvd valparaiso , Santa Fe, Tijuana"
        property.save(update_fields=("title",))
        old_id = property.pk
        old_media = set(property.media.values_list("pk", flat=True))

        call_command("seed_demo", verbosity=0)

        property.refresh_from_db()
        self.assertEqual(property.title, "Casa en Bulevar Valparaíso, Santa Fe, Tijuana")
        self.assertEqual(property.pk, old_id)
        self.assertEqual(set(property.media.values_list("pk", flat=True)), old_media)
        self.assertEqual(Property.objects.count(), 46)

    def test_seed_preserves_user_media(self):
        call_command("seed_demo", verbosity=0)
        property = Property.objects.get(title="Casa contemporánea en Cacho, Tijuana")
        old = PropertyMedia(property=property, alt_text="Imagen de demostración: Casa", is_cover=True)
        old.file.save("demo-casa-centro.svg", ContentFile(b"<svg></svg>"))
        old_path = old.file.path
        user_media = PropertyMedia(property=property, alt_text="Fotografía propia", is_cover=False)
        user_media.file.save("foto-propia.jpg", ContentFile(b"foto"))

        call_command("seed_demo", verbosity=0)

        self.assertFalse(PropertyMedia.objects.filter(pk=old.pk).exists())
        self.assertTrue(PropertyMedia.objects.filter(pk=user_media.pk).exists())
        from pathlib import Path
        self.assertTrue(Path(old_path).exists())


class DashboardScopeTests(TestCase):
    def test_sales_goal_uses_month_and_advisor_scope(self):
        Organization.objects.create(name="Team", timezone="UTC", monthly_sales_target=5)
        advisor = User.objects.create_user(username="advisor", role=User.Role.ADVISOR)
        other = User.objects.create_user(username="other", role=User.Role.ADVISOR)
        contact = Contact.objects.create(name="Contact", phone="5550000000", advisor=advisor)
        property = Property.objects.create(title="Property", type="casa", operation="venta", status="cerrada", price=1000, city="Tijuana", advisor=advisor)
        Closing.objects.create(property=property, contact=contact, advisor=advisor, operation="venta", closed_on=timezone.localdate(), amount=1000)
        client = APIClient()
        client.force_authenticate(advisor)
        self.assertEqual(client.get("/api/v1/dashboard/").json()["sales_goal"], {"target": 5, "count": 1, "scope": "personal"})
        client.force_authenticate(other)
        self.assertEqual(client.get("/api/v1/dashboard/").json()["sales_goal"], {"target": 5, "count": 0, "scope": "personal"})

    def test_only_admin_can_set_positive_sales_goal(self):
        Organization.objects.create(name="Team")
        advisor = User.objects.create_user(username="advisor", role=User.Role.ADVISOR)
        admin = User.objects.create_user(username="admin", role=User.Role.ADMIN)
        client = APIClient()
        client.force_authenticate(advisor)
        self.assertEqual(client.patch("/api/v1/organization/", {"monthly_sales_target": 5}, format="json").status_code, 403)
        client.force_authenticate(admin)
        self.assertEqual(client.patch("/api/v1/organization/", {"monthly_sales_target": 0}, format="json").status_code, 400)
        self.assertEqual(client.patch("/api/v1/organization/", {"monthly_sales_target": 5}, format="json").json()["monthly_sales_target"], 5)
        self.assertIsNone(client.patch("/api/v1/organization/", {"monthly_sales_target": None}, format="json").json()["monthly_sales_target"])

    def test_monthly_sales_include_only_current_mxn_sales(self):
        advisor = User.objects.create_user(username="advisor", role=User.Role.ADVISOR)
        contact = Contact.objects.create(name="Contact", phone="5550000000", advisor=advisor)
        property = Property.objects.create(title="Property", type="casa", operation="venta", status="cerrada", price=1000, city="Tijuana", advisor=advisor)
        Closing.objects.create(property=property, contact=contact, advisor=advisor, operation="venta", closed_on=timezone.localdate(), amount=1000, currency="MXN", status=Closing.Status.CURRENT)
        Closing.objects.create(property=property, contact=contact, advisor=advisor, operation="venta", closed_on=timezone.localdate(), amount=9000, currency="USD", status=Closing.Status.VOID)
        client = APIClient()
        client.force_authenticate(advisor)
        data = client.get("/api/v1/dashboard/").json()
        sales = data["monthly_sales"]
        self.assertEqual(len(sales), 6)
        self.assertEqual(float(sales[-1]["amount"]), 1000)
        self.assertEqual(data["sales_count"], 1)

    def test_dashboard_separates_upcoming_and_overdue(self):
        advisor = User.objects.create_user(username="advisor", role=User.Role.ADVISOR)
        contact = Contact.objects.create(name="Contact", phone="5550000000", advisor=advisor)
        now = timezone.now()
        upcoming = Appointment.objects.create(contact=contact, advisor=advisor, starts_at=now + timedelta(days=30))
        overdue = Appointment.objects.create(contact=contact, advisor=advisor, starts_at=now - timedelta(days=1))
        Appointment.objects.create(contact=contact, advisor=advisor, starts_at=now + timedelta(days=1), status=Appointment.Status.CANCELLED)
        client = APIClient()
        client.force_authenticate(advisor)
        data = client.get("/api/v1/dashboard/").json()
        self.assertEqual([item["id"] for item in data["upcoming_appointments"]], [str(upcoming.id)])
        self.assertEqual([item["id"] for item in data["overdue_appointments"]], [str(overdue.id)])

    def test_appointment_chart_is_scoped_and_fills_empty_days(self):
        advisor = User.objects.create_user(username="advisor", role=User.Role.ADVISOR)
        other = User.objects.create_user(username="other", role=User.Role.ADVISOR)
        contact = Contact.objects.create(name="Contact", phone="5550000000", advisor=advisor)
        other_contact = Contact.objects.create(name="Other", phone="5550000001", advisor=other)
        now = timezone.now()
        Appointment.objects.create(contact=contact, advisor=advisor, starts_at=now)
        Appointment.objects.create(contact=contact, advisor=advisor, starts_at=now - timedelta(days=7))
        Appointment.objects.create(contact=other_contact, advisor=other, starts_at=now)
        client = APIClient()
        client.force_authenticate(advisor)

        trends = client.get("/api/v1/dashboard/").json()["appointment_trends"]

        self.assertEqual(len(trends), 7)
        self.assertEqual(trends[-1], {"date": timezone.localdate(now).isoformat(), "count": 1, "previous_count": 1})
        self.assertTrue(all(day["count"] == day["previous_count"] == 0 for day in trends[:-1]))

    def test_advisor_dashboard_activity(self):
        advisor = User.objects.create_user(username="asesor", role=User.Role.ADVISOR)
        contact = Contact.objects.create(name="Contacto", phone="5550000000", advisor=advisor)
        ContactActivity.objects.create(contact=contact, content="Nota", occurred_at=timezone.now(), created_by=advisor)
        client = APIClient()
        client.force_authenticate(advisor)

        response = client.get("/api/v1/dashboard/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["recent_activity"][0]["contact"], "Contacto")
