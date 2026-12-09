"""
users/api/views.py - auth, registration, company, subscription and Super
Admin views.

Views are thin adapters (ADR 0015, ADR 0016): parse the request, call a
selector (reads) or a command (writes and business rules), translate the
domain errors into HTTP errors, serialize the response. They never touch a
model, a manager or a transaction.

This is also the one layer of `users` allowed to import `site_manage`, and
only its public interfaces (ADR 0009): `site_manage.integration`, plus the
provider selector/serializer for the company drill-down.

Sections:
  1. AUTH          - login, logout, current user, password change, timeout
  2. REGISTRATION  - register, password reset
  3. COMPANIES     - Super Admin company management
  5. SUBSCRIPTIONS - Super Admin subscription management
  6. STATS         - Super Admin statistics
"""

import logging

from django.conf import settings
from django.http import Http404
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import generics, serializers, status
from rest_framework.exceptions import (
    APIException,
    NotAuthenticated,
    ValidationError,
)
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from core.messages import ErrorMessages, SuccessMessages
from core.openapi import message_response, object_response


# T-11 / ADR 0009: the API layer is the only place that composes both domains,
# through the public interface (`integration`) and with top-level imports. The
# payroll-config provisioner is injected into CompanyManager from here.
from site_manage.integration import (
    ProviderRepresentation,
    create_default_payroll_config,
    get_company_providers,
    get_total_providers_for_super_admin,
)
from users.application.commands.company_manager import CompanyManager
from users.application.commands.user_service import SubscriptionService, UserService
from users.application.exceptions import CompanyAlreadyActiveError, InvalidPasswordError
from users.application.queries.selectors import (
    company_get_by_id,
    company_list_filtered,
    subscription_get_by_id,
    subscription_list,
    super_admin_stats,
    user_get_by_login,
    user_list_for_company,
)
from core.errors import DomainError
from core.pagination import CustomPageNumberPagination
from users.api.auth_cookies import (
    clear_auth_cookies,
    refresh_token_from,
    set_auth_cookies,
)
from users.infrastructure.permissions import IsSuperAdmin
from users.models import UserRole

from .serializers import (
    CompanySerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    RegisterSerializer,
    SubscriptionRenewSerializer,
    SubscriptionSerializer,
    UpdateTimeoutSerializer,
    UserSerializer,
)

logger = logging.getLogger(__name__)


# ==============================================================================
# 1. AUTH
# ==============================================================================
# B2: the auth endpoints used to be @api_view functions. Function views cannot
# carry `throttle_scope`, which forced a custom `FunctionScopedRateThrottle`.
# As class-based views they use the project-wide `ScopedRateThrottle`
# (DEFAULT_THROTTLE_CLASSES) like the login view does, with the same scopes,
# so the rates and cache buckets are unchanged
# (users/tests/test_auth_views_contract.py).


class CustomTokenObtainPairView(TokenObtainPairView):
    """Login endpoint — aceita email ou username, armazena tokens em cookies httpOnly."""

    permission_classes = [AllowAny]
    throttle_scope = "auth_login"

    def post(self, request, *args, **kwargs):
        data = request.data
        raw_identifier = data.get("username") or data.get("email", "")

        # Resolve email → username before passing to JWT (which requires username)
        resolved_user = user_get_by_login(identifier=raw_identifier)
        if resolved_user and raw_identifier != resolved_user.username:
            if hasattr(data, "_mutable"):
                data._mutable = True
            data["username"] = resolved_user.username
            if hasattr(data, "_mutable"):
                data._mutable = False

        response = super().post(request, *args, **kwargs)

        if response.status_code == 200:
            set_auth_cookies(
                response,
                access=response.data.get("access"),
                refresh=response.data.get("refresh"),
            )

            user = resolved_user or user_get_by_login(
                identifier=request.data.get("username", "")
            )
            if user:
                response.data["user"] = UserSerializer(user).data

            # The SPA authenticates via the httpOnly cookies set above. Echoing
            # the tokens in the body would make them readable from JS (XSS), so
            # strip them — keep only the user profile the frontend reads.
            response.data.pop("access", None)
            response.data.pop("refresh", None)

        return response


