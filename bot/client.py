"""
Low-level Binance Futures Testnet REST client.

Handles:
  - HMAC-SHA256 request signing
  - Server-time synchronisation (timestamp offset)
  - Automatic retry on transient network errors
  - Structured logging of every request, response, and error
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger("trading_bot.client")

TESTNET_BASE_URL = "https://testnet.binancefuture.com"
_DEFAULT_RECV_WINDOW = 5_000  # ms
_MAX_RETRIES = 3
_BACKOFF_FACTOR = 0.5


class BinanceAPIError(Exception):
    """Raised when the Binance API returns a non-2xx response or an error payload."""

    def __init__(self, code: int, message: str, http_status: int = 0) -> None:
        self.code = code
        self.message = message
        self.http_status = http_status
        super().__init__(f"Binance API error {code}: {message}")


class BinanceFuturesClient:
    """
    Thin wrapper around the Binance USDT-M Futures Testnet REST API.

    Parameters
    ----------
    api_key:     Your Testnet API key.
    api_secret:  Your Testnet API secret.
    base_url:    Override the default testnet URL (useful for tests).
    recv_window: Server tolerance window in milliseconds (default 5,000).
    """

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        base_url: str = TESTNET_BASE_URL,
        recv_window: int = _DEFAULT_RECV_WINDOW,
    ) -> None:
        if not api_key or not api_secret:
            raise ValueError("api_key and api_secret must not be empty.")

        self.api_key = api_key
        self._api_secret = api_secret.encode()
        self.base_url = base_url.rstrip("/")
        self.recv_window = recv_window
        self._time_offset: int = 0

        self._session = self._build_session()
        self._sync_server_time()

    # Internal helpers

    @staticmethod
    def _build_session() -> requests.Session:
        session = requests.Session()
        retry = Retry(
            total=_MAX_RETRIES,
            backoff_factor=_BACKOFF_FACTOR,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET", "POST", "DELETE"],
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    def _sync_server_time(self) -> None:
        """Fetch server time and compute clock offset to avoid timestamp errors."""
        try:
            local_before = int(time.time() * 1_000)
            resp = self._session.get(f"{self.base_url}/fapi/v1/time", timeout=10)
            resp.raise_for_status()
            server_time: int = resp.json()["serverTime"]
            local_after = int(time.time() * 1_000)
            local_mid = (local_before + local_after) // 2
            self._time_offset = server_time - local_mid
            logger.debug("Server time synced - offset: %d ms", self._time_offset)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not sync server time: %s - using local clock.", exc)

    def _timestamp(self) -> int:
        return int(time.time() * 1_000) + self._time_offset

    def _sign(self, params: Dict[str, Any]) -> str:
        query = urlencode(params)
        return hmac.new(self._api_secret, query.encode(), hashlib.sha256).hexdigest()

    def _signed_params(self, extra: Dict[str, Any]) -> Dict[str, Any]:
        params = {
            "timestamp": self._timestamp(),
            "recvWindow": self.recv_window,
            **extra,
        }
        params["signature"] = self._sign(params)
        return params

    @property
    def _auth_headers(self) -> Dict[str, str]:
        return {"X-MBX-APIKEY": self.api_key}

    # Public API methods

    def get_account_info(self) -> Dict[str, Any]:
        """Return USDT-M futures account information."""
        return self._get("/fapi/v2/account", signed=True)

    def get_exchange_info(self) -> Dict[str, Any]:
        """Return exchange information (symbol rules, filters)."""
        return self._get("/fapi/v1/exchangeInfo", signed=False)

    def place_order(self, **kwargs: Any) -> Dict[str, Any]:
        """
        Place a new futures order.

        Accepted kwargs: symbol, side, type, quantity, price,
                         stopPrice, timeInForce, reduceOnly, newClientOrderId ...
        """
        logger.info(
            "Placing order - symbol=%s side=%s type=%s qty=%s price=%s",
            kwargs.get("symbol"),
            kwargs.get("side"),
            kwargs.get("type"),
            kwargs.get("quantity"),
            kwargs.get("price", "N/A"),
        )
        logger.debug("Full order params: %s", kwargs)
        response = self._post("/fapi/v1/order", payload=kwargs, signed=True)
        logger.debug("Order response: %s", response)
        return response

    def cancel_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Cancel an open order."""
        logger.info("Cancelling order - symbol=%s orderId=%d", symbol, order_id)
        return self._delete(
            "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
            signed=True,
        )

    def get_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Return the latest snapshot for a single order."""
        return self._get(
            "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
            signed=True,
        )

    def get_open_orders(self, symbol: Optional[str] = None) -> list:
        """Return all open orders, optionally filtered by symbol."""
        params = {}
        if symbol:
            params["symbol"] = symbol
        return self._get("/fapi/v1/openOrders", params=params, signed=True)

    # HTTP primitives

    def _get(
        self,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        signed: bool = False,
    ) -> Any:
        p = self._signed_params(params or {}) if signed else (params or {})
        url = self.base_url + path
        logger.debug("GET %s params=%s", url, {k: v for k, v in p.items() if k != "signature"})
        try:
            resp = self._session.get(
                url, params=p, headers=self._auth_headers if signed else {}, timeout=15
            )
        except requests.RequestException as exc:
            logger.error("Network error on GET %s: %s", path, exc)
            raise
        return self._handle_response(resp)

    def _post(
        self,
        path: str,
        payload: Optional[Dict[str, Any]] = None,
        signed: bool = False,
    ) -> Any:
        p = self._signed_params(payload or {}) if signed else (payload or {})
        url = self.base_url + path
        logger.debug("POST %s body=%s", url, {k: v for k, v in p.items() if k != "signature"})
        try:
            resp = self._session.post(
                url, data=p, headers=self._auth_headers, timeout=15
            )
        except requests.RequestException as exc:
            logger.error("Network error on POST %s: %s", path, exc)
            raise
        return self._handle_response(resp)

    def _delete(
        self,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        signed: bool = False,
    ) -> Any:
        p = self._signed_params(params or {}) if signed else (params or {})
        url = self.base_url + path
        logger.debug(
            "DELETE %s params=%s", url, {k: v for k, v in p.items() if k != "signature"}
        )
        try:
            resp = self._session.delete(
                url, params=p, headers=self._auth_headers, timeout=15
            )
        except requests.RequestException as exc:
            logger.error("Network error on DELETE %s: %s", path, exc)
            raise
        return self._handle_response(resp)

    @staticmethod
    def _handle_response(resp: requests.Response) -> Any:
        """Parse JSON and raise BinanceAPIError on error payloads."""
        try:
            data = resp.json()
        except ValueError:
            resp.raise_for_status()
            return {}

        if isinstance(data, dict) and "code" in data and data["code"] != 200:
            err_code = data.get("code", -1)
            err_msg = data.get("msg", "Unknown error")
            logger.error(
                "Binance API error - HTTP %d | code=%s | msg=%s",
                resp.status_code,
                err_code,
                err_msg,
            )
            raise BinanceAPIError(err_code, err_msg, resp.status_code)

        if not resp.ok:
            logger.error("HTTP error %d: %s", resp.status_code, resp.text[:200])
            resp.raise_for_status()

        return data
