"""
users/views.py — All user, auth, company, and subscription views.

Views are THIN ORCHESTRATORS: validate input → call service/selector → serialize response.
Zero direct model access. All business logic lives in services/.
All read queries live in site_manage/selectors.py.

Sections:
  1. AUTH          — Login, logout, current user, password change, timeout
  2. REGISTRATION  — Register, check email, password reset
  3. COMPANIES     — CompanyViewSet (Super Admin)
  4. CONFIG        — PayrollMathTemplateViewSet, PayrollConfigurationViewSet
  5. SUBSCRIPTIONS — SubscriptionViewSet
  6. STATS         — SuperAdminStatsViewSet
"""

import logging

from django.conf import settings
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import (
    action,
    api_view,
    permission_classes,
    throttle_classes,
)
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle, SimpleRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from site_manage.api.serializers import (
    PayrollConfigurationSerializer,
    ProviderSerializer,
)
from site_manage.application.queries.selectors import (
    math_template_get_by_id,
    provider_list_for_user,
)

# ── Selectors (read-only queries) ─────────────────────────────────────────────
from users.application.commands.company_manager import CompanyManager

# ── Services ──────────────────────────────────────────────────────────────────
from users.application.commands.user_service import (
    CompanyAlreadyActiveError,
    EmailAlreadyExistsError,
    InvalidPasswordError,
    InvalidTokenError,
    PayrollConfigService,
    SubscriptionService,
    UsernameAlreadyExistsError,
    UserService,
    UserServiceError,
)
from users.application.queries.selectors import (
    company_get_by_id,
    company_list_filtered,
    super_admin_stats,
    user_list_for_company,
)
from users.models import User, UserRole
from site_manage.infrastructure.pagination import CustomPageNumberPagination

# ── Utilities ─────────────────────────────────────────────────────────────────
from utils.redis_publisher import event_publisher
from utils.token_crypto import encrypt_reset_token

from .permissions import IsSuperAdmin
from .serializers import (
    CompanySerializer,
    SubscriptionSerializer,
    UserSerializer,
)

logger = logging.getLogger(__name__)


# ==============================================================================
# THROTTLING
# ==============================================================================
# ScopedRateThrottle reads `throttle_scope` from the view instance. That works
# for class-based views (CustomTokenObtainPairView), but @api_view function
# views can't carry a `throttle_scope` attribute onto the generated view class.
# For those we attach small fixed-scope throttle classes via @throttle_classes.


class FunctionScopedRateThrottle(ScopedRateThrottle):
    """ScopedRateThrottle variant for function-based views.

    Uses a hardcoded `scope_name` (resolved against DEFAULT_THROTTLE_RATES)
    instead of reading `throttle_scope` from the view.
    """

    scope_name = None

    def allow_request(self, request, view):
        self.scope = self.scope_name
        self.rate = self.get_rate()
        self.num_requests, self.duration = self.parse_rate(self.rate)
        # Skip ScopedRateThrottle's view-attribute lookup; go straight to the
        # SimpleRateThrottle bucketing logic.
        return SimpleRateThrottle.allow_request(self, request, view)


class RegisterRateThrottle(FunctionScopedRateThrottle):
    scope_name = "auth_register"


class PasswordResetRateThrottle(FunctionScopedRateThrottle):
    scope_name = "auth_password_reset"


class ChangePasswordRateThrottle(FunctionScopedRateThrottle):
    scope_name = "auth_change_password"


# ==============================================================================
# 1. AUTH
# ==============================================================================


