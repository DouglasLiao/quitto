"""
site_manage/api/views.py - payroll domain views (providers, payrolls,
dashboard, receipts, payroll configuration).

Views are thin adapters (ADR 0015, ADR 0016): parse the request, call a
selector (reads) or a command (writes and business rules), translate the
domain errors into HTTP errors, serialize the response. They never touch a
model, a manager or a transaction.
"""

import logging

from django.http import Http404, HttpResponse
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import generics, serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from rest_framework.exceptions import (
    APIException,
    NotFound,
    PermissionDenied,
    ValidationError,
)
from core.exceptions import ConflictError
from core.messages import ErrorMessages, SuccessMessages
from core.openapi import file_response, message_response, object_response

from site_manage.api.serializers import (
    BulkVTFareSerializer,
    PayrollConfigurationSerializer,
    PayrollCreateSerializer,
    PayrollDetailSerializer,
    PayrollMathTemplateSerializer,
    PayrollSerializer,
    PayrollUpdateSerializer,
    ProviderSerializer,
)
from site_manage.application.commands.email_service import EmailService
from site_manage.application.commands.excel_service import ExcelService
from site_manage.application.commands.payroll_config_service import (
    DefaultTemplateImmutableError,
    PayrollConfigService,
)
from site_manage.application.commands.payroll_service import (
    PayrollNotDeletableError,
    PayrollService,
)
from site_manage.application.commands.provider_service import (
    ProviderLimitReachedError,
    ProviderService,
)
from site_manage.application.commands.report_service import ReportService
from site_manage.application.queries.selectors import (
    dashboard_overview_for_company,
    math_template_get_by_id,
    math_template_list,
    payment_get_for_company,
    payroll_config_list,
    payroll_get_by_id,
    payroll_list_filtered,
    payroll_stats_for_user,
    provider_exists,
    provider_get_by_id,
    provider_list_filtered,
)
from site_manage.domain.periods import (
    DEFAULT_PERIOD,
    InvalidPeriodDate,
    reference_months_between,
    resolve_period,
)
from site_manage.infrastructure.pagination import CustomPageNumberPagination
from users.infrastructure.permissions import (
    IsCustomerAdminOrReadOnly,
    IsSuperAdmin,
)
from users.application.queries.selectors import company_get_by_id
from users.models import UserRole

logger = logging.getLogger(__name__)



# ==============================================================================
# PROVIDERS
# ==============================================================================


class ProviderListCreateAPIView(generics.ListCreateAPIView):
    """
    List Providers for the tenant or create a new one.

    GET /providers/
    POST /providers/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]
    serializer_class = ProviderSerializer
    pagination_class = CustomPageNumberPagination

    def get_queryset(self):
        params = self.request.query_params
        return provider_list_filtered(
            user=self.request.user,
            role=params.get("role"),
            payment_method=params.get("payment_method"),
            search=params.get("search"),
        )

    def perform_create(self, serializer):
        # Only a CUSTOMER_ADMIN reaches this point: IsCustomerAdminOrReadOnly
        # rejects every other role on POST. The provider joins the admin's
        # company; the plan limit is the command's rule.
        try:
            serializer.instance = ProviderService.create_provider(
                company=self.request.user.company,
                data=serializer.validated_data,
            )
        except ProviderLimitReachedError:
            raise ValidationError(ErrorMessages.PROVIDER_LIMIT_REACHED)


class ProviderDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    """
    Retrieve, update or delete a single Provider.

    GET /providers/{id}/
    PUT /providers/{id}/
    PATCH /providers/{id}/
    DELETE /providers/{id}/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]
    serializer_class = ProviderSerializer

    def get_object(self):
        # Tenant isolation lives in the selector.
        provider = provider_get_by_id(
            provider_id=self.kwargs["pk"], user=self.request.user
        )
        if provider is None:
            raise NotFound(ErrorMessages.PROVIDER_NOT_FOUND)
        return provider


