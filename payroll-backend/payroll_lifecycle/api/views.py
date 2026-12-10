"""
HTTP delivery of the event-sourced lifecycle (ADR 0018).

The transition views answer exactly like the `site_manage` ones they replace
when `PAYROLL_LIFECYCLE_EVENT_SOURCED` is on: same URLs, bodies, statuses and
the payroll detail representation. Errors are `DomainError`s, mapped by the
central exception handler.
"""

from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.messages import ErrorMessages
from payroll_lifecycle.api.serializers import (
    LifecycleTransitionRequestSerializer,
    PayrollTimelineEntrySerializer,
)
from payroll_lifecycle.application.commands.handlers import (
    LifecycleCommandHandler,
    command_for,
)
from payroll_lifecycle.application.queries.selectors import (
    payroll_visible_to_company,
    timeline_for_payroll,
    timeline_pending_count,
)
from site_manage.integration import PayrollDetailRepresentation, get_payroll_detail
from users.infrastructure.permissions import IsCustomerAdminOrReadOnly


class PayrollLifecycleTransitionAPIView(APIView):
    """
    POST /payrolls/{id}/transition/  body: {"action": "close" | "mark-paid" | "reopen"}

    Also serves the legacy POST /close/, /mark-as-paid/ and /reopen/ routes,
    registered with a `fixed_action`.
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]
    fixed_action: str | None = None

    @extend_schema(
        request=LifecycleTransitionRequestSerializer,
        responses=PayrollDetailRepresentation,
    )
    def post(self, request, pk, *args, **kwargs):
        action = self.fixed_action or request.data.get("action")
        command = command_for(str(action), payroll_id=pk, actor_id=request.user.id)
        if command is None:
            raise ValidationError(ErrorMessages.PAYROLL_INVALID_ACTION)

        company_id = request.user.company_id
        LifecycleCommandHandler(company_id=company_id).handle(command)

        # CQRS: the command returned no entity; the response is a query.
        return Response(
            get_payroll_detail(company_id=company_id, payroll_id=pk),
            status=status.HTTP_200_OK,
        )


class PayrollTimelineAPIView(APIView):
    """
    GET /payrolls/{id}/timeline/ - the payroll's lifecycle history, oldest first.

    Empty for a payroll whose status has never changed through the event store.
    The timeline is eventually consistent (phase 2): the `X-Timeline-Pending`
    header says how many of the payroll's events are not projected yet.
    """

    permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]

    @extend_schema(
        responses=OpenApiResponse(
            response=PayrollTimelineEntrySerializer(many=True),
            description=(
                "The projected history. Header `X-Timeline-Pending`: events of "
                "this payroll not projected yet (0 = up to date)."
            ),
        )
    )
    def get(self, request, pk, *args, **kwargs):
        company_id = request.user.company_id
        if company_id is None or not payroll_visible_to_company(
            company_id=company_id, payroll_id=pk
        ):
            raise NotFound(ErrorMessages.PAYROLL_NOT_FOUND)
        entries = timeline_for_payroll(company_id=company_id, payroll_id=pk)
        pending = timeline_pending_count(company_id=company_id, payroll_id=pk)
        return Response(
            PayrollTimelineEntrySerializer(entries, many=True).data,
            headers={"X-Timeline-Pending": str(pending)},
        )
