"""
Per-company payroll configuration service.

Task T-10: this service used to live in
`users/application/commands/user_service.py`, but `PayrollConfiguration` and
`PayrollMathTemplate` are `site_manage` models. Under the "whoever owns the
model owns the writes" rule, that left the `users` app mutating payroll data and
forced `user_service` to import `site_manage` models.

Behaviour is unchanged: same signature, same transaction, same log line.
"""

import logging

from django.db import transaction

from site_manage.infrastructure.models import (
    PayrollConfiguration,
    PayrollMathTemplate,
)

logger = logging.getLogger(__name__)


class PayrollConfigService:
    """
    Service that owns the companies' payroll configuration logic.

    Responsibilities:
    - Apply a MathTemplate to a company
    """

    @staticmethod
    @transaction.atomic
    def apply_template(*, company, template: PayrollMathTemplate) -> PayrollConfiguration:
        """
        Apply a PayrollMathTemplate to a company's payroll configuration.

        Creates the configuration when it does not exist yet.

        Args:
            company: the company receiving the configuration (`users.Company`)
            template: the template holding the calculation rules

        Returns:
            The updated PayrollConfiguration
        """
        config, created = PayrollConfiguration.objects.get_or_create(company=company)

        config.overtime_percentage = template.overtime_percentage
        config.night_shift_percentage = template.night_shift_percentage
        config.holiday_percentage = template.holiday_percentage
        config.advance_percentage = template.advance_percentage
        config.transport_voucher_type = template.transport_voucher_type
        config.business_days_rule = template.business_days_rule
        config.save()

        action = "created" if created else "updated"
        logger.info(
            f"[PayrollConfigService] Config {action} for {company.name} "
            f"using template '{template.name}'"
        )
        return config
