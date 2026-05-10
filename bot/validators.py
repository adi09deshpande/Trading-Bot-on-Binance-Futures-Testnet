"""
Input validation for order parameters.
All validators raise ValidationError (a ValueError subclass) on failure.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET", "STOP_LIMIT"}


class ValidationError(ValueError):
    """Raised when user-supplied order parameters fail validation."""


def validate_symbol(symbol: str) -> str:
    symbol = symbol.strip().upper()
    if not symbol or not symbol.isalnum():
        raise ValidationError(f"Invalid symbol '{symbol}'. Must be alphanumeric, e.g. BTCUSDT.")
    return symbol


def validate_side(side: str) -> str:
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValidationError(f"Invalid side '{side}'. Must be one of: {', '.join(sorted(VALID_SIDES))}.")
    return side


def validate_order_type(order_type: str) -> str:
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValidationError(
            f"Invalid order type '{order_type}'. Must be one of: {', '.join(sorted(VALID_ORDER_TYPES))}."
        )
    return order_type


def validate_quantity(quantity) -> Decimal:
    try:
        qty = Decimal(str(quantity))
    except InvalidOperation:
        raise ValidationError(f"Invalid quantity '{quantity}'. Must be a positive number.")
    if qty <= 0:
        raise ValidationError(f"Quantity must be positive, got {qty}.")
    return qty


def validate_price(price) -> Optional[Decimal]:
    if price is None:
        return None
    try:
        p = Decimal(str(price))
    except InvalidOperation:
        raise ValidationError(f"Invalid price '{price}'. Must be a positive number.")
    if p <= 0:
        raise ValidationError(f"Price must be positive, got {p}.")
    return p


def validate_stop_price(stop_price) -> Optional[Decimal]:
    return validate_price(stop_price)


def validate_order_params(
    symbol: str,
    side: str,
    order_type: str,
    quantity,
    price=None,
    stop_price=None,
) -> dict:
    """Run all validations and return a clean params dict."""
    params: dict = {}
    params["symbol"] = validate_symbol(symbol)
    params["side"] = validate_side(side)
    params["order_type"] = validate_order_type(order_type)
    params["quantity"] = validate_quantity(quantity)

    if params["order_type"] in {"LIMIT", "STOP_LIMIT"}:
        if price is None:
            raise ValidationError(f"Price is required for {params['order_type']} orders.")
        params["price"] = validate_price(price)

    if params["order_type"] in {"STOP_MARKET", "STOP_LIMIT"}:
        if stop_price is None:
            raise ValidationError(f"stop_price is required for {params['order_type']} orders.")
        params["stop_price"] = validate_stop_price(stop_price)

    if params["order_type"] == "MARKET" and price is not None:
        raise ValidationError("Price must NOT be set for MARKET orders.")

    return params
