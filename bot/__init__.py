"""Binance Futures Testnet Trading Bot package."""

from .client import BinanceAPIError, BinanceFuturesClient
from .logging_config import setup_logging
from .orders import (
    OrderResult,
    place_limit_order,
    place_market_order,
    place_stop_limit_order,
    place_stop_market_order,
)

__all__ = [
    "BinanceFuturesClient",
    "BinanceAPIError",
    "place_market_order",
    "place_limit_order",
    "place_stop_limit_order",
    "place_stop_market_order",
    "OrderResult",
    "setup_logging",
]