class ProviderBulkVTFareAPIView(APIView):
    """
    Update the transport voucher fare for every provider of the tenant that
    receives the voucher (vt_enabled=True), in a single transaction.

    POST /providers/bulk-vt-fare/
    Body: {"vt_fare": "<decimal>"}
    Response: {"updated": <int>, "vt_fare": "<decimal>"}
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    @extend_schema(
        request=inline_serializer(
            name="BulkVTFareRequest",
            fields={"vt_fare": serializers.DecimalField(max_digits=5, decimal_places=2)},
        ),
        responses=inline_serializer(
            name="BulkVTFareResponse",
            fields={"updated": serializers.IntegerField(), "vt_fare": serializers.CharField()},
        ),
    )
    def post(self, request, *args, **kwargs):
        serializer = BulkVTFareSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        fare = serializer.validated_data["vt_fare"]

        updated = ProviderService.bulk_update_vt_fare(user=request.user, fare=fare)

        return Response(
            {"updated": updated, "vt_fare": str(fare)},
            status=status.HTTP_200_OK,
        )


# ==============================================================================
# PAYROLLS
# ==============================================================================


class PayrollListAPIView(generics.ListAPIView):
    """
    List of Payrolls for the tenant.
    GET /payrolls/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]
    serializer_class = PayrollSerializer
    pagination_class = CustomPageNumberPagination

    def get_queryset(self):
        params = self.request.query_params
        return payroll_list_filtered(
            user=self.request.user,
            status=params.get("status"),
            reference_month=params.get("reference_month"),
            provider_id=params.get("provider"),
        )


class PayrollDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    """
    Retrieve, update or delete a payroll's details through the scoped serializers.
    GET /payrolls/{id}/
    PUT /payrolls/{id}/
    PATCH /payrolls/{id}/
    DELETE /payrolls/{id}/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    def get_object(self):
        payroll = payroll_get_by_id(payroll_id=self.kwargs["pk"], user=self.request.user)
        if payroll is None:
            raise Http404
        return payroll

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return PayrollUpdateSerializer
        return PayrollDetailSerializer

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = PayrollUpdateSerializer(
            instance, data=request.data, partial=partial
        )
        serializer.is_valid(raise_exception=True)
        payroll = PayrollService().recalculate_payroll(
            instance.id, **serializer.validated_data
        )
        return Response(
            PayrollDetailSerializer(payroll).data, status=status.HTTP_200_OK
        )

    def perform_destroy(self, instance):
        try:
            PayrollService.delete_payroll(payroll=instance)
        except PayrollNotDeletableError:
            raise ConflictError(ErrorMessages.PAYROLL_DELETE_ONLY_DRAFT)


class PayrollCalculateAPIView(APIView):
    """
    Create and calculate a new payroll.
    POST /payrolls/calculate/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    @extend_schema(request=PayrollCreateSerializer, responses={201: PayrollDetailSerializer})
    def post(self, request, *args, **kwargs):
        serializer = PayrollCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        provider_id = serializer.validated_data["provider_id"]
        # B1: the tenant-scoped selector decides access. The contract keeps
        # "another company's provider" (403) apart from "no such provider" (404).
        if provider_get_by_id(provider_id=provider_id, user=request.user) is None:
            if provider_exists(provider_id=provider_id):
                raise PermissionDenied(ErrorMessages.PAYROLL_CREATE_PROVIDER_FORBIDDEN)
            raise NotFound(ErrorMessages.PROVIDER_NOT_FOUND)

        try:
            payroll = PayrollService().create_payroll(
                provider_id=provider_id,
                reference_month=serializer.validated_data["reference_month"],
                overtime_hours_50=serializer.validated_data.get("overtime_hours_50", 0),
                holiday_hours=serializer.validated_data.get("holiday_hours", 0),
                night_hours=serializer.validated_data.get("night_hours", 0),
                late_minutes=serializer.validated_data.get("late_minutes", 0),
                absence_days=serializer.validated_data.get("absence_days", 0),
                absence_hours=serializer.validated_data.get("absence_hours", 0),
                manual_discounts=serializer.validated_data.get("manual_discounts", 0),
                notes=serializer.validated_data.get("notes", ""),
            )
        except ValueError:
            raise ValidationError(ErrorMessages.PAYROLL_OPERATION_FAILED)

        return Response(
            PayrollDetailSerializer(payroll).data, status=status.HTTP_201_CREATED
        )


