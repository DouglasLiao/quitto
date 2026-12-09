"""
Users, companies and licensing service.

This module owns every write-side business rule for:
- Users (creation, authentication, passwords, lookup by email/username)
- Companies (registration, approval, rejection, notifications)
- Subscriptions/licences (creation, renewal, plan changes)

Payroll configuration (applying a template) left this module in task T-10: it
now lives in `site_manage.application.commands.payroll_config_service`, the app
that owns the `PayrollConfiguration` and `PayrollMathTemplate` models.

Following the Django-Styleguide:
- Services own every write-side business rule
- Model.save() only persists data - no business rules
- Views only orchestrate: they call services/selectors and serialise responses
- Selectors own the read queries (SELECT)
"""

import hashlib
import logging
import secrets
from datetime import timedelta
from typing import Optional, Tuple

from django.contrib.auth.hashers import make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone

from users.models import (
    Company,
    PasswordResetToken,
    PlanType,
    Subscription,
    User,
    UserRole,
)

logger = logging.getLogger(__name__)


# ==============================================================================
# EXCEPTIONS
# ==============================================================================


class UserServiceError(Exception):
    """Base error raised by UserService."""


class EmailAlreadyExistsError(UserServiceError):
    """The email is already registered."""


class UsernameAlreadyExistsError(UserServiceError):
    """The username is already registered."""


class InvalidPasswordError(UserServiceError):
    """The password does not meet the requirements."""


class InvalidTokenError(UserServiceError):
    """The token is invalid or expired."""


class SubscriptionLimitError(UserServiceError):
    """The subscription's provider limit was reached."""


class CompanyAlreadyActiveError(UserServiceError):
    """The company is already active."""


class PayrollConfigError(UserServiceError):
    """Payroll configuration error."""


# ==============================================================================
# USER SERVICE
# ==============================================================================


