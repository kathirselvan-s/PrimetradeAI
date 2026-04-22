"""
Unit tests — no network calls, no credentials needed.
Run: pytest tests/ -v
"""

from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from bot.exceptions import APIError, ValidationError
from bot.orders import OrderResult, OrderService
from bot.validators import (
    validate_order_params,
    validate_price,
    validate_quantity,
    validate_side,
    validate_symbol,
)


# ── Validator tests ───────────────────────────────────────────────────────────

class TestValidateSymbol:
    def test_normalises_to_uppercase(self):
        assert validate_symbol("btcusdt") == "BTCUSDT"

    def test_rejects_empty(self):
        with pytest.raises(ValidationError):
            validate_symbol("")

    def test_rejects_non_alphanumeric(self):
        with pytest.raises(ValidationError):
            validate_symbol("BTC/USDT")


class TestValidateSide:
    def test_accepts_buy(self):
        assert validate_side("buy") == "BUY"

    def test_accepts_sell(self):
        assert validate_side("SELL") == "SELL"

    def test_rejects_invalid(self):
        with pytest.raises(ValidationError, match="invalid"):
            validate_side("HOLD")


class TestValidateQuantity:
    def test_valid_decimal(self):
        assert validate_quantity("0.001") == Decimal("0.001")

    def test_rejects_zero(self):
        with pytest.raises(ValidationError):
            validate_quantity("0")

    def test_rejects_negative(self):
        with pytest.raises(ValidationError):
            validate_quantity("-1")

    def test_rejects_non_numeric(self):
        with pytest.raises(ValidationError):
            validate_quantity("abc")


class TestValidatePrice:
    def test_none_not_required(self):
        assert validate_price(None, required=False) is None

    def test_none_required_raises(self):
        with pytest.raises(ValidationError, match="required"):
            validate_price(None, required=True)

    def test_valid_price(self):
        assert validate_price("30000") == Decimal("30000")


class TestValidateOrderParams:
    def test_market_order_valid(self):
        params = validate_order_params("BTCUSDT", "BUY", "MARKET", "0.001")
        assert params["order_type"] == "MARKET"
        assert params["price"] is None

    def test_limit_order_requires_price(self):
        with pytest.raises(ValidationError, match="required"):
            validate_order_params("BTCUSDT", "BUY", "LIMIT", "0.001", price=None)

    def test_limit_order_valid(self):
        params = validate_order_params("BTCUSDT", "SELL", "LIMIT", "0.001", price="30000")
        assert params["price"] == Decimal("30000")


# ── OrderService tests ────────────────────────────────────────────────────────

def _mock_response(order_type="MARKET", status="FILLED"):
    return {
        "orderId":        12345,
        "symbol":         "BTCUSDT",
        "side":           "BUY",
        "type":           order_type,
        "status":         status,
        "origQty":        "0.001",
        "executedQty":    "0.001" if status == "FILLED" else "0.000",
        "avgPrice":       "65000.00" if status == "FILLED" else "0",
        "clientOrderId":  "test_order",
    }


class TestOrderService:
    def _make_service(self, response: dict) -> OrderService:
        mock_client = MagicMock()
        mock_client.new_order.return_value = response
        return OrderService(client=mock_client)

    def test_place_market_order(self):
        svc    = self._make_service(_mock_response("MARKET", "FILLED"))
        result = svc.place_market("BTCUSDT", "BUY", Decimal("0.001"))
        assert result.order_id == 12345
        assert result.status == "FILLED"
        assert result.executed_qty == Decimal("0.001")

    def test_place_limit_order(self):
        svc    = self._make_service(_mock_response("LIMIT", "NEW"))
        result = svc.place_limit("BTCUSDT", "BUY", Decimal("0.001"), Decimal("65000"))
        assert result.status == "NEW"

    def test_api_error_propagates(self):
        mock_client = MagicMock()
        mock_client.new_order.side_effect = APIError("Invalid symbol", status_code=400, error_code=-1121)
        svc = OrderService(client=mock_client)
        with pytest.raises(APIError, match="Invalid symbol"):
            svc.place_market("BADPAIR", "BUY", Decimal("0.001"))

    def test_dispatch_via_place(self):
        svc    = self._make_service(_mock_response("MARKET", "FILLED"))
        params = validate_order_params("BTCUSDT", "BUY", "MARKET", "0.001")
        result = svc.place(params)
        assert isinstance(result, OrderResult)