class PayrollCloseAPIView(APIView):
    """
    Close the payroll. (DRAFT -> CLOSED)
    POST /payrolls/{id}/close/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    @extend_schema(request=None, responses=PayrollDetailSerializer, deprecated=True)
    def post(self, request, pk, *args, **kwargs):
        payroll = payroll_get_by_id(payroll_id=pk, user=request.user)
        if payroll is None:
            raise NotFound(ErrorMessages.PAYROLL_NOT_FOUND)

        if payroll.provider.company != request.user.company:
            raise PermissionDenied(ErrorMessages.PERMISSION_DENIED)

        try:
            payroll = PayrollService().close_payroll(payroll_id=payroll.id)
        except ValueError:
            raise ValidationError(ErrorMessages.PAYROLL_OPERATION_FAILED)

        return Response(
            PayrollDetailSerializer(payroll).data, status=status.HTTP_200_OK
        )


class PayrollMarkPaidAPIView(APIView):
    """
    Mark the payroll as paid. (CLOSED -> PAID)
    POST /payrolls/{id}/mark-as-paid/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    @extend_schema(request=None, responses=PayrollDetailSerializer, deprecated=True)
    def post(self, request, pk, *args, **kwargs):
        payroll = payroll_get_by_id(payroll_id=pk, user=request.user)
        if payroll is None:
            raise NotFound(ErrorMessages.PAYROLL_NOT_FOUND)

        try:
            payroll = PayrollService().mark_as_paid(payroll_id=payroll.id)
        except ValueError:
            raise ValidationError(ErrorMessages.PAYROLL_OPERATION_FAILED)

        return Response(
            PayrollDetailSerializer(payroll).data, status=status.HTTP_200_OK
        )


class PayrollReopenAPIView(APIView):
    """
    Reopen a closed payroll. (CLOSED -> DRAFT)
    POST /payrolls/{id}/reopen/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    @extend_schema(request=None, responses=PayrollDetailSerializer, deprecated=True)
    def post(self, request, pk, *args, **kwargs):
        payroll = payroll_get_by_id(payroll_id=pk, user=request.user)
        if payroll is None:
            raise NotFound(ErrorMessages.PAYROLL_NOT_FOUND)

        try:
            payroll = PayrollService().reopen_payroll(payroll_id=payroll.id)
        except ValueError:
            raise ValidationError(ErrorMessages.PAYROLL_OPERATION_FAILED)

        return Response(
            PayrollDetailSerializer(payroll).data, status=status.HTTP_200_OK
        )


class PayrollTransitionAPIView(APIView):
    """
    Unified payroll state-transition endpoint.
    POST /payrolls/{id}/transition/  body: {"action": "close" | "mark-paid" | "reopen"}

    Supersedes (additively) PayrollClose/MarkPaid/Reopen; the old URLs keep
    working throughout the deprecation window.
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    _ACTIONS = {
        "close": "close_payroll",
        "mark-paid": "mark_as_paid",
        "reopen": "reopen_payroll",
    }

    @extend_schema(
        request=inline_serializer(
            name="PayrollTransitionRequest",
            fields={"action": serializers.ChoiceField(choices=["close", "mark-paid", "reopen"])},
        ),
        responses=PayrollDetailSerializer,
    )
    def post(self, request, pk, *args, **kwargs):
        method_name = self._ACTIONS.get(request.data.get("action"))
        if method_name is None:
            raise ValidationError(ErrorMessages.PAYROLL_INVALID_ACTION)

        payroll = payroll_get_by_id(payroll_id=pk, user=request.user)
        if payroll is None:
            raise NotFound(ErrorMessages.PAYROLL_NOT_FOUND)

        if payroll.provider.company != request.user.company:
            raise PermissionDenied(ErrorMessages.PERMISSION_DENIED)

        try:
            payroll = getattr(PayrollService(), method_name)(payroll_id=payroll.id)
        except ValueError:
            raise ValidationError(ErrorMessages.PAYROLL_OPERATION_FAILED)

        return Response(
            PayrollDetailSerializer(payroll).data, status=status.HTTP_200_OK
        )


