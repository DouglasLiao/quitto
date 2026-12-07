from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase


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
