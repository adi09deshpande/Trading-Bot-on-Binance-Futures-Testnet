"""
tests/test_trading_bot.py

Full test suite — no real API calls, everything is mocked.
Run with: python -m pytest tests/ -v
"""

from __future__ import annotations

import json
import logging
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

# ── Fixtures / helpers ─────────────────────────────────────────────────────────

def _order_payload(
    order_id=1,
    symbol="BTCUSDT",
    side="BUY",
    order_type="MARKET",
    status="FILLED",
    price="0",
    avg_price="97000.0",
    orig_qty="0.001",
    executed_qty="0.001",
    stop_price=None,
):
    d = {
        "orderId": order_id,
        "symbol": symbol,
        "side": side,
        "type": order_type,
        "status": status,
        "clientOrderId": f"test_{order_id}",
        "price": price,
        "avgPrice": avg_price,
        "origQty": orig_qty,
        "executedQty": executed_qty,
        "cumQty": executed_qty,
        "cumQuote": "97.0",
        "timeInForce": "GTC",
    }
    if stop_price:
        d["stopPrice"] = stop_price
    return d


# ══════════════════════════════════════════════════════════════════════════════
# validators
# ══════════════════════════════════════════════════════════════════════════════

class TestValidators:
    from bot.validators import (
        validate_symbol, validate_side, validate_order_type,
        validate_quantity, validate_price, validate_order_params, ValidationError,
    )

    def test_symbol_normalised(self):
        from bot.validators import validate_symbol
        assert validate_symbol("btcusdt") == "BTCUSDT"
        assert validate_symbol("  ETHUSDT  ") == "ETHUSDT"

    def test_symbol_invalid(self):
        from bot.validators import validate_symbol, ValidationError
        with pytest.raises(ValidationError):
            validate_symbol("BTC USDT")
        with pytest.raises(ValidationError):
            validate_symbol("")

    def test_side_normalised(self):
        from bot.validators import validate_side
        assert validate_side("buy") == "BUY"
        assert validate_side("SELL") == "SELL"

    def test_side_invalid(self):
        from bot.validators import validate_side, ValidationError
        with pytest.raises(ValidationError):
            validate_side("HOLD")

    def test_order_type_normalised(self):
        from bot.validators import validate_order_type
        assert validate_order_type("market") == "MARKET"
        assert validate_order_type("LIMIT") == "LIMIT"
        assert validate_order_type("stop_market") == "STOP_MARKET"
        assert validate_order_type("stop_limit") == "STOP_LIMIT"

    def test_order_type_invalid(self):
        from bot.validators import validate_order_type, ValidationError
        with pytest.raises(ValidationError):
            validate_order_type("OCO")

    def test_quantity_valid(self):
        from bot.validators import validate_quantity
        assert validate_quantity("0.001") == Decimal("0.001")
        assert validate_quantity(10) == Decimal("10")

    def test_quantity_invalid(self):
        from bot.validators import validate_quantity, ValidationError
        with pytest.raises(ValidationError):
            validate_quantity(-1)
        with pytest.raises(ValidationError):
            validate_quantity(0)
        with pytest.raises(ValidationError):
            validate_quantity("abc")

    def test_price_none_allowed(self):
        from bot.validators import validate_price
        assert validate_price(None) is None

    def test_price_invalid(self):
        from bot.validators import validate_price, ValidationError
        with pytest.raises(ValidationError):
            validate_price(-100)
        with pytest.raises(ValidationError):
            validate_price(0)

    def test_market_order_params(self):
        from bot.validators import validate_order_params
        p = validate_order_params("BTCUSDT", "BUY", "MARKET", 0.001)
        assert p["symbol"] == "BTCUSDT"
        assert p["side"] == "BUY"
        assert p["order_type"] == "MARKET"
        assert "price" not in p

    def test_limit_order_needs_price(self):
        from bot.validators import validate_order_params, ValidationError
        with pytest.raises(ValidationError, match="Price is required"):
            validate_order_params("BTCUSDT", "BUY", "LIMIT", 0.001)

    def test_market_order_rejects_price(self):
        from bot.validators import validate_order_params, ValidationError
        with pytest.raises(ValidationError, match="must NOT be set"):
            validate_order_params("BTCUSDT", "BUY", "MARKET", 0.001, price=97000)

    def test_stop_market_needs_stop_price(self):
        from bot.validators import validate_order_params, ValidationError
        with pytest.raises(ValidationError, match="stop_price is required"):
            validate_order_params("BTCUSDT", "BUY", "STOP_MARKET", 0.001)

    def test_stop_limit_needs_both_price_and_stop_price(self):
        from bot.validators import validate_order_params, ValidationError
        with pytest.raises(ValidationError, match="Price is required"):
            validate_order_params("BTCUSDT", "BUY", "STOP_LIMIT", 0.001, stop_price=90000)
        with pytest.raises(ValidationError, match="stop_price is required"):
            validate_order_params("BTCUSDT", "BUY", "STOP_LIMIT", 0.001, price=89500)


