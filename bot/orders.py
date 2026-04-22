"""
Order placement layer.

Translates validated Python objects → Binance API params → normalised OrderResult.
No CLI, no validation, no HTTP details here — single responsibility.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from bot.client import BinanceClient
from bot.exceptions import APIError

logger = logging.getLogger(__name__)


# ── Response model ────────────────────────────────────────────────────────────

@dataclass
class OrderResult:
    """Normalised view of a Binance order response."""

    order_id:     int
    symbol:       str
    side:         str
    order_type:   str
    status:       str
    orig_qty:     Decimal
    executed_qty: Decimal
    avg_price:    Decimal
    client_order_id: str
    raw:          dict = field(repr=False)

    @classmethod
    def from_response(cls, data: dict) -> "OrderResult":
        return cls(
            order_id        = data["orderId"],
            symbol          = data["symbol"],
            side            = data["side"],
            order_type      = data["type"],
            status          = data["status"],
            orig_qty        = Decimal(data.get("origQty",      "0")),
            executed_qty    = Decimal(data.get("executedQty",  "0")),
            avg_price       = Decimal(data.get("avgPrice",     "0")),
            client_order_id = data.get("clientOrderId", ""),
            raw             = data,
        )

    def summary_lines(self) -> list[str]:
        lines = [
            f"  Order ID   : {self.order_id}",
            f"  Symbol     : {self.symbol}",
            f"  Side       : {self.side}",
            f"  Type       : {self.order_type}",
            f"  Status     : {self.status}",
            f"  Quantity   : {self.orig_qty}",
            f"  Executed   : {self.executed_qty}",
        ]
        if self.avg_price:
            lines.append(f"  Avg Price  : {self.avg_price}")
        return lines


# ── Order service ─────────────────────────────────────────────────────────────

class OrderService:
    """Facade that maps high-level order intents to Binance API calls."""

    def __init__(self, client: BinanceClient | None = None) -> None:
        self._client = client or BinanceClient()

    def _log_and_place(self, label: str, params: dict[str, Any]) -> OrderResult:
        logger.info(
            "Placing %s order",
            label,
            extra={f"ctx_{k}": v for k, v in params.items()},
        )
        try:
            response = self._client.new_order(**params)
        except APIError as exc:
            logger.error(
                "API error placing %s order — code=%s msg=%s",
                label, exc.error_code, exc,
            )
            raise
        result = OrderResult.from_response(response)
        logger.info(
            "Order accepted — id=%s status=%s executedQty=%s avgPrice=%s",
            result.order_id, result.status, result.executed_qty, result.avg_price,
        )
        return result

    def place_market(self, symbol: str, side: str, quantity: Decimal) -> OrderResult:
        params = dict(symbol=symbol, side=side, type="MARKET", quantity=str(quantity))
        return self._log_and_place("MARKET", params)

    def place_limit(
        self, symbol: str, side: str, quantity: Decimal, price: Decimal
    ) -> OrderResult:
        params = dict(
            symbol      = symbol,
            side        = side,
            type        = "LIMIT",
            quantity    = str(quantity),
            price       = str(price),
            timeInForce = "GTC",
        )
        return self._log_and_place("LIMIT", params)

    def place_stop_market(
        self, symbol: str, side: str, quantity: Decimal, stop_price: Decimal
    ) -> OrderResult:
        """BONUS: stop-market order — triggers a market order when stopPrice is hit."""
        params = dict(
            symbol     = symbol,
            side       = side,
            type       = "STOP_MARKET",
            quantity   = str(quantity),
            stopPrice  = str(stop_price),
        )
        return self._log_and_place("STOP_MARKET", params)

    def place(self, validated_params: dict) -> OrderResult:
        """
        Dispatch to the correct placement method based on order_type.
        Accepts the dict returned by validators.validate_order_params().
        """
        ot  = validated_params["order_type"]
        sym = validated_params["symbol"]
        sd  = validated_params["side"]
        qty = validated_params["quantity"]

        if ot == "MARKET":
            return self.place_market(sym, sd, qty)
        elif ot == "LIMIT":
            return self.place_limit(sym, sd, qty, validated_params["price"])
        elif ot == "STOP_MARKET":
            return self.place_stop_market(sym, sd, qty, validated_params["stop_price"])
        else:
            raise ValueError(f"Unsupported order type: {ot}")