class PayrollExportFileAPIView(APIView):
    """
    Export the Excel file.
    GET /payrolls/{id}/export-file/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    @extend_schema(responses=file_response("The payroll as an XLSX workbook."))
    def get(self, request, pk, *args, **kwargs):
        payroll = payroll_get_by_id(payroll_id=pk, user=request.user)
        if payroll is None:
            raise NotFound(ErrorMessages.PAYROLL_NOT_FOUND)
        try:
            excel_service = ExcelService()
            file_content = excel_service.generate_payroll_excel(payroll)
            filename = excel_service.get_filename(payroll)

            response = HttpResponse(
                file_content.getvalue(),
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            response["Content-Disposition"] = f'attachment; filename="{filename}"'
            return response
        except ValueError as e:
            logger.warning("Domain failure exporting payroll %s: %s", pk, e)
            raise APIException(ErrorMessages.REPORT_GENERATION_FAILED)


class PayrollMonthlyReportAPIView(APIView):
    """
    Monthly report as CSV.
    GET /payrolls/monthly-report/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    @extend_schema(
        parameters=[OpenApiParameter("reference_month", str, required=True, description="MM/YYYY")],
        responses=file_response("CSV summary of the month (`;` separated, UTF-8 with BOM)."),
    )
    def get(self, request, *args, **kwargs):
        reference_month = request.query_params.get("reference_month")

        if not reference_month:
            raise ValidationError(ErrorMessages.REPORT_REFERENCE_MONTH_REQUIRED)
        # A GET passes IsCustomerAdminOrReadOnly for any role: this is the guard.
        if request.user.role != UserRole.CUSTOMER_ADMIN:
            raise PermissionDenied(ErrorMessages.CUSTOMER_ADMIN_ONLY)

        try:
            file_content = ReportService().generate_monthly_summary(
                company_id=request.user.company.id, reference_month=reference_month
            )
            filename = f"monthly_report_{reference_month.replace('/', '-')}.csv"
            response = HttpResponse(
                file_content.getvalue(), content_type="text/csv; charset=utf-8"
            )
            response["Content-Disposition"] = f'attachment; filename="{filename}"'
            return response
        except ValueError as e:
            logger.warning(
                "Monthly report refused (company=%s, month=%s): %s",
                request.user.company_id,
                reference_month,
                e,
            )
            raise APIException(ErrorMessages.REPORT_GENERATION_FAILED)


