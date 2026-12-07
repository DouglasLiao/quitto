from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import NoReverseMatch, reverse
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.test import APIClient

from core.exceptions import custom_exception_handler
from users.models import User


class ErrorEnvelopeTests(TestCase):
    """FIX-14: every API error normalizes to {"error": {code, message, field_errors}}."""

    def test_unhandled_exception_returns_500_without_leaking(self):
        response = custom_exception_handler(Exception("boom secret trace"), {})
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.data["error"]["code"], "server_error")
        self.assertEqual(response.data["error"]["field_errors"], {})
        self.assertNotIn("boom", str(response.data))

    def test_not_found_is_wrapped(self):
        response = custom_exception_handler(NotFound(), {})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["error"]["code"], "not_found")

PROD_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


class CheckEmailEndpointRemovedTests(TestCase):
    """FIX-7: the public check-email enumeration endpoint must be gone."""

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_check_email_route_does_not_resolve(self):
        with self.assertRaises(NoReverseMatch):
            reverse("users_check_email")

    def test_check_email_path_returns_404(self):
        response = self.client.post(
            "/users/auth/check-email/",
            {"email": "someone@example.com"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class RegisterDuplicateEmailTests(TestCase):
    """FIX-7: duplicate email at registration returns a clean 400, never 500."""

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.register_url = reverse("users_register")
        User.objects.create_user(
            username="existing",
            email="taken@example.com",
            password="somepassword123",
        )

    def test_register_with_existing_email_returns_400_email_error(self):
        payload = {
            "email": "taken@example.com",
            "username": "brandnewuser",
            "password": "supersecret123",
            "password_confirm": "supersecret123",
            "company_name": "Nova Empresa",
            "company_cnpj": "12.345.678/0001-90",
        }
        response = self.client.post(self.register_url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        # Unified error envelope (fix-14): field-level error keyed on `email`
        self.assertEqual(response.data["error"]["code"], "validation_error")
        self.assertIn("email", response.data["error"]["field_errors"])


@override_settings(AUTH_PASSWORD_VALIDATORS=PROD_PASSWORD_VALIDATORS)
class RegisterPasswordStrengthTests(TestCase):
    """FIX-16: registration enforces AUTH_PASSWORD_VALIDATORS (prod-only in dev)."""

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.register_url = reverse("users_register")

    def test_register_with_weak_password_is_rejected(self):
        payload = {
            "email": "newco@example.com",
            "username": "newcoadmin",
            "password": "12345678",  # numeric + too common → fails validators
            "password_confirm": "12345678",
            "company_name": "Nova Empresa",
            "company_cnpj": "12.345.678/0001-90",
        }
        response = self.client.post(self.register_url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(email="newco@example.com").exists())
