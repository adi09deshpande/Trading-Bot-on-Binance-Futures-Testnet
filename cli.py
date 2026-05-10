#!/usr/bin/env python3
"""
Command-line interface for the Binance Futures Testnet Trading Bot.

Usage examples:
  python cli.py place-order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
  python cli.py place-order --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 90000
  python cli.py place-order --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --stop-price 85000
  python cli.py place-order --symbol BTCUSDT --side SELL --type STOP_LIMIT --quantity 0.001 --price 84500 --stop-price 85000
  python cli.py account-info
  python cli.py open-orders --symbol BTCUSDT
  python cli.py order-status --symbol BTCUSDT --order-id 123456789
"""

from __future__ import annotations

import json
import logging
import os
import sys
from typing import Optional

import click
from dotenv import load_dotenv

from bot import (
    BinanceAPIError,
    BinanceFuturesClient,
    place_limit_order,
    place_market_order,
    place_stop_limit_order,
    place_stop_market_order,
    setup_logging,
)
from bot.validators import ValidationError

load_dotenv()
setup_logging(log_dir="logs")
logger = logging.getLogger("trading_bot.cli")


def _get_client() -> BinanceFuturesClient:
    api_key = os.getenv("BINANCE_API_KEY", "")
    api_secret = os.getenv("BINANCE_API_SECRET", "")
    if not api_key or not api_secret:
        click.secho(
            "ERROR: BINANCE_API_KEY and BINANCE_API_SECRET must be set "
            "(environment variables or .env file).",
            fg="red",
            err=True,
        )
        sys.exit(1)
    return BinanceFuturesClient(api_key=api_key, api_secret=api_secret)


def _print_section(title: str) -> None:
    divider = "-" * 52
    click.secho(f"\n{divider}", fg="cyan")
    click.secho(f"  {title}", fg="cyan", bold=True)
    click.secho(divider, fg="cyan")


@click.group()
@click.version_option("1.0.0", prog_name="trading-bot")
def cli() -> None:
    """Binance Futures Testnet Trading Bot."""


@cli.command("place-order")
@click.option("--symbol", "-s", required=True, help="Trading pair, e.g. BTCUSDT")
@click.option(
    "--side",
    required=True,
    type=click.Choice(["BUY", "SELL"], case_sensitive=False),
    help="Order side: BUY or SELL",
)
@click.option(
    "--type",
    "order_type",
    required=True,
    type=click.Choice(["MARKET", "LIMIT", "STOP_MARKET", "STOP_LIMIT"], case_sensitive=False),
    help="Order type",
)
@click.option(
    "--quantity",
    "-q",
    required=True,
    type=float,
    help="Order quantity (base asset units)",
)
@click.option(
    "--price",
    "-p",
    default=None,
    type=float,
    help="Limit price (required for LIMIT and STOP_LIMIT orders)",
)
@click.option(
    "--stop-price",
    default=None,
    type=float,
    help="Stop price (required for STOP_MARKET and STOP_LIMIT orders)",
)
@click.option(
    "--time-in-force",
    default="GTC",
    type=click.Choice(["GTC", "IOC", "FOK"], case_sensitive=False),
    help="Time-in-force for LIMIT and STOP_LIMIT orders (default: GTC)",
)
@click.option(
    "--json-output",
    is_flag=True,
    default=False,
    help="Print raw JSON response instead of formatted output",
)
def place_order(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: Optional[float],
    stop_price: Optional[float],
    time_in_force: str,
    json_output: bool,
) -> None:
    """Place a new futures order on Binance Testnet."""
    order_type = order_type.upper()
    side = side.upper()

    _print_section("ORDER REQUEST SUMMARY")
    click.echo(f"  Symbol      : {symbol.upper()}")
    click.echo(f"  Side        : {side}")
    click.echo(f"  Type        : {order_type}")
    click.echo(f"  Quantity    : {quantity}")
    if price is not None:
        click.echo(f"  Price       : {price}")
    if stop_price is not None:
        click.echo(f"  Stop Price  : {stop_price}")
    if order_type in {"LIMIT", "STOP_LIMIT"}:
        click.echo(f"  TimeInForce : {time_in_force}")
    click.secho("-" * 52, fg="cyan")

    logger.info(
        "CLI place-order - symbol=%s side=%s type=%s qty=%s price=%s stop_price=%s",
        symbol,
        side,
        order_type,
        quantity,
        price,
        stop_price,
    )

    try:
        client = _get_client()

        if order_type == "MARKET":
            result = place_market_order(client, symbol, side, quantity)
        elif order_type == "LIMIT":
            if price is None:
                raise click.UsageError("--price is required for LIMIT orders.")
            result = place_limit_order(
                client, symbol, side, quantity, price, time_in_force=time_in_force
            )
        elif order_type == "STOP_MARKET":
            if stop_price is None:
                raise click.UsageError("--stop-price is required for STOP_MARKET orders.")
            result = place_stop_market_order(client, symbol, side, quantity, stop_price)
        elif order_type == "STOP_LIMIT":
            if price is None:
                raise click.UsageError("--price is required for STOP_LIMIT orders.")
            if stop_price is None:
                raise click.UsageError("--stop-price is required for STOP_LIMIT orders.")
            result = place_stop_limit_order(
                client,
                symbol,
                side,
                quantity,
                price,
                stop_price,
                time_in_force=time_in_force,
            )
        else:
            raise click.UsageError(f"Unsupported order type: {order_type}")
    except click.UsageError as exc:
        click.secho(f"\nX  Validation error: {exc.format_message()}", fg="red")
        logger.error("Usage error: %s", exc.format_message())
        sys.exit(2)
    except (ValueError, ValidationError) as exc:
        click.secho(f"\nX  Validation error: {exc}", fg="red")
        logger.error("Validation error: %s", exc)
        sys.exit(2)
    except BinanceAPIError as exc:
        click.secho(f"\nX  Binance API error [{exc.code}]: {exc.message}", fg="red")
        logger.error("Binance API error: %s", exc)
        sys.exit(3)
    except Exception as exc:  # noqa: BLE001
        click.secho(f"\nX  Unexpected error: {exc}", fg="red")
        logger.exception("Unexpected error placing order: %s", exc)
        sys.exit(4)

    if json_output:
        click.echo(json.dumps(result.raw, indent=2))
    else:
        _print_section("ORDER RESPONSE")
        click.echo(result.summary())
        click.secho("\nOK  Order placed successfully!\n", fg="green", bold=True)

    logger.info(
        "Order placed successfully - orderId=%d status=%s",
        result.order_id,
        result.status,
    )


