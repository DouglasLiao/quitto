import logging
from datetime import timedelta

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone

from site_manage.integration import create_default_payroll_config
from users.application.commands.user_service import (
    CompanyAlreadyActiveError,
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


class CompanyManager:
    """
    Serviço responsável pela lógica de negócio de empresas.

    Responsabilidades:
    - Registro de nova empresa (com config e assinatura trial)
    - Aprovação de empresa pendente
    - Rejeição de empresa
    - Alternância de status ativo/inativo
    - Notificações de email relacionadas ao ciclo de vida da empresa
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
    ) -> tuple[Company, User]:
        if User.objects.filter(email=admin_email).exists():
            raise EmailAlreadyExistsError(f"Email '{admin_email}' já está cadastrado.")

        if User.objects.filter(username=admin_username).exists():
            raise UsernameAlreadyExistsError(f"Username '{admin_username}' já existe.")

        # Enforce the configured password-strength validators (AUTH_PASSWORD_VALIDATORS).
        try:
            validate_password(admin_password)
        except DjangoValidationError as e:
            raise InvalidPasswordError(
                e.messages[0] if e.messages else "Senha inválida."
            )

        # 1. Empresa (inativa até aprovação)
        company = Company.objects.create(
            name=company_name,
            cnpj=company_cnpj,
            email=admin_email,
            phone=company_phone,
            is_active=False,
        )

        # 2. Configuração de folha com defaults (via integration para não acoplar model do site_manage)
        create_default_payroll_config(company_id=company.id)

        # 3. Assinatura Trial (90 dias)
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

        logger.info(
            f"[CompanyManager] Empresa registrada: {company.name} (CNPJ: {company.cnpj}) "
            f"| Admin: {user.username}"
        )
        return company, user

    @staticmethod
    @transaction.atomic
    def approve_company(*, company: Company) -> Company:
        if company.is_active:
            raise CompanyAlreadyActiveError(f"Empresa '{company.name}' já está ativa.")

        company.is_active = True
        company.save(update_fields=["is_active", "updated_at"])

        # Ativa assinatura existente ou cria uma nova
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

        # Garante que a configuração de folha existe (via integration)
        create_default_payroll_config(company_id=company.id)

        logger.info(f"[CompanyManager] Empresa aprovada: {company.name}")
        return company

    @staticmethod
    def toggle_company_status(*, company: Company) -> Company:
        company.is_active = not company.is_active
        company.save(update_fields=["is_active", "updated_at"])
        status_str = "ativada" if company.is_active else "desativada"
        logger.info(f"[CompanyManager] Empresa {status_str}: {company.name}")
        return company

    @staticmethod
    @transaction.atomic
    def reject_company(*, company: Company) -> str:
        company_name = company.name
        company.delete()
        logger.info(f"[CompanyManager] Empresa rejeitada e removida: {company_name}")
        return company_name

    @staticmethod
    def notify_registration(*, company: Company, user: User) -> None:
        try:
            from app_emails.services import EmailSender

            sender = EmailSender()
            super_admins = User.objects.filter(role=UserRole.SUPER_ADMIN).values_list(
                "email", flat=True
            )
            for admin_email in super_admins:
                if admin_email:
                    sender.send_email(
                        to_email=admin_email,
                        subject=f"Novo Cadastro (Pendente): {company.name}",
                        text_content=(
                            f"Novo cadastro aguardando aprovação:\n\n"
                            f"Empresa: {company.name} (CNPJ: {company.cnpj})\n"
                            f"Usuário: {user.username} ({user.email})"
                        ),
                        html_content=(
                            f"<h2>Novo Cadastro (Pendente)</h2>"
                            f"<p><strong>Empresa:</strong> {company.name} — CNPJ: {company.cnpj}</p>"
                            f"<p><strong>Usuário:</strong> {user.username} ({user.email})</p>"
                        ),
                    )
            sender.send_email(
                to_email=user.email,
                subject="Cadastro Recebido - Aguardando Aprovação",
                text_content=(
                    f"Olá {user.first_name},\n\nRecebemos seu cadastro para {company.name}.\n"
                    f"Aguardando aprovação. Você será notificado por email."
                ),
                html_content=(
                    f"<h2>Cadastro Recebido!</h2>"
                    f"<p>Olá <strong>{user.first_name}</strong>,</p>"
                    f"<p>Seu cadastro para <strong>{company.name}</strong> está aguardando aprovação.</p>"
                ),
            )
        except Exception as e:
            logger.error(
                f"[CompanyManager.notify_registration] Falha ao enviar email: {e}"
            )

    @staticmethod
    def notify_approval(*, company: Company) -> None:
        try:
            from app_emails.services import EmailSender

            admin_user = company.users.filter(role=UserRole.CUSTOMER_ADMIN).first()
            if admin_user and admin_user.email:
                EmailSender().send_email(
                    to_email=admin_user.email,
                    subject=f"Cadastro Aprovado! - {company.name}",
                    text_content=(
                        f"Olá {admin_user.first_name},\n\n"
                        f"O cadastro da empresa {company.name} foi aprovado!\n"
                        f"Você já pode acessar o sistema."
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
            logger.error(f"[CompanyManager.notify_approval] Falha ao enviar email: {e}")

    @staticmethod
    def notify_rejection(*, company: Company) -> None:
        try:
            from app_emails.services import EmailSender

            admin_user = company.users.filter(role=UserRole.CUSTOMER_ADMIN).first()
            if admin_user and admin_user.email:
                EmailSender().send_email(
                    to_email=admin_user.email,
                    subject=f"Cadastro Reprovado - {company.name}",
                    text_content=(
                        f"Olá {admin_user.first_name},\n\n"
                        f"O cadastro da empresa {company.name} não foi aprovado."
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
            logger.error(
                f"[CompanyManager.notify_rejection] Falha ao enviar email: {e}"
            )