class PayrollEmailReportAPIView(APIView):
    """
    Send the report by email.
    POST /payrolls/email-report/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    @extend_schema(
        request=inline_serializer(
            name="PayrollEmailReportRequest",
            fields={
                "reference_month": serializers.CharField(),
                "email": serializers.EmailField(required=False),
            },
        ),
        responses=message_response("PayrollEmailReportResponse", email=serializers.EmailField()),
    )
    def post(self, request, *args, **kwargs):
        reference_month = request.data.get("reference_month")
        email_address = request.data.get("email") or request.user.email

        if not reference_month or not email_address:
            raise ValidationError(ErrorMessages.REPORT_MONTH_AND_EMAIL_REQUIRED)

        try:
            file_content = ReportService().generate_monthly_summary(
                company_id=request.user.company.id, reference_month=reference_month
            )
            filename = f"monthly_report_{reference_month.replace('/', '-')}.csv"

            success = EmailService().send_report_email(
                recipient_email=email_address,
                subject=f"Payroll Report - {reference_month}",
                body="The report is attached.",
                attachment_name=filename,
                attachment_content=file_content.getvalue(),
                content_type="text/csv",
            )
            if success:
                return Response(
                    {
                        "message": SuccessMessages.REPORT_EMAIL_SENT,
                        "email": email_address,
                    }
                )
            raise APIException(ErrorMessages.REPORT_EMAIL_FAILED)
        except ValueError as e:
            logger.warning(
                "Report delivery refused (company=%s, month=%s): %s",
                request.user.company_id,
                reference_month,
                e,
            )
            raise APIException(ErrorMessages.REPORT_GENERATION_FAILED)


class PayrollStatsAPIView(APIView):
    """
    Payroll status stats.
    GET /payrolls/stats/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    @extend_schema(
        responses=inline_serializer(
            name="PayrollStats",
            fields={
                "total": serializers.IntegerField(),
                "draft": serializers.IntegerField(),
                "paid": serializers.IntegerField(),
            },
        )
    )
    def get(self, request, *args, **kwargs):
        return Response(payroll_stats_for_user(user=request.user))


# ==============================================================================
# DASHBOARD
# ==============================================================================


class DashboardView(APIView):
    """
    Protected dashboard -- only Customer Admin can access.
    Delegates queries to the dashboard_stats_for_company() selector.

    GET /dashboard/
    GET /dashboard/?period=7d|30d|90d|1y|all
    GET /dashboard/?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=[
            OpenApiParameter("period", str, enum=["7d", "30d", "90d", "1y", "all"]),
            OpenApiParameter("start_date", str, description="YYYY-MM-DD (with end_date)"),
            OpenApiParameter("end_date", str, description="YYYY-MM-DD (with start_date)"),
        ],
        responses=object_response(
            "`{stats, monthly_aggregation, trends, recent_activity}`; "
            "`recent_activity` items use the Payroll list representation."
        ),
    )
    def get(self, request):
        user = request.user

        if user.role != UserRole.CUSTOMER_ADMIN:
            raise PermissionDenied(ErrorMessages.DASHBOARD_ADMIN_ONLY)

        try:
            # T-09: `timezone.localdate()` honours the configured TIME_ZONE;
            # `datetime.now()` used the process' local time instead.
            start, end = resolve_period(
                today=timezone.localdate(),
                period=request.GET.get("period", DEFAULT_PERIOD),
                start_date=request.GET.get("start_date"),
                end_date=request.GET.get("end_date"),
            )
        except InvalidPeriodDate:
            raise ValidationError(ErrorMessages.INVALID_DATE_FORMAT)
        months_in_range = reference_months_between(start, end)

        overview = dashboard_overview_for_company(
            company_id=user.company.id,
            months_in_range=months_in_range,
        )

        return Response(
            {
                "stats": overview["stats"],
                "monthly_aggregation": overview["monthly_aggregation"],
                "trends": overview["trends"],
                "recent_activity": PayrollSerializer(
                    overview["recent_payrolls"], many=True
                ).data,
            }
        )


# ==============================================================================
# RECEIPT
# ==============================================================================


class ReceiptDownloadAPIView(APIView):
    """
    Simple Text Receipt for MVP.

    Requires authentication and is scoped to the caller's tenant: a payment
    that does not belong to the user's company returns 404 (not 403) to avoid
    confirming the existence of other tenants' payments.

    GET /receipt/<pk>/
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(responses=file_response("Plain-text payment receipt."))
    def get(self, request, pk, *args, **kwargs):
        payment = payment_get_for_company(payment_id=pk, company=request.user.company)
        if payment is None:
            raise NotFound(ErrorMessages.NOT_FOUND)

        content = f"""
        PAYMENT RECEIPT
        ---------------
        Provider: {payment.provider.name}
        Reference: {payment.reference}
        Amount: R$ {payment.total_calculated}
        Date: {payment.paid_at}
        Status: {payment.status}
        ---------------
        Generated by the Payroll System
        """
        response = HttpResponse(content, content_type="text/plain")
        response["Content-Disposition"] = f'attachment; filename="receipt_{pk}.txt"'
        return response


