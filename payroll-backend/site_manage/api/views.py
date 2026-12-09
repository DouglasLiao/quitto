"""
site_manage/views.py — Payroll domain views.

Auth, registration, company, subscription, and config views have moved to users/views.py.

ViewSets:
  - ProviderViewSet       → /providers/
  - PayrollViewSet        → /payrolls/
  - DashboardView         → /dashboard/
  - generate_receipt      → /receipt/<pk>/
"""

import logging
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from django.shortcuts import get_object_or_404

from site_manage.api.serializers import (
    PayrollConfigurationSerializer,
    PayrollCreateSerializer,
    PayrollDetailSerializer,
    PayrollMathTemplateSerializer,
    PayrollSerializer,
    PayrollUpdateSerializer,
    ProviderSerializer,
)
from site_manage.application.commands.email_service import EmailService
from site_manage.application.commands.payroll_config_service import (
    PayrollConfigService,
)
from site_manage.application.commands.payroll_service import PayrollService
from site_manage.application.queries.selectors import (
    dashboard_stats_for_company,
    math_template_get_by_id,
    math_template_list,
    payroll_config_list,
    payroll_list_for_user,
    provider_count_for_company,
    provider_list_for_user,
)
from site_manage.infrastructure.models import (
    Payment,
    Payroll,
    PayrollConfiguration,
    PayrollMathTemplate,
    Provider,
)
from site_manage.infrastructure.pagination import CustomPageNumberPagination
from site_manage.infrastructure.permissions import (
    IsCustomerAdminOrReadOnly,
    IsSuperAdmin,
)
from users.application.queries.selectors import (
    company_get_by_id,
    subscription_can_add_provider,
)

logger = logging.getLogger(__name__)

# ==============================================================================
# PROVIDERS
# ==============================================================================


