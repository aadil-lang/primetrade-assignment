"""
cli.py
======
Command-line interface entry point for the Binance USDT-M Futures trading bot.

Responsibility
--------------
This module owns *only* three concerns:
1. Parsing CLI arguments with ``argparse``.
2. Delegating to the appropriate ``bot/`` business-logic function.
3. Rendering formatted output to the terminal and exiting with a status code.

It never contains business logic, never reads from the exchange directly, and
never calls ``logging`` -- that is all inside ``bot/``.

Supported subcommands
---------------------
place       Place a MARKET, LIMIT, or STOP_LIMIT order.

Usage
-----
    python cli.py place --symbol BTCUSDT --side BUY  --type MARKET --quantity 0.001
    python cli.py place --symbol ETHUSDT --side SELL --type LIMIT  --quantity 0.5 --price 2000.0
    python cli.py place --symbol ETHUSDT --side SELL --type STOP_LIMIT --quantity 0.5 --price 1900.0 --stop-price 1950.0

Exit codes
----------
0   Success.
1   Validation error, API error, or any other failure.
2   Bad CLI arguments (argparse default).

Output (plain-text fallback)
-----------------------------
    -------------------------
    Order Summary
    -------------------------
    Symbol   : BTCUSDT
    Side     : BUY
    Type     : MARKET
    Quantity : 0.001

    SUCCESS
    -------------------------
    Order ID  : 12345678
    Status    : FILLED
    Exec. Qty : 0.001
    Avg Price : 65000.00
    -------------------------

Rich output
-----------
If the ``rich`` package is installed, output is rendered with colours,
styled panels, and a table.  If it is not installed the module falls back
to identical plain-text output with no import error.
"""

from __future__ import annotations

import argparse
import contextlib
import sys
from typing import Any, Callable, Iterator

# ---------------------------------------------------------------------------
# Optional Rich import — graceful fallback to plain text
# ---------------------------------------------------------------------------

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    from rich import box
    _RICH_AVAILABLE = True
except ImportError:
    _RICH_AVAILABLE = False

# ---------------------------------------------------------------------------
# Local imports
# ---------------------------------------------------------------------------

from bot.logging_config import setup_logging, get_logger
from bot.client import get_futures_client
from bot.orders import OrderManager, OrderResult
from bot.exceptions import (
    TradingBotException,
    ValidationException,
    BinanceConnectionException,
    OrderPlacementException,
    InsufficientBalanceException,
)

# ---------------------------------------------------------------------------
# Module-level setup
# ---------------------------------------------------------------------------

# Logging must be initialised before any other bot module emits a record.
setup_logging()
logger = get_logger(__name__)

# Rich consoles (None when Rich is not installed)
_console: Any | None = Console() if _RICH_AVAILABLE else None
_err_console: Any | None = Console(stderr=True) if _RICH_AVAILABLE else None

# Separator used in plain-text mode
_SEP = "-" * 33


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    """
    Construct and return the fully configured top-level argument parser.

    Subcommands
    -----------
    place
        Place a MARKET, LIMIT, or STOP_LIMIT futures order.

    Returns:
        argparse.ArgumentParser: Ready-to-use parser.
    """
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description=(
            "Binance USDT-M Futures Testnet trading bot.\n\n"
            "Example:\n"
            "  python cli.py place --symbol BTCUSDT --side BUY "
            "--type MARKET --quantity 0.001\n"
            "  python cli.py place --symbol ETHUSDT --side SELL "
            "--type LIMIT  --quantity 0.5 --price 2000\n"
            "  python cli.py place --symbol ETHUSDT --side SELL "
            "--type STOP_LIMIT --quantity 0.5 --price 1900 --stop-price 1950"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s 1.0.0",
    )

    subparsers = parser.add_subparsers(
        dest="command",
        metavar="<command>",
        help="Available sub-commands (run `%(prog)s <command> --help` for details).",
    )

    _add_place_subparser(subparsers)

    return parser