class CustomTokenObtainPairView(TokenObtainPairView):
    """Login endpoint — aceita email ou username, armazena tokens em cookies httpOnly."""

    permission_classes = [AllowAny]
    throttle_scope = "auth_login"

    def post(self, request, *args, **kwargs):
        data = request.data
        raw_identifier = data.get("username") or data.get("email", "")

        # Resolve email → username before passing to JWT (which requires username)
        resolved_user = UserService.get_user_by_email_or_username(
            identifier=raw_identifier
        )
        if resolved_user and raw_identifier != resolved_user.username:
            if hasattr(data, "_mutable"):
                data._mutable = True
            data["username"] = resolved_user.username
            if hasattr(data, "_mutable"):
                data._mutable = False

        response = super().post(request, *args, **kwargs)

        if response.status_code == 200:
            access_token = response.data.get("access")
            refresh_token = response.data.get("refresh")
            cookie_kwargs = {
                "httponly": True,
                "secure": settings.SIMPLE_JWT.get("AUTH_COOKIE_SECURE", False),
                "samesite": settings.SIMPLE_JWT.get("AUTH_COOKIE_SAMESITE", "Lax"),
            }
            response.set_cookie(
                "access_token", access_token, max_age=3600, **cookie_kwargs
            )
            response.set_cookie(
                "refresh_token", refresh_token, max_age=604800, **cookie_kwargs
            )

            user = resolved_user or UserService.get_user_by_email_or_username(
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


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def current_user(request):
    """Retorna informações do usuário logado incluindo timeout configurado."""
    data = UserSerializer(request.user).data
    data["inactivity_timeout"] = getattr(
        request.user, "inactivity_timeout", settings.SESSION_INACTIVITY_TIMEOUT
    )
    return Response(data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([ChangePasswordRateThrottle])
def change_password(request):
    """Altera senha do usuário via UserService."""
    old_password = request.data.get("old_password")
    new_password = request.data.get("new_password")

    if not old_password or not new_password:
        return Response(
            {"error": "old_password e new_password são obrigatórios"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        UserService.change_password(
            user=request.user,
            old_password=old_password,
            new_password=new_password,
        )
    except InvalidPasswordError as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    return Response({"message": "Senha alterada com sucesso"})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def update_timeout_preference(request):
    """Atualiza preferência de timeout de inatividade via UserService."""
    timeout = request.data.get("timeout")
    if timeout is None:
        return Response(
            {"error": "timeout é obrigatório"}, status=status.HTTP_400_BAD_REQUEST
        )
    try:
        timeout = int(timeout)
    except (ValueError, TypeError):
        return Response(
            {"error": "timeout deve ser um número inteiro"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        user = UserService.update_timeout_preference(
            user=request.user, timeout_seconds=timeout
        )
    except UserServiceError as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    return Response(
        {
            "message": "Timeout atualizado com sucesso",
            "timeout": user.inactivity_timeout,
        }
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def logout(request):
    """Logout do usuário removendo cookies."""
    response = Response({"message": "Logout realizado com sucesso"})
    response.delete_cookie("access_token")
    response.delete_cookie("refresh_token")
    return response


# ==============================================================================
# 2. REGISTRATION & PASSWORD RESET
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
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("Este email já está cadastrado.")
        return value

    def validate(self, data):
        if data["password"] != data["password_confirm"]:
            raise serializers.ValidationError(
                {"password_confirm": "As senhas não coincidem."}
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
                {"new_password_confirm": "As senhas não coincidem."}
            )
        return data


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([RegisterRateThrottle])
def register(request):
    """POST /users/auth/register/ — delegates to CompanyService.register_company()"""
    serializer = RegisterSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    d = serializer.validated_data

    try:
        company, user = CompanyManager.register_company(
            company_name=d["company_name"],
            company_cnpj=d["company_cnpj"],
            company_phone=d.get("company_phone", ""),
            admin_username=d["username"],
            admin_email=d["email"],
            admin_password=d["password"],
            admin_first_name=d.get("first_name", ""),
            admin_last_name=d.get("last_name", ""),
        )
    except (
        EmailAlreadyExistsError,
        UsernameAlreadyExistsError,
        InvalidPasswordError,
    ) as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        logger.error(f"Error during registration: {e}", exc_info=True)
        return Response(
            {"message": "Erro ao criar conta. Tente novamente."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    CompanyManager.notify_registration(company=company, user=user)

    return Response(
        {
            "message": "Conta criada com sucesso! Aguardando aprovação.",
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


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([PasswordResetRateThrottle])
def password_reset_request(request):
    """POST /users/auth/password-reset/request/ — delegates to UserService"""
    serializer = PasswordResetRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    # `raw_token` is the plaintext token; only its hash is persisted. It is
    # encrypted (never stored/broadcast in clear text) for the email worker.
    token_obj, raw_token = UserService.request_password_reset(
        email=serializer.validated_data["email"]
    )

    if token_obj:
        try:
            # The email worker receives the token ENCRYPTED with the shared key
            # (utils.token_crypto) and decrypts it to build the reset link.
            event_publisher.publish_password_reset_requested(
                user_email=token_obj.user.email,
                token_id=token_obj.pk,
                token_ciphertext=encrypt_reset_token(raw_token),
                user_name=token_obj.user.get_full_name() or token_obj.user.username,
                tenant_id=(
                    str(token_obj.user.company_id)
                    if token_obj.user.company_id
                    else None
                ),
            )
        except Exception as e:
            logger.error(f"Failed to publish password reset event: {e}")

    # Always 200 — don't reveal if email exists
    return Response(
        {
            "message": "Se o email estiver cadastrado, você receberá instruções para redefinir sua senha."
        },
        status=status.HTTP_200_OK,
    )


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([PasswordResetRateThrottle])
def password_reset_confirm(request):
    """POST /users/auth/password-reset/confirm/ — delegates to UserService"""
    serializer = PasswordResetConfirmSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    try:
        UserService.confirm_password_reset(
            token=serializer.validated_data["token"],
            new_password=serializer.validated_data["new_password"],
        )
    except InvalidTokenError as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
    except InvalidPasswordError as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    return Response(
        {
            "message": "Senha redefinida com sucesso! Você já pode fazer login com sua nova senha."
        },
        status=status.HTTP_200_OK,
    )


# ==============================================================================
# 4. PAYROLL CONFIG & MATH TEMPLATES
# ==============================================================================

# ==============================================================================
# 3. COMPANIES
# ==============================================================================


class CompanyListAPIView(APIView):
    """GET /users/companies/"""

    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def get(self, request):
        params = request.query_params
        is_active_raw = params.get("is_active")
        is_active = None
        if is_active_raw is not None:
            is_active = is_active_raw.lower() in ["true", "1"]
        qs = company_list_filtered(
            is_active=is_active,
            search=params.get("search"),
        )

        paginator = CustomPageNumberPagination()
        page = paginator.paginate_queryset(qs, request)
        if page is not None:
            serializer = CompanySerializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)

        return Response(CompanySerializer(qs, many=True).data)


class CompanyDetailAPIView(APIView):
    """GET/PUT/PATCH/DELETE /users/companies/<pk>/"""

    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def _get_object(self, pk):
        from django.shortcuts import get_object_or_404

        from users.infrastructure.models import Company

        return get_object_or_404(Company, pk=pk)

    def get(self, request, pk):
        company = self._get_object(pk)
        return Response(CompanySerializer(company).data)

    def put(self, request, pk):
        company = self._get_object(pk)
        serializer = CompanySerializer(company, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def patch(self, request, pk):
        company = self._get_object(pk)
        serializer = CompanySerializer(company, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, pk):
        company = self._get_object(pk)
        if company.id == 1:
            return Response(
                {"error": "A empresa Super Admin não pode ser excluída."},
                status=status.HTTP_403_FORBIDDEN,
            )
        company.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CompanyApproveAPIView(APIView):
    """POST /users/companies/<pk>/approve/"""

    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def post(self, request, pk):
        from django.shortcuts import get_object_or_404

        from users.infrastructure.models import Company

        company = get_object_or_404(Company, pk=pk)
        try:
            company = CompanyManager.approve_company(company=company)
        except CompanyAlreadyActiveError as e:
            return Response({"message": str(e)}, status=status.HTTP_200_OK)

        CompanyManager.notify_approval(company=company)
        return Response(
            {"message": f"Empresa {company.name} aprovada com sucesso!"},
            status=status.HTTP_200_OK,
        )


class CompanyToggleStatusAPIView(APIView):
    """POST /users/companies/<pk>/toggle-status/"""

    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def post(self, request, pk):
        from django.shortcuts import get_object_or_404

        from users.infrastructure.models import Company

        company = get_object_or_404(Company, pk=pk)
        company = CompanyManager.toggle_company_status(company=company)
        status_msg = "ativada" if company.is_active else "desativada"
        return Response(
            {
                "message": f"Empresa {company.name} {status_msg} com sucesso!",
                "is_active": company.is_active,
            },
            status=status.HTTP_200_OK,
        )


class CompanyRejectAPIView(APIView):
    """POST /users/companies/<pk>/reject/"""

    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def post(self, request, pk):
        from django.shortcuts import get_object_or_404

        from users.infrastructure.models import Company

        company = get_object_or_404(Company, pk=pk)
        CompanyManager.notify_rejection(company=company)
        company_name = CompanyManager.reject_company(company=company)
        return Response(
            {"message": f"Empresa {company_name} rejeitada e removida com sucesso!"},
            status=status.HTTP_200_OK,
        )


class CompanyCreateAdminAPIView(APIView):
    """POST /users/companies/<pk>/create-admin/"""

    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def post(self, request, pk):
        from django.shortcuts import get_object_or_404

        from users.infrastructure.models import Company

        company = get_object_or_404(Company, pk=pk)
        username = request.data.get("username")
        email = request.data.get("email")
        password = request.data.get("password")

        if not all([username, email, password]):
            return Response(
                {"error": "username, email e password são obrigatórios"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = UserService.create_customer_admin(
                username=username,
                email=email,
                password=password,
                company=company,
                first_name=request.data.get("first_name", ""),
                last_name=request.data.get("last_name", ""),
            )
        except (
            EmailAlreadyExistsError,
            UsernameAlreadyExistsError,
            InvalidPasswordError,
        ) as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class CompanyAdminsAPIView(APIView):
    """GET /users/companies/<pk>/admins/"""

    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def get(self, request, pk):
        from django.shortcuts import get_object_or_404

        from users.infrastructure.models import Company

        company = get_object_or_404(Company, pk=pk)
        admins = user_list_for_company(company=company, role=UserRole.CUSTOMER_ADMIN)
        return Response(UserSerializer(admins, many=True).data)


class CompanyProvidersAPIView(APIView):
    """GET /users/companies/<pk>/providers/"""

    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def get(self, request, pk):
        from django.shortcuts import get_object_or_404

        from users.infrastructure.models import Company

        company = get_object_or_404(Company, pk=pk)
        providers = provider_list_for_user(user=request.user).filter(company=company)
        return Response(ProviderSerializer(providers, many=True).data)


from django.shortcuts import get_object_or_404

from site_manage.infrastructure.models import PayrollConfiguration, PayrollMathTemplate


class PayrollMathTemplateListCreateAPIView(APIView):
    """GET/POST /users/math-templates/"""

    permission_classes = [IsSuperAdmin]

    def get(self, request):
        from site_manage.api.serializers import PayrollMathTemplateSerializer
        from site_manage.application.queries.selectors import math_template_list

        qs = math_template_list()
        paginator = CustomPageNumberPagination()
        page = paginator.paginate_queryset(qs, request)
        if page is not None:
            serializer = PayrollMathTemplateSerializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)

        return Response(PayrollMathTemplateSerializer(qs, many=True).data)

    def post(self, request):
        from site_manage.api.serializers import PayrollMathTemplateSerializer

        serializer = PayrollMathTemplateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class PayrollMathTemplateDetailAPIView(APIView):
    """GET/PUT/PATCH/DELETE /users/math-templates/<pk>/"""

    permission_classes = [IsSuperAdmin]

    def _get_object(self, pk):
        return get_object_or_404(PayrollMathTemplate, pk=pk)

    def get(self, request, pk):
        from site_manage.api.serializers import PayrollMathTemplateSerializer

        template = self._get_object(pk)
        return Response(PayrollMathTemplateSerializer(template).data)

    def put(self, request, pk):
        from site_manage.api.serializers import PayrollMathTemplateSerializer

        template = self._get_object(pk)
        if getattr(template, "is_default", False):
            return Response(
                {"error": "Não é possível alterar o template padrão do sistema."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = PayrollMathTemplateSerializer(template, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def patch(self, request, pk):
        from site_manage.api.serializers import PayrollMathTemplateSerializer

        template = self._get_object(pk)
        if getattr(template, "is_default", False):
            return Response(
                {"error": "Não é possível alterar o template padrão do sistema."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = PayrollMathTemplateSerializer(
            template, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, pk):
        template = self._get_object(pk)
        if getattr(template, "is_default", False):
            return Response(
                {"error": "Não é possível excluir o template padrão do sistema."},
                status=status.HTTP_403_FORBIDDEN,
            )
        template.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PayrollConfigurationListCreateAPIView(APIView):
    """GET/POST /users/payroll-configs/"""

    permission_classes = [IsSuperAdmin]

    def get(self, request):
        from site_manage.api.serializers import PayrollConfigurationSerializer
        from site_manage.application.queries.selectors import payroll_config_list

        qs = payroll_config_list(company_id=request.query_params.get("company_id"))

        paginator = CustomPageNumberPagination()
        page = paginator.paginate_queryset(qs, request)
        if page is not None:
            serializer = PayrollConfigurationSerializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)

        return Response(PayrollConfigurationSerializer(qs, many=True).data)

    def post(self, request):
        from site_manage.api.serializers import PayrollConfigurationSerializer

        serializer = PayrollConfigurationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class PayrollConfigurationDetailAPIView(APIView):
    """GET/PUT/PATCH/DELETE /users/payroll-configs/<pk>/"""

    permission_classes = [IsSuperAdmin]

    def _get_object(self, pk):
        return get_object_or_404(PayrollConfiguration, pk=pk)

    def get(self, request, pk):
        from site_manage.api.serializers import PayrollConfigurationSerializer

        config = self._get_object(pk)
        return Response(PayrollConfigurationSerializer(config).data)

    def put(self, request, pk):
        from site_manage.api.serializers import PayrollConfigurationSerializer

        config = self._get_object(pk)
        serializer = PayrollConfigurationSerializer(config, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def patch(self, request, pk):
        from site_manage.api.serializers import PayrollConfigurationSerializer

        config = self._get_object(pk)
        serializer = PayrollConfigurationSerializer(
            config, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, pk):
        config = self._get_object(pk)
        config.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PayrollConfigurationApplyTemplateAPIView(APIView):
    """POST /users/payroll-configs/apply-template/"""

    permission_classes = [IsSuperAdmin]

    def post(self, request):
        from site_manage.api.serializers import PayrollConfigurationSerializer

        company_id = request.data.get("company_id")
        template_id = request.data.get("template_id")

        if not company_id or not template_id:
            return Response(
                {"error": "company_id e template_id são obrigatórios"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        company = company_get_by_id(company_id=company_id)
        template = math_template_get_by_id(template_id=template_id)

        if not company:
            return Response(
                {"error": "Empresa não encontrada."}, status=status.HTTP_404_NOT_FOUND
            )
        if not template:
            return Response(
                {"error": "Template não encontrado."}, status=status.HTTP_404_NOT_FOUND
            )

        config = PayrollConfigService.apply_template(company=company, template=template)
        return Response(
            PayrollConfigurationSerializer(config).data, status=status.HTTP_200_OK
        )


# ==============================================================================
# 5. SUBSCRIPTIONS
# ==============================================================================

from users.application.queries.selectors import subscription_list
from users.infrastructure.models import Subscription


class SubscriptionListAPIView(APIView):
    """GET /users/subscriptions/ - Lista assinaturas"""

    permission_classes = [IsSuperAdmin]

    def get(self, request):
        qs = subscription_list(company_id=request.query_params.get("company_id"))

        paginator = CustomPageNumberPagination()
        page = paginator.paginate_queryset(qs, request)
        if page is not None:
            serializer = SubscriptionSerializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)

        serializer = SubscriptionSerializer(qs, many=True)
        return Response(serializer.data)


class SubscriptionDetailAPIView(APIView):
    """GET/PUT/PATCH/DELETE /users/subscriptions/<pk>/"""

    permission_classes = [IsSuperAdmin]

    def _get_object(self, pk):
        return get_object_or_404(Subscription, pk=pk)

    def get(self, request, pk):
        sub = self._get_object(pk)
        return Response(SubscriptionSerializer(sub).data)

    def put(self, request, pk):
        sub = self._get_object(pk)
        serializer = SubscriptionSerializer(sub, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def patch(self, request, pk):
        sub = self._get_object(pk)
        serializer = SubscriptionSerializer(sub, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, pk):
        sub = self._get_object(pk)
        sub.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class SubscriptionRenewAPIView(APIView):
    """POST /users/subscriptions/<pk>/renew/"""

    permission_classes = [IsSuperAdmin]

    def post(self, request, pk):
        sub = get_object_or_404(Subscription, pk=pk)
        try:
            sub = SubscriptionService.renew_subscription(
                subscription=sub,
                plan_type=request.data.get("plan_type"),
                end_date=request.data.get("end_date"),
            )
        except UserServiceError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(SubscriptionSerializer(sub).data)


# ==============================================================================
# 6. SUPER ADMIN STATS
# ==============================================================================


class SuperAdminStatsAPIView(APIView):
    """Estatísticas globais para o Dashboard do Super Admin."""

    permission_classes = [IsSuperAdmin]

    def get(self, request):
        return Response(super_admin_stats())