# ==============================================================================
# PAYROLL CONFIGURATION (T-10)
# ==============================================================================
# These views used to live in `users/api/views.py`, even though
# `PayrollMathTemplate` and `PayrollConfiguration` are `site_manage` models. The
# `users` app imported payroll serializers, selectors and models directly, and
# used in-method imports to work around the coupling.
#
# The URLs are still `/users/math-templates/` and `/users/payroll-configs/`,
# with the same route names: see `site_manage/api/config_urls.py`, included by
# `users/api/urls.py`. The API contract is unchanged.


class PayrollMathTemplateListCreateAPIView(generics.ListCreateAPIView):
    """GET/POST /users/math-templates/"""

    permission_classes = [IsSuperAdmin]
    serializer_class = PayrollMathTemplateSerializer
    pagination_class = CustomPageNumberPagination

    def get_queryset(self):
        return math_template_list()


class PayrollMathTemplateDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    """GET/PUT/PATCH/DELETE /users/math-templates/<pk>/"""

    permission_classes = [IsSuperAdmin]
    serializer_class = PayrollMathTemplateSerializer

    def get_queryset(self):
        return math_template_list()

    def perform_update(self, serializer):
        try:
            serializer.instance = PayrollConfigService.update_template(
                template=serializer.instance, data=serializer.validated_data
            )
        except DefaultTemplateImmutableError:
            raise PermissionDenied(ErrorMessages.TEMPLATE_DEFAULT_IMMUTABLE)

    def perform_destroy(self, instance):
        try:
            PayrollConfigService.delete_template(template=instance)
        except DefaultTemplateImmutableError:
            raise PermissionDenied(ErrorMessages.TEMPLATE_DEFAULT_UNDELETABLE)


class PayrollConfigurationListCreateAPIView(generics.ListCreateAPIView):
    """GET/POST /users/payroll-configs/"""

    permission_classes = [IsSuperAdmin]
    serializer_class = PayrollConfigurationSerializer
    pagination_class = CustomPageNumberPagination

    def get_queryset(self):
        return payroll_config_list(
            company_id=self.request.query_params.get("company_id")
        ).order_by("id")


class PayrollConfigurationDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    """GET/PUT/PATCH/DELETE /users/payroll-configs/<pk>/"""

    permission_classes = [IsSuperAdmin]
    serializer_class = PayrollConfigurationSerializer

    def get_queryset(self):
        return payroll_config_list()


class PayrollConfigurationApplyTemplateAPIView(APIView):
    """POST /users/payroll-configs/apply-template/"""

    permission_classes = [IsSuperAdmin]

    @extend_schema(
        request=inline_serializer(
            name="ApplyTemplateRequest",
            fields={"company_id": serializers.IntegerField(), "template_id": serializers.IntegerField()},
        ),
        responses=PayrollConfigurationSerializer,
    )
    def post(self, request):
        company_id = request.data.get("company_id")
        template_id = request.data.get("template_id")

        if not company_id or not template_id:
            raise ValidationError(
                ErrorMessages.CONFIG_APPLY_TEMPLATE_PARAMS_REQUIRED
            )

        company = company_get_by_id(company_id=company_id)
        template = math_template_get_by_id(template_id=template_id)

        if not company:
            raise NotFound(ErrorMessages.COMPANY_NOT_FOUND)
        if not template:
            raise NotFound(ErrorMessages.TEMPLATE_NOT_FOUND)

        config = PayrollConfigService.apply_template(company=company, template=template)
        return Response(
            PayrollConfigurationSerializer(config).data, status=status.HTTP_200_OK
        )
