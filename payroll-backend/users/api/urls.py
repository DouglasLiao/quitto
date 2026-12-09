"""
users/urls.py — URL routes for the users/ app.

All routes are mounted under /users/ in core/urls.py.

Auth:         /users/auth/...
Companies:    /users/companies/
Subscriptions:/users/subscriptions/
Super Admin:  /users/super-admin/stats/

Math templates (/users/math-templates/) and payroll configs
(/users/payroll-configs/) are still served under /users/, but their views
belong to `site_manage`; see `site_manage/api/config_urls.py` (T-10).
"""

from django.urls import include, path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    CompanyAdminsAPIView,
    CompanyApproveAPIView,
    CompanyCreateAdminAPIView,
    CompanyDetailAPIView,
    # Companies
    CompanyListAPIView,
    CompanyProvidersAPIView,
    CompanyRejectAPIView,
    CompanyToggleStatusAPIView,
    # Auth
    CustomTokenObtainPairView,
    SubscriptionDetailAPIView,
    # Subscriptions
    SubscriptionListAPIView,
    SubscriptionRenewAPIView,
    # Stats
    SuperAdminStatsAPIView,
    ChangePasswordAPIView,
    CurrentUserAPIView,
    LogoutAPIView,
    UpdateTimeoutPreferenceAPIView,
    # Registration & Password Reset
    PasswordResetConfirmAPIView,
    PasswordResetRequestAPIView,
    RegisterAPIView,
)

urlpatterns = [
    # ── Auth ──────────────────────────────────────────────────────────────────
    path(
        "auth/token/",
        CustomTokenObtainPairView.as_view(),
        name="users_token_obtain_pair",
    ),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="users_token_refresh"),
    path("auth/me/", CurrentUserAPIView.as_view(), name="users_current_user"),
    path("auth/logout/", LogoutAPIView.as_view(), name="users_logout"),
    path("auth/change-password/", ChangePasswordAPIView.as_view(), name="users_change_password"),
    path(
        "auth/update-timeout/", UpdateTimeoutPreferenceAPIView.as_view(), name="users_update_timeout"
    ),
    # ── Registration ──────────────────────────────────────────────────────────
    path("auth/register/", RegisterAPIView.as_view(), name="users_register"),
    path(
        "auth/password-reset/request/",
        PasswordResetRequestAPIView.as_view(),
        name="users_password_reset_request",
    ),
    path(
        "auth/password-reset/confirm/",
        PasswordResetConfirmAPIView.as_view(),
        name="users_password_reset_confirm",
    ),
    # ── Companies ────────────────────────────────────────────────────────────
    path("companies/", CompanyListAPIView.as_view(), name="company-list"),
    path("companies/<int:pk>/", CompanyDetailAPIView.as_view(), name="company-detail"),
    path(
        "companies/<int:pk>/approve/",
        CompanyApproveAPIView.as_view(),
        name="company-approve",
    ),
    path(
        "companies/<int:pk>/toggle-status/",
        CompanyToggleStatusAPIView.as_view(),
        name="company-toggle-status",
    ),
    path(
        "companies/<int:pk>/reject/",
        CompanyRejectAPIView.as_view(),
        name="company-reject",
    ),
    path(
        "companies/<int:pk>/create-admin/",
        CompanyCreateAdminAPIView.as_view(),
        name="company-create-admin",
    ),
    path(
        "companies/<int:pk>/admins/",
        CompanyAdminsAPIView.as_view(),
        name="company-admins",
    ),
    path(
        "companies/<int:pk>/providers/",
        CompanyProvidersAPIView.as_view(),
        name="company-providers",
    ),
    # ── Subscriptions ────────────────────────────────────────────────────────
    path("subscriptions/", SubscriptionListAPIView.as_view(), name="subscription-list"),
    path(
        "subscriptions/<int:pk>/",
        SubscriptionDetailAPIView.as_view(),
        name="subscription-detail",
    ),
    path(
        "subscriptions/<int:pk>/renew/",
        SubscriptionRenewAPIView.as_view(),
        name="subscription-renew",
    ),
    # -- Payroll configuration (math-templates, payroll-configs) -------------
    # T-10: the URLs stay here, under /users/, but the views live in the app
    # that owns the models. Same paths, same route names, same contract.
    path("", include("site_manage.api.config_urls")),
    # ── Super Admin ──────────────────────────────────────────────────────────
    path(
        "super-admin/stats/", SuperAdminStatsAPIView.as_view(), name="super-admin-stats"
    ),
]