# ══════════════════════════════════════════════════════════════════════════════
# client
# ══════════════════════════════════════════════════════════════════════════════

class TestBinanceFuturesClient:
    def _make_client(self, post_data=None, get_data=None):
        """Build a client whose HTTP session is fully mocked."""
        with patch("bot.client.requests.Session") as MockSession:
            mock_session = MagicMock()
            MockSession.return_value = mock_session

            # server-time sync
            time_resp = MagicMock()
            time_resp.json.return_value = {"serverTime": 1_736_931_122_000}
            time_resp.raise_for_status = MagicMock()
            mock_session.get.return_value = time_resp

            if post_data is not None:
                post_resp = MagicMock()
                post_resp.ok = True
                post_resp.json.return_value = post_data
                mock_session.post.return_value = post_resp

            from bot.client import BinanceFuturesClient
            client = BinanceFuturesClient("key", "secret")
            client._session = mock_session  # keep mock in place after __init__
            return client, mock_session

    def test_place_order_returns_data(self):
        payload = _order_payload()
        client, mock_session = self._make_client()
        post_resp = MagicMock()
        post_resp.ok = True
        post_resp.json.return_value = payload
        mock_session.post.return_value = post_resp

        result = client.place_order(symbol="BTCUSDT", side="BUY", type="MARKET", quantity="0.001")
        assert result["orderId"] == 1
        assert result["status"] == "FILLED"

    def test_api_error_raises_binance_api_error(self):
        from bot.client import BinanceAPIError
        client, mock_session = self._make_client()
        err_resp = MagicMock()
        err_resp.ok = True
        err_resp.status_code = 400
        err_resp.json.return_value = {"code": -1121, "msg": "Invalid symbol."}
        mock_session.post.return_value = err_resp

        with pytest.raises(BinanceAPIError) as exc_info:
            client.place_order(symbol="INVALID", side="BUY", type="MARKET", quantity="0.001")
        assert exc_info.value.code == -1121

    def test_sign_includes_signature(self):
        client, _ = self._make_client()
        params = client._signed_params({"symbol": "BTCUSDT"})
        assert "signature" in params
        assert len(params["signature"]) == 64  # SHA-256 hex digest

    def test_get_order_returns_data(self):
        payload = _order_payload(order_id=7, status="FILLED")
        client, mock_session = self._make_client()
        get_resp = MagicMock()
        get_resp.ok = True
        get_resp.json.return_value = payload
        mock_session.get.return_value = get_resp

        result = client.get_order("BTCUSDT", 7)
        assert result["orderId"] == 7
        assert result["status"] == "FILLED"


# ══════════════════════════════════════════════════════════════════════════════
# orders
# ══════════════════════════════════════════════════════════════════════════════

