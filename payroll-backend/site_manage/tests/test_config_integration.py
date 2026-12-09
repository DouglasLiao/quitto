from decimal import Decimal

from rest_framework import status
from rest_framework.test import APITestCase

from site_manage.api.serializers import (
    PayrollConfiguration,
    PayrollConfigurationSerializer,
    PayrollMathTemplate,
    ProviderSerializer,
)
from users.models import (
    Company,
    User,
    UserRole,
)


class TestPayrollConfigurationIntegration(APITestCase):
    def setUp(self):
        # Create Super Admin
        self.super_admin = User.objects.create_superuser(
            username="superadmin",
            email="super@admin.com",
            password="password123",
            role=UserRole.SUPER_ADMIN,
        )

        # Create Company & Default Config
        self.company = Company.objects.create(
            name="Test Company", cnpj="12345678901234"
        )
        self.config = PayrollConfiguration.objects.create(company=self.company)

    def test_get_configuration(self):
        """Test retrieving configuration for a company"""
        self.client.force_authenticate(user=self.super_admin)
        response = self.client.get(
            f"/users/payroll-configs/?company_id={self.company.id}"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # The endpoint paginates: response.data is {count, next, previous, results}.
        results = (
            response.data["results"]
            if isinstance(response.data, dict) and "results" in response.data
            else response.data
        )
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["overtime_percentage"], "50.00")  # Default

    def test_update_configuration(self):
        """Test updating configuration values"""
        self.client.force_authenticate(user=self.super_admin)

        payload = {"overtime_percentage": "100.00", "night_shift_percentage": "30.00"}

        response = self.client.patch(
            f"/users/payroll-configs/{self.config.id}/", payload
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["overtime_percentage"], "100.00")

        # Verify persistence
        self.config.refresh_from_db()
        self.assertEqual(self.config.overtime_percentage, Decimal("100.00"))

    def test_apply_template(self):
        """Test applying a template to a company"""
        self.client.force_authenticate(user=self.super_admin)

        # Create a template
        template = PayrollMathTemplate.objects.create(
            name="High Performance", overtime_percentage=Decimal("200.00")
        )

        payload = {"company_id": self.company.id, "template_id": template.id}

        response = self.client.post("/users/payroll-configs/apply-template/", payload)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["overtime_percentage"], "200.00")

        self.company.payroll_config.refresh_from_db()
        self.assertEqual(
            self.company.payroll_config.overtime_percentage, Decimal("200.00")
        )

    def test_cannot_update_default_template(self):
        """Test that the default template cannot be updated"""
        self.client.force_authenticate(user=self.super_admin)
        # T-07: the default template is now guaranteed by data migration
        # 0006, so it ALREADY exists here. Before that task it did not exist
        # and this test created it — which would now collide with the unique
        # `name`.
        template = PayrollMathTemplate.objects.get(is_default=True)
        self.assertEqual(template.name, "Default")

        payload = {"overtime_percentage": "100.00"}
        response = self.client.patch(f"/users/math-templates/{template.id}/", payload)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            response.data["error"],
            "The system default template cannot be changed.",
        )

    def test_cannot_delete_default_template(self):
        """Test that the default template cannot be deleted"""
        self.client.force_authenticate(user=self.super_admin)
        template = PayrollMathTemplate.objects.create(
            name="Default Delete",
            is_default=True,
            overtime_percentage=Decimal("50.00"),
        )

        response = self.client.delete(f"/users/math-templates/{template.id}/")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            response.data["error"],
            "The system default template cannot be deleted.",
        )