class CurrentUserAPIView(APIView):
    """GET /users/auth/me/ - the signed-in user, plus the inactivity timeout."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        responses=object_response(
            "The `User` fields (same as `UserSerializer`), flat, plus "
            "`inactivity_timeout` in seconds."
        )
    )
    def get(self, request):
        """Return the signed-in user's details, including the configured timeout."""
        data = UserSerializer(request.user).data
        data["inactivity_timeout"] = getattr(
            request.user, "inactivity_timeout", settings.SESSION_INACTIVITY_TIMEOUT
        )
        return Response(data)


class ChangePasswordAPIView(APIView):
    """POST /users/auth/change-password/"""

    permission_classes = [IsAuthenticated]
    throttle_scope = "auth_change_password"

    @extend_schema(
        request=inline_serializer(
            name="ChangePasswordRequest",
            fields={
                "old_password": serializers.CharField(),
                "new_password": serializers.CharField(),
            },
        ),
        responses=message_response("ChangePasswordResponse"),
    )
    def post(self, request):
        """Change the user's password through UserService."""
        old_password = request.data.get("old_password")
        new_password = request.data.get("new_password")

        if not old_password or not new_password:
            raise ValidationError(ErrorMessages.AUTH_PASSWORDS_REQUIRED)

        try:
            UserService.change_password(
                user=request.user,
                old_password=old_password,
                new_password=new_password,
            )
        except InvalidPasswordError:
            # Here a wrong *current* password is the meaningful message, so
            # this view overrides the error's default key.
            raise ValidationError(ErrorMessages.AUTH_INVALID_OLD_PASSWORD)

        return Response({"message": SuccessMessages.AUTH_PASSWORD_CHANGED})


class UpdateTimeoutPreferenceAPIView(APIView):
    """POST /users/auth/update-timeout/"""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=UpdateTimeoutSerializer,
        responses=message_response(
            "UpdateTimeoutResponse", timeout=serializers.IntegerField()
        ),
        description="`timeout` in seconds, 60-3600.",
    )
    def post(self, request):
        """Update the inactivity timeout preference through UserService."""
        serializer = UpdateTimeoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # Out of range raises InvalidTimeoutError: {"timeout": [USER_TIMEOUT_INVALID]}.
        user = UserService.update_timeout_preference(
            user=request.user, timeout_seconds=serializer.validated_data["timeout"]
        )

        return Response(
            {
                "message": SuccessMessages.USER_TIMEOUT_UPDATED,
                "timeout": user.inactivity_timeout,
            }
        )


class LogoutAPIView(APIView):
    """
    POST /users/auth/logout/ - revokes the refresh token and clears the cookies.

    No authentication: an expired access cookie must not stop a logout.
    """

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(request=None, responses=message_response("LogoutResponse"))
    def post(self, request):
        raw_refresh = refresh_token_from(request)
        if raw_refresh:
            try:
                # S2: without this, a stolen refresh token stayed valid for
                # its whole lifetime after the user logged out.
                RefreshToken(raw_refresh).blacklist()
            except TokenError:
                pass  # already invalid, expired or revoked: nothing to revoke
        response = Response({"message": SuccessMessages.AUTH_LOGGED_OUT})
        clear_auth_cookies(response)
        return response


class CookieTokenRefreshView(TokenRefreshView):
    """
    POST /users/auth/token/refresh/ - a new access token from the refresh token.

    S2: the refresh token lives in an httpOnly cookie that the stock
    `TokenRefreshView` never read (it expects it in the body). This view reads
    the cookie (or the body, for API clients), rotates the refresh token -
    the used one is blacklisted, so a replay is refused - and sets both
    cookies. As with login, no token travels in the body.
    """

    @extend_schema(
        request=None,
        responses=message_response("TokenRefreshResponse"),
        description="Reads the `refresh_token` cookie (or `{\"refresh\"}` in the body).",
    )
    def post(self, request, *args, **kwargs):
        raw_refresh = refresh_token_from(request)
        if not raw_refresh:
            raise NotAuthenticated(ErrorMessages.NOT_AUTHENTICATED)
        serializer = TokenRefreshSerializer(data={"refresh": raw_refresh})
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as exc:
            raise InvalidToken(exc.args[0]) from exc

        tokens = serializer.validated_data
        response = Response({"message": SuccessMessages.AUTH_TOKEN_REFRESHED})
        set_auth_cookies(response, access=tokens["access"], refresh=tokens.get("refresh"))
        return response


