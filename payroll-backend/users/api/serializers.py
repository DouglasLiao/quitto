from datetime import date
from typing import Optional

from django.utils import timezone
from rest_framework import serializers

from core.messages import ErrorMessages
from users.application.queries.selectors import user_email_exists
from users.domain.subscription import subscription_status_label
from users.models import Company, Subscription, User

# ==============================================================================
# AUTHENTICATION SERIALIZERS
# ==============================================================================


class UserSerializer(serializers.ModelSerializer):
    """User serializer, including the company details."""

    company_name = serializers.CharField(source="company.name", read_only=True)
    company_cnpj = serializers.CharField(source="company.cnpj", read_only=True)
    role_display = serializers.CharField(source="get_role_display", read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "role",
            "role_display",
            "company",
            "company_name",
            "company_cnpj",
            "inactivity_timeout",
            "created_at",
        ]
        read_only_fields = ["id", "role", "company", "created_at"]


class CompanySerializer(serializers.ModelSerializer):
    """
    Company serializer.

    Serialize companies from `company_list_filtered()`: the counters are
    annotations of that selector (one query for the whole page), never queries
    issued from here.
    """

    admin_count = serializers.SerializerMethodField()
    provider_count = serializers.SerializerMethodField()
    subscription_end_date = serializers.SerializerMethodField()

    class Meta:
        model = Company
        fields = [
            "id",
            "name",
            "cnpj",
            "email",
            "phone",
            "is_active",
            "admin_count",
            "provider_count",
            "subscription_end_date",
            "created_at",
        ]

    def get_admin_count(self, obj) -> int:
        return obj.annotated_admin_count

    def get_provider_count(self, obj) -> int:
        return obj.annotated_provider_count

    def get_subscription_end_date(self, obj) -> Optional[date]:
        if hasattr(obj, "subscription"):
            return obj.subscription.end_date
        return None


# ==============================================================================
# SUBSCRIPTION SERIALIZERS
# ==============================================================================


class SubscriptionSerializer(serializers.ModelSerializer):
    """Subscription serializer."""

    plan_type_display = serializers.CharField(
        source="get_plan_type_display", read_only=True
    )
    company_name = serializers.CharField(source="company.name", read_only=True)
    status_display = serializers.SerializerMethodField()

    class Meta:
        model = Subscription
        fields = "__all__"
        read_only_fields = [
            "company",
            "created_at",
            "updated_at",
            "price",
            "max_providers",
        ]

    def get_status_display(self, obj) -> str:
        return subscription_status_label(
            is_active=obj.is_active,
            end_date=obj.end_date,
            today=timezone.now().date(),
        )


# ==============================================================================
# AUTH: REGISTRATION & PASSWORD RESET (B2: moved out of users/api/views.py)
# ==============================================================================


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    username = serializers.CharField(required=True, min_length=3, max_length=150)
    password = serializers.CharField(required=True, min_length=8, write_only=True)
    password_confirm = serializers.CharField(
        required=True, min_length=8, write_only=True
    )
    first_name = serializers.CharField(required=False, max_length=150, allow_blank=True)
    last_name = serializers.CharField(required=False, max_length=150, allow_blank=True)
    company_name = serializers.CharField(required=True, max_length=255)
    company_cnpj = serializers.CharField(required=True, max_length=18)
    company_phone = serializers.CharField(
        required=False, max_length=20, allow_blank=True
    )

    def validate_email(self, value):
        """Surface a clean field-level error on duplicate email (no 500)."""
        if user_email_exists(email=value):
            raise serializers.ValidationError(
                ErrorMessages.AUTH_EMAIL_ALREADY_REGISTERED
            )
        return value

    def validate(self, data):
        if data["password"] != data["password_confirm"]:
            raise serializers.ValidationError(
                {"password_confirm": ErrorMessages.AUTH_PASSWORDS_MISMATCH}
            )
        return data


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)


class PasswordResetConfirmSerializer(serializers.Serializer):
    token = serializers.CharField(required=True, max_length=255)
    new_password = serializers.CharField(
        required=True, min_length=8, max_length=128, write_only=True
    )
    new_password_confirm = serializers.CharField(
        required=True, min_length=8, max_length=128, write_only=True
    )

    def validate(self, data):
        if data["new_password"] != data["new_password_confirm"]:
            raise serializers.ValidationError(
                {"new_password_confirm": ErrorMessages.AUTH_PASSWORDS_MISMATCH}
            )
        return data


class SubscriptionRenewSerializer(serializers.Serializer):
    """
    Input of `POST /users/subscriptions/<pk>/renew/`.

    E2: the view used to pass `request.data` straight to the service, so a
    malformed date reached the model and answered 500 (and even a valid date
    was saved as a string). The plan is checked by the service
    (`InvalidPlanError`), which keeps its `error.subscription_error` key.
    """

    plan_type = serializers.CharField(required=False, allow_blank=True)
    end_date = serializers.DateField(
        required=False,
        allow_null=True,
        error_messages={"invalid": ErrorMessages.INVALID_DATE_FORMAT},
    )


class UpdateTimeoutSerializer(serializers.Serializer):
    """
    Input of `POST /users/auth/update-timeout/`.

    Only the shape is checked here (present, an integer); the allowed range
    is the service's rule (`InvalidTimeoutError`).
    """

    timeout = serializers.IntegerField(
        error_messages={
            "required": ErrorMessages.USER_TIMEOUT_REQUIRED,
            "null": ErrorMessages.USER_TIMEOUT_REQUIRED,
            "invalid": ErrorMessages.USER_TIMEOUT_INVALID,
            "max_string_length": ErrorMessages.USER_TIMEOUT_INVALID,
        }
    )
