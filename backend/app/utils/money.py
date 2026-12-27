"""Mesajlarda para gösterimi."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal


def format_tl(value: Decimal | float | int | str) -> str:
    """Tutarı ön yüzdeki gibi yazar: 1250.5 -> "1.250,50 TL"."""
    amount = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{amount:,.2f}".translate(str.maketrans({",": ".", ".": ","})) + " TL"
