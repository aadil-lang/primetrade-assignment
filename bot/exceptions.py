"""
exceptions.py
=============
Custom exception hierarchy for the Binance USDT-M Futures trading bot.

Design rationale
----------------
* All bot-specific exceptions inherit from ``TradingBotException``.
  Callers can catch the entire family with a single
  ``except TradingBotException`` clause, or be granular when needed.

* Every exception carries:
    - ``message`` (str)  — human-readable description, safe to show the user.
    - ``detail``  (dict) — structured context (API codes, field names, raw
      responses) for logging and programmatic inspection.

Exception hierarchy
-------------------

    TradingBotException                         ← root for all bot exceptions
    │
    ├── ValidationException                     ← bad input before any API call
    │
    ├── BinanceConnectionException              ← client init / network failures
    │
    ├── OrderPlacementException                 ← exchange rejected the order
    │   ├── InsufficientBalanceException        ← Binance code -2019
    │   └── OrderNotFoundException              ← Binance code -2013
    │
    └── ConfigurationException                  ← missing / malformed .env

Backward-compatibility aliases
-------------------------------
The names below are kept so that any code written against the original
``*Error`` naming continues to work without modification:

    TradingBotError           = TradingBotException
    ValidationError           = ValidationException
    ClientInitError           = BinanceConnectionException
    OrderError                = OrderPlacementException
    InsufficientBalanceError  = InsufficientBalanceException
    OrderNotFoundError        = OrderNotFoundException
    ConfigurationError        = ConfigurationException

Usage
-----
    from bot.exceptions import ValidationException, OrderPlacementException

    raise ValidationException(
        "Symbol must be uppercase and end with 'USDT'.",
        detail={"field": "symbol", "value": symbol},
    )
"""

from __future__ import annotations

from typing import Any


# ---------------------------------------------------------------------------
# Base exception
# ---------------------------------------------------------------------------

class TradingBotException(Exception):
    """
    Root exception for all trading bot errors.

    All other bot exceptions inherit from this class, allowing callers to
    write a single broad ``except TradingBotException`` handler or to be
    selective with subclasses.

    Attributes:
        message (str):
            A human-readable description of the error, safe to display in
            the terminal or include in a log record.
        detail (dict[str, Any]):
            Optional structured context — API error codes, field names,
            raw exchange responses, etc.  Defaults to an empty dict.

    Example::

        try:
            manager.place_market_order(...)
        except TradingBotException as exc:
            logger.error("%s | detail=%s", exc.message, exc.detail)
    """

    def __init__(
        self,
        message: str,
        detail: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message: str = message
        self.detail: dict[str, Any] = detail or {}

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"{self.__class__.__name__}("
            f"message={self.message!r}, "
            f"detail={self.detail!r})"
        )


# ---------------------------------------------------------------------------
# Validation errors
# ---------------------------------------------------------------------------

class ValidationException(TradingBotException):
    """
    Raised when a caller-supplied parameter fails validation.

    This exception is raised *before* any network call, so catching it
    means no order has been sent to the exchange.

    Typical triggers:
        - Symbol not in uppercase or not ending with ``"USDT"``.
        - Quantity is zero, negative, or non-finite.
        - Price is required for LIMIT orders but was not provided.
        - Price provided for MARKET orders (ambiguity guard).
        - Invalid order side (not ``"BUY"`` or ``"SELL"``).
        - Invalid order type (not ``"MARKET"`` or ``"LIMIT"``).

    Raised by:
        ``bot.validators`` — all ``validate_*()`` functions.

    Example::

        raise ValidationException(
            "Quantity must be strictly positive.",
            detail={"field": "quantity", "value": -1.0},
        )
    """


# ---------------------------------------------------------------------------
# Connection / client-init errors
# ---------------------------------------------------------------------------

class BinanceConnectionException(TradingBotException):
    """
    Raised when the bot cannot establish or maintain a connection to Binance.

    Covers two distinct failure modes:
        1. **Client initialisation** — missing API credentials, invalid key
           format, connection refused when pinging the Testnet endpoint.
        2. **Network failures during an order** — DNS resolution errors,
           TCP timeouts, non-JSON responses from the exchange.

    Raised by:
        - ``bot.client.get_futures_client()`` on startup.
        - ``bot.orders.OrderManager._execute_order()`` when a
          ``BinanceRequestException`` is caught.

    Example::

        raise BinanceConnectionException(
            "Cannot reach Binance Testnet — check your network.",
            detail={"endpoint": "https://testnet.binancefuture.com"},
        )
    """


