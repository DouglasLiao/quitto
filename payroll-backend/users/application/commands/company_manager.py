import logging
from datetime import timedelta
from typing import Protocol

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone

from app_emails.services import EmailSender
from users.application.exceptions import (
    CompanyAlreadyActiveError,
    CompanyUndeletableError,
    EmailAlreadyExistsError,
    InvalidPasswordError,
    UsernameAlreadyExistsError,
)
from users.models import (
    Company,
    PlanType,
    Subscription,
    User,
    UserRole,
)

logger = logging.getLogger(__name__)

# The platform owner's company (the Super Admin's). It must never be deleted.
PLATFORM_COMPANY_ID = 1


class PayrollConfigProvisioner(Protocol):
    """
    Creates a company's default payroll configuration.

    ADR 0009: the payroll configuration is a `site_manage` model, and the inner
    layers of `users` never import `site_manage`. The API layer injects
    `site_manage.integration.create_default_payroll_config` instead.
    """

    def __call__(self, *, company_id: int) -> None: ...


class CompanyManager:
    """
    Service that owns the companies' business rules.

    Responsibilities:
    - Register a new company (with its config and a trial subscription)
    - Approve a pending company
    - Reject a company
    - Delete a company (never the platform's own)
    - Toggle the active/inactive status
    - Send the email notifications tied to the company lifecycle

    The `*_and_notify` methods are what the API calls: the state change runs
    in its own transaction and the email goes out after it commits.
    """

    @staticmethod
    @transaction.atomic
    def register_company(
        *,
        company_name: str,
        company_cnpj: str,
        company_phone: str = "",
        admin_username: str,
        admin_email: str,
        admin_password: str,
        admin_first_name: str = "",
        admin_last_name: str = "",
        provision_payroll_config: PayrollConfigProvisioner,
    ) -> tuple[Company, User]:
        if User.objects.filter(email=admin_email).exists():
            raise EmailAlreadyExistsError("email already registered")

        if User.objects.filter(username=admin_username).exists():
            raise UsernameAlreadyExistsError("username already registered")

        # Enforce the configured password-strength validators (AUTH_PASSWORD_VALIDATORS).
        try:
            validate_password(admin_password)
        except DjangoValidationError as e:
            raise InvalidPasswordError(
                e.messages[0] if e.messages else "Invalid password."
            )

        # 1. Company (inactive until approved)
        company = Company.objects.create(
            name=company_name,
            cnpj=company_cnpj,
            email=admin_email,
            phone=company_phone,
            is_active=False,
        )

        # 2. Payroll configuration with defaults (injected: see
        #    PayrollConfigProvisioner)
        provision_payroll_config(company_id=company.id)

        # 3. Trial subscription (90 days)
        trial_defaults = Subscription.get_plan_defaults(PlanType.TRIAL)
        Subscription.objects.create(
            company=company,
            plan_type=PlanType.TRIAL,
            max_providers=trial_defaults.get("max_providers", 5),
            price=trial_defaults.get("price", 0),
            start_date=timezone.now().date(),
            end_date=timezone.now().date() + timedelta(days=90),
            is_active=True,
        )

        # 4. Customer Admin
        user = User.objects.create_user(
            username=admin_username,
            email=admin_email,
            password=admin_password,
            first_name=admin_first_name,
            last_name=admin_last_name,
            role=UserRole.CUSTOMER_ADMIN,
            company=company,
        )

        logger.info("[CompanyManager] Company %s registered with admin user %s", company.pk, user.pk)
        return company, user

    @staticmethod
    @transaction.atomic
    def approve_company(
        *, company: Company, provision_payroll_config: PayrollConfigProvisioner
    ) -> Company:
        if company.is_active:
            raise CompanyAlreadyActiveError(f"company {company.pk}")

        company.is_active = True
        company.save(update_fields=["is_active", "updated_at"])

        # Activate the existing subscription, or create a new one
        try:
            subscription = company.subscription
            if not subscription.is_active:
                subscription.is_active = True
                subscription.start_date = timezone.now().date()
                subscription.save(
                    update_fields=["is_active", "start_date", "updated_at"]
                )
        except Subscription.DoesNotExist:
            trial_defaults = Subscription.get_plan_defaults(PlanType.TRIAL)
            Subscription.objects.create(
                company=company,
                plan_type=PlanType.TRIAL,
                max_providers=trial_defaults.get("max_providers", 5),
                price=trial_defaults.get("price", 0),
                start_date=timezone.now().date(),
                end_date=timezone.now().date() + timedelta(days=90),
                is_active=True,
            )

        # Make sure the payroll configuration exists (injected provisioner)
        provision_payroll_config(company_id=company.id)

        logger.info("[CompanyManager] Company %s approved", company.pk)
        return company

    @staticmethod
    def register_and_notify(
        *,
        company_name: str,
        company_cnpj: str,
        company_phone: str = "",
        admin_username: str,
        admin_email: str,
        admin_password: str,
        admin_first_name: str = "",
        admin_last_name: str = "",
        provision_payroll_config: PayrollConfigProvisioner,
    ) -> tuple[Company, User]:
        """`register_company`, then the registration emails."""
        company, user = CompanyManager.register_company(
            company_name=company_name,
            company_cnpj=company_cnpj,
            company_phone=company_phone,
            admin_username=admin_username,
            admin_email=admin_email,
            admin_password=admin_password,
            admin_first_name=admin_first_name,
            admin_last_name=admin_last_name,
            provision_payroll_config=provision_payroll_config,
        )
        CompanyManager.notify_registration(company=company, user=user)
        return company, user

    @staticmethod
    def approve_and_notify(
        *, company: Company, provision_payroll_config: PayrollConfigProvisioner
    ) -> Company:
        """
        `approve_company`, then the approval email.

        Raises:
            CompanyAlreadyActiveError: nothing changes and no email goes out.
        """
        company = CompanyManager.approve_company(
            company=company, provision_payroll_config=provision_payroll_config
        )
        CompanyManager.notify_approval(company=company)
        return company

    @staticmethod
    def reject_and_notify(*, company: Company) -> str:
        """
        The rejection email, then `reject_company`.

        The email goes first on purpose: it reads the company's admin, who is
        deleted together with the company.
        """
        CompanyManager.notify_rejection(company=company)
        return CompanyManager.reject_company(company=company)

    @staticmethod
    @transaction.atomic
    def delete_company(*, company: Company) -> None:
        """
        Delete a company and everything that cascades from it.

        Raises:
            CompanyUndeletableError: for the platform's own company.
        """
        company_id = company.pk
        if company_id == PLATFORM_COMPANY_ID:
            raise CompanyUndeletableError(f"company {company_id}")
        company.delete()
        logger.info("[CompanyManager] Company %s deleted", company_id)

    @staticmethod
    def toggle_company_status(*, company: Company) -> Company:
        company.is_active = not company.is_active
        company.save(update_fields=["is_active", "updated_at"])
        status_str = "activated" if company.is_active else "deactivated"
        logger.info("[CompanyManager] Company %s %s", company.pk, status_str)
        return company

    @staticmethod
    @transaction.atomic
    def reject_company(*, company: Company) -> str:
        company_name = company.name
        company.delete()
        logger.info(
            f"[CompanyManager] Company rejected and removed: {company_name}"
        )
        return company_name

    @staticmethod
    def notify_registration(*, company: Company, user: User) -> None:
        try:
            sender = EmailSender()
            super_admins = User.objects.filter(role=UserRole.SUPER_ADMIN).values_list(
                "email", flat=True
            )
            for admin_email in super_admins:
                if admin_email:
                    sender.send_email(
                        to_email=admin_email,
                        subject=f"New Registration (Pending): {company.name}",
                        text_content=(
                            f"A new registration is awaiting approval:\n\n"
                            f"Company: {company.name} (CNPJ: {company.cnpj})\n"
                            f"User: {user.username} ({user.email})"
                        ),
                        html_content=(
                            f"<h2>New Registration (Pending)</h2>"
                            f"<p><strong>Company:</strong> {company.name} - "
                            f"CNPJ: {company.cnpj}</p>"
                            f"<p><strong>User:</strong> {user.username} "
                            f"({user.email})</p>"
                        ),
                    )
            sender.send_email(
                to_email=user.email,
                subject="Registration Received - Awaiting Approval",
                text_content=(
                    f"Hello {user.first_name},\n\nWe have received your "
                    f"registration for {company.name}.\n"
                    f"It is awaiting approval. You will be notified by email."
                ),
                html_content=(
                    f"<h2>Registration Received</h2>"
                    f"<p>Hello <strong>{user.first_name}</strong>,</p>"
                    f"<p>Your registration for <strong>{company.name}</strong> "
                    f"is awaiting approval.</p>"
                ),
            )
        except Exception as e:
            logger.error("[CompanyManager.notify_registration] Failed to send email: %s", type(e).__name__)

    @staticmethod
    def notify_approval(*, company: Company) -> None:
        try:
            admin_user = company.users.filter(role=UserRole.CUSTOMER_ADMIN).first()
            if admin_user and admin_user.email:
                EmailSender().send_email(
                    to_email=admin_user.email,
                    subject=f"Registration Approved - {company.name}",
                    text_content=(
                        f"Hello {admin_user.first_name},\n\n"
                        f"The registration for {company.name} has been "
                        f"approved.\nYou can now sign in to the system."
                    ),
                    html_content=render_to_string(
                        "emails/company_approved.html",
                        {
                            "first_name": admin_user.first_name,
                            "company_name": company.name,
                            "login_url": "http://localhost:5173/login",  # TODO: get from settings
                        },
                    ),
                )
        except Exception as e:
            logger.error("[CompanyManager.notify_approval] Failed to send email: %s", type(e).__name__)

    @staticmethod
    def notify_rejection(*, company: Company) -> None:
        try:
            admin_user = company.users.filter(role=UserRole.CUSTOMER_ADMIN).first()
            if admin_user and admin_user.email:
                EmailSender().send_email(
                    to_email=admin_user.email,
                    subject=f"Registration Rejected - {company.name}",
                    text_content=(
                        f"Hello {admin_user.first_name},\n\n"
                        f"The registration for {company.name} was not approved."
                    ),
                    html_content=render_to_string(
                        "emails/company_rejected.html",
                        {
                            "first_name": admin_user.first_name,
                            "company_name": company.name,
                        },
                    ),
                )
        except Exception as e:
            logger.error("[CompanyManager.notify_rejection] Failed to send email: %s", type(e).__name__)
