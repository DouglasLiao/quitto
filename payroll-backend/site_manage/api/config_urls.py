"""
site_manage/api/config_urls.py - payroll configuration routes.

Task T-10. These routes are still served under `/users/` by an explicit
decision: changing the URL would break the frontend. What changed is only who
owns the code - `PayrollMathTemplate` and `PayrollConfiguration` are
`site_manage` models, so the views live here.

`users/api/urls.py` `include()`s this module, so that:

  GET/POST                    /users/math-templates/
  GET/PUT/PATCH/DELETE        /users/math-templates/<pk>/
  GET/POST                    /users/payroll-configs/
  POST                        /users/payroll-configs/apply-template/
  GET/PUT/PATCH/DELETE        /users/payroll-configs/<pk>/

The route *names* are identical to the ones before the move - `reverse()` and
the contract tests depend on them.
"""

from django.urls import path

from .views import (
    PayrollConfigurationApplyTemplateAPIView,
    PayrollConfigurationDetailAPIView,
    PayrollConfigurationListCreateAPIView,
    PayrollMathTemplateDetailAPIView,
    PayrollMathTemplateListCreateAPIView,
)

urlpatterns = [
    # ── Payroll Math Templates ───────────────────────────────────────────────
    path(
        "math-templates/",
        PayrollMathTemplateListCreateAPIView.as_view(),
        name="math-template-list-create",
    ),
    path(
        "math-templates/<int:pk>/",
        PayrollMathTemplateDetailAPIView.as_view(),
        name="math-template-detail",
    ),
    # ── Payroll Configs ──────────────────────────────────────────────────────
    # `apply-template/` comes BEFORE `<int:pk>/` on purpose: swapped around,
    # the int converter would not match it. The original order is preserved.
    path(
        "payroll-configs/",
        PayrollConfigurationListCreateAPIView.as_view(),
        name="payroll-config-list-create",
    ),
    path(
        "payroll-configs/apply-template/",
        PayrollConfigurationApplyTemplateAPIView.as_view(),
        name="payroll-config-apply-template",
    ),
    path(
        "payroll-configs/<int:pk>/",
        PayrollConfigurationDetailAPIView.as_view(),
        name="payroll-config-detail",
    ),
]
