"""
Base Django settings for core project.

Shared across all environments (development, production, test).
Environment-specific overrides live in:
  - core/settings/development.py
  - core/settings/production.py
  - core/settings/test.py
"""

import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent.parent


def env_bool(name, default=False):
    """Parse a boolean environment variable consistently (case-insensitive)."""
    v = os.getenv(name)
    if v is None:
        return default
    return v.strip().lower() in ("1", "true", "t", "yes", "on")


SECRET_KEY = os.environ.get("SECRET_KEY")
if not SECRET_KEY:
    raise ValueError("SECRET_KEY environment variable is not set!")

DEBUG = env_bool("DEBUG", False)

# Application definition
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt",
    # S2: refresh tokens are rotated and the used ones revoked (and logout
    # revokes the current one), which needs the blacklist tables.
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular",
    "corsheaders",
    "django_filters",
    "site_manage",
    "users",
    "app_emails",
    "payroll_lifecycle",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "core.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "core.wsgi.application"

# Database
DATABASES = {
    "default": {
        "ENGINE": os.environ.get("DB_ENGINE", "django.db.backends.sqlite3"),
        "NAME": os.environ.get("DB_NAME", BASE_DIR / "db.sqlite3"),
        "USER": os.environ.get("DB_USER", ""),
        "PASSWORD": os.environ.get("DB_PASSWORD", ""),
        "HOST": os.environ.get("DB_HOST", ""),
        "PORT": os.environ.get("DB_PORT", ""),
    }
}

# Custom User Model
AUTH_USER_MODEL = "users.User"

# Internationalization
LANGUAGE_CODE = "en-us"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True

# Static files
STATIC_URL = "static/"
STATIC_ROOT = os.getenv("STATIC_ROOT", str(BASE_DIR / "staticfiles"))

# Redis (used by utils.redis_publisher for async email events)
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# Symmetric key (Fernet, url-safe base64 of 32 bytes) shared with the email
# worker to encrypt the password-reset token carried in the Redis event. When
# unset, utils.token_crypto derives a stable key from SECRET_KEY.
EMAIL_TOKEN_ENCRYPTION_KEY = os.getenv("EMAIL_TOKEN_ENCRYPTION_KEY")

# Event-sourced payroll lifecycle, a study (ADR 0018). Off: transitions go
# through PayrollService as before. On: core.urls routes them to
# payroll_lifecycle, and the event stream becomes the source of truth.
PAYROLL_LIFECYCLE_EVENT_SOURCED = env_bool("PAYROLL_LIFECYCLE_EVENT_SOURCED", False)

# CORS Configuration
CORS_ALLOWED_ORIGINS = os.getenv(
    "CORS_ALLOWED_ORIGINS", "http://localhost:3000,http://localhost:5173"
).split(",")

CORS_ALLOW_CREDENTIALS = True

# Allowed headers
CORS_ALLOW_HEADERS = [
    "accept",
    "accept-encoding",
    "authorization",
    "content-type",
    "dnt",
    "origin",
    "user-agent",
    "x-csrftoken",
    "x-requested-with",
]

CORS_EXPOSE_HEADERS = [
    "content-disposition",
]

# Django REST Framework Configuration
REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "core.exceptions.custom_exception_handler",
    "DEFAULT_PAGINATION_CLASS": "core.pagination.CustomPageNumberPagination",
    "PAGE_SIZE": 10,
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "site_manage.infrastructure.authentication.JWTCookieAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    # Throttling — ScopedRateThrottle only applies to views that declare a
    # throttle_scope, so unscoped endpoints are unaffected.
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.ScopedRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "auth_login": "10/min",
        "auth_register": "3/hour",
        "auth_password_reset": "5/hour",
        "auth_change_password": "10/hour",
    },
}

# drf-spectacular Configuration
SPECTACULAR_SETTINGS = {
    "TITLE": "PJ Payroll Management System - API",
    "DESCRIPTION": """
# Payroll system for PJ service providers

This system computes payments for **PJ ("Pessoa Jurídica")** service providers
under custom contractual rules, covering:

- Overtime (+50%)
- Hours worked on holidays (+100%)
- Night-shift premium (+20%)
- DSR (Descanso Semanal Remunerado - weekly paid rest)
- Discounts (lateness, absences, transport voucher)
- Mid-month advance

## Authentication & Authorization

Every endpoint requires authentication unless explicitly marked public
(`AllowAny`, such as login, registration, and password reset).

- **JWT transport**: tokens are read from the `access_token` httpOnly cookie or
  the `Authorization: Bearer <token>` header via
  `site_manage.infrastructure.authentication.JWTCookieAuthentication`.
- **Roles**: `SUPER_ADMIN` (platform-wide administration), `CUSTOMER_ADMIN`
  (tenant-scoped company management), and `PROVIDER` (read-only self-service).
- **Rate limiting**: scoped throttling (`ScopedRateThrottle`) protects
  authentication endpoints (`auth_login`: 10/min, `auth_register`: 3/hour,
  `auth_password_reset`: 5/hour, `auth_change_password`: 10/hour).
    """,
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "CONTACT": {"name": "Development Team", "email": "dev@payroll-system.com"},
    "LICENSE": {"name": "Proprietary"},
    "TAGS": [
        {"name": "providers", "description": "PJ provider management"},
        {
            "name": "payrolls",
            "description": "Payrolls with automatic calculations",
        },
    ],
    "COMPONENT_SPLIT_REQUEST": True,
    "SORT_OPERATIONS": False,
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# JWT Configuration
SIMPLE_JWT = {
    "SIGNING_KEY": os.environ.get("JWT_SECRET", SECRET_KEY),
    "ACCESS_TOKEN_LIFETIME": timedelta(
        hours=int(os.getenv("JWT_ACCESS_TOKEN_LIFETIME_HOURS", "1"))
    ),
    "REFRESH_TOKEN_LIFETIME": timedelta(
        days=int(os.getenv("JWT_REFRESH_TOKEN_LIFETIME_DAYS", "7"))
    ),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "AUTH_COOKIE": "access_token",
    "AUTH_COOKIE_REFRESH": "refresh_token",
    "AUTH_COOKIE_SECURE": env_bool("JWT_COOKIE_SECURE", True),
    "AUTH_COOKIE_HTTP_ONLY": True,
    "AUTH_COOKIE_SAMESITE": os.getenv("JWT_COOKIE_SAMESITE", "Lax"),
    "AUTH_COOKIE_PATH": "/",
    "AUTH_COOKIE_DOMAIN": None,
}

# Inactivity timeout configuration (default: 300 seconds = 5 minutes)
SESSION_INACTIVITY_TIMEOUT = 300  # seconds

# Email Configuration
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = os.getenv("EMAIL_HOST", "mailhog")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "1025"))
EMAIL_USE_TLS = False
EMAIL_USE_SSL = False
DEFAULT_FROM_EMAIL = "noreply@payroll-system.com"

# Logging
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "{asctime} [{levelname}] {name}: {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": os.getenv("LOG_LEVEL", "INFO"),
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": os.getenv("DJANGO_LOG_LEVEL", "INFO"),
            "propagate": False,
        },
        "django.request": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": False,
        },
    },
}
