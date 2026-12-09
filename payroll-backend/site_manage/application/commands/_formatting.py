"""
Shared currency formatting for the export services (CSV, Excel, monthly report).

T-20: replaces three hand-rolled copies. The Brazilian layout (comma as the
decimal separator, dot for thousands) is a locale concern of the exported
files, not a UI string, so it stays in the backend.
"""

from decimal import Decimal


def format_brl(
    value, *, with_symbol: bool = False, group_thousands: bool = True
) -> str:
    """
    Format an amount using the Brazilian decimal/thousands separators.

    Args:
        value: a Decimal, int, float or numeric string; None renders as zero.
        with_symbol: prefix the result with "R$ " (Excel export).
        group_thousands: add the "." thousands separator. The monthly report
            CSV historically omits it, so spreadsheet tools parse its columns
            as numbers.

    Returns:
        e.g. "1.234,56", "R$ 1.234,56" or, without grouping, "1234,56".
    """
    prefix = "R$ " if with_symbol else ""
    amount = Decimal("0") if value is None else Decimal(str(value))

    if group_thousands:
        # Swap the separators of Python's "1,234.56" layout.
        formatted = (
            f"{amount:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        )
    else:
        formatted = f"{amount:.2f}".replace(".", ",")

    return f"{prefix}{formatted}"
