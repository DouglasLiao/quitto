from django.apps import AppConfig


class PayrollLifecycleConfig(AppConfig):
    """The event-sourced payroll lifecycle, a CQRS + ES study (ADR 0018)."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "payroll_lifecycle"
    verbose_name = "Payroll lifecycle (event-sourced study)"

    def ready(self):
        # Register the models under this app's label (ADR 0002).
        from payroll_lifecycle.infrastructure import models  # noqa: F401
