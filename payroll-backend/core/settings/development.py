"""
Development Django settings.
"""

import os

from .base import *  # noqa: F401, F403

DEBUG = True

_allowed_hosts_env = os.getenv("ALLOWED_HOSTS", "").strip()
if _allowed_hosts_env:
    ALLOWED_HOSTS = [h.strip() for h in _allowed_hosts_env.split(",") if h.strip()]
else:
    # Sane development default — never "*".
    ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

AUTH_PASSWORD_VALIDATORS = []
