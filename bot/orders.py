"""
Order placement logic that sits between the CLI layer and the raw HTTP client.

Each public function:
  1. Validates inputs
  2. Builds the correct Binance API payload
  3. Calls the client
  4. Returns a normalised OrderResult dataclass
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Dict

from .client import BinanceFuturesClient
from .validators import validate_order_params

logger = logging.getLogger("trading_bot.orders")


@dataclass
class OrderResult:
    """Normalised representation of a Binance order response."""

    order_id: int
    client_order_id: str
    symbol: str
    side: str
    order_type: str
    status: str
    quantity: str
    executed_qty: str
    avg_price: str
    price: str
    raw: Dict[str, Any] = field(repr=False)

    @classmethod
    def from_response(cls, data: Dict[str, Any]) -> "OrderResult":
        return cls(
            order_id=data.get("orderId", 0),
            client_order_id=data.get("clientOrderId", ""),
            symbol=data.get("symbol", ""),
            side=data.get("side", ""),
            order_type=data.get("type", ""),
            status=data.get("status", ""),
            quantity=data.get("origQty", ""),
            executed_qty=data.get("executedQty", "0"),
            avg_price=data.get("avgPrice", data.get("price", "0")),
            price=data.get("price", "0"),
            raw=data,
        )

    def summary(self) -> str:
        lines = [
            "-" * 52,
            f"  Order ID      : {self.order_id}",
            f"  Client OID    : {self.client_order_id}",
            f"  Symbol        : {self.symbol}",
            f"  Side          : {self.side}",
            f"  Type          : {self.order_type}",
            f"  Status        : {self.status}",
            f"  Quantity      : {self.quantity}",
            f"  Executed Qty  : {self.executed_qty}",
            f"  Avg Price     : {self.avg_price}",
        ]
        if self.order_type in {"LIMIT", "STOP_LIMIT", "STOP"}:
            lines.append(f"  Limit Price   : {self.price}")
        lines.append("-" * 52)
        return "\n".join(lines)


def _refresh_order_snapshot(
    client: BinanceFuturesClient,
    placement_response: Dict[str, Any],
    fallback_symbol: str | None = None,
) -> Dict[str, Any]:
    """Fetch a fresh order snapshot after placement when possible."""
    order_id = placement_response.get("orderId")
    symbol = fallback_symbol or placement_response.get("symbol")

    if not order_id or not symbol:
        return placement_response

    try:
        return client.get_order(symbol=symbol, order_id=order_id)
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Could not refresh order snapshot for orderId=%s: %s",
            order_id,
            exc,
        )
        return placement_response


def place_market_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: str | float,
) -> OrderResult:
    """Place a MARKET order."""
    params = validate_order_params(symbol, side, "MARKET", quantity)
    logger.info(
        "Market order - %s %s qty=%s",
        params["side"],
        params["symbol"],
        params["quantity"],
    )
    payload = {
        "symbol": params["symbol"],
        "side": params["side"],
        "type": "MARKET",
        "quantity": str(params["quantity"]),
    }
    response = _refresh_order_snapshot(
        client,
        client.place_order(**payload),
        fallback_symbol=params["symbol"],
    )
    result = OrderResult.from_response(response)
    logger.info(
        "Market order placed - orderId=%d status=%s executedQty=%s avgPrice=%s",
        result.order_id,
        result.status,
        result.executed_qty,
        result.avg_price,
    )
    return result


def place_limit_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: str | float,
    price: str | float,
    time_in_force: str = "GTC",
) -> OrderResult:
    """Place a LIMIT order (GTC by default)."""
    params = validate_order_params(symbol, side, "LIMIT", quantity, price=price)
    logger.info(
        "Limit order - %s %s qty=%s price=%s tif=%s",
        params["side"],
        params["symbol"],
        params["quantity"],
        params["price"],
        time_in_force,
    )
    payload = {
        "symbol": params["symbol"],
        "side": params["side"],
        "type": "LIMIT",
        "quantity": str(params["quantity"]),
        "price": str(params["price"]),
        "timeInForce": time_in_force,
    }
    response = _refresh_order_snapshot(
        client,
        client.place_order(**payload),
        fallback_symbol=params["symbol"],
    )
    result = OrderResult.from_response(response)
    logger.info(
        "Limit order placed - orderId=%d status=%s price=%s",
        result.order_id,
        result.status,
        result.price,
    )
    return result


def place_stop_market_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: str | float,
    stop_price: str | float,
) -> OrderResult:
    """Place a STOP_MARKET order."""
    params = validate_order_params(
        symbol, side, "STOP_MARKET", quantity, stop_price=stop_price
    )
    logger.info(
        "Stop-Market order - %s %s qty=%s stopPrice=%s",
        params["side"],
        params["symbol"],
        params["quantity"],
        params["stop_price"],
    )
    payload = {
        "symbol": params["symbol"],
        "side": params["side"],
        "type": "STOP_MARKET",
        "quantity": str(params["quantity"]),
        "stopPrice": str(params["stop_price"]),
    }
    response = _refresh_order_snapshot(
        client,
        client.place_order(**payload),
        fallback_symbol=params["symbol"],
    )
    result = OrderResult.from_response(response)
    logger.info(
        "Stop-Market order placed - orderId=%d status=%s",
        result.order_id,
        result.status,
    )
    return result


def place_stop_limit_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: str | float,
    price: str | float,
    stop_price: str | float,
    time_in_force: str = "GTC",
) -> OrderResult:
    """Place a STOP_LIMIT order."""
    params = validate_order_params(
        symbol,
        side,
        "STOP_LIMIT",
        quantity,
        price=price,
        stop_price=stop_price,
    )
    logger.info(
        "Stop-Limit order - %s %s qty=%s price=%s stopPrice=%s tif=%s",
        params["side"],
        params["symbol"],
        params["quantity"],
        params["price"],
        params["stop_price"],
        time_in_force,
    )
    payload = {
        "symbol": params["symbol"],
        "side": params["side"],
        "type": "STOP",
        "quantity": str(params["quantity"]),
        "price": str(params["price"]),
        "stopPrice": str(params["stop_price"]),
        "timeInForce": time_in_force,
        "workingType": "CONTRACT_PRICE",
    }
    response = _refresh_order_snapshot(
        client,
        client.place_order(**payload),
        fallback_symbol=params["symbol"],
    )
    result = OrderResult.from_response(response)
    logger.info(
        "Stop-Limit order placed - orderId=%d status=%s price=%s stopPrice=%s",
        result.order_id,
        result.status,
        result.price,
        params["stop_price"],
    )
    return result