# ==============================================================================
# 2. REGISTRATION & PASSWORD RESET
# ==============================================================================


class RegisterAPIView(APIView):
    """POST /users/auth/register/ - delegates to CompanyManager.register_and_notify()"""

    permission_classes = [AllowAny]
    throttle_scope = "auth_register"

    @extend_schema(
        request=RegisterSerializer,
        responses={
            201: object_response(
                "`{message, user: {id, username, email, first_name, last_name, "
                "company: {id, name, status}}}`; the company starts as PENDING_APPROVAL."
            )
        },
    )
    def post(self, request):
        """Register a company and its admin; both wait for Super Admin approval."""
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data

        try:
            company, user = CompanyManager.register_and_notify(
                company_name=d["company_name"],
                company_cnpj=d["company_cnpj"],
                company_phone=d.get("company_phone", ""),
                admin_username=d["username"],
                admin_email=d["email"],
                admin_password=d["password"],
                admin_first_name=d.get("first_name", ""),
                admin_last_name=d.get("last_name", ""),
                provision_payroll_config=create_default_payroll_config,
            )
        except DomainError:
            # Email/username taken, weak password: mapped centrally.
            raise
        except Exception:
            # Anything else is unexpected: logged with the traceback, and the
            # client gets the generic registration failure.
            logger.exception("Registration failed")
            raise APIException(ErrorMessages.AUTH_REGISTER_FAILED)

        return Response(
            {
                "message": SuccessMessages.AUTH_ACCOUNT_CREATED_PENDING,
                "user": {
                    "id": user.id,
                    "username": user.username,
                    "email": user.email,
                    "first_name": user.first_name,
                    "last_name": user.last_name,
                    "company": {
                        "id": company.id,
                        "name": company.name,
                        "status": "PENDING_APPROVAL",
                    },
                },
            },
            status=status.HTTP_201_CREATED,
        )


class PasswordResetRequestAPIView(APIView):
    """POST /users/auth/password-reset/request/ - delegates to UserService"""

    permission_classes = [AllowAny]
    throttle_scope = "auth_password_reset"

    @extend_schema(
        request=PasswordResetRequestSerializer,
        responses=message_response("PasswordResetRequestResponse"),
        description="Always 200, whether or not the e-mail exists.",
    )
    def post(self, request):
        """POST /users/auth/password-reset/request/ — delegates to UserService"""
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        UserService.send_password_reset(email=serializer.validated_data["email"])

        # Always 200 — don't reveal if email exists
        return Response(
            {"message": SuccessMessages.AUTH_PASSWORD_RESET_SENT},
            status=status.HTTP_200_OK,
        )


class PasswordResetConfirmAPIView(APIView):
    """POST /users/auth/password-reset/confirm/ - delegates to UserService"""

    permission_classes = [AllowAny]
    throttle_scope = "auth_password_reset"

    @extend_schema(
        request=PasswordResetConfirmSerializer,
        responses=message_response("PasswordResetConfirmResponse"),
    )
    def post(self, request):
        """POST /users/auth/password-reset/confirm/ — delegates to UserService"""
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # InvalidTokenError / InvalidPasswordError are mapped centrally.
        UserService.confirm_password_reset(
            token=serializer.validated_data["token"],
            new_password=serializer.validated_data["new_password"],
        )

        return Response(
            {"message": SuccessMessages.AUTH_PASSWORD_RESET_CONFIRMED},
            status=status.HTTP_200_OK,
        )


# ==============================================================================
# 3. COMPANIES
# ==============================================================================


