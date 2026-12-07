from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from users.models import User, UserRole


class TestReceiptEndpointAuth(APITestCase):
    """FIX-1: the receipt endpoint must not be reachable anonymously."""

    def test_anonymous_receipt_request_is_rejected(self):
        url = reverse("download-receipt", args=[1])
        response = self.client.get(url)

        # DRF's default for an unauthenticated request with the configured
        # auth classes is 401/403 — the key assertion is that it is NOT 200
        # (no anonymous payment enumeration).
        self.assertNotEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

    def test_super_admin_cannot_download_receipts(self):
        """FIX-1 policy (deny-by-default): a company-less SUPER_ADMIN gets 404.

        Receipts are tenant data; the platform SUPER_ADMIN (company=None) has no
        tenant scope and must not enumerate or download them. This locks the
        agreed deny-by-default decision.
        """
        super_admin = User.objects.create_superuser(
            username="superadmin",
            email="super@admin.com",
            password="password123",
            role=UserRole.SUPER_ADMIN,
        )
        self.client.force_authenticate(user=super_admin)

        response = self.client.get(reverse("download-receipt", args=[1]))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
