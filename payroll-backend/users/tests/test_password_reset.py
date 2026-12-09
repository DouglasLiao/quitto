import hashlib
from datetime import timedelta
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from users.application.commands.user_service import UserService
from users.models import PasswordResetToken, User
from utils.token_crypto import decrypt_reset_token, encrypt_reset_token


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


class PasswordResetTests(TestCase):
    def setUp(self):
        # Reset throttle history between tests so scoped auth throttles
        # (ScopedRateThrottle) don't accumulate across the suite.
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="testuser", email="test@example.com", password="oldpassword123"
        )
        self.request_url = reverse("users_password_reset_request")
        self.confirm_url = reverse("users_password_reset_confirm")

    @patch("utils.redis_publisher.event_publisher.publish_password_reset_requested")
    def test_request_reset_valid_email(self, mock_publish):
        """Requesting reset stores a hash and publishes only an opaque id."""
        data = {"email": "test@example.com"}
        response = self.client.post(self.request_url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Token row created, unused
        token = PasswordResetToken.objects.filter(user=self.user).first()
        self.assertIsNotNone(token)
        self.assertFalse(token.used)

        # The DB stores a 64-char SHA-256 hex digest, NOT a raw token
        self.assertEqual(len(token.token), 64)
        int(token.token, 16)  # raises if not valid hex

        # Redis event carries the opaque row id plus the ENCRYPTED token —
        # never the raw token nor its hash in clear text.
        mock_publish.assert_called_once()
        call_kwargs = mock_publish.call_args[1]
        self.assertEqual(call_kwargs["user_email"], "test@example.com")
        self.assertEqual(call_kwargs["token_id"], token.pk)
        self.assertNotIn("token", call_kwargs)

        ciphertext = call_kwargs["token_ciphertext"]
        # The ciphertext is neither the stored hash nor an obvious plaintext.
        self.assertNotEqual(ciphertext, token.token)
        # Decrypting yields the raw token whose hash is exactly what is stored.
        recovered_raw = decrypt_reset_token(ciphertext)
        self.assertEqual(_hash(recovered_raw), token.token)

    def test_token_crypto_round_trip(self):
        """encrypt_reset_token/decrypt_reset_token round-trips and hides the token."""
        raw = "a-secret-reset-token"
        ciphertext = encrypt_reset_token(raw)
        self.assertNotEqual(ciphertext, raw)
        self.assertNotIn(raw, ciphertext)
        self.assertEqual(decrypt_reset_token(ciphertext), raw)

    @patch("utils.redis_publisher.event_publisher.publish_password_reset_requested")
    def test_request_reset_invalid_email(self, mock_publish):
        """Requesting reset for a non-existent email stays silent (no event)."""
        data = {"email": "doesnotexist@example.com"}
        response = self.client.post(self.request_url, data, format="json")

        # Should still return 200 OK for security (no account enumeration)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        mock_publish.assert_not_called()

    def test_confirm_reset_success(self):
        """Confirm resolves the raw token via its hash and resets the password."""
        # Drive the request through the service path to obtain the raw token
        # exactly as the email worker would receive it (never read from the DB).
        token_obj, raw_token = UserService.request_password_reset(
            email="test@example.com"
        )
        self.assertIsNotNone(raw_token)
        # Sanity: what's stored is the hash of the raw token
        self.assertEqual(token_obj.token, _hash(raw_token))

        data = {
            "token": raw_token,
            "new_password": "newpassword123",
            "new_password_confirm": "newpassword123",
        }
        response = self.client.post(self.confirm_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Password updated
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("newpassword123"))

        # Token marked used
        token_obj.refresh_from_db()
        self.assertTrue(token_obj.used)
        self.assertIsNotNone(token_obj.used_at)

    def test_confirm_reset_invalidates_other_tokens(self):
        """Confirming one token invalidates all other unused tokens for the user."""
        stale = PasswordResetToken.objects.create(
            user=self.user,
            token=_hash("stale-raw-token"),
            expires_at=timezone.now() + timedelta(hours=1),
        )
        _, raw_token = UserService.request_password_reset(email="test@example.com")

        data = {
            "token": raw_token,
            "new_password": "newpassword123",
            "new_password_confirm": "newpassword123",
        }
        response = self.client.post(self.confirm_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        stale.refresh_from_db()
        self.assertTrue(stale.used)

    def test_confirm_reset_invalid_token(self):
        """A token that hashes to nothing on file is rejected."""
        data = {
            "token": "invalid-token",
            "new_password": "newpassword123",
            "new_password_confirm": "newpassword123",
        }
        response = self.client.post(self.confirm_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_confirm_reset_expired_token(self):
        """An expired (hashed) token is rejected."""
        raw = "expired-raw-token"
        PasswordResetToken.objects.create(
            user=self.user,
            token=_hash(raw),
            expires_at=timezone.now() - timedelta(hours=1),
        )
        data = {
            "token": raw,
            "new_password": "newpassword123",
            "new_password_confirm": "newpassword123",
        }
        response = self.client.post(self.confirm_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_confirm_reset_password_mismatch(self):
        """Mismatched new passwords are rejected at validation."""
        raw = "valid-raw-token"
        PasswordResetToken.objects.create(
            user=self.user,
            token=_hash(raw),
            expires_at=timezone.now() + timedelta(hours=1),
        )
        data = {
            "token": raw,
            "new_password": "passwordA",
            "new_password_confirm": "passwordB",
        }
        response = self.client.post(self.confirm_url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