class UserService:
    """
    Service that owns the users' business rules.

    Responsibilities:
    - Look a user up by email or username (for login)
    - Check whether an email is available
    - Create users (Customer Admin, Provider)
    - Change a password
    - Reset a password (token generation and confirmation)
    - Update the session preferences
    """

    @staticmethod
    def get_user_by_email_or_username(*, identifier: str) -> Optional[User]:
        """
        Look a user up by email or username.

        Used at login so that both forms are accepted.

        Args:
            identifier: the user's email or username

        Returns:
            A User instance, or None when not found
        """
        if "@" in identifier:
            return User.objects.filter(email=identifier).first()
        return User.objects.filter(username=identifier).first()

    @staticmethod
    def email_is_available(*, email: str) -> bool:
        """
        Check whether an email is available for registration.

        Args:
            email: the email to check

        Returns:
            True when available, False when already registered
        """
        return not User.objects.filter(email=email).exists()

    @staticmethod
    def get_company_admins(*, company: Company):
        """
        Return every Customer Admin of a company.

        Args:
            company: the company

        Returns:
            A User QuerySet filtered to role=CUSTOMER_ADMIN
        """
        return User.objects.filter(
            company=company, role=UserRole.CUSTOMER_ADMIN
        ).order_by("username")

    @staticmethod
    @transaction.atomic
    def create_customer_admin(
        *,
        username: str,
        email: str,
        password: str,
        company: Company,
        first_name: str = "",
        last_name: str = "",
    ) -> User:
        """
        Create a Customer Admin for an existing company.

        Args:
            username: unique username
            email: the user's unique email
            password: plain-text password (it gets hashed)
            company: the company the user belongs to
            first_name: first name (optional)
            last_name: last name (optional)

        Returns:
            The created User instance

        Raises:
            EmailAlreadyExistsError: when the email is already registered
            UsernameAlreadyExistsError: when the username already exists
        """
        if User.objects.filter(email=email).exists():
            raise EmailAlreadyExistsError(
                f"Email '{email}' is already registered."
            )

        if User.objects.filter(username=username).exists():
            raise UsernameAlreadyExistsError(
                f"Username '{username}' already exists."
            )

        # Enforce the configured password-strength validators (AUTH_PASSWORD_VALIDATORS).
        try:
            validate_password(password)
        except DjangoValidationError as e:
            raise InvalidPasswordError(
                e.messages[0] if e.messages else "Invalid password."
            )

        user = User.objects.create(
            username=username,
            email=email,
            password=make_password(password),
            first_name=first_name,
            last_name=last_name,
            role=UserRole.CUSTOMER_ADMIN,
            company=company,
            is_staff=False,
            is_superuser=False,
        )
        logger.info(
            f"[UserService] Customer Admin created: {user.username} "
            f"(company: {company.name})"
        )
        return user

    @staticmethod
    def change_password(*, user: User, old_password: str, new_password: str) -> None:
        """
        Change an authenticated user's password.

        Args:
            user: the user changing their password
            old_password: the current plain-text password
            new_password: the new plain-text password

        Raises:
            InvalidPasswordError: when the current password is wrong, or the new
                one does not meet the requirements
        """
        if not user.check_password(old_password):
            raise InvalidPasswordError("The current password is incorrect.")

        try:
            validate_password(new_password, user=user)
        except DjangoValidationError as e:
            raise InvalidPasswordError("; ".join(e.messages))

        user.set_password(new_password)
        user.save(update_fields=["password", "updated_at"])
        logger.info(f"[UserService] Password changed for user: {user.username}")

    @staticmethod
    def update_timeout_preference(*, user: User, timeout_seconds: int) -> User:
        """
        Update the user's inactivity timeout preference.

        Args:
            user: the user to update
            timeout_seconds: the new timeout (60-3600 seconds)

        Returns:
            The updated user

        Raises:
            UserServiceError: when the value falls outside the allowed range
        """
        if not (60 <= timeout_seconds <= 3600):
            raise UserServiceError(
                "The timeout must be between 60 and 3600 seconds."
            )

        user.inactivity_timeout = timeout_seconds
        user.save(update_fields=["inactivity_timeout", "updated_at"])
        logger.info(
            f"[UserService] Timeout updated to {timeout_seconds}s: {user.username}"
        )
        return user

    @staticmethod
    def _hash_token(raw_token: str) -> str:
        """Compute the SHA-256 hex digest used for storing/looking up reset tokens."""
        return hashlib.sha256(raw_token.encode()).hexdigest()

    @staticmethod
    def request_password_reset(
        *, email: str
    ) -> Tuple[Optional[PasswordResetToken], Optional[str]]:
        """
        Generate a password reset token for the given email.

        Follows the practice of never revealing whether the email exists
        (a security requirement).

        Only the token's SHA-256 HASH is persisted. The plain-text token
        (`raw`) is returned so it can be delivered EXCLUSIVELY over the email
        path - it is never stored, nor sent through the event channel.

        Args:
            email: the user's email

        Returns:
            Tuple (token_obj, raw_token) when the user exists;
            (None, None) otherwise.
        """
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            logger.warning(
                f"[UserService] Reset requested for an unknown email: {email}"
            )
            return None, None

        raw = secrets.token_urlsafe(32)
        token_hash = UserService._hash_token(raw)
        expires_at = timezone.now() + timedelta(hours=1)
        token_obj = PasswordResetToken.objects.create(
            user=user,
            token=token_hash,
            expires_at=expires_at,
        )
        logger.info(f"[UserService] Reset token generated for: {user.username}")
        return token_obj, raw

    @staticmethod
    @transaction.atomic
    def confirm_password_reset(*, token: str, new_password: str) -> User:
        """
        Confirm a password reset using the token received by email.

        Args:
            token: the reset token (sent by email)
            new_password: the new plain-text password

        Returns:
            The user, with the password updated

        Raises:
            InvalidTokenError: when the token is invalid or expired
            InvalidPasswordError: when the new password fails the requirements
        """
        token_hash = UserService._hash_token(token)
        try:
            token_obj = PasswordResetToken.objects.select_related("user").get(
                token=token_hash
            )
        except PasswordResetToken.DoesNotExist:
            raise InvalidTokenError("Invalid token.")

        if not token_obj.is_valid():
            raise InvalidTokenError("The token has expired or was already used.")

        user = token_obj.user
        try:
            validate_password(new_password, user=user)
        except DjangoValidationError as e:
            raise InvalidPasswordError("; ".join(e.messages))

        user.set_password(new_password)
        user.save(update_fields=["password", "updated_at"])

        # Invalidate this token AND any other still-unused tokens for the user,
        # so a reset can only ever be consumed once (same transaction).
        PasswordResetToken.objects.filter(user=user, used=False).update(
            used=True, used_at=timezone.now()
        )

        logger.info(
            f"[UserService] Password reset via token for: {user.username}"
        )
        return user


