"""
Shared currency formatting helpers for export services (CSV, Excel, reports).
"""


def format_brl(value, *, with_symbol: bool = False) -> str:
    """
    Format a numeric/Decimal amount using Brazilian thousand/decimal separators.

    Args:
        value: numeric or Decimal amount (or None).
        with_symbol: when True, prefixes the formatted string with "R$ ".

    Returns:
        Formatted string, e.g. "1.234,56" or "R$ 1.234,56".
    """
    prefix = "R$ " if with_symbol else ""
    if value is None:
        return f"{prefix}0,00"

    float_value = float(value)
    formatted = (
        f"{float_value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    )
    return f"{prefix}{formatted}"
