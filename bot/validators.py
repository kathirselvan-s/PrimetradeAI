"""
Input validation.

Rules are kept as plain functions so they can be unit-tested independently
of any CLI or HTTP layer.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from bot.exceptions import ValidationError

VALID_SIDES       = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET"}
MAX_SYMBOL_LEN    = 20


# ── Primitive validators ──────────────────────────────────────────────────────

def validate_symbol(symbol: str) -> str:
    symbol = symbol.strip().upper()
    if not symbol:
        raise ValidationError("Symbol cannot be empty.")
    if not symbol.isalnum():
        raise ValidationError(f"Symbol '{symbol}' must be alphanumeric (e.g. BTCUSDT).")
    if len(symbol) > MAX_SYMBOL_LEN:
        raise ValidationError(f"Symbol '{symbol}' is too long (max {MAX_SYMBOL_LEN} chars).")
    return symbol


def validate_side(side: str) -> str:
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValidationError(
            f"Side '{side}' is invalid. Choose from: {', '.join(sorted(VALID_SIDES))}."
        )
    return side


def validate_order_type(order_type: str) -> str:
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValidationError(
            f"Order type '{order_type}' is invalid. "
            f"Choose from: {', '.join(sorted(VALID_ORDER_TYPES))}."
        )
    return order_type


def validate_quantity(qty: str | float) -> Decimal:
    try:
        value = Decimal(str(qty))
    except InvalidOperation:
        raise ValidationError(f"Quantity '{qty}' is not a valid number.")
    if value <= 0:
        raise ValidationError(f"Quantity must be greater than 0 (got {value}).")
    return value


def validate_price(price: str | float | None, *, required: bool = False) -> Decimal | None:
    if price is None or str(price).strip() == "":
        if required:
            raise ValidationError("Price is required for LIMIT and STOP_MARKET orders.")
        return None
    try:
        value = Decimal(str(price))
    except InvalidOperation:
        raise ValidationError(f"Price '{price}' is not a valid number.")
    if value <= 0:
        raise ValidationError(f"Price must be greater than 0 (got {value}).")
    return value


# ── Composite validator ───────────────────────────────────────────────────────

def validate_order_params(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str | float,
    price: str | float | None = None,
    stop_price: str | float | None = None,
) -> dict:
    """
    Validate all order parameters together and return a clean dict.
    Raises ValidationError with a descriptive message on any failure.
    """
    order_type_clean = validate_order_type(order_type)

    params = {
        "symbol":     validate_symbol(symbol),
        "side":       validate_side(side),
        "order_type": order_type_clean,
        "quantity":   validate_quantity(quantity),
        "price":      validate_price(price, required=(order_type_clean == "LIMIT")),
        "stop_price": validate_price(stop_price, required=(order_type_clean == "STOP_MARKET")),
    }
    return params