class TestOrders:
    def _mock_client(self, response_data):
        c = MagicMock()
        c.place_order.return_value = response_data
        c.get_order.return_value = response_data
        return c

    def test_place_market_order(self):
        from bot.orders import place_market_order
        placement = _order_payload(order_id=10, status="NEW", avg_price="0", executed_qty="0.000")
        refreshed = _order_payload(order_id=10, status="FILLED", avg_price="97000.0", executed_qty="0.001")
        c = self._mock_client(placement)
        c.get_order.return_value = refreshed
        r = place_market_order(c, "BTCUSDT", "buy", 0.001)
        assert r.order_id == 10
        assert r.status == "FILLED"
        c.place_order.assert_called_once()
        c.get_order.assert_called_once_with(symbol="BTCUSDT", order_id=10)
        call_kwargs = c.place_order.call_args[1]
        assert call_kwargs["type"] == "MARKET"
        assert "price" not in call_kwargs

    def test_place_limit_order(self):
        from bot.orders import place_limit_order
        payload = _order_payload(order_id=20, order_type="LIMIT", status="NEW", price="99500", avg_price="0")
        c = self._mock_client(payload)
        r = place_limit_order(c, "BTCUSDT", "SELL", 0.001, 99500)
        assert r.order_id == 20
        assert r.status == "NEW"
        c.get_order.assert_called_once_with(symbol="BTCUSDT", order_id=20)
        call_kwargs = c.place_order.call_args[1]
        assert call_kwargs["type"] == "LIMIT"
        assert call_kwargs["price"] == "99500"
        assert call_kwargs["timeInForce"] == "GTC"

    def test_place_limit_order_custom_tif(self):
        from bot.orders import place_limit_order
        payload = _order_payload(order_id=21, order_type="LIMIT", status="NEW")
        c = self._mock_client(payload)
        place_limit_order(c, "BTCUSDT", "BUY", 0.001, 97000, time_in_force="IOC")
        call_kwargs = c.place_order.call_args[1]
        assert call_kwargs["timeInForce"] == "IOC"

    def test_place_stop_market_order(self):
        from bot.orders import place_stop_market_order
        payload = _order_payload(order_id=30, order_type="STOP_MARKET", status="NEW", stop_price="3100")
        c = self._mock_client(payload)
        r = place_stop_market_order(c, "ETHUSDT", "BUY", 0.01, 3100)
        assert r.order_id == 30
        c.get_order.assert_called_once_with(symbol="ETHUSDT", order_id=30)
        call_kwargs = c.place_order.call_args[1]
        assert call_kwargs["type"] == "STOP_MARKET"
        assert call_kwargs["stopPrice"] == "3100"

    def test_place_stop_limit_order(self):
        from bot.orders import place_stop_limit_order
        payload = _order_payload(
            order_id=31,
            symbol="ETHUSDT",
            order_type="STOP",
            status="NEW",
            price="3000",
            stop_price="3100",
        )
        c = self._mock_client(payload)
        r = place_stop_limit_order(c, "ETHUSDT", "SELL", 0.01, 3000, 3100)
        assert r.order_id == 31
        c.get_order.assert_called_once_with(symbol="ETHUSDT", order_id=31)
        call_kwargs = c.place_order.call_args[1]
        assert call_kwargs["type"] == "STOP"
        assert call_kwargs["price"] == "3000"
        assert call_kwargs["stopPrice"] == "3100"
        assert call_kwargs["timeInForce"] == "GTC"

    def test_order_refresh_failure_falls_back_to_placement_response(self):
        from bot.orders import place_market_order
        payload = _order_payload(order_id=11, status="NEW", avg_price="0", executed_qty="0.000")
        c = self._mock_client(payload)
        c.get_order.side_effect = RuntimeError("temporary lookup failure")

        r = place_market_order(c, "BTCUSDT", "BUY", 0.001)

        assert r.order_id == 11
        assert r.status == "NEW"

    def test_order_result_summary_contains_key_fields(self):
        from bot.orders import OrderResult
        r = OrderResult.from_response(_order_payload(order_id=99))
        summary = r.summary()
        assert "99" in summary
        assert "BTCUSDT" in summary
        assert "FILLED" in summary

    def test_market_order_validation_propagates(self):
        from bot.orders import place_market_order
        from bot.validators import ValidationError
        c = MagicMock()
        with pytest.raises(ValidationError):
            place_market_order(c, "BTCUSDT", "BUY", -1)

    def test_limit_order_validation_propagates(self):
        from bot.orders import place_limit_order
        from bot.validators import ValidationError
        c = MagicMock()
        with pytest.raises(ValidationError):
            place_limit_order(c, "BTCUSDT", "BUY", 0.001, price=None)


# ══════════════════════════════════════════════════════════════════════════════
# CLI
# ══════════════════════════════════════════════════════════════════════════════

