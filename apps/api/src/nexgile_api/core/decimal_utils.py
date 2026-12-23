"""Decimal helpers and Pydantic types for money and unit quantities."""

from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Any

from pydantic import BeforeValidator, PlainSerializer

MONEY_QUANT = Decimal("0.0001")
UNIT_QUANT = Decimal("0.00000001")


def _parse_decimal(value: Any) -> Decimal:
    if isinstance(value, float):
        raise ValueError(
            "float is not permitted for monetary or unit quantities; use str or Decimal"
        )
    if isinstance(value, Decimal):
        return value
    if isinstance(value, (int, str)):
        return Decimal(str(value))
    raise ValueError(f"Cannot parse Decimal from {type(value).__name__}")


def quantize_money(value: Decimal) -> Decimal:
    """Quantize a monetary Decimal to 4 decimal places."""
    return value.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


def quantize_units(value: Decimal) -> Decimal:
    """Quantize a unit/share Decimal to 8 decimal places."""
    return value.quantize(UNIT_QUANT, rounding=ROUND_HALF_UP)


MoneyDecimal = Annotated[
    Decimal,
    BeforeValidator(_parse_decimal),
    PlainSerializer(lambda v: str(quantize_money(v)), return_type=str),
]

UnitsDecimal = Annotated[
    Decimal,
    BeforeValidator(_parse_decimal),
    PlainSerializer(lambda v: str(quantize_units(v)), return_type=str),
]
