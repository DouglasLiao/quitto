"""
Liveness/readiness probe for container healthchecks (INFRA-6).

A plain Django view on purpose: it must not depend on DRF authentication,
throttling or the error envelope, and it must stay cheap. It answers 200 when
the process is up **and** the database accepts a query, 503 otherwise, so
`depends_on: condition: service_healthy` waits for a backend that can serve
requests, not just for a running process.
"""

import logging

from django.db import connection
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

logger = logging.getLogger(__name__)


@never_cache
@require_GET
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        logger.exception("Health check failed: database unavailable")
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})