class TestCLI:
    """Integration tests for the Click CLI using CliRunner."""

    def _runner(self):
        from cli import cli
        return CliRunner(), cli

    def _mock_orders_env(self, order_data):
        """Context manager that patches the client and sets fake env vars."""
        import os
        env = {"BINANCE_API_KEY": "fakekey", "BINANCE_API_SECRET": "fakesecret"}
        mock_client = MagicMock()
        mock_client.place_order.return_value = order_data
        return env, mock_client

    def test_help(self):
        runner, cli = self._runner()
        result = runner.invoke(cli, ["--help"])
        assert result.exit_code == 0
        assert "place-order" in result.output
        assert "order-status" in result.output

    def test_place_order_help(self):
        runner, cli = self._runner()
        result = runner.invoke(cli, ["place-order", "--help"])
        assert result.exit_code == 0
        assert "--symbol" in result.output
        assert "--side" in result.output

    def test_market_order_success(self):
        runner, cli = self._runner()
        payload = _order_payload(order_id=100, status="FILLED")
        env = {"BINANCE_API_KEY": "k", "BINANCE_API_SECRET": "s"}
        with patch("cli._get_client") as mock_get, \
             patch("cli.place_market_order") as mock_place:
            from bot.orders import OrderResult
            mock_place.return_value = OrderResult.from_response(payload)
            result = runner.invoke(cli, [
                "place-order", "--symbol", "BTCUSDT",
                "--side", "BUY", "--type", "MARKET", "--quantity", "0.001",
            ], env=env)
        assert "Order placed successfully" in result.output
        assert "100" in result.output

    def test_limit_order_success(self):
        runner, cli = self._runner()
        payload = _order_payload(order_id=200, order_type="LIMIT", status="NEW", price="99500")
        env = {"BINANCE_API_KEY": "k", "BINANCE_API_SECRET": "s"}
        with patch("cli._get_client"), \
             patch("cli.place_limit_order") as mock_place:
            from bot.orders import OrderResult
            mock_place.return_value = OrderResult.from_response(payload)
            result = runner.invoke(cli, [
                "place-order", "--symbol", "BTCUSDT", "--side", "SELL",
                "--type", "LIMIT", "--quantity", "0.001", "--price", "99500",
            ], env=env)
        assert "Order placed successfully" in result.output

    def test_limit_order_missing_price(self):
        runner, cli = self._runner()
        env = {"BINANCE_API_KEY": "k", "BINANCE_API_SECRET": "s"}
        with patch("cli._get_client"):
            result = runner.invoke(cli, [
                "place-order", "--symbol", "BTCUSDT", "--side", "BUY",
                "--type", "LIMIT", "--quantity", "0.001",
            ], env=env)
        assert "--price is required" in result.output
        assert result.exit_code != 0

    def test_stop_market_missing_stop_price(self):
        runner, cli = self._runner()
        env = {"BINANCE_API_KEY": "k", "BINANCE_API_SECRET": "s"}
        with patch("cli._get_client"):
            result = runner.invoke(cli, [
                "place-order", "--symbol", "BTCUSDT", "--side", "BUY",
                "--type", "STOP_MARKET", "--quantity", "0.001",
            ], env=env)
        assert "--stop-price is required" in result.output
        assert result.exit_code != 0

    def test_stop_limit_missing_price(self):
        runner, cli = self._runner()
        env = {"BINANCE_API_KEY": "k", "BINANCE_API_SECRET": "s"}
        with patch("cli._get_client"):
            result = runner.invoke(cli, [
                "place-order", "--symbol", "BTCUSDT", "--side", "BUY",
                "--type", "STOP_LIMIT", "--quantity", "0.001", "--stop-price", "90000",
            ], env=env)
        assert "--price is required for STOP_LIMIT orders." in result.output
        assert result.exit_code != 0

    def test_stop_limit_success(self):
        runner, cli = self._runner()
        payload = _order_payload(order_id=210, order_type="STOP", status="NEW", price="89500", stop_price="90000")
        env = {"BINANCE_API_KEY": "k", "BINANCE_API_SECRET": "s"}
        with patch("cli._get_client"), \
             patch("cli.place_stop_limit_order") as mock_place:
            from bot.orders import OrderResult
            mock_place.return_value = OrderResult.from_response(payload)
            result = runner.invoke(cli, [
                "place-order", "--symbol", "BTCUSDT", "--side", "SELL",
                "--type", "STOP_LIMIT", "--quantity", "0.001",
                "--price", "89500", "--stop-price", "90000",
            ], env=env)
        assert "Order placed successfully" in result.output

    def test_missing_credentials_exits(self):
        runner, cli = self._runner()
        result = runner.invoke(cli, [
            "place-order", "--symbol", "BTCUSDT", "--side", "BUY",
            "--type", "MARKET", "--quantity", "0.001",
        ], env={"BINANCE_API_KEY": "", "BINANCE_API_SECRET": ""})
        assert "BINANCE_API_KEY" in result.output
        assert result.exit_code == 1

    def test_binance_api_error_handled(self):
        runner, cli = self._runner()
        from bot.client import BinanceAPIError
        env = {"BINANCE_API_KEY": "k", "BINANCE_API_SECRET": "s"}
        with patch("cli._get_client"), \
             patch("cli.place_market_order", side_effect=BinanceAPIError(-1121, "Invalid symbol.", 400)):
            result = runner.invoke(cli, [
                "place-order", "--symbol", "INVALID", "--side", "BUY",
                "--type", "MARKET", "--quantity", "0.001",
            ], env=env)
        assert "Binance API error" in result.output
        assert result.exit_code == 3

    def test_json_output_flag(self):
        runner, cli = self._runner()
        payload = _order_payload(order_id=300)
        env = {"BINANCE_API_KEY": "k", "BINANCE_API_SECRET": "s"}
        with patch("cli._get_client"), \
             patch("cli.place_market_order") as mock_place:
            from bot.orders import OrderResult
            mock_place.return_value = OrderResult.from_response(payload)
            result = runner.invoke(cli, [
                "place-order", "--symbol", "BTCUSDT", "--side", "BUY",
                "--type", "MARKET", "--quantity", "0.001", "--json-output",
            ], env=env)
        # Output includes the request summary header then the JSON body;
        # extract just the JSON object that starts with '{'
        json_start = result.output.index("{")
        data = json.loads(result.output[json_start:])
        assert data["orderId"] == 300

    def test_account_info_command(self):
        runner, cli = self._runner()
        env = {"BINANCE_API_KEY": "k", "BINANCE_API_SECRET": "s"}
        with patch("cli._get_client") as mock_get:
            mock_get.return_value.get_account_info.return_value = {
                "totalWalletBalance": "10000.00",
                "totalUnrealizedProfit": "150.00",
                "totalMarginBalance": "10150.00",
                "availableBalance": "8000.00",
                "canTrade": True,
            }
            result = runner.invoke(cli, ["account-info"], env=env)
        assert "10000.00" in result.output
        assert result.exit_code == 0

    def test_open_orders_command_empty(self):
        runner, cli = self._runner()
        env = {"BINANCE_API_KEY": "k", "BINANCE_API_SECRET": "s"}
        with patch("cli._get_client") as mock_get:
            mock_get.return_value.get_open_orders.return_value = []
            result = runner.invoke(cli, ["open-orders", "--symbol", "BTCUSDT"], env=env)
        assert "No open orders" in result.output
        assert result.exit_code == 0

    def test_open_orders_lists_orders(self):
        runner, cli = self._runner()
        env = {"BINANCE_API_KEY": "k", "BINANCE_API_SECRET": "s"}
        with patch("cli._get_client") as mock_get:
            mock_get.return_value.get_open_orders.return_value = [
                {
                    "orderId": 555, "symbol": "BTCUSDT", "side": "SELL",
                    "type": "LIMIT", "origQty": "0.001", "price": "99500",
                    "status": "NEW",
                }
            ]
            result = runner.invoke(cli, ["open-orders"], env=env)
        assert "555" in result.output
        assert "BTCUSDT" in result.output

    def test_order_status_command(self):
        runner, cli = self._runner()
        env = {"BINANCE_API_KEY": "k", "BINANCE_API_SECRET": "s"}
        with patch("cli._get_client") as mock_get:
            mock_get.return_value.get_order.return_value = _order_payload(order_id=777, status="FILLED")
            result = runner.invoke(
                cli,
                ["order-status", "--symbol", "BTCUSDT", "--order-id", "777"],
                env=env,
            )
        assert "777" in result.output
        assert "FILLED" in result.output
        assert result.exit_code == 0

    def test_order_status_json_output(self):
        runner, cli = self._runner()
        env = {"BINANCE_API_KEY": "k", "BINANCE_API_SECRET": "s"}
        with patch("cli._get_client") as mock_get:
            mock_get.return_value.get_order.return_value = _order_payload(order_id=778, status="NEW")
            result = runner.invoke(
                cli,
                ["order-status", "--symbol", "BTCUSDT", "--order-id", "778", "--json-output"],
                env=env,
            )
        data = json.loads(result.output)
        assert data["orderId"] == 778
        assert data["status"] == "NEW"


# ══════════════════════════════════════════════════════════════════════════════
# logging
# ══════════════════════════════════════════════════════════════════════════════

class TestLogging:
    def test_logger_created(self, tmp_path):
        # Clear existing handlers to avoid pollution between test runs
        import logging
        log = logging.getLogger("trading_bot")
        log.handlers.clear()

        from bot.logging_config import setup_logging
        logger = setup_logging(log_dir=str(tmp_path))
        assert logger.name == "trading_bot"

    def test_file_created(self, tmp_path):
        import logging
        log = logging.getLogger("trading_bot")
        log.handlers.clear()

        from bot.logging_config import setup_logging
        setup_logging(log_dir=str(tmp_path))
        log.info("test message")

        log_file = tmp_path / "trading_bot.log"
        assert log_file.exists()
        assert "test message" in log_file.read_text()
