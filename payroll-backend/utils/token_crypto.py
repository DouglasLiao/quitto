"""
token_crypto.py — symmetric encryption for the password-reset token that is
carried to the email worker over Redis.

The database only ever stores the SHA-256 hash of the reset token (see
UserService.request_password_reset). To let the asynchronous email worker build
the reset link without the raw token ever being persisted or broadcast in clear
text, the raw token is Fernet-encrypted and only the ciphertext travels in the
Redis event. The worker decrypts it with the same shared key.

Key resolution (both services must agree):
  1. settings.EMAIL_TOKEN_ENCRYPTION_KEY if set (a url-safe base64 Fernet key);
  2. otherwise a key derived deterministically from SECRET_KEY, so dev works out
     of the box and the worker can reproduce it from the same shared secret.
"""

import base64
import hashlib

from cryptography.fernet import Fernet
from django.conf import settings


def _fernet() -> Fernet:
    key = getattr(settings, "EMAIL_TOKEN_ENCRYPTION_KEY", None)
    if key:
        return Fernet(key if isinstance(key, bytes) else key.encode())
    # Deterministic fallback: a valid 32-byte Fernet key derived from SECRET_KEY.
    digest = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_reset_token(raw_token: str) -> str:
    """Encrypt the plaintext reset token for transport to the email worker."""
    return _fernet().encrypt(raw_token.encode()).decode()


def decrypt_reset_token(ciphertext: str) -> str:
    """Decrypt a token produced by encrypt_reset_token (used by the worker)."""
    return _fernet().decrypt(ciphertext.encode()).decode()
