"""
Routes of the event-sourced lifecycle (ADR 0018).

- `urlpatterns`: the timeline, always available.
- `transition_urlpatterns`: the transition routes. `core.urls` mounts them
  BEFORE `site_manage.api.urls` only when `PAYROLL_LIFECYCLE_EVENT_SOURCED` is
  on, so they shadow the `site_manage` routes with the same paths and names.
"""

from django.urls import path

from payroll_lifecycle.api.views import PayrollLifecycleTransitionAPIView, PayrollTimelineAPIView

urlpatterns = [
    path(
        "payrolls/<int:pk>/timeline/",
        PayrollTimelineAPIView.as_view(),
        name="payroll-timeline",
    ),
]

transition_urlpatterns = [
    path(
        "payrolls/<int:pk>/close/",
        PayrollLifecycleTransitionAPIView.as_view(fixed_action="close"),
        name="payroll-close",
    ),
    path(
        "payrolls/<int:pk>/mark-as-paid/",
        PayrollLifecycleTransitionAPIView.as_view(fixed_action="mark-paid"),
        name="payroll-mark-paid",
    ),
    path(
        "payrolls/<int:pk>/reopen/",
        PayrollLifecycleTransitionAPIView.as_view(fixed_action="reopen"),
        name="payroll-reopen",
    ),
    path(
        "payrolls/<int:pk>/transition/",
        PayrollLifecycleTransitionAPIView.as_view(),
        name="payroll-transition",
    ),
]