def _company_or_404(pk):
    """
    B1: read through the selector, never through the model's manager.

    Raising Django's `Http404` (not a DRF `NotFound` with a custom key) keeps
    the 404 body identical to what Django's shortcut produced.
    """
    company = company_get_by_id(company_id=pk)
    if company is None:
        raise Http404
    return company


class CompanyListAPIView(generics.ListAPIView):
    """GET /users/companies/"""

    permission_classes = [IsAuthenticated, IsSuperAdmin]
    serializer_class = CompanySerializer
    pagination_class = CustomPageNumberPagination

    def get_queryset(self):
        params = self.request.query_params
        is_active_raw = params.get("is_active")
        is_active = None
        if is_active_raw is not None:
            is_active = is_active_raw.lower() in ["true", "1"]
        return company_list_filtered(
            is_active=is_active,
            search=params.get("search"),
        )


class CompanyDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    """GET/PUT/PATCH/DELETE /users/companies/<pk>/"""

    permission_classes = [IsAuthenticated, IsSuperAdmin]
    serializer_class = CompanySerializer
    queryset = company_list_filtered()

    def perform_destroy(self, instance):
        # The platform company raises CompanyUndeletableError (403).
        CompanyManager.delete_company(company=instance)


class CompanyApproveAPIView(APIView):
    """POST /users/companies/<pk>/approve/"""

    permission_classes = [IsAuthenticated, IsSuperAdmin]

    @extend_schema(request=None, responses=message_response("CompanyApproveResponse", company_name=serializers.CharField(required=False)))
    def post(self, request, pk):
        company = _company_or_404(pk)
        try:
            company = CompanyManager.approve_and_notify(
                company=company,
                provision_payroll_config=create_default_payroll_config,
            )
        except CompanyAlreadyActiveError:
            return Response(
                {"message": SuccessMessages.COMPANY_ALREADY_ACTIVE},
                status=status.HTTP_200_OK,
            )

        return Response(
            {
                "message": SuccessMessages.COMPANY_APPROVED,
                "company_name": company.name,
            },
            status=status.HTTP_200_OK,
        )


class CompanyToggleStatusAPIView(APIView):
    """POST /users/companies/<pk>/toggle-status/"""

    permission_classes = [IsAuthenticated, IsSuperAdmin]

    @extend_schema(request=None, responses=message_response("CompanyToggleStatusResponse", company_name=serializers.CharField(), is_active=serializers.BooleanField()))
    def post(self, request, pk):
        company = _company_or_404(pk)
        company = CompanyManager.toggle_company_status(company=company)
        message_key = (
            SuccessMessages.COMPANY_ACTIVATED
            if company.is_active
            else SuccessMessages.COMPANY_DEACTIVATED
        )
        return Response(
            {
                "message": message_key,
                "company_name": company.name,
                "is_active": company.is_active,
            },
            status=status.HTTP_200_OK,
        )


class CompanyRejectAPIView(APIView):
    """POST /users/companies/<pk>/reject/"""

    permission_classes = [IsAuthenticated, IsSuperAdmin]

    @extend_schema(request=None, responses=message_response("CompanyRejectResponse", company_name=serializers.CharField()))
    def post(self, request, pk):
        company = _company_or_404(pk)
        company_name = CompanyManager.reject_and_notify(company=company)
        return Response(
            {
                "message": SuccessMessages.COMPANY_REJECTED,
                "company_name": company_name,
            },
            status=status.HTTP_200_OK,
        )


