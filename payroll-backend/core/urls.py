from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

from core.health import health

urlpatterns = [
    # Container healthcheck (INFRA-6); not part of the public API contract.
    path("health/", health, name="health"),
    path("admin/", admin.site.urls),
    # Payroll domain: providers, payrolls, dashboard
    path("", include("site_manage.api.urls")),
    # User domain: auth, companies, subscriptions, config
    path("users/", include("users.api.urls")),
    # Swagger/OpenAPI Documentation
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]