class ProviderListCreateAPIView(APIView):
    """
    Lista Providers do tenant ou cria novo.

    GET /providers/
    POST /providers/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    def get(self, request, *args, **kwargs):
        # Seleciona de acordo com tenant/user rules
        providers = provider_list_for_user(user=request.user).order_by("name")

        # Basic manual filters, compatible with the legacy DjangoFilterBackend
        role_filter = request.query_params.get("role")
        if role_filter:
            providers = providers.filter(role=role_filter)

        payment_method_filter = request.query_params.get("payment_method")
        if payment_method_filter:
            providers = providers.filter(payment_method=payment_method_filter)

        search_query = request.query_params.get("search")
        if search_query:
            providers = providers.filter(
                Q(name__icontains=search_query) | Q(role__icontains=search_query)
            )

        paginator = CustomPageNumberPagination()
        paginated_queryset = paginator.paginate_queryset(providers, request, view=self)
        if paginated_queryset is not None:
            serializer = ProviderSerializer(paginated_queryset, many=True)
            return paginator.get_paginated_response(serializer.data)

        serializer = ProviderSerializer(providers, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request, *args, **kwargs):
        serializer = ProviderSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        # Attach to the Admin's company
        if request.user.role == "CUSTOMER_ADMIN":
            company = request.user.company
            # T-11: `Provider` is a model of this app, so the count is taken
            # here and injected into the `users` selector, instead of `users`
            # querying `site_manage`.
            if not subscription_can_add_provider(
                company=company,
                current_provider_count=provider_count_for_company(
                    company_id=company.id
                ),
            ):
                return Response(
                    {
                        "detail": "Provider limit reached. Upgrade your plan to add more."
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            serializer.save(company=company)
        else:
            serializer.save()

        return Response(serializer.data, status=status.HTTP_201_CREATED)


class ProviderDetailAPIView(APIView):
    """
    Retrieve, update or delete a single Provider.

    GET /providers/{id}/
    PUT /providers/{id}/
    PATCH /providers/{id}/
    DELETE /providers/{id}/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    def get_object(self, request, pk):
        try:
            # Garante tenant isolation
            provider = provider_list_for_user(user=request.user).get(pk=pk)
            return provider
        except Provider.DoesNotExist:
            return None

    def get(self, request, pk, *args, **kwargs):
        provider = self.get_object(request, pk)
        if not provider:
            return Response(
                {"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND
            )

        serializer = ProviderSerializer(provider)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def put(self, request, pk, *args, **kwargs):
        provider = self.get_object(request, pk)
        if not provider:
            return Response(
                {"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND
            )

        serializer = ProviderSerializer(provider, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def patch(self, request, pk, *args, **kwargs):
        provider = self.get_object(request, pk)
        if not provider:
            return Response(
                {"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND
            )

        serializer = ProviderSerializer(provider, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk, *args, **kwargs):
        provider = self.get_object(request, pk)
        if not provider:
            return Response(
                {"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND
            )

        provider.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProviderBulkVTFareAPIView(APIView):
    """
    Update the transport voucher fare for every provider of the tenant that
    receives the voucher (vt_enabled=True), in a single transaction.

    POST /providers/bulk-vt-fare/
    Body: {"vt_fare": "<decimal>"}
    Response: {"updated": <int>, "vt_fare": "<decimal>"}
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    def post(self, request, *args, **kwargs):
        raw = request.data.get("vt_fare")
        if raw is None or str(raw).strip() == "":
            return Response(
                {"vt_fare": ["This field is required."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            fare = Decimal(str(raw))
        except (InvalidOperation, TypeError):
            return Response(
                {"vt_fare": ["Invalid value."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if fare < 0:
            return Response(
                {"vt_fare": ["The value cannot be negative."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        # DecimalField(max_digits=5, decimal_places=2): 999.99 at most.
        if fare >= Decimal("1000"):
            return Response(
                {"vt_fare": ["The value exceeds the allowed limit (999.99)."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            updated = (
                provider_list_for_user(user=request.user)
                .filter(vt_enabled=True)
                .update(vt_fare=fare)
            )

        return Response(
            {"updated": updated, "vt_fare": str(fare)},
            status=status.HTTP_200_OK,
        )


# ==============================================================================
# PAYROLLS
# ==============================================================================


class PayrollListAPIView(APIView):
    """
    Lista de Payrolls do tenant.
    GET /payrolls/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    def get(self, request, *args, **kwargs):
        # T-06: ordena pela data derivada. Ordenar por `reference_month`
        # (texto "MM/YYYY") colocava 02/2026 antes de 12/2025.
        payrolls = payroll_list_for_user(user=request.user).order_by(
            "-reference_date", "provider__name"
        )

        # Basic manual filters, standing in for DjangoFilterBackend
        status_filter = request.query_params.get("status")
        if status_filter:
            payrolls = payrolls.filter(status=status_filter)

        ref_month_filter = request.query_params.get("reference_month")
        if ref_month_filter:
            payrolls = payrolls.filter(reference_month=ref_month_filter)

        provider_filter = request.query_params.get("provider")
        if provider_filter:
            payrolls = payrolls.filter(provider_id=provider_filter)

        paginator = CustomPageNumberPagination()
        paginated_queryset = paginator.paginate_queryset(payrolls, request, view=self)
        if paginated_queryset is not None:
            serializer = PayrollSerializer(paginated_queryset, many=True)
            return paginator.get_paginated_response(serializer.data)

        serializer = PayrollSerializer(payrolls, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class PayrollDetailAPIView(APIView):
    """
    Retrieve or update a payroll's details through the scoped serializers.
    GET /payrolls/{id}/
    PUT /payrolls/{id}/
    PATCH /payrolls/{id}/
    DELETE /payrolls/{id}/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    def get_object(self, request, pk):
        from django.http import Http404

        try:
            return payroll_list_for_user(user=request.user).get(pk=pk)
        except Payroll.DoesNotExist:
            raise Http404

    def get(self, request, pk, *args, **kwargs):
        payroll = self.get_object(request, pk)
        serializer = PayrollDetailSerializer(payroll)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def perform_update(self, instance, validated_data):
        service = PayrollService()
        service.recalculate_payroll(instance.id, **validated_data)

    def put(self, request, pk, *args, **kwargs):
        return self._update(request, pk, partial=False)

    def patch(self, request, pk, *args, **kwargs):
        return self._update(request, pk, partial=True)

    def _update(self, request, pk, partial):
        instance = self.get_object(request, pk)
        serializer = PayrollUpdateSerializer(
            instance, data=request.data, partial=partial
        )
        if serializer.is_valid():
            self.perform_update(instance, serializer.validated_data)
            instance.refresh_from_db()
            return Response(
                PayrollDetailSerializer(instance).data, status=status.HTTP_200_OK
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk, *args, **kwargs):
        instance = self.get_object(request, pk)
        if str(instance.status) != "DRAFT":
            return Response(
                {
                    "error": "Only draft (DRAFT) payrolls can be deleted. "
                    "Closed or paid payrolls preserve the history."
                },
                status=status.HTTP_409_CONFLICT,
            )
        instance.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PayrollCalculateAPIView(APIView):
    """
    Create and calculate a new payroll.
    POST /payrolls/calculate/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    def post(self, request, *args, **kwargs):
        if request.user.role != "CUSTOMER_ADMIN":
            return Response(
                {"error": "Only a Customer Admin can create payrolls."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = PayrollCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        provider_id = serializer.validated_data["provider_id"]
        try:
            provider = Provider.objects.get(id=provider_id)
            if provider.company != request.user.company:
                return Response(
                    {
                        "error": "You do not have permission to create a payroll for this provider."
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )
        except Provider.DoesNotExist:
            return Response(
                {"error": "Provider not found."}, status=status.HTTP_404_NOT_FOUND
            )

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
        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            PayrollDetailSerializer(payroll).data, status=status.HTTP_201_CREATED
        )


class PayrollCloseAPIView(APIView):
    """
    Close the payroll. (DRAFT -> CLOSED)
    POST /payrolls/{id}/close/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    def post(self, request, pk, *args, **kwargs):
        if request.user.role != "CUSTOMER_ADMIN":
            return Response(
                {"error": "Only a Customer Admin can close payrolls."},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            payroll = payroll_list_for_user(user=request.user).get(pk=pk)
        except Payroll.DoesNotExist:
            return Response(
                {"error": "Payroll not found."}, status=status.HTTP_404_NOT_FOUND
            )

        if payroll.provider.company != request.user.company:
            return Response(
                {"error": "Permission denied."}, status=status.HTTP_403_FORBIDDEN
            )

        try:
            payroll = PayrollService().close_payroll(payroll_id=payroll.id)
        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            PayrollDetailSerializer(payroll).data, status=status.HTTP_200_OK
        )


class PayrollMarkPaidAPIView(APIView):
    """
    Mark the payroll as paid. (CLOSED -> PAID)
    POST /payrolls/{id}/mark-as-paid/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    def post(self, request, pk, *args, **kwargs):
        if request.user.role != "CUSTOMER_ADMIN":
            return Response(
                {"error": "Only a Customer Admin can mark a payroll as paid."},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            payroll = payroll_list_for_user(user=request.user).get(pk=pk)
        except Payroll.DoesNotExist:
            return Response(
                {"error": "Payroll not found."}, status=status.HTTP_404_NOT_FOUND
            )

        try:
            payroll = PayrollService().mark_as_paid(payroll_id=payroll.id)
        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            PayrollDetailSerializer(payroll).data, status=status.HTTP_200_OK
        )


class PayrollReopenAPIView(APIView):
    """
    Reopen a closed payroll. (CLOSED -> DRAFT)
    POST /payrolls/{id}/reopen/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    def post(self, request, pk, *args, **kwargs):
        if request.user.role != "CUSTOMER_ADMIN":
            return Response(
                {"error": "Only a Customer Admin can reopen a payroll."},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            payroll = payroll_list_for_user(user=request.user).get(pk=pk)
        except Payroll.DoesNotExist:
            return Response(
                {"error": "Payroll not found."}, status=status.HTTP_404_NOT_FOUND
            )

        try:
            payroll = PayrollService().reopen_payroll(payroll_id=payroll.id)
        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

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

    def post(self, request, pk, *args, **kwargs):
        if request.user.role != "CUSTOMER_ADMIN":
            return Response(
                {"error": "Only a Customer Admin can change a payroll's state."},
                status=status.HTTP_403_FORBIDDEN,
            )

        method_name = self._ACTIONS.get(request.data.get("action"))
        if method_name is None:
            return Response(
                {"error": "Invalid action. Use: close, mark-paid or reopen."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            payroll = payroll_list_for_user(user=request.user).get(pk=pk)
        except Payroll.DoesNotExist:
            return Response(
                {"error": "Payroll not found."}, status=status.HTTP_404_NOT_FOUND
            )

        if payroll.provider.company != request.user.company:
            return Response(
                {"error": "Permission denied."}, status=status.HTTP_403_FORBIDDEN
            )

        try:
            payroll = getattr(PayrollService(), method_name)(payroll_id=payroll.id)
        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            PayrollDetailSerializer(payroll).data, status=status.HTTP_200_OK
        )


class PayrollExportFileAPIView(APIView):
    """
    Export the Excel file.
    GET /payrolls/{id}/export-file/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    def get(self, request, pk, *args, **kwargs):
        from site_manage.application.commands.excel_service import ExcelService

        try:
            payroll = payroll_list_for_user(user=request.user).get(pk=pk)
            excel_service = ExcelService()
            file_content = excel_service.generate_payroll_excel(payroll)
            filename = excel_service.get_filename(payroll)

            response = HttpResponse(
                file_content.getvalue(),
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            response["Content-Disposition"] = f'attachment; filename="{filename}"'
            return response
        except Payroll.DoesNotExist:
            return Response(
                {"error": "Payroll not found."}, status=status.HTTP_404_NOT_FOUND
            )
        except ValueError as e:
            # Domain error (a message we wrote ourselves, no internal detail).
            # The 500 status is preserved on purpose: see the T-08 note in
            # REFACTORING_PLAN - changing it to 400 belongs to T-12.
            logger.warning("Domain failure exporting payroll %s: %s", pk, e)
            return Response(
                {"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class PayrollMonthlyReportAPIView(APIView):
    """
    Monthly report as CSV.
    GET /payrolls/monthly-report/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    def get(self, request, *args, **kwargs):
        from site_manage.application.commands.report_service import ReportService

        reference_month = request.query_params.get("reference_month")

        if not reference_month:
            return Response(
                {"error": "The reference_month parameter is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if request.user.role != "CUSTOMER_ADMIN":
            return Response(
                {"error": "Customer Admin only."}, status=status.HTTP_403_FORBIDDEN
            )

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
            return Response(
                {"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class PayrollEmailReportAPIView(APIView):
    """
    Send the report by email.
    POST /payrolls/email-report/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    def post(self, request, *args, **kwargs):
        from site_manage.application.commands.report_service import ReportService

        reference_month = request.data.get("reference_month")
        email_address = request.data.get("email") or request.user.email

        if not reference_month or not email_address:
            return Response(
                {"error": "Reference month and email are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if request.user.role != "CUSTOMER_ADMIN":
            return Response(
                {"error": "Customer Admin only."}, status=status.HTTP_403_FORBIDDEN
            )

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
                return Response({"message": f"Sent to {email_address}."})
            return Response(
                {"error": "Failed to send."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        except ValueError as e:
            logger.warning(
                "Report delivery refused (company=%s, month=%s): %s",
                request.user.company_id,
                reference_month,
                e,
            )
            return Response(
                {"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class PayrollStatsAPIView(APIView):
    """
    Stats de status das folhas.
    GET /payrolls/stats/
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    def get(self, request, *args, **kwargs):
        queryset = payroll_list_for_user(user=request.user)
        return Response(
            {
                "total": queryset.count(),
                "draft": queryset.filter(status="DRAFT").count(),
                "paid": queryset.filter(status="PAID").count(),
            }
        )


# ==============================================================================
# DASHBOARD
# ==============================================================================


class DashboardView(APIView):
    """
    Dashboard protegido — apenas Customer Admin pode acessar.
    Delega as queries ao selector dashboard_stats_for_company().

    GET /dashboard/
    GET /dashboard/?period=7d|30d|90d|1y|all
    GET /dashboard/?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if user.role != "CUSTOMER_ADMIN":
            return Response(
                {
                    "error": "Acesso negado. Apenas Customer Admin pode acessar o dashboard."
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        # Parse period filters
        period = request.GET.get("period", "30d")
        start_date = request.GET.get("start_date")
        end_date = request.GET.get("end_date")

        if start_date and end_date:
            try:
                start = datetime.strptime(start_date, "%Y-%m-%d").date()
                end = datetime.strptime(end_date, "%Y-%m-%d").date()
            except ValueError:
                return Response(
                    {"error": "Invalid date format. Use YYYY-MM-DD"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        else:
            # T-09: `datetime.now()` returns the process' local time, ignoring
            # USE_TZ=True and TIME_ZONE. Close to midnight that shifted the
            # period window by a whole day. `timezone.localdate()` honours the
            # timezone Django is configured with.
            end = timezone.localdate()
            period_map = {"7d": 7, "30d": 30, "90d": 90, "1y": 365}
            days = period_map.get(period)
            start = (end - timedelta(days=days)) if days else None

        # Work out the months inside the period
        months_in_range = None
        if start:
            from dateutil.relativedelta import relativedelta

            months_in_range = []
            current = start.replace(day=1)
            end_month = end.replace(day=1)
            while current <= end_month:
                months_in_range.append(current.strftime("%m/%Y"))
                current = current + relativedelta(months=1)

        # Stats via selector
        stats = dashboard_stats_for_company(company_id=user.company.id)

        # Monthly aggregation
        from decimal import Decimal

        from django.db.models import Count, Sum

        company_payrolls = Payroll.objects.filter(provider__company=user.company)
        if months_in_range:
            company_payrolls = company_payrolls.filter(
                reference_month__in=months_in_range
            )

        monthly_aggregated = (
            company_payrolls.values("reference_month", "status")
            .annotate(count=Count("id"), total_value=Sum("net_value"))
            .order_by("reference_month", "status")
        )

        monthly_data = {}
        for item in monthly_aggregated:
            month = item["reference_month"]
            item_status = item["status"].lower()

            if month not in monthly_data:
                monthly_data[month] = {
                    "draft": {"count": 0, "value": 0},
                    "closed": {"count": 0, "value": 0},
                    "paid": {"count": 0, "value": 0},
                    "total_count": 0,
                    "total_value": 0,
                    "avg_value": 0,
                }

            monthly_data[month][item_status] = {
                "count": item["count"],
                "value": float(item["total_value"] or Decimal("0")),
            }
            monthly_data[month]["total_count"] += item["count"]
            monthly_data[month]["total_value"] += float(
                item["total_value"] or Decimal("0")
            )

        for month in monthly_data:
            count = monthly_data[month]["total_count"]
            if count > 0:
                monthly_data[month]["avg_value"] = (
                    monthly_data[month]["total_value"] / count
                )

        # Trends
        trends = {
            "monthly_growth_percentage": 0,
            "period_vs_previous": {
                "payrolls_change": 0,
                "value_change": 0,
            },
        }
        sorted_months = sorted(
            monthly_data.keys(), key=lambda x: (x.split("/")[1], x.split("/")[0])
        )
        if len(sorted_months) >= 2:
            last_month = sorted_months[-1]
            prev_month = sorted_months[-2]
            last_total = sum(
                monthly_data[last_month][s]["value"]
                for s in ["draft", "closed", "paid"]
            )
            prev_total = sum(
                monthly_data[prev_month][s]["value"]
                for s in ["draft", "closed", "paid"]
            )
            last_count = monthly_data[last_month]["total_count"]
            prev_count = monthly_data[prev_month]["total_count"]
            if prev_total > 0:
                trends["monthly_growth_percentage"] = (
                    (last_total - prev_total) / prev_total
                ) * 100
                trends["period_vs_previous"]["value_change"] = (
                    (last_total - prev_total) / prev_total
                ) * 100
            if prev_count > 0:
                trends["period_vs_previous"]["payrolls_change"] = (
                    (last_count - prev_count) / prev_count
                ) * 100

        # Atividade recente
        recent_payrolls = company_payrolls.select_related("provider").order_by(
            "-created_at"
        )[:10]

        return Response(
            {
                "stats": stats,
                "monthly_aggregation": monthly_data,
                "trends": trends,
                "recent_activity": PayrollSerializer(recent_payrolls, many=True).data,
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

    def get(self, request, pk, *args, **kwargs):
        try:
            # Scope to the caller's company via the provider->company chain.
            payment = Payment.objects.select_related("provider").get(
                pk=pk, provider__company=request.user.company
            )
        except Payment.DoesNotExist:
            return HttpResponse("Payment not found", status=404)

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


class PayrollMathTemplateListCreateAPIView(APIView):
    """GET/POST /users/math-templates/"""

    permission_classes = [IsSuperAdmin]

    def get(self, request):
        qs = math_template_list()
        paginator = CustomPageNumberPagination()
        page = paginator.paginate_queryset(qs, request)
        if page is not None:
            serializer = PayrollMathTemplateSerializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)

        return Response(PayrollMathTemplateSerializer(qs, many=True).data)

    def post(self, request):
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
        template = self._get_object(pk)
        return Response(PayrollMathTemplateSerializer(template).data)

    def put(self, request, pk):
        template = self._get_object(pk)
        if getattr(template, "is_default", False):
            return Response(
                {"error": "The system default template cannot be changed."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = PayrollMathTemplateSerializer(template, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def patch(self, request, pk):
        template = self._get_object(pk)
        if getattr(template, "is_default", False):
            return Response(
                {"error": "The system default template cannot be changed."},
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
                {"error": "The system default template cannot be deleted."},
                status=status.HTTP_403_FORBIDDEN,
            )
        template.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PayrollConfigurationListCreateAPIView(APIView):
    """GET/POST /users/payroll-configs/"""

    permission_classes = [IsSuperAdmin]

    def get(self, request):
        qs = payroll_config_list(company_id=request.query_params.get("company_id"))

        paginator = CustomPageNumberPagination()
        page = paginator.paginate_queryset(qs, request)
        if page is not None:
            serializer = PayrollConfigurationSerializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)

        return Response(PayrollConfigurationSerializer(qs, many=True).data)

    def post(self, request):
        # NOTE (T-10): this path has been broken since before this task -
        # `company` is read_only on the serializer, so the INSERT goes out with
        # company_id NULL and the endpoint returns 500. It is characterised in
        # `site_manage/tests/test_config_api_contract.py`. Fixing it changes the
        # API contract and belongs to T-12/T-13, with approval.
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
        config = self._get_object(pk)
        return Response(PayrollConfigurationSerializer(config).data)

    def put(self, request, pk):
        config = self._get_object(pk)
        serializer = PayrollConfigurationSerializer(config, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def patch(self, request, pk):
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
        company_id = request.data.get("company_id")
        template_id = request.data.get("template_id")

        if not company_id or not template_id:
            return Response(
                {"error": "company_id and template_id are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        company = company_get_by_id(company_id=company_id)
        template = math_template_get_by_id(template_id=template_id)

        if not company:
            return Response(
                {"error": "Company not found."}, status=status.HTTP_404_NOT_FOUND
            )
        if not template:
            return Response(
                {"error": "Template not found."}, status=status.HTTP_404_NOT_FOUND
            )

        config = PayrollConfigService.apply_template(company=company, template=template)
        return Response(
            PayrollConfigurationSerializer(config).data, status=status.HTTP_200_OK
        )
