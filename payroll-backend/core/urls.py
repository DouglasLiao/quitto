from django.conf import settings
from django.contrib import admin
from django.urls import URLPattern, URLResolver, include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

from core.health import health
from payroll_lifecycle.api import urls as lifecycle_urls


def build_urlpatterns(*, event_sourced_lifecycle: bool) -> list[URLPattern | URLResolver]:
    """
    The project's routes. With `event_sourced_lifecycle`, the payroll
    transition routes are served by `payroll_lifecycle` (ADR 0018): they are
    mounted first, so they shadow the `site_manage` routes with the same paths.
    """
    lifecycle_overrides = (
        lifecycle_urls.transition_urlpatterns if event_sourced_lifecycle else []
    )
    return [
        # Container healthcheck (INFRA-6); not part of the public API contract.
        path("health/", health, name="health"),
        path("admin/", admin.site.urls),
        # Event-sourced payroll transitions, when the flag is on (ADR 0018)
        path("", include(lifecycle_overrides)),
        # Payroll domain: providers, payrolls, dashboard
        path("", include("site_manage.api.urls")),
        # Payroll lifecycle history (ADR 0018)
        path("", include(lifecycle_urls.urlpatterns)),
        # User domain: auth, companies, subscriptions, config
        path("users/", include("users.api.urls")),
        # Swagger/OpenAPI Documentation
        path("schema/", SpectacularAPIView.as_view(), name="schema"),
        path("docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
        path("redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    ]


urlpatterns = build_urlpatterns(
    event_sourced_lifecycle=settings.PAYROLL_LIFECYCLE_EVENT_SOURCED
)