# ---------------------------------------------------------------------------
# Order placement errors
# ---------------------------------------------------------------------------

class OrderPlacementException(TradingBotException):
    """
    Base class for failures that occur when the exchange processes an order.

    This exception and its subclasses are raised *after* a request has been
    sent to Binance — i.e. something the exchange itself has rejected.

    Typical triggers:
        - API rejects the order due to bad parameters (``-1111`` bad
          precision, ``-1121`` invalid symbol, etc.).
        - Market is closed or in a restricted trading mode.
        - Unexpected response structure from the exchange.

    Raised by:
        ``bot.orders.OrderManager._execute_order()``.

    Example::

        raise OrderPlacementException(
            "Binance API error [-1111]: Bad precision on quantity.",
            detail={"binance_code": -1111, "params": params},
        )
    """


class InsufficientBalanceException(OrderPlacementException):
    """
    Raised when the account does not have enough margin to place the order.

    Binance error code: ``-2019`` (``"Margin is insufficient"``).

    The ``detail`` dict always includes:
        ``binance_code``    (int)  — ``-2019``.
        ``binance_message`` (str)  — raw message from Binance.
        ``symbol``          (str)  — the trading pair.
        ``side``            (str)  — ``"BUY"`` or ``"SELL"``.
        ``quantity``        (float) — the attempted quantity.
        ``price``           (float | None) — the limit price, if applicable.

    Raised by:
        ``bot.orders.OrderManager._execute_order()`` when
        ``BinanceAPIException.code == -2019``.

    Example::

        raise InsufficientBalanceException(
            "Insufficient margin to place order: Margin is insufficient.",
            detail={"binance_code": -2019, "symbol": "BTCUSDT", ...},
        )
    """


class OrderNotFoundException(OrderPlacementException):
    """
    Raised when an order ID referenced in a cancellation request does not exist.

    Binance error code: ``-2013`` (``"Order does not exist"``).

    The ``detail`` dict always includes:
        ``binance_code``    (int)  — ``-2013``.
        ``binance_message`` (str)  — raw message from Binance.
        ``symbol``          (str)  — the trading pair.
        ``order_id``        (int)  — the order ID that was not found.

    Raised by:
        ``bot.orders.OrderManager`` cancel methods (to be implemented).
    """


# ---------------------------------------------------------------------------
# Configuration errors
# ---------------------------------------------------------------------------

class ConfigurationException(TradingBotException):
    """
    Raised when the application is misconfigured.

    Typical triggers:
        - ``BINANCE_API_KEY`` or ``BINANCE_API_SECRET`` environment variables
          are missing or empty.
        - The ``.env`` file cannot be found or parsed.
        - ``LOG_LEVEL`` contains an unrecognised value.

    Raised by:
        ``bot.client.get_futures_client()`` and
        ``bot.logging_config.setup_logging()`` on startup.

    Example::

        raise ConfigurationException(
            "BINANCE_API_KEY is not set. Copy .env.example to .env and add your keys.",
            detail={"missing_var": "BINANCE_API_KEY"},
        )
    """


# ---------------------------------------------------------------------------
# Backward-compatibility aliases
# ---------------------------------------------------------------------------
# These aliases preserve the original ``*Error`` naming convention used in
# the initial scaffold so that any existing code importing the old names
# continues to work without modification.

#: Alias for ``TradingBotException``.
TradingBotError = TradingBotException

#: Alias for ``ValidationException``.
ValidationError = ValidationException

#: Alias for ``BinanceConnectionException``.
ClientInitError = BinanceConnectionException

#: Alias for ``OrderPlacementException``.
OrderError = OrderPlacementException

#: Alias for ``InsufficientBalanceException``.
InsufficientBalanceError = InsufficientBalanceException

#: Alias for ``OrderNotFoundException``.
OrderNotFoundError = OrderNotFoundException

#: Alias for ``ConfigurationException``.
ConfigurationError = ConfigurationException
