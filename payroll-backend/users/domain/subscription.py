"""
Subscription rules that need no database: pure functions over plain values.
"""

from datetime import date
from typing import Optional

# The labels are part of the API contract (`status_display`), and the frontend
# shows them as they are. B-07 tracks moving them to message keys.
STATUS_INACTIVE = "Inativa"
STATUS_EXPIRED = "Expirada"
STATUS_ACTIVE = "Ativa"


def subscription_status_label(
    *, is_active: bool, end_date: Optional[date], today: date
) -> str:
    """
    The subscription's display status.

    Inactive wins over expired. A subscription without an end date never
    expires, and one ending today is still active.
    """
    if not is_active:
        return STATUS_INACTIVE
    if end_date and end_date < today:
        return STATUS_EXPIRED
    return STATUS_ACTIVE