# ==============================================================================
# PAYROLL CONFIG SERVICE
# ==============================================================================


# ==============================================================================
# SUBSCRIPTION SERVICE
# ==============================================================================


class SubscriptionService:
    """
    Service that owns the subscriptions' business rules.

    Responsibilities:
    - Create a subscription with the plan defaults applied
    - Renew a subscription and change its plan
    - Check the usage limits
    """

    @staticmethod
    @transaction.atomic
    def create_subscription(
        *,
        company: Company,
        plan_type: str = PlanType.TRIAL,
        end_date=None,
    ) -> Subscription:
        """
        Create a subscription for a company, applying the plan defaults.

        Args:
            company: the company receiving the subscription
            plan_type: the plan (TRIAL, BASIC, PRO, ENTERPRISE, UNLIMITED)
            end_date: end date (None = perpetual)

        Returns:
            The created Subscription instance

        Raises:
            UserServiceError: when the plan is invalid
        """
        if plan_type not in PlanType.values:
            raise UserServiceError(
                f"Invalid plan: '{plan_type}'. Options: {PlanType.values}"
            )

        defaults = Subscription.get_plan_defaults(plan_type)
        subscription = Subscription.objects.create(
            company=company,
            plan_type=plan_type,
            max_providers=defaults["max_providers"],
            price=defaults["price"],
            start_date=timezone.now().date(),
            end_date=end_date,
            is_active=True,
        )
        logger.info(
            f"[SubscriptionService] Subscription created: {company.name} -> "
            f"{plan_type} (max: {defaults['max_providers']} providers)"
        )
        return subscription

    @staticmethod
    @transaction.atomic
    def renew_subscription(
        *,
        subscription: Subscription,
        plan_type: Optional[str] = None,
        end_date=None,
    ) -> Subscription:
        """
        Renew an existing subscription, or move it to another plan.

        When plan_type is given, the new price and limit defaults are applied.
        When end_date is given, the end date is updated.

        Args:
            subscription: the subscription to renew
            plan_type: the new plan (optional - the current one is kept when
                omitted)
            end_date: the new end date (optional)

        Returns:
            The updated subscription

        Raises:
            UserServiceError: when the plan is invalid
        """
        if plan_type:
            if plan_type not in PlanType.values:
                raise UserServiceError(
                    f"Invalid plan: '{plan_type}'. Options: {PlanType.values}"
                )

            defaults = Subscription.get_plan_defaults(plan_type)
            subscription.plan_type = plan_type
            subscription.max_providers = defaults["max_providers"]
            subscription.price = defaults["price"]

        if end_date is not None:
            subscription.end_date = end_date

        subscription.is_active = True
        subscription.save()

        logger.info(
            f"[SubscriptionService] Subscription renewed: "
            f"{subscription.company.name} -> {subscription.plan_type}"
        )
        return subscription

    @staticmethod
    def can_add_provider(
        *, company: Company, current_provider_count: int
    ) -> tuple[bool, str]:
        """
        Check whether the company may add more providers.

        T-11: the provider count is **injected**. `Provider` is a `site_manage`
        model, and the `users` application layer does not query the other app -
        see `site_manage.application.queries.selectors
        .provider_count_for_company`.

        NOTE: this method has no callers today; it duplicates
        `users.application.queries.selectors.subscription_can_add_provider`,
        which is the path the API actually uses. Deduplicating/removing it is
        task T-19, which needs explicit approval because it deletes code.

        Args:
            company: the company to check
            current_provider_count: how many providers the company already has

        Returns:
            Tuple (can_add: bool, reason: str)
        """
        try:
            subscription = company.subscription
        except Subscription.DoesNotExist:
            return False, "The company has no active subscription."

        if not subscription.is_active:
            return False, "The subscription is inactive."

        if current_provider_count >= subscription.max_providers:
            return (
                False,
                f"The limit of {subscription.max_providers} providers has been "
                f"reached ({subscription.get_plan_type_display()} plan).",
            )

        return True, ""
