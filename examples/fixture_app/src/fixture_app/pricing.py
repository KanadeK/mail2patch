from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal


def total_with_tax(subtotal: Decimal, tax_rate: Decimal) -> Decimal:
    if subtotal < 0:
        raise ValueError("subtotal must not be negative")
    if tax_rate < 0:
        raise ValueError("tax_rate must not be negative")
    total = subtotal * (Decimal("1") + tax_rate)
    return total.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)