def _add_place_subparser(
    subparsers: argparse._SubParsersAction,  # type: ignore[type-arg]
) -> None:
    """
    Register the ``place`` subcommand with its arguments.

    Arguments
    ---------
    --symbol    Trading pair, e.g. BTCUSDT.  Required.
    --side      BUY or SELL.  Required.
    --type        MARKET, LIMIT, or STOP_LIMIT.  Required.
    --quantity    Number of contracts.  Required.
    --price       Limit price in USDT.  Required for LIMIT and STOP_LIMIT orders.
    --stop-price  Trigger price in USDT. Required for STOP_LIMIT orders.

    Args:
        subparsers: The subparser group from the parent parser.
    """
    place_parser = subparsers.add_parser(
        "place",
        help="Place a MARKET, LIMIT, or STOP_LIMIT futures order.",
        description="Place a MARKET, LIMIT, or STOP_LIMIT order on Binance USDT-M Futures Testnet.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    place_parser.add_argument(
        "--symbol",
        required=True,
        metavar="SYMBOL",
        help=(
            "Trading pair in uppercase, e.g. BTCUSDT, ETHUSDT. "
            "Must end with USDT."
        ),
    )

    place_parser.add_argument(
        "--side",
        required=True,
        choices=["BUY", "SELL"],
        metavar="SIDE",
        help="Order direction: BUY or SELL.",
    )

    place_parser.add_argument(
        "--type",
        dest="order_type",
        required=True,
        choices=["MARKET", "LIMIT", "STOP_LIMIT"],
        metavar="TYPE",
        help="Order type: MARKET, LIMIT, or STOP_LIMIT.",
    )

    place_parser.add_argument(
        "--quantity",
        required=True,
        type=float,
        metavar="QTY",
        help="Number of contracts (base asset units). Must be positive.",
    )

    place_parser.add_argument(
        "--price",
        required=False,
        type=float,
        default=None,
        metavar="PRICE",
        help="Limit price in USDT. Required for LIMIT and STOP_LIMIT orders; omit for MARKET.",
    )

    place_parser.add_argument(
        "--stop-price",
        required=False,
        type=float,
        default=None,
        metavar="STOP_PRICE",
        help="Stop price in USDT. Required for STOP_LIMIT orders.",
    )


# ---------------------------------------------------------------------------
# Output helpers — Rich-aware, plain-text fallback
# ---------------------------------------------------------------------------

def _print_order_summary(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: float | None,
    stop_price: float | None,
) -> None:
    """
    Print a pre-execution order summary panel to stdout.

    Uses Rich formatting when available; falls back to plain text otherwise.

    Args:
        symbol:     Trading pair.
        side:       ``"BUY"`` or ``"SELL"``.
        order_type: ``"MARKET"``, ``"LIMIT"``, or ``"STOP_LIMIT"``.
        quantity:   Contract quantity.
        price:      Limit price (``None`` for MARKET).
        stop_price: Stop price (``None`` unless STOP_LIMIT).
    """
    rows = [
        ("Symbol",   symbol),
        ("Side",     side),
        ("Type",     order_type),
        ("Quantity", str(quantity)),
    ]
    if price is not None:
        rows.append(("Price", f"{price:,.4f} USDT"))
    if stop_price is not None:
        rows.append(("Stop Price", f"{stop_price:,.4f} USDT"))

    if _RICH_AVAILABLE and _console is not None:
        table = Table(box=box.SIMPLE, show_header=False, padding=(0, 1))
        table.add_column(style="bold cyan",  no_wrap=True)
        table.add_column(style="bold white", no_wrap=True)
        for label, value in rows:
            table.add_row(label, value)
        _console.print(
            Panel(table, title="[bold yellow]Order Summary[/bold yellow]", border_style="yellow"),
            "",
        )
    else:
        print(_SEP)
        print("Order Summary")
        print(_SEP)
        for label, value in rows:
            print(f"{label:<10}: {value}")
        print()


def _print_success(result: OrderResult) -> None:
    """
    Print a post-execution success panel to stdout.

    Args:
        result: The ``OrderResult`` returned by ``OrderManager``.
    """
    rows = [
        ("Order ID",  str(result.order_id)),
        ("Status",    result.status),
        ("Exec. Qty", result.executed_qty),
        ("Avg Price", f"{result.avg_price} USDT"),
    ]

    if _RICH_AVAILABLE and _console is not None:
        table = Table(box=box.SIMPLE, show_header=False, padding=(0, 1))
        table.add_column(style="bold green", no_wrap=True)
        table.add_column(style="bold white", no_wrap=True)
        for label, value in rows:
            table.add_row(label, value)
        _console.print("[bold green]SUCCESS[/bold green]")
        _console.print(
            Panel(table, title="[bold green]Order Confirmation[/bold green]", border_style="green"),
        )
    else:
        print("SUCCESS")
        print(_SEP)
        for label, value in rows:
            print(f"{label:<10}: {value}")
        print(_SEP)


def _print_failure(message: str) -> None:
    """
    Print a failure message to stderr.

    Args:
        message: Human-readable description of what went wrong.
    """
    if _RICH_AVAILABLE and _err_console is not None:
        _err_console.print(f"[bold red]FAILED[/bold red]  {message}")
    else:
        print(f"FAILED  {message}", file=sys.stderr)


