# Binance Futures Testnet Trading Bot

A small but production-structured Python CLI application for placing orders on the Binance USDT-M Futures Testnet.

This project was built around the application task requirements:
- place `MARKET` and `LIMIT` orders on Binance Futures Testnet
- support both `BUY` and `SELL`
- validate CLI input cleanly
- print a clear request summary and response summary
- separate CLI, validation, order, and API client responsibilities
- log requests, responses, and errors to file
- handle invalid input, API failures, and network exceptions

The project also includes extra features beyond the minimum:
- `STOP_MARKET` support
- `STOP_LIMIT` support
- `account-info` command
- `open-orders` command
- `order-status` command
- automatic order refresh after placement so market orders show a more accurate final snapshot when possible

## Submission Contents

This repository includes:
- source code
- `README.md`
- `requirements.txt`
- real log artifacts from successful testnet orders:
  - [logs/market_order_example.log](/d:/trading_bot/logs/market_order_example.log:1)
  - [logs/limit_order_example.log](/d:/trading_bot/logs/limit_order_example.log:1)

The captured example orders are:
- Market order: `BTCUSDT BUY MARKET 0.001`, order id `13125486369`
- Limit order: `BTCUSDT SELL LIMIT 0.001 @ 200000`, order id `13125486417`

## Features

| Area | Status |
|---|---|
| MARKET orders | Done |
| LIMIT orders | Done |
| BUY and SELL support | Done |
| CLI built with Click | Done |
| Input validation | Done |
| Structured logging to file and console | Done |
| API and network error handling | Done |
| Clean project layering | Done |
| Bonus: STOP_MARKET | Done |
| Bonus: STOP_LIMIT | Done |
| Extra: account info, open orders, order status | Done |

## Project Structure

```text
trading_bot/
|-- bot/
|   |-- __init__.py
|   |-- client.py
|   |-- logging_config.py
|   |-- orders.py
|   |-- validators.py
|-- logs/
|   |-- trading_bot.log
|   |-- market_order_example.log
|   |-- limit_order_example.log
|-- tests/
|   |-- __init__.py
|   |-- test_trading_bot.py
|-- .gitignore
|-- cli.py
|-- README.md
|-- requirements.txt
```

## Tech Stack

- Python 3.x
- `requests` for direct Binance REST calls
- `click` for CLI
- `python-dotenv` for environment loading
- `pytest` for the optional local test suite

## Binance Testnet Setup

1. Visit `https://testnet.binancefuture.com`
2. Sign in with GitHub
3. Generate a Binance Futures Testnet API key and secret
4. Keep the credentials ready for `.env`

This project is hardcoded to the Binance Futures Testnet base URL:

```text
https://testnet.binancefuture.com
```

## Local Setup

### 1. Clone the repository

```bash
git clone <your-public-repo-url>
cd trading_bot
```

### 2. Create and activate a virtual environment

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\activate
```

Linux / macOS:

```bash
python -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure credentials

Create a `.env` file in the project root with:

```env
BINANCE_API_KEY=your_testnet_api_key_here
BINANCE_API_SECRET=your_testnet_api_secret_here
```

## How to Start the Application

This is a CLI application, so there is no long-running server to boot.

You run commands directly with:

```bash
python cli.py <command> [options]
```

To see the top-level help:

```bash
python cli.py --help
```

To see command-specific help:

```bash
python cli.py place-order --help
python cli.py order-status --help
```

## Available Commands

### `account-info`

Shows USDT-M futures account balances and trading availability.

```bash
python cli.py account-info
```

Raw JSON:

```bash
python cli.py account-info --json-output
```

### `open-orders`

Shows all currently open futures orders.

```bash
python cli.py open-orders
```

Filter by symbol:

```bash
python cli.py open-orders --symbol BTCUSDT
```

Raw JSON:

```bash
python cli.py open-orders --json-output
```

### `order-status`

Fetches the latest snapshot for a specific order.

```bash
python cli.py order-status --symbol BTCUSDT --order-id 13125486417
```

Raw JSON:

```bash
python cli.py order-status --symbol BTCUSDT --order-id 13125486417 --json-output
```

### `place-order`

Places a new order on Binance Futures Testnet.

Common flags:
- `--symbol`
- `--side`
- `--type`
- `--quantity`
- `--price`
- `--stop-price`
- `--time-in-force`
- `--json-output`

## Order Examples

### Market order

```bash
python cli.py place-order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

### Limit order

```bash
python cli.py place-order --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 200000
```

### Stop market order

```bash
python cli.py place-order --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.001 --stop-price 100000
```

### Stop limit order

Example: trigger the order when price reaches `100000`, then place a limit order at `99500`.

```bash
python cli.py place-order --symbol BTCUSDT --side SELL --type STOP_LIMIT --quantity 0.001 --price 99500 --stop-price 100000
```

### Raw response output

```bash
python cli.py place-order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --json-output
```

## Example CLI Output

### Successful market order

```text
----------------------------------------------------
  ORDER REQUEST SUMMARY
----------------------------------------------------
  Symbol      : BTCUSDT
  Side        : BUY
  Type        : MARKET
  Quantity    : 0.001
----------------------------------------------------

----------------------------------------------------
  ORDER RESPONSE
