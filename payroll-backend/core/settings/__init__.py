"""
core/settings package entrypoint.

Selects the environment module based on DJANGO_ENV (development | production | test),
falling back to DEBUG=True -> development, DEBUG=False -> production so existing
`DJANGO_SETTINGS_MODULE=core.settings` entrypoints continue to work seamlessly.
"""

import os

_env = os.getenv("DJANGO_ENV", "").strip().lower()
if not _env:
    _debug_raw = os.getenv("DEBUG", "False").strip().lower()
    _env = "development" if _debug_raw in ("1", "true", "t", "yes", "on") else "production"

if _env == "test":
    from .test import *  # noqa: F401, F403
elif _env == "development":
    from .development import *  # noqa: F401, F403
else:
    from .production import *  # noqa: F401, F403
