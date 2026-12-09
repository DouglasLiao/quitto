from django.utils import timezone
from rest_framework import serializers

from users.models import Company, Subscription, User, UserRole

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
    """Company serializer."""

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

    def get_admin_count(self, obj):
        if hasattr(obj, "annotated_admin_count"):
            return obj.annotated_admin_count
        return obj.users.filter(role__in=[UserRole.CUSTOMER_ADMIN, UserRole.SUPER_ADMIN]).count()

    def get_provider_count(self, obj):
        if hasattr(obj, "annotated_provider_count"):
            return obj.annotated_provider_count
        # Access reverse relation from Company to Provider (defined in site_manage.models.Provider)
        return getattr(obj, "providers", []).count() if hasattr(obj, "providers") else 0

    def get_subscription_end_date(self, obj):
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

    def get_status_display(self, obj):
        if not obj.is_active:
            return "Inativa"

        # Check expiry
        if obj.end_date and obj.end_date < timezone.now().date():
            return "Expirada"

        return "Ativa"
