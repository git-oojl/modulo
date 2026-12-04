from tempfile import TemporaryDirectory

from django.core.management import call_command
from django.core.files.base import ContentFile
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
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
        call_command("seed_demo", verbosity=0)

        self.assertEqual(Property.objects.count(), 18)
        self.assertFalse(Property.objects.filter(title__startswith="DEMO · ").exists())
        self.assertEqual(Contact.objects.count(), 12)
        self.assertEqual(PropertyMedia.objects.filter(is_cover=True).count(), 6)
        self.assertEqual(PropertyMedia.objects.count(), 28)
        self.assertFalse(PropertyMedia.objects.filter(file__endswith=".svg").exists())
        self.assertEqual(Closing.objects.count(), 2)
        self.assertEqual(Closing.objects.filter(status=Closing.Status.CURRENT).count(), 1)
        self.assertEqual(Property.objects.filter(status=Property.Status.CLOSED).count(), 2)
        self.assertEqual(Property.objects.filter(city="Tijuana").count(), 12)
        self.assertEqual(Property.objects.filter(city="Mexicali").count(), 5)
        self.assertEqual(Property.objects.filter(city="Playas de Rosarito").count(), 1)

    def test_seed_updates_legacy_titles(self):
        call_command("seed_demo", verbosity=0)
        property = Property.objects.get(title="Casa contemporánea en Cacho")
        property.title = "DEMO · Casa contemporánea en Cacho"
        property.save(update_fields=("title",))

        call_command("seed_demo", verbosity=0)

        property.refresh_from_db()
        self.assertEqual(property.title, "Casa contemporánea en Cacho")
        self.assertEqual(Property.objects.count(), 18)

    def test_seed_preserves_user_media(self):
        call_command("seed_demo", verbosity=0)
        property = Property.objects.get(title="Casa contemporánea en Cacho")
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
    def test_advisor_dashboard_activity(self):
        advisor = User.objects.create_user(username="asesor", role=User.Role.ADVISOR)
        contact = Contact.objects.create(name="Contacto", phone="5550000000", advisor=advisor)
        ContactActivity.objects.create(contact=contact, content="Nota", occurred_at=timezone.now(), created_by=advisor)
        client = APIClient()
        client.force_authenticate(advisor)

        response = client.get("/api/v1/dashboard/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["recent_activity"][0]["contact"], "Contacto")
