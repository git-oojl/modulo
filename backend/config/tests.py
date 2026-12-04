from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from rest_framework.permissions import IsAuthenticated
from rest_framework.settings import api_settings


class ApiBaseTests(SimpleTestCase):
    def test_api_requires_authentication(self):
        self.assertIn(IsAuthenticated, api_settings.DEFAULT_PERMISSION_CLASSES)

    def test_versioned_api_docs(self):
        self.assertEqual(reverse('schema'), '/api/v1/schema/')
        self.assertEqual(reverse('swagger-ui'), '/api/v1/docs/')


class HealthCheckTests(TestCase):
    def test_health_check(self):
        response = self.client.get(reverse('health'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'ok', 'database': 'ok'})
