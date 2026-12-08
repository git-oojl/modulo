from tempfile import TemporaryDirectory
from datetime import timedelta
from unittest.mock import MagicMock, patch

from django.core.management import call_command, CommandError
from django.core.files.base import ContentFile
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import AccessRequest, User
from appointments.models import Appointment
from organizations.models import Organization
from closings.models import Closing, CommissionEstimate
from closings.services import void_closing
from contacts.models import Contact, ContactActivity, PropertyInterest
from properties.models import Property, PropertyMedia


class DemoSeedTests(TestCase):
    def setUp(self):
        self.media_directory = TemporaryDirectory()
        self.settings_override = self.settings(MEDIA_ROOT=self.media_directory.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.addCleanup(self.media_directory.cleanup)

    def test_missing_seed_photo_fails_before_creating_data(self):
        with patch("pathlib.Path.is_file", return_value=False):
            with self.assertRaises(CommandError):
                call_command("seed_demo", verbosity=0)
        self.assertFalse(Organization.objects.exists())

    def test_empty_seed_manifest_fails_before_creating_data(self):
        with patch("pathlib.Path.read_text", return_value="[]"):
            with self.assertRaises(CommandError):
                call_command("seed_demo", verbosity=0)
        self.assertFalse(Organization.objects.exists())

    def test_seed_is_idempotent(self):
        call_command("seed_demo", verbosity=0)
        admin = User.objects.get(username="admin.demo")
        self.assertEqual(admin.display_name, "Admin")
        admin.first_name = "María"
        admin.last_name = "Pérez"
        admin.set_password("OtraContraseña123!")
        admin.save(update_fields=("first_name", "last_name", "password"))
        contact = Contact.objects.get(phone="+52 664 555 1001")
        contact.notes = "Información actualizada por el equipo."
        contact.save(update_fields=("notes",))
        photographed = Property.objects.get(title="Casa en Caborca, Chapultepec, Tijuana")
        photographed.price = 1234567
        photographed.save(update_fields=("price",))
        commission = CommissionEstimate.objects.filter(closing__status=Closing.Status.CURRENT).first()
        commission.agent_share_percentage = 37
        commission.save()
        call_command("seed_demo", verbosity=0)

        admin.refresh_from_db()
        self.assertEqual(admin.display_name, "María Pérez")
        self.assertTrue(admin.check_password("OtraContraseña123!"))
        contact.refresh_from_db()
        self.assertEqual(contact.notes, "Información actualizada por el equipo.")
        photographed.refresh_from_db()
        self.assertEqual(photographed.price, 1234567)
        commission.refresh_from_db()
        self.assertEqual(commission.agent_share_percentage, 37)
        self.assertEqual(Property.objects.count(), 69)
        self.assertFalse(Property.objects.filter(title__icontains="operación histórica").exists())
        self.assertFalse(Closing.objects.filter(notes="Operación histórica de muestra.").exists())
        self.assertFalse(Property.objects.filter(title__startswith="DEMO · ").exists())
        self.assertEqual(Contact.objects.count(), 32)
        self.assertEqual(PropertyMedia.objects.filter(is_cover=True).count(), 28)
        self.assertEqual(PropertyMedia.objects.count(), 148)
        self.assertEqual(Property.objects.filter(media__isnull=False).distinct().count(), 28)
        self.assertGreater(Property.objects.filter(media__isnull=False, bedrooms__isnull=False, bathrooms__isnull=False).distinct().count(), 10)
        self.assertTrue(Closing.objects.filter(status=Closing.Status.CURRENT, operation="renta").exists())
        self.assertTrue(Closing.objects.filter(status=Closing.Status.CURRENT, currency="USD").exists())
        self.assertTrue(CommissionEstimate.objects.filter(percentage__isnull=True).exists())
        self.assertTrue(CommissionEstimate.objects.filter(payment_confirmed_at__isnull=False).exists())
        self.assertEqual(AccessRequest.objects.filter(status="pendiente").count(), 2)
        self.assertEqual(Organization.objects.first().monthly_sales_target, 5)
        self.assertEqual(set(Property.objects.values_list("type", flat=True)), {choice.value for choice in Property.Type})
        self.assertEqual(set(Property.objects.values_list("status", flat=True)), {choice.value for choice in Property.Status})
        self.assertEqual(set(Appointment.objects.values_list("status", flat=True)), {choice.value for choice in Appointment.Status})
        self.assertEqual(set(Appointment.objects.values_list("purpose", flat=True)), {choice.value for choice in Appointment.Purpose})
        self.assertFalse(PropertyMedia.objects.filter(file__endswith=".svg").exists())
        self.assertEqual(Closing.objects.count(), 28)
        self.assertEqual(Closing.objects.filter(status=Closing.Status.CURRENT).count(), 27)
        self.assertEqual(Property.objects.filter(status=Property.Status.CLOSED).count(), 28)
        self.assertGreater(Property.objects.filter(city="Tijuana").count(), 12)
        self.assertEqual(Property.objects.filter(city="Mexicali").count(), 12)
        self.assertEqual(Property.objects.filter(city="Playas de Rosarito").count(), 5)
        client = APIClient()
        client.force_authenticate(User.objects.get(username="gerencia.demo"))
        for period in ("week", "month", "quarter", "year", "all"):
            response = client.get(f"/api/v1/dashboard/?period={period}")
            self.assertEqual(response.status_code, 200)
            data = response.json()
            self.assertTrue(any(bucket["values"] for bucket in data["finance_series"]), period)
            self.assertTrue(data["money_by_currency"], period)
        weekly = client.get("/api/v1/dashboard/?period=week").json()
        self.assertGreaterEqual(sum(bool(bucket["values"]) for bucket in weekly["finance_series"]), 6)
        self.assertEqual({item["currency"] for item in weekly["money_by_currency"]}, {"MXN", "USD"})
        for username in ("camila.ramos", "diego.mendoza", "sofia.soto", "mateo.ruiz"):
            client.force_authenticate(User.objects.get(username=username))
            dashboard = client.get("/api/v1/dashboard/?period=month")
            self.assertEqual(dashboard.status_code, 200)
            self.assertTrue(dashboard.json()["money_by_currency"], username)

    def test_seed_updates_legacy_titles(self):
        call_command("seed_demo", verbosity=0)
        property = Property.objects.get(title="Casa contemporánea en Cacho, Tijuana")
        property.title = "DEMO · Casa contemporánea en Cacho"
        property.save(update_fields=("title",))

        call_command("seed_demo", verbosity=0)

        property.refresh_from_db()
        self.assertEqual(property.title, "Casa contemporánea en Cacho, Tijuana")
        self.assertEqual(Property.objects.count(), 69)

    def test_seed_does_not_recreate_voided_closing(self):
        call_command("seed_demo", verbosity=0)
        closing = Closing.objects.get(property__title="Casa en Zona Río, Tijuana")
        void_closing(closing=closing, actor=User.objects.get(username="gerencia.demo"))
        call_command("seed_demo", verbosity=0)
        self.assertEqual(Closing.objects.filter(property=closing.property).count(), 1)
        closing.refresh_from_db()
        self.assertEqual(closing.status, Closing.Status.VOID)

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
        self.assertEqual(Property.objects.count(), 69)

    def test_seed_preserves_user_media(self):
        call_command("seed_demo", verbosity=0)
        seeded_photo = PropertyMedia.objects.filter(file__contains="seed-").first()
        seeded_photo.file.delete(save=False)
        property = Property.objects.get(title="Casa contemporánea en Cacho, Tijuana")
        old = PropertyMedia(property=property, alt_text="Imagen de demostración: Casa", is_cover=True)
        old.file.save("demo-casa-centro.svg", ContentFile(b"<svg></svg>"))
        old_path = old.file.path
        user_media = PropertyMedia(property=property, alt_text="Fotografía propia", is_cover=False)
        user_media.file.save("foto-propia.jpg", ContentFile(b"foto"))

        call_command("seed_demo", verbosity=0)

        self.assertFalse(PropertyMedia.objects.filter(pk=old.pk).exists())
        self.assertTrue(PropertyMedia.objects.filter(pk=user_media.pk).exists())
        seeded_photo.refresh_from_db()
        self.assertTrue(seeded_photo.file.storage.exists(seeded_photo.file.name))
        from pathlib import Path
        self.assertTrue(Path(old_path).exists())


class DemoTargetTests(SimpleTestCase):
    @override_settings(DEBUG=True)
    @patch("core.management.commands.check_demo_target.connection")
    def test_accepts_only_local_compose_target(self, connection):
        connection.settings_dict = {"ENGINE": "django.db.backends.postgresql", "HOST": "127.0.0.1", "PORT": "5432", "NAME": "modulo", "USER": "modulo"}
        connection.cursor.return_value.__enter__.return_value.fetchone.return_value = ("modulo", "modulo")
        call_command("check_demo_target", verbosity=0)
        for field, unsafe in (("HOST", "remote.example"), ("PORT", "5433"), ("NAME", "production"), ("USER", "postgres"), ("ENGINE", "django.db.backends.sqlite3")):
            with self.subTest(field=field):
                original = connection.settings_dict[field]
                connection.settings_dict[field] = unsafe
                with self.assertRaises(CommandError):
                    call_command("check_demo_target", verbosity=0)
                connection.settings_dict[field] = original

    @override_settings(DEBUG=False)
    @patch("core.management.commands.check_demo_target.connection")
    def test_rejects_production_settings(self, connection):
        connection.settings_dict = MagicMock()
        with self.assertRaises(CommandError):
            call_command("check_demo_target", verbosity=0)


class DashboardScopeTests(TestCase):
    def test_hot_properties_count_only_visible_recent_activity(self):
        advisor = User.objects.create_user(username="advisor", role=User.Role.ADVISOR)
        other = User.objects.create_user(username="other", role=User.Role.ADVISOR)
        contact = Contact.objects.create(name="Contact", phone="5550000000", advisor=advisor)
        foreign_contact = Contact.objects.create(name="Other", phone="5550000001", advisor=other)
        prop = Property.objects.create(title="Casa", type="casa", operation="venta", status="activa", price=1000, city="Tijuana", advisor=advisor)
        PropertyInterest.objects.create(contact=contact, property=prop)
        PropertyInterest.objects.create(contact=foreign_contact, property=prop)
        Appointment.objects.create(contact=contact, advisor=advisor, property=prop, starts_at=timezone.now() - timedelta(days=1))
        Appointment.objects.create(contact=foreign_contact, advisor=other, property=prop, starts_at=timezone.now() - timedelta(days=1))
        old = Appointment.objects.create(contact=contact, advisor=advisor, property=prop, starts_at=timezone.now() - timedelta(days=40))
        Appointment.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=40))
        client = APIClient()
        client.force_authenticate(advisor)
        data = client.get('/api/v1/dashboard/').json()['hot_properties']
        self.assertEqual(len(data), 1)
        self.assertEqual((data[0]['interests'], data[0]['appointments']), (1, 1))
        self.assertEqual(data[0]['id'], str(prop.id))
        prop.status = Property.Status.ARCHIVED
        prop.save()
        self.assertEqual(client.get('/api/v1/dashboard/').json()['hot_properties'], [])

    def test_finance_period_filters_graph_and_totals_without_changing_goal(self):
        today = timezone.localdate()
        advisor = User.objects.create_user(username="advisor", role=User.Role.ADVISOR)
        other = User.objects.create_user(username="other", role=User.Role.ADVISOR)
        contact = Contact.objects.create(name="Contact", phone="5550000000", advisor=advisor)
        for name, owner, day, amount in (("recent", advisor, today, 100), ("older", advisor, today - timedelta(days=20), 200), ("other", other, today, 900)):
            prop = Property.objects.create(title=name, type="casa", operation="venta", status="cerrada", price=amount, city="Tijuana", advisor=owner)
            closing = Closing.objects.create(property=prop, contact=contact, advisor=owner, operation="venta", closed_on=day, amount=amount, currency="MXN")
            CommissionEstimate.objects.create(closing=closing, percentage=5)
        client = APIClient()
        client.force_authenticate(advisor)
        week = client.get("/api/v1/dashboard/?period=week").json()
        self.assertEqual(week["finance_period"]["granularity"], "day")
        self.assertEqual(len(week["finance_series"]), 7)
        self.assertEqual(float(week["finance_series"][-1]["values"]["MXN"]["sales"]), 100)
        self.assertEqual(float(week["money_by_currency"][0]["sales"]), 100)
        month = client.get("/api/v1/dashboard/?period=month").json()
        self.assertEqual(month["finance_period"]["granularity"], "week")
        self.assertEqual(float(month["money_by_currency"][0]["sales"]), 300)
        self.assertEqual(week["sales_goal"], month["sales_goal"])
        custom = client.get(f"/api/v1/dashboard/?period=custom&from={today - timedelta(days=20)}&to={today - timedelta(days=20)}").json()
        self.assertEqual(float(custom["finance_series"][0]["values"]["MXN"]["sales"]), 200)
        self.assertEqual(float(custom["money_by_currency"][0]["sales"]), 200)
        self.assertEqual(client.get("/api/v1/dashboard/?period=custom&from=not-a-date&to=2020-01-01").status_code, 400)
        self.assertEqual(client.get("/api/v1/dashboard/?period=custom&from=2020-01-02&to=2020-01-01").status_code, 400)

    def test_financial_totals_separate_currency_status_and_agent(self):
        advisor = User.objects.create_user(username="advisor", role=User.Role.ADVISOR)
        other = User.objects.create_user(username="other", role=User.Role.ADVISOR)
        contact = Contact.objects.create(name="Contact", phone="5550000000", advisor=advisor)
        def closing(title, agent, currency, operation, amount, percentage, status=Closing.Status.CURRENT, commission_status="pendiente", day=None):
            prop = Property.objects.create(title=title, type="casa", operation=operation, status="cerrada", price=amount, city="Tijuana", advisor=agent)
            item = Closing.objects.create(property=prop, contact=contact, advisor=agent, operation=operation, closed_on=day or timezone.localdate(), amount=amount, currency=currency, status=status)
            CommissionEstimate.objects.create(closing=item, percentage=percentage, status=commission_status)
        closing("MXN sale", advisor, "MXN", "venta", 1000, 5)
        closing("MXN rent", advisor, "MXN", "renta", 400, 10, commission_status="reportada_pagada")
        closing("USD sale", advisor, "USD", "venta", 300, None)
        closing("Voided", advisor, "USD", "venta", 500, 5, status=Closing.Status.VOID)
        closing("Other", other, "MXN", "venta", 9000, 5)
        closing("Future", advisor, "MXN", "venta", 6000, 5, day=timezone.localdate() + timedelta(days=1))
        client = APIClient()
        client.force_authenticate(advisor)
        data = client.get("/api/v1/dashboard/").json()
        values = {item["currency"]: item for item in data["money_by_currency"]}
        self.assertEqual(set(values), {"MXN", "USD"})
        self.assertEqual(float(values["MXN"]["sales"]), 1000)
        self.assertEqual(float(values["MXN"]["rentals"]), 400)
        self.assertEqual(float(values["MXN"]["pending_commission"]), 50)
        self.assertEqual(float(values["MXN"]["reported_commission"]), 40)
        self.assertEqual(values["USD"]["uncalculated_commissions"], 1)
        self.assertEqual(data["closings"]["count"], 3)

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

    def test_contact_activity_and_follow_up_are_reflected_in_dashboard(self):
        advisor = User.objects.create_user(username="advisor", role=User.Role.ADVISOR)
        contact = Contact.objects.create(name="Contact", phone="5550000000", advisor=advisor)
        client = APIClient()
        client.force_authenticate(advisor)
        activity = client.post(f"/api/v1/contacts/{contact.id}/activities/", {"type": "llamada", "content": "Llamada realizada", "occurred_at": timezone.now().isoformat()}, format="json")
        follow_up = client.post(f"/api/v1/contacts/{contact.id}/follow-ups/", {"due_at": timezone.now().isoformat(), "note": "Enviar propuesta"}, format="json")
        self.assertEqual(activity.status_code, 201)
        self.assertEqual(follow_up.status_code, 201)
        data = client.get("/api/v1/dashboard/").json()
        self.assertEqual(data["recent_activity"][0]["content"], "Llamada realizada")
        self.assertEqual(data["recent_activity"][0]["contact_id"], str(contact.id))
        self.assertEqual(data["pending_follow_up_count"], 1)
        client.post(f"/api/v1/contacts/{contact.id}/follow-ups/{follow_up.data['id']}/complete/")
        self.assertEqual(client.get("/api/v1/dashboard/").json()["pending_follow_up_count"], 0)
