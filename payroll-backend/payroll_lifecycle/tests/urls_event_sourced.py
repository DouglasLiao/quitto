"""The project's routes with the event-sourced lifecycle switched on (tests)."""

from core.urls import build_urlpatterns

urlpatterns = build_urlpatterns(event_sourced_lifecycle=True)
