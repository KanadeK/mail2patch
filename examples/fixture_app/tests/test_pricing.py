from __future__ import annotations

from decimal import Decimal

from fixture_app.pricing import total_with_tax


def test_tax_total_uses_two_decimal_currency_precision() -> None:
    assert total_with_tax(Decimal("11.43"), Decimal("0.08")) == Decimal("12.34")