----------------------------------------------------
----------------------------------------------------
  Order ID      : 13125486369
  Client OID    : lZGkhR66bRvi9cchMN9DCO
  Symbol        : BTCUSDT
  Side          : BUY
  Type          : MARKET
  Status        : FILLED
  Quantity      : 0.0010
  Executed Qty  : 0.0010
  Avg Price     : 80799.700000
----------------------------------------------------

OK  Order placed successfully!
```

### Successful limit order

```text
----------------------------------------------------
  ORDER REQUEST SUMMARY
----------------------------------------------------
  Symbol      : BTCUSDT
  Side        : SELL
  Type        : LIMIT
  Quantity    : 0.001
  Price       : 200000.0
  TimeInForce : GTC
----------------------------------------------------

----------------------------------------------------
  ORDER RESPONSE
----------------------------------------------------
----------------------------------------------------
  Order ID      : 13125486417
  Client OID    : IIZnkL4a90VWJ3tyeBkIUr
  Symbol        : BTCUSDT
  Side          : SELL
  Type          : LIMIT
  Status        : NEW
  Quantity      : 0.0010
  Executed Qty  : 0.0000
  Avg Price     : 0.00
  Limit Price   : 200000.00
----------------------------------------------------

OK  Order placed successfully!
```

## Logging

The application writes logs to:

- [logs/trading_bot.log](/d:/trading_bot/logs/trading_bot.log:1)

Dedicated submission examples:

- [logs/market_order_example.log](/d:/trading_bot/logs/market_order_example.log:1)
- [logs/limit_order_example.log](/d:/trading_bot/logs/limit_order_example.log:1)

Logging behavior:
- `DEBUG` goes to the rotating file handler
- `INFO` goes to file and console
- `ERROR` goes to file and console

What gets logged:
- CLI request intent
- order placement summaries
- request payload metadata
- raw API response payloads
- API error payloads
- network failures
- unexpected exceptions with traceback

Current log configuration:
- file: `logs/trading_bot.log`
- max size: `5 MB`
- backups: `3`
- submission sample logs `logs/market_order_example.log` and `logs/limit_order_example.log` are intended to be committed

## Validation Rules

The CLI and validator layer enforce:
- symbol must be alphanumeric
- side must be `BUY` or `SELL`
- order type must be one of `MARKET`, `LIMIT`, `STOP_MARKET`, `STOP_LIMIT`
- quantity must be positive
- price is required for `LIMIT` and `STOP_LIMIT`
- stop price is required for `STOP_MARKET` and `STOP_LIMIT`
- market orders reject explicit price

## Error Handling

The app handles:
- missing credentials
- invalid symbol / quantity / side / type
- missing required `price` or `stop-price`
- Binance API errors such as invalid symbol
- connection failures / timeouts
- unexpected runtime exceptions

Exit codes:

| Scenario | Exit code |
|---|---|
| Missing credentials | `1` |
| Validation or usage error | `2` |
| Binance API error | `3` |
| Unexpected or network error | `4` |

## Architecture Notes

### `cli.py`

Owns:
- command definitions
- command-line options
- human-readable console output
- high-level exception handling

### `bot/validators.py`

Owns:
- input normalization
- semantic validation
- clear validation errors

### `bot/orders.py`

Owns:
- order payload construction
- per-order-type orchestration
- normalized order result objects
- post-placement refresh lookup

### `bot/client.py`

Owns:
- Binance REST communication
- HMAC signing
- session configuration and retries
- server time synchronization
- response parsing
- API error translation

### `bot/logging_config.py`

Owns:
- rotating file logger
- console logger
- formatter setup

## Testing

Automated tests are included as an extra quality measure beyond the task requirements.

Run the test suite with:

```bash
python -m pytest tests -q
```

Current result:

```text
46 passed
```

The tests cover:
- validation rules
- REST client behavior
- order helper behavior
- CLI behavior
- logging setup

## Assumptions

- This project targets Binance Futures Testnet only, not mainnet.
- Only the USDT-M futures API family is used.
- The application places orders but does not manage positions, leverage, liquidation, or PnL workflows.
- Quantity and price precision are passed through as provided; Binance is the final source of truth for symbol filters such as lot size and tick size.
- For market orders, the bot performs a follow-up order fetch so the displayed status is more likely to show the final fill result instead of the initial acknowledgement.
- The sample limit order in the submission logs was intentionally placed far from market price so it would remain open and produce a clean `LIMIT` example.

## Requirements

Runtime dependencies in [requirements.txt](/d:/trading_bot/requirements.txt:1):

```text
requests>=2.31.0
urllib3>=2.0.0
click>=8.1.0
python-dotenv>=1.0.0
pytest>=7.4.0
```

Development note:
- `pytest` is included in `requirements.txt` so reviewers can run the optional test suite directly after setup

## Final Notes

If you are reviewing this for the application task, the quickest way to verify the project is:

1. Create `.env` with Binance Futures Testnet credentials.
2. Install dependencies from `requirements.txt`.
3. Run `python cli.py account-info`.
4. Run a market order example.
5. Run a limit order example.
6. Inspect the generated logs in `logs/`.

That flow exercises the required correctness, validation, CLI output, logging, and overall structure.