class CompanyCreateAdminAPIView(APIView):
    """POST /users/companies/<pk>/create-admin/"""

    permission_classes = [IsAuthenticated, IsSuperAdmin]

    @extend_schema(
        request=inline_serializer(
            name="CompanyCreateAdminRequest",
            fields={
                "username": serializers.CharField(),
                "email": serializers.EmailField(),
                "password": serializers.CharField(),
                "first_name": serializers.CharField(required=False),
                "last_name": serializers.CharField(required=False),
            },
        ),
        responses={201: UserSerializer},
    )
    def post(self, request, pk):
        company = _company_or_404(pk)
        username = request.data.get("username")
        email = request.data.get("email")
        password = request.data.get("password")

        if not all([username, email, password]):
            raise ValidationError(ErrorMessages.COMPANY_ADMIN_FIELDS_REQUIRED)

        user = UserService.create_customer_admin(
            username=username,
            email=email,
            password=password,
            company=company,
            first_name=request.data.get("first_name", ""),
            last_name=request.data.get("last_name", ""),
        )

        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class CompanyAdminsAPIView(APIView):
    """GET /users/companies/<pk>/admins/"""

    permission_classes = [IsAuthenticated, IsSuperAdmin]

    @extend_schema(responses=UserSerializer(many=True))
    def get(self, request, pk):
        company = _company_or_404(pk)
        admins = user_list_for_company(company=company, role=UserRole.CUSTOMER_ADMIN)
        return Response(UserSerializer(admins, many=True).data)


class CompanyProvidersAPIView(APIView):
    """GET /users/companies/<pk>/providers/"""

    permission_classes = [IsAuthenticated, IsSuperAdmin]

    @extend_schema(responses=ProviderRepresentation(many=True))
    def get(self, request, pk):
        company = _company_or_404(pk)
        return Response(get_company_providers(company_id=company.id))


# ==============================================================================
# PAYROLL CONFIGURATION - moved in task T-10
# ==============================================================================
# The `math-templates/` and `payroll-configs/` views used to live here, even
# though `PayrollMathTemplate` and `PayrollConfiguration` are `site_manage`
# models. They now live in `site_manage/api/views.py`, with their routes in
# `site_manage/api/config_urls.py`, included by `users/api/urls.py`.
#
# The public URLs have NOT changed: they are still `/users/math-templates/` and
# `/users/payroll-configs/`, with the same names, statuses and payloads.


# ==============================================================================
# 5. SUBSCRIPTIONS
# ==============================================================================


class SubscriptionListAPIView(generics.ListAPIView):
    """GET /users/subscriptions/ - list subscriptions"""

    permission_classes = [IsSuperAdmin]
    serializer_class = SubscriptionSerializer
    pagination_class = CustomPageNumberPagination

    def get_queryset(self):
        return subscription_list(
            company_id=self.request.query_params.get("company_id")
        )


class SubscriptionDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    """GET/PUT/PATCH/DELETE /users/subscriptions/<pk>/"""

    permission_classes = [IsSuperAdmin]
    serializer_class = SubscriptionSerializer

    def get_queryset(self):
        return subscription_list()


class SubscriptionRenewAPIView(APIView):
    """POST /users/subscriptions/<pk>/renew/"""

    permission_classes = [IsSuperAdmin]

    @extend_schema(request=SubscriptionRenewSerializer, responses=SubscriptionSerializer)
    def post(self, request, pk):
        sub = subscription_get_by_id(subscription_id=pk)
        if sub is None:
            raise Http404
        serializer = SubscriptionRenewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        # An unknown plan raises InvalidPlanError (400 SUBSCRIPTION_ERROR).
        sub = SubscriptionService.renew_subscription(
            subscription=sub,
            plan_type=serializer.validated_data.get("plan_type") or None,
            end_date=serializer.validated_data.get("end_date"),
        )

        return Response(SubscriptionSerializer(sub).data)


# ==============================================================================
# 6. SUPER ADMIN STATS
# ==============================================================================


class SuperAdminStatsAPIView(APIView):
    """Platform-wide statistics for the Super Admin dashboard."""

    permission_classes = [IsSuperAdmin]

    @extend_schema(
        responses=object_response(
            "Platform totals: companies, providers, users, subscriptions and "
            "payroll figures (see `users.integration.get_super_admin_stats_integration`)."
        )
    )
    def get(self, request):
        # Provider total lives in `site_manage`; this view fetches and injects
        # it into the `users` selector (T-11). Response matches the previous
        # format: the same 5 keys with the same values.
        return Response(
            super_admin_stats(
                total_providers=get_total_providers_for_super_admin()
            )
        )