@cli.command("account-info")
@click.option("--json-output", is_flag=True, default=False, help="Print raw JSON")
def account_info(json_output: bool) -> None:
    """Display USDT-M futures account information."""
    try:
        client = _get_client()
        info = client.get_account_info()
    except BinanceAPIError as exc:
        click.secho(f"X  Binance API error [{exc.code}]: {exc.message}", fg="red")
        sys.exit(3)
    except Exception as exc:  # noqa: BLE001
        click.secho(f"X  Error: {exc}", fg="red")
        sys.exit(4)

    if json_output:
        click.echo(json.dumps(info, indent=2))
        return

    _print_section("ACCOUNT INFORMATION")
    click.echo(f"  Total Wallet Balance  : {info.get('totalWalletBalance', 'N/A')} USDT")
    click.echo(f"  Unrealised PnL        : {info.get('totalUnrealizedProfit', 'N/A')} USDT")
    click.echo(f"  Margin Balance        : {info.get('totalMarginBalance', 'N/A')} USDT")
    click.echo(f"  Available Balance     : {info.get('availableBalance', 'N/A')} USDT")
    click.echo(f"  Can Trade             : {info.get('canTrade', 'N/A')}")
    click.secho("-" * 52, fg="cyan")


@cli.command("open-orders")
@click.option("--symbol", "-s", default=None, help="Filter by symbol (optional)")
@click.option("--json-output", is_flag=True, default=False, help="Print raw JSON")
def open_orders(symbol: Optional[str], json_output: bool) -> None:
    """List all open futures orders."""
    try:
        client = _get_client()
        orders = client.get_open_orders(symbol=symbol)
    except BinanceAPIError as exc:
        click.secho(f"X  Binance API error [{exc.code}]: {exc.message}", fg="red")
        sys.exit(3)
    except Exception as exc:  # noqa: BLE001
        click.secho(f"X  Error: {exc}", fg="red")
        sys.exit(4)

    if json_output:
        click.echo(json.dumps(orders, indent=2))
        return

    title = f"OPEN ORDERS - {symbol.upper()}" if symbol else "OPEN ORDERS"
    _print_section(title)
    if not orders:
        click.echo("  No open orders found.")
    else:
        for order in orders:
            click.echo(
                f"  [{order['orderId']}]  {order['symbol']:<10}  {order['side']:<4}  "
                f"{order['type']:<12}  qty={order['origQty']}  price={order['price']}  "
                f"status={order['status']}"
            )
    click.secho("-" * 52, fg="cyan")


@cli.command("order-status")
@click.option("--symbol", "-s", required=True, help="Trading pair, e.g. BTCUSDT")
@click.option("--order-id", required=True, type=int, help="Binance order ID")
@click.option("--json-output", is_flag=True, default=False, help="Print raw JSON")
def order_status(symbol: str, order_id: int, json_output: bool) -> None:
    """Fetch the latest status for a specific futures order."""
    try:
        client = _get_client()
        order = client.get_order(symbol=symbol.upper(), order_id=order_id)
    except BinanceAPIError as exc:
        click.secho(f"X  Binance API error [{exc.code}]: {exc.message}", fg="red")
        sys.exit(3)
    except Exception as exc:  # noqa: BLE001
        click.secho(f"X  Error: {exc}", fg="red")
        sys.exit(4)

    if json_output:
        click.echo(json.dumps(order, indent=2))
        return

    _print_section(f"ORDER STATUS - {symbol.upper()} [{order_id}]")
    click.echo(f"  Order ID      : {order.get('orderId', 'N/A')}")
    click.echo(f"  Client OID    : {order.get('clientOrderId', 'N/A')}")
    click.echo(f"  Symbol        : {order.get('symbol', 'N/A')}")
    click.echo(f"  Side          : {order.get('side', 'N/A')}")
    click.echo(f"  Type          : {order.get('type', 'N/A')}")
    click.echo(f"  Status        : {order.get('status', 'N/A')}")
    click.echo(f"  Quantity      : {order.get('origQty', 'N/A')}")
    click.echo(f"  Executed Qty  : {order.get('executedQty', 'N/A')}")
    click.echo(f"  Avg Price     : {order.get('avgPrice', order.get('price', 'N/A'))}")
    if order.get("type") in {"LIMIT", "STOP", "STOP_LIMIT"}:
        click.echo(f"  Limit Price   : {order.get('price', 'N/A')}")
    if "stopPrice" in order:
        click.echo(f"  Stop Price    : {order.get('stopPrice', 'N/A')}")
    click.secho("-" * 52, fg="cyan")


if __name__ == "__main__":
    cli()