@contextlib.contextmanager
def _status_spinner(message: str) -> Iterator[None]:
    """
    Display a Rich progress spinner. Yields silently if Rich is unavailable.
    """
    if _RICH_AVAILABLE and _console is not None:
        with _console.status(f"[bold yellow]{message}[/bold yellow]", spinner="dots"):
            yield
    else:
        yield


# ---------------------------------------------------------------------------
# Command handler
# ---------------------------------------------------------------------------

def handle_place(args: argparse.Namespace) -> int:
    """
    Handle the ``place`` subcommand end-to-end.

    Sequence:
        1. Print the order summary panel.
        2. Initialise the Binance Futures client.
        3. Delegate to ``OrderManager.place_market_order()`` or
           ``OrderManager.place_limit_order()`` based on ``args.order_type``.
        4. Print the confirmation panel on success, or the failure message on error.

    Args:
        args: Parsed ``argparse.Namespace`` with attributes:
              ``symbol``, ``side``, ``order_type``, ``quantity``, ``price``.

    Returns:
        int: ``0`` on success, ``1`` on any error.
    """
    # ── Step 1: print pre-execution summary ──────────────────────────────────
    _print_order_summary(
        symbol=args.symbol,
        side=args.side,
        order_type=args.order_type,
        quantity=args.quantity,
        price=args.price,
        stop_price=args.stop_price,
    )

    # ── Step 2: initialise client ─────────────────────────────────────────────
    try:
        with _status_spinner("Connecting to Binance Testnet..."):
            client = get_futures_client()
    except BinanceConnectionException as exc:
        logger.error("Client initialisation failed: %s", exc.message)
        _print_failure(f"Could not connect to Binance: {exc.message}")
        return 1
    except Exception as exc:
        logger.error("Unexpected error during client init: %s", exc)
        _print_failure(f"Unexpected error during client initialisation: {exc}")
        return 1

    # ── Step 3: place order ───────────────────────────────────────────────────
    manager = OrderManager(client)

    try:
        with _status_spinner("Placing order..."):
            if args.order_type == "MARKET":
                result = manager.place_market_order(
                    symbol=args.symbol,
                    side=args.side,
                    quantity=args.quantity,
                )
            elif args.order_type == "LIMIT":
                result = manager.place_limit_order(
                    symbol=args.symbol,
                    side=args.side,
                    quantity=args.quantity,
                    price=args.price,
                )
            else:  # STOP_LIMIT
                result = manager.place_stop_limit_order(
                    symbol=args.symbol,
                    side=args.side,
                    quantity=args.quantity,
                    price=args.price,
                    stop_price=args.stop_price,
                )

    except ValidationException as exc:
        logger.warning("Validation failed: %s | detail=%s", exc.message, exc.detail)
        _print_failure(f"Validation error: {exc.message}")
        return 1

    except InsufficientBalanceException as exc:
        logger.error("Insufficient balance: %s", exc.message)
        _print_failure(f"Insufficient balance: {exc.message}")
        return 1

    except BinanceConnectionException as exc:
        logger.error("Connection error: %s | detail=%s", exc.message, exc.detail)
        _print_failure(f"Network error: {exc.message}")
        return 1

    except OrderPlacementException as exc:
        logger.error("Order placement error: %s | detail=%s", exc.message, exc.detail)
        _print_failure(f"Order failed: {exc.message}")
        return 1

    except TradingBotException as exc:
        logger.error("Bot error: %s", exc.message)
        _print_failure(f"Error: {exc.message}")
        return 1

    except Exception as exc:
        logger.error("Unexpected error during order placement: %s", exc)
        _print_failure(f"Unexpected error: {exc}")
        return 1

    # ── Step 4: print confirmation ────────────────────────────────────────────
    _print_success(result)
    return 0


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------

_COMMAND_HANDLERS: dict[str, Callable[[argparse.Namespace], int]] = {
    "place": handle_place,
}


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    """
    Parse arguments, dispatch to the correct handler, and exit.

    Guarantees:
        - ``setup_logging()`` has already been called at module import time.
        - Prints help and exits with code 1 if no subcommand is provided.
        - Always exits via ``sys.exit()`` — never returns normally.
    """
    parser = build_parser()
    args = parser.parse_args()

    if args.command is None:
        parser.print_help(sys.stderr)
        sys.exit(1)

    handler = _COMMAND_HANDLERS.get(args.command)
    if handler is None:
        # Should never happen because argparse validates subcommands, but
        # guard against future dispatcher table mismatches.
        _print_failure(f"Unknown command: {args.command!r}")
        sys.exit(1)

    exit_code: int = handler(args)  # type: ignore[operator]
    sys.exit(exit_code)


# ---------------------------------------------------------------------------
# Script entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    main()
