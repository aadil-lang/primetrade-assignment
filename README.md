# trading_bot

> **A production-quality Python CLI bot for placing orders on the Binance USDT-M Futures Testnet.**

---

## Table of Contents

1. [Project Overview](#project-overview)
2. [Features](#features)
3. [Project Structure](#project-structure)
4. [Requirements](#requirements)
5. [Installation](#installation)
6. [Create `.env`](#create-env)
7. [How to Run](#how-to-run)
   - [Market Order](#market-order)
   - [Limit Order](#limit-order)
8. [Example CLI Commands](#example-cli-commands)
9. [Output](#output)
10. [Logging](#logging)
11. [Error Handling](#error-handling)
12. [Assumptions](#assumptions)
13. [Future Improvements](#future-improvements)

---

## Project Overview

`trading_bot` is a command-line trading interface for the **Binance USDT-M Futures Testnet**. It allows traders and developers to programmatically place `MARKET` and `LIMIT` futures orders directly from the terminal, with structured logging, descriptive error messages, and optional rich terminal output.

The project is built around clean architecture principles:

- **Business logic** lives entirely in the `bot/` package.
- **The CLI** (`cli.py`) only handles argument parsing and output formatting.
- **No business logic, no `print()` calls, and no `argparse`** ever appear in the core modules.

> ⚠️ **Testnet only.** This bot is configured for the Binance Futures Testnet and will not place real orders. Do not use production API keys with this configuration.

---

## Features

| Feature | Detail |
|---|---|
| **Market Orders** | Instantly execute BUY or SELL at the best available price |
| **Limit Orders** | Place resting orders at a specified price |
| **Input Validation** | All parameters are validated before any network request is made |
| **Structured Logging** | Every request and response is logged to both console and a rotating file |
| **Rich Terminal Output** | Coloured panels and tables when `rich` is installed; plain text fallback otherwise |
| **Typed Exceptions** | Custom exception hierarchy with descriptive messages and structured `detail` dicts |
| **Clean Architecture** | Business logic is fully decoupled from CLI concerns |
| **Testnet Safe** | Targets `testnet.binancefuture.com` — no real funds are ever at risk |

---

## Project Structure

```
trading_bot/
│
├── bot/                        Core business logic package
│   ├── __init__.py             Package descriptor
│   ├── client.py               Binance Futures client factory
│   ├── orders.py               OrderManager class (MARKET + LIMIT)
│   ├── validators.py           Pure input validation functions
│   ├── logging_config.py       Centralised rotating-file + console logging
│   └── exceptions.py           Custom exception hierarchy
│
├── logs/                       Runtime log files (auto-created, git-ignored)
│   └── trading_bot.log         Primary rotating log file
│
├── cli.py                      argparse CLI entry point
├── requirements.txt            Python dependencies
├── .env.example                Credential template — copy to .env
├── .gitignore
└── README.md
```

---

## Requirements

| Requirement | Version |
|---|---|
| Python | 3.11 or higher |
| python-binance | 1.0.19 |
| python-dotenv | 1.0.1 |
| rich *(optional)* | 13.0.0+ |

A **Binance Futures Testnet** account is required. Register and obtain API keys at:
**https://testnet.binancefuture.com/**

---

## Installation

### 1. Clone the repository

```bash
git clone <repository-url>
cd trading_bot
```

### 2. Create and activate a virtual environment

```bash
# Create
python -m venv .venv

# Activate — Windows (PowerShell)
.venv\Scripts\Activate.ps1

# Activate — Windows (CMD)
.venv\Scripts\activate.bat

# Activate — macOS / Linux
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

To install **without** Rich (plain-text output only):

```bash
pip install python-binance==1.0.19 python-dotenv==1.0.1
```

To install **with** Rich (coloured terminal output):

```bash
pip install -r requirements.txt   # rich>=13.0.0 is already listed
```

---

## Create `.env`

The bot reads credentials from a `.env` file in the project root.  
The file is **never committed to version control** (it is listed in `.gitignore`).

### Step 1 — Copy the template

```bash
# Windows
copy .env.example .env

# macOS / Linux
cp .env.example .env
```

### Step 2 — Add your Testnet credentials

Open `.env` in any text editor and replace the placeholder values:

```dotenv
# .env — Binance USDT-M Futures Testnet credentials
# Obtain keys from: https://testnet.binancefuture.com/

BINANCE_API_KEY=your_testnet_api_key_here
BINANCE_API_SECRET=your_testnet_api_secret_here

# Optional — override the log level (DEBUG | INFO | WARNING | ERROR)
# LOG_LEVEL=INFO
```

> 🔑 **Never share or commit your `.env` file.** It is already excluded by `.gitignore`.

### Environment variables reference

| Variable | Required | Default | Description |
|---|---|---|---|
| `BINANCE_API_KEY` | ✅ Yes | — | Testnet API key from binancefuture.com |
| `BINANCE_API_SECRET` | ✅ Yes | — | Testnet API secret |
| `LOG_LEVEL` | ❌ No | `INFO` | Log verbosity: `DEBUG`, `INFO`, `WARNING`, `ERROR` |

---

## How to Run

All commands are run from inside the `trading_bot/` directory.

```bash
cd trading_bot
```

The general syntax is:

```
python cli.py place --symbol SYMBOL --side SIDE --type TYPE --quantity QTY [--price PRICE]
```

| Argument | Required | Values | Description |
|---|---|---|---|
| `--symbol` | ✅ | e.g. `BTCUSDT` | Uppercase trading pair, must end with `USDT` |
| `--side` | ✅ | `BUY` \| `SELL` | Order direction |
| `--type` | ✅ | `MARKET` \| `LIMIT` | Order type |
| `--quantity` | ✅ | positive float | Number of contracts (base asset units) |
| `--price` | LIMIT only | positive float | Limit price in USDT — **required** for LIMIT, **omit** for MARKET |

---

### Market Order

A **MARKET** order executes immediately at the current best market price.  
Do **not** provide `--price` for market orders.

```bash
# Buy 0.001 BTC at market price
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

# Sell 0.5 ETH at market price
python cli.py place --symbol ETHUSDT --side SELL --type MARKET --quantity 0.5
```

---

### Limit Order

A **LIMIT** order rests in the order book until the market reaches your price,
or until it is cancelled. `--price` is **mandatory**.

```bash
# Buy 0.001 BTC if the price drops to 60,000 USDT
python cli.py place --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.001 --price 60000

# Sell 0.5 ETH when the price reaches 2,500 USDT
python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.5 --price 2500
```

---

## Example CLI Commands

```bash
# ── Market orders ────────────────────────────────────────────────────────────
python cli.py place --symbol BTCUSDT  --side BUY  --type MARKET --quantity 0.001
python cli.py place --symbol ETHUSDT  --side SELL --type MARKET --quantity 0.5
python cli.py place --symbol SOLUSDT  --side BUY  --type MARKET --quantity 2.0
python cli.py place --symbol BNBUSDT  --side SELL --type MARKET --quantity 1.0

# ── Limit orders ─────────────────────────────────────────────────────────────
python cli.py place --symbol BTCUSDT  --side BUY  --type LIMIT --quantity 0.001 --price 60000
python cli.py place --symbol ETHUSDT  --side SELL --type LIMIT --quantity 0.5   --price 2500
python cli.py place --symbol SOLUSDT  --side BUY  --type LIMIT --quantity 2.0   --price 130
python cli.py place --symbol BNBUSDT  --side SELL --type LIMIT --quantity 1.0   --price 550

# ── Help ─────────────────────────────────────────────────────────────────────
python cli.py --help
python cli.py place --help
python cli.py --version
```

---

## Output

### Successful Market Order

```
---------------------------------
Order Summary
---------------------------------
Symbol    : BTCUSDT
Side      : BUY
Type      : MARKET
Quantity  : 0.001

SUCCESS
---------------------------------
Order ID  : 123456789
Status    : FILLED
Exec. Qty : 0.001
Avg Price : 65432.10 USDT
---------------------------------
```

### Successful Limit Order

```
---------------------------------
Order Summary
---------------------------------
Symbol    : ETHUSDT
Side      : SELL
Type      : LIMIT
Quantity  : 0.5
Price     : 2,500.0000 USDT

SUCCESS
---------------------------------
Order ID  : 987654321
Status    : NEW
Exec. Qty : 0
Avg Price : 0 USDT
---------------------------------
```

> **Note on LIMIT order status:** A newly placed limit order will show `Status: NEW` and `Exec. Qty: 0` because it has not been matched yet. It will fill when the market reaches your price.

### Failed Order

```
---------------------------------
Order Summary
---------------------------------
Symbol    : btcusdt
Side      : BUY
Type      : MARKET
Quantity  : 0.001

FAILED  Validation error: Invalid symbol 'btcusdt'. Symbol must consist of
        uppercase letters/digits and end with 'USDT' (e.g. 'BTCUSDT', 'ETHUSDT').
```

> When `rich` is installed, `SUCCESS` is printed in **green**, `FAILED` in **red**, and the summary panels have coloured borders.

---

## Logging

All activity is logged **automatically** — no configuration required.

### Log destinations

| Destination | Format | Level | Location |
|---|---|---|---|
| **Console** (stderr) | Human-readable | `INFO` and above | Terminal |
| **Rotating file** | Human-readable | `INFO` and above | `logs/trading_bot.log` |

### Log format

```
2026-08-03 15:04:27 | INFO     | trading_bot.bot.orders | Placing MARKET order — symbol=BTCUSDT side=BUY quantity=0.001
2026-08-03 15:04:27 | INFO     | trading_bot.bot.orders | MARKET order placed — order_id=123456789 status=FILLED executed_qty=0.001 avg_price=65432.10
2026-08-03 15:04:27 | ERROR    | trading_bot.bot.orders | Binance API error -- code=-2019 message=Margin insufficient.
```

### Rotating file policy

| Setting | Value |
|---|---|
| Max file size | **2 MB** per file |
| Backup count | **5 files** kept |
| Total max history | ~12 MB |
| Encoding | UTF-8 |

When `logs/trading_bot.log` reaches 2 MB it is renamed to `trading_bot.log.1`, and a fresh log file is created. Files `.1` through `.5` are retained; older files are deleted automatically.

### Changing log verbosity

Set `LOG_LEVEL` in your `.env` file before running:

```dotenv
LOG_LEVEL=DEBUG    # See full API request params and response dicts
LOG_LEVEL=WARNING  # Only warnings and errors
```

---

## Error Handling

The bot uses a custom exception hierarchy. Every error is **logged before it propagates**, and the CLI converts each exception type into a user-friendly `FAILED` message with a non-zero exit code.

### Exception hierarchy

```
TradingBotException                   Root for all bot exceptions
│
├── ValidationException               Bad input — raised before any API call
│
├── BinanceConnectionException        Client init failure or network error
│
├── OrderPlacementException           Exchange rejected the order
│   ├── InsufficientBalanceException  Binance error code -2019 (low margin)
│   └── OrderNotFoundException        Binance error code -2013 (order not found)
│
└── ConfigurationException            Missing or malformed .env / config
```

### Error scenarios and responses

| Scenario | Exception | CLI output |
|---|---|---|
| Symbol in lowercase | `ValidationException` | `FAILED Validation error: Invalid symbol 'btcusdt'…` |
| Quantity is zero or negative | `ValidationException` | `FAILED Validation error: Quantity must be positive…` |
| `--price` omitted for LIMIT | `ValidationException` | `FAILED Validation error: A price is required for LIMIT orders.` |
| `--price` provided for MARKET | `ValidationException` | `FAILED Validation error: A price must not be specified for MARKET orders.` |
| Missing API key in `.env` | `BinanceConnectionException` | `FAILED Could not connect to Binance: …` |
| Network timeout | `BinanceConnectionException` | `FAILED Network error: Network error communicating with Binance…` |
| Insufficient margin | `InsufficientBalanceException` | `FAILED Insufficient balance: Insufficient margin to place order…` |
| Invalid symbol on exchange | `OrderPlacementException` | `FAILED Order failed: Binance API error [-1121]: Invalid symbol.` |

### Exit codes

| Code | Meaning |
|---|---|
| `0` | Order placed successfully |
| `1` | Any error (validation, network, API rejection) |
| `2` | Bad CLI arguments (argparse default) |

---

## Assumptions

The following assumptions were made during development:

1. **Testnet only.** The bot is explicitly configured for `testnet.binancefuture.com`. Using production keys would require changing the `testnet=True` flag in `client.py`.

2. **USDT-M Futures only.** All symbols are expected to end with `USDT`. COIN-M futures (e.g. `BTCUSD_PERP`) are not supported.

3. **Synchronous execution.** Orders are placed using the synchronous `binance.Client`, not the async variant. The bot waits for the exchange response before returning.

4. **Single order per invocation.** Each CLI call places exactly one order. Batch ordering or strategy execution is not in scope.

5. **No persistence.** Order IDs and history are not stored locally. The exchange holds all order records and can be queried via the Binance Futures web interface.

6. **Quantity precision.** The validator enforces a minimum quantity of `1e-8` and positive finite values. Exchange-specific lot size and step-size constraints (returned by `futures_exchange_info`) are not yet enforced client-side.

7. **Price precision.** The validator enforces positive finite values below `1,000,000,000 USDT`. Tick-size conformance (returned by `futures_exchange_info`) is not yet enforced client-side.

8. **`LOG_LEVEL` defaults to `INFO`.** This is intentional: `DEBUG` would expose full API response payloads which may be noisy in production use.

---

## Future Improvements

The following features are planned for future iterations:

### Order Management
- [ ] **Cancel order by ID** — `python cli.py cancel --symbol BTCUSDT --order-id 123456`
- [ ] **Cancel all open orders** — `python cli.py cancel-all --symbol BTCUSDT`
- [ ] **List open orders** — `python cli.py orders --symbol BTCUSDT`
- [ ] **Order history** — `python cli.py history --symbol BTCUSDT --limit 20`
- [ ] **Stop-market orders** — `--type STOP_MARKET` with `--stop-price`
- [ ] **Take-profit / stop-loss** — combined order placement in one command

### Exchange-Info Validation
- [ ] **Lot size validation** — enforce `minQty`, `maxQty`, and `stepSize` from `futures_exchange_info()`
- [ ] **Tick size validation** — enforce price precision from `PRICE_FILTER`
- [ ] **Symbol whitelist** — reject unknown symbols before sending to the exchange

### Account Management
- [ ] **Account balance command** — display available USDT margin
- [ ] **Open positions command** — display current futures positions and PnL

### Async Support
- [ ] **Async client** — migrate to `AsyncClient` for non-blocking order submission
- [ ] **WebSocket market data** — stream real-time price feeds for monitoring fills

### Configuration
- [ ] **Multiple environments** — support `.env.testnet`, `.env.prod` via `--env` flag
- [ ] **Config file support** — YAML/TOML config as an alternative to environment variables

### Testing
- [ ] **Unit tests** — `pytest` suite with mocked Binance responses for all modules
- [ ] **Integration tests** — end-to-end tests against the live Testnet
- [ ] **CI/CD pipeline** — GitHub Actions workflow for lint + test on push

### Developer Experience
- [ ] **`pyproject.toml`** — migrate from `requirements.txt` to a modern packaging setup
- [ ] **Pre-commit hooks** — `ruff`, `black`, `mypy` on every commit
- [ ] **Docker support** — `Dockerfile` for containerised deployment

---

## Quick Reference

```bash
# Setup (one-time)
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env          # then edit .env with your keys

# Place a market order
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

# Place a limit order
python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.5 --price 2500

# Check the logs
type logs\trading_bot.log       # Windows
cat logs/trading_bot.log        # macOS / Linux
```

---

## License

MIT License — see [LICENSE](LICENSE) for details.
