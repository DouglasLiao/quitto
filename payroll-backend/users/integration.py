"""
users/integration.py - the `users` app's public interface for other apps.

It owns no logic: each helper delegates to a selector or a command, so the
rule lives in one place whichever app asks. It never imports `site_manage`
(ADR 0009); data from that app comes in as arguments (T-11).
"""

from users.application.queries.selectors import super_admin_stats


def get_super_admin_stats_integration(*, total_providers: int) -> dict:
    """
    Platform-wide statistics, read from the `users` domain.

    Args:
        total_providers: the platform's provider total, injected by the caller
            (see `site_manage.integration.get_total_providers_for_super_admin`).
    """
    return super_admin_stats(total_providers=total_providers)
