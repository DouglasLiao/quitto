from decimal import Decimal

from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models
from django.utils import timezone

# ==============================================================================
# COMPANY MODEL
# ==============================================================================


class Company(models.Model):
    """A customer company of the system."""

    name = models.CharField(max_length=255, verbose_name="Company Name")
    cnpj = models.CharField(max_length=18, unique=True, verbose_name="CNPJ")
    email = models.EmailField(verbose_name="Email")
    phone = models.CharField(max_length=20, blank=True, verbose_name="Phone")
    is_active = models.BooleanField(default=True, verbose_name="Active")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Company"
        verbose_name_plural = "Companies"
        ordering = ["name"]

    def __str__(self):
        return self.name


# ==============================================================================
# USER & AUTH MODELS
# ==============================================================================


class UserRole(models.TextChoices):
    """User roles across the system."""

    SUPER_ADMIN = "SUPER_ADMIN", "Super Admin"
    CUSTOMER_ADMIN = "CUSTOMER_ADMIN", "Customer Admin"
    PROVIDER = "PROVIDER", "Provider"


class CustomUserManager(UserManager):
    """Custom manager that creates superusers with the SUPER_ADMIN role."""

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("role", UserRole.SUPER_ADMIN)
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)

        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    """A system user, with a role and session preferences."""

    role = models.CharField(
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.PROVIDER,
        verbose_name="Role",
    )
    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="users",
        null=True,
        blank=True,
        verbose_name="Company",
        help_text="The user's company (null for a Super Admin)",
    )

    # Inactivity timeout preference (in seconds)
    inactivity_timeout = models.IntegerField(
        default=300,
        verbose_name="Inactivity Timeout",
        help_text="Idle time before the automatic logout (seconds)",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = CustomUserManager()

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"
        ordering = ["username"]

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"


class PasswordResetToken(models.Model):
    """A password reset token."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="password_reset_tokens",
        verbose_name="User",
    )
    # Stores the SHA-256 hash (64 hex chars) of the raw reset token, never the
    # raw token itself. The raw token is only ever sent to the user by email.
    token = models.CharField(
        max_length=64, unique=True, verbose_name="Token Hash"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Created At")
    expires_at = models.DateTimeField(verbose_name="Expires At")
    used = models.BooleanField(default=False, verbose_name="Used")
    used_at = models.DateTimeField(null=True, blank=True, verbose_name="Used At")

    class Meta:
        verbose_name = "Password Reset Token"
        verbose_name_plural = "Password Reset Tokens"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["token"]),
            models.Index(fields=["user", "-created_at"]),
        ]

    def __str__(self):
        return f"Reset token for {self.user.username}"

    def is_valid(self):
        """Whether the token is still valid."""
        return not self.used and self.expires_at > timezone.now()


# ==============================================================================
# SUBSCRIPTION MODELS
# ==============================================================================


class PlanType(models.TextChoices):
    TRIAL = "TRIAL", "Trial (90 Days)"
    BASIC = "BASIC", "Basic (5 Providers)"
    PRO = "PRO", "Pro (20 Providers)"
    ENTERPRISE = "ENTERPRISE", "Enterprise (100 Providers)"
    UNLIMITED = "UNLIMITED", "Unlimited"


class Subscription(models.Model):
    """
    Company subscription and licensing.

    Enforces the usage limits (how many providers are allowed).
    """

    company = models.OneToOneField(
        Company,
        on_delete=models.CASCADE,
        related_name="subscription",
        verbose_name="Company",
    )

    plan_type = models.CharField(
        max_length=20,
        choices=PlanType.choices,
        default=PlanType.BASIC,
        verbose_name="Plan",
    )

    max_providers = models.IntegerField(
        verbose_name="Provider Limit",
        help_text="Maximum number of active providers allowed",
    )

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="Subscription Price (R$)",
        help_text="Monthly amount charged",
    )

    start_date = models.DateField(verbose_name="Start Date")
    end_date = models.DateField(
        null=True, blank=True, verbose_name="End Date (null = perpetual)"
    )

    is_active = models.BooleanField(default=True, verbose_name="Subscription Active")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Subscription"
        verbose_name_plural = "Subscriptions"

    # Per-plan defaults - use SubscriptionService.create_subscription() to create
    PLAN_DEFAULTS = {
        PlanType.TRIAL: {"max_providers": 5, "price": Decimal("0.00")},
        PlanType.BASIC: {"max_providers": 5, "price": Decimal("29.90")},
        PlanType.PRO: {"max_providers": 20, "price": Decimal("59.90")},
        PlanType.ENTERPRISE: {"max_providers": 100, "price": Decimal("99.90")},
        PlanType.UNLIMITED: {"max_providers": 999999, "price": Decimal("199.90")},
    }

    @classmethod
    def get_plan_defaults(cls, plan_type: str) -> dict:
        """Return a plan's default values. Meant for SubscriptionService."""
        return cls.PLAN_DEFAULTS.get(plan_type, {})

    def save(self, *args, **kwargs):
        """
        Persist the subscription.

        NOTE: use SubscriptionService.create_subscription() so that the plan
        defaults are applied automatically.
        """
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.company.name} - {self.get_plan_type_display()}"
