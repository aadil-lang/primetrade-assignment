"""
validators.py
=============
Pure input-validation layer for the Binance USDT-M Futures trading bot.

Design principles
-----------------
* **Raise, don't return.**
  Every function raises ``ValidationException`` on bad input.
  Callers can assume data is clean when no exception is raised.

* **Pure functions.**
  No network calls, no side effects, no mutable state.

* **Descriptive errors.**
  Each ``ValidationException`` carries a human-readable ``message`` and a
  ``detail`` dict with the offending value, so CLI handlers can surface
  precise feedback to the user.

* **DRY set validation.**
  ``_validate_in_set()`` is a private helper used by ``validate_side()`` and
  ``validate_order_type()`` to eliminate duplicated membership-check logic.

* **Single composite entry-point.**
  ``validate_order_params()`` orchestrates all individual validators so that
  ``orders.py`` makes exactly one call instead of five.

Exported validators
-------------------
validate_symbol(symbol)
    Non-empty uppercase string ending with ``"USDT"``.

validate_side(side)
    Exactly ``"BUY"`` or ``"SELL"``.

validate_order_type(order_type)
    Exactly ``"MARKET"``, ``"LIMIT"``, or ``"STOP_LIMIT"``.

validate_quantity(quantity)
    Strictly positive, finite, real number >= 1e-8.

validate_price(price, order_type)
    Required (strictly positive finite float) for LIMIT and STOP_LIMIT orders.
    Must be ``None`` for MARKET orders.

validate_stop_price(stop_price, order_type)
    Required (strictly positive finite float) for STOP_LIMIT orders.
    Must be ``None`` for MARKET and LIMIT orders.

validate_order_params(symbol, side, order_type, quantity, price, stop_price)
    Composite validator — call this from ``orders.py`` instead of the
    individual validators above.

Usage
-----
    from bot.validators import validate_order_params

    # Raises ValidationException with a descriptive message on bad input:
    validate_order_params(
        symbol="BTCUSDT",
        side="BUY",
        order_type="STOP_LIMIT",
        quantity=0.001,
        price=65_000.0,
        stop_price=64_000.0,
    )
"""

from __future__ import annotations

import math
import re

from bot.exceptions import ValidationException
from bot.logging_config import get_logger

# ---------------------------------------------------------------------------
# Module logger
# ---------------------------------------------------------------------------

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Allowed value sets
# ---------------------------------------------------------------------------

#: The only two order sides accepted by Binance Futures.
VALID_SIDES: frozenset[str] = frozenset({"BUY", "SELL"})

#: Order types supported by this bot.  Extend when adding TAKE_PROFIT, etc.
VALID_ORDER_TYPES: frozenset[str] = frozenset({"MARKET", "LIMIT", "STOP_LIMIT"})

#: Symbol must be all uppercase ASCII letters/digits and end with "USDT".
_SYMBOL_RE: re.Pattern[str] = re.compile(r"^[A-Z0-9]+USDT$")

#: Minimum accepted quantity (prevents float precision artefacts like 1e-300).
_MIN_QUANTITY: float = 1e-8

#: Maximum accepted price (sanity cap; real exchange filters apply separately).
_MAX_PRICE: float = 1_000_000_000.0


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _validate_in_set(
    value: str,
    valid_set: frozenset[str],
    field_name: str,
) -> None:
    """
    Assert that ``value`` is a member of ``valid_set``.

    Shared by ``validate_side()`` and ``validate_order_type()`` to avoid
    duplicating the membership-check pattern.

    Args:
        value:      The string to check.
        valid_set:  The set of accepted values.
        field_name: The parameter name used in the error message and detail dict
                    (e.g. ``"side"``, ``"order_type"``).

    Raises:
        ValidationException: If ``value`` is not in ``valid_set``.
    """
    if value not in valid_set:
        accepted = sorted(valid_set)
        raise ValidationException(
            f"Invalid {field_name} '{value}'. Accepted values: {accepted}.",
            detail={"field": field_name, "value": value, "accepted": accepted},
        )


def _validate_finite_positive(
    value: float,
    field_name: str,
    min_value: float,
    max_value: float | None = None,
) -> None:
    """
    Assert that ``value`` is a finite, real number within the given bounds.

    Shared by ``validate_quantity()`` and the numeric checks in
    ``validate_price()`` to avoid repeating the isinstance / isfinite /
    range pattern.

    Args:
        value:      The number to check.
        field_name: The parameter name used in error messages (e.g. ``"quantity"``).
        min_value:  Inclusive lower bound (value must be >= min_value).
        max_value:  Optional inclusive upper bound (value must be <= max_value).

    Raises:
        ValidationException: If any numeric constraint is violated.
    """
    if not isinstance(value, (int, float)):
        raise ValidationException(
            f"{field_name.capitalize()} must be a number, "
            f"got {type(value).__name__!r}.",
            detail={"field": field_name, "value": value},
        )

    if not math.isfinite(value):
        raise ValidationException(
            f"{field_name.capitalize()} must be a finite number, got {value!r}.",
            detail={"field": field_name, "value": value},
        )

    if value < min_value:
        raise ValidationException(
            f"{field_name.capitalize()} must be >= {min_value} (got {value!r}).",
            detail={"field": field_name, "value": value, "minimum": min_value},
        )

    if max_value is not None and value > max_value:
        raise ValidationException(
            f"{field_name.capitalize()} {value!r} exceeds the maximum of "
            f"{max_value:,.0f}. Check for a unit error.",
            detail={"field": field_name, "value": value, "maximum": max_value},
        )


# ---------------------------------------------------------------------------
# Public validators
# ---------------------------------------------------------------------------

def validate_symbol(symbol: str) -> None:
    """
    Validate a Binance USDT-M Futures trading symbol.

    Rules:
        - Must be a ``str`` (not ``None``, not numeric).
        - Must be non-empty after stripping whitespace.
        - Must contain only uppercase ASCII letters and digits.
        - Must end with ``"USDT"`` (USDT-margined futures convention).

    Args:
        symbol: The trading pair, e.g. ``"BTCUSDT"``, ``"ETHUSDT"``.

    Raises:
        ValidationException: If any rule above is violated.

    Examples:
        >>> validate_symbol("BTCUSDT")   # OK — no exception
        >>> validate_symbol("btcusdt")   # raises ValidationException (lowercase)
        >>> validate_symbol("BTCBUSD")   # raises ValidationException (not USDT)
        >>> validate_symbol("")          # raises ValidationException (empty)
    """
    if not isinstance(symbol, str) or not symbol.strip():
        raise ValidationException(
            "Symbol must be a non-empty string.",
            detail={"field": "symbol", "value": symbol},
        )

    symbol = symbol.strip()

    if not _SYMBOL_RE.match(symbol):
        raise ValidationException(
            f"Invalid symbol '{symbol}'. "
            "Symbol must consist of uppercase letters/digits and end with "
            "'USDT' (e.g. 'BTCUSDT', 'ETHUSDT').",
            detail={"field": "symbol", "value": symbol},
        )

    logger.debug("Symbol validated: %s", symbol)


def validate_side(side: str) -> None:
    """
    Validate an order side.

    Args:
        side: The order direction. Must be exactly ``"BUY"`` or ``"SELL"``
              (uppercase, no surrounding whitespace).

    Raises:
        ValidationException: If ``side`` is not in ``{"BUY", "SELL"}``.

    Examples:
        >>> validate_side("BUY")    # OK
        >>> validate_side("SELL")   # OK
        >>> validate_side("buy")    # raises ValidationException (lowercase)
        >>> validate_side("LONG")   # raises ValidationException (not accepted)
    """
    _validate_in_set(side, VALID_SIDES, "side")
    logger.debug("Side validated: %s", side)


def validate_order_type(order_type: str) -> None:
    """
    Validate an order type.

    Args:
        order_type: Must be exactly ``"MARKET"``, ``"LIMIT"``, or ``"STOP_LIMIT"``
                    (uppercase, no surrounding whitespace).

    Raises:
        ValidationException: If ``order_type`` is not in ``{"MARKET", "LIMIT", "STOP_LIMIT"}``.

    Examples:
        >>> validate_order_type("MARKET")   # OK
        >>> validate_order_type("LIMIT")    # OK
        >>> validate_order_type("market")   # raises ValidationException (lowercase)
        >>> validate_order_type("STOP")     # raises ValidationException (unsupported)
    """
    _validate_in_set(order_type, VALID_ORDER_TYPES, "order_type")
    logger.debug("Order type validated: %s", order_type)


def validate_quantity(quantity: float) -> None:
    """
    Validate an order quantity.

    Rules:
        - Must be an ``int`` or ``float`` (not ``None``, not a string).
        - Must be finite (no ``inf`` or ``nan``).
        - Must be >= ``1e-8`` (strictly positive, preventing precision artefacts).

    Args:
        quantity: Number of contracts or base-asset units to trade.

    Raises:
        ValidationException: If any rule above is violated.

    Examples:
        >>> validate_quantity(0.001)          # OK
        >>> validate_quantity(1)              # OK (int accepted)
        >>> validate_quantity(0)              # raises ValidationException (zero)
        >>> validate_quantity(-1.5)           # raises ValidationException (negative)
        >>> validate_quantity(float("inf"))   # raises ValidationException (not finite)
    """
    _validate_finite_positive(quantity, "quantity", min_value=_MIN_QUANTITY)
    logger.debug("Quantity validated: %s", quantity)


def validate_price(price: float | None, order_type: str) -> None:
    """
    Validate a limit price, enforcing the rule that price is required for
    LIMIT and STOP_LIMIT orders and must be absent (``None``) for MARKET orders.

    Rules:
        - **LIMIT / STOP_LIMIT orders**: ``price`` must be provided, strictly positive,
          finite, and not exceed ``_MAX_PRICE``.
        - **MARKET orders**: ``price`` must be ``None``.  Providing a price
          for a market order is rejected to prevent accidental limit-as-market
          mistakes.

    Args:
        price:      The limit price in USDT, or ``None`` for MARKET orders.
        order_type: ``"LIMIT"``, ``"STOP_LIMIT"``, or ``"MARKET"`` — must already be validated
                    by ``validate_order_type()`` before calling this function.

    Raises:
        ValidationException: If any rule above is violated.

    Examples:
        >>> validate_price(65_000.0, "LIMIT")    # OK
        >>> validate_price(None, "MARKET")        # OK
        >>> validate_price(None, "LIMIT")         # raises -- price required
        >>> validate_price(65_000.0, "MARKET")    # raises -- price not allowed
        >>> validate_price(-1.0, "LIMIT")         # raises -- non-positive
        >>> validate_price(0.0, "LIMIT")          # raises -- zero price
    """
    if order_type == "MARKET":
        if price is not None:
            raise ValidationException(
                "A price must not be specified for MARKET orders. "
                "Set 'price' to None or omit it.",
                detail={"field": "price", "value": price, "order_type": order_type},
            )
        logger.debug("Price check skipped -- MARKET order.")
        return

    # LIMIT / STOP_LIMIT order: price is mandatory and must pass numeric checks.
    if price is None:
        raise ValidationException(
            f"A price is required for {order_type} orders.",
            detail={"field": "price", "value": price, "order_type": order_type},
        )

    _validate_finite_positive(
        price,
        "price",
        min_value=1e-8,       # strictly positive
        max_value=_MAX_PRICE,
    )
    logger.debug("Price validated: %s", price)


def validate_stop_price(stop_price: float | None, order_type: str) -> None:
    """
    Validate a stop price, enforcing the rule that stop_price is required for
    STOP_LIMIT orders and must be absent (``None``) for others.

    Rules:
        - **STOP_LIMIT orders**: ``stop_price`` must be provided, strictly positive,
          finite, and not exceed ``_MAX_PRICE``.
        - **Other orders**: ``stop_price`` must be ``None``.

    Args:
        stop_price: The stop price in USDT, or ``None`` if not applicable.
        order_type: Must already be validated by ``validate_order_type()``.

    Raises:
        ValidationException: If any rule above is violated.
    """
    if order_type != "STOP_LIMIT":
        if stop_price is not None:
            raise ValidationException(
                f"A stop price must not be specified for {order_type} orders. "
                "Set 'stop_price' to None or omit it.",
                detail={"field": "stop_price", "value": stop_price, "order_type": order_type},
            )
        logger.debug("Stop price check skipped -- %s order.", order_type)
        return

    if stop_price is None:
        raise ValidationException(
            "A stop price is required for STOP_LIMIT orders.",
            detail={"field": "stop_price", "value": stop_price, "order_type": order_type},
        )

    _validate_finite_positive(
        stop_price,
        "stop_price",
        min_value=1e-8,
        max_value=_MAX_PRICE,
    )
    logger.debug("Stop price validated: %s", stop_price)


# ---------------------------------------------------------------------------
# Composite entry-point
# ---------------------------------------------------------------------------

def validate_order_params(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: float | None = None,
    stop_price: float | None = None,
) -> None:
    """
    Validate all parameters required to place a futures order in one call.

    This is the **single entry-point** that ``orders.py`` calls before hitting
    the Binance API.  Validators run in the order listed below and
    short-circuit on the first failure, so the caller always receives exactly
    one clear error message.

    Validation sequence:
        1. ``validate_symbol``     -- rejects malformed or non-USDT pairs.
        2. ``validate_side``       -- rejects anything other than BUY / SELL.
        3. ``validate_order_type`` -- rejects unsupported order types.
        4. ``validate_quantity``   -- rejects non-positive / non-finite values.
        5. ``validate_price``      -- enforces price-presence rules per type.
        6. ``validate_stop_price`` -- enforces stop_price rules per type.

    Args:
        symbol:     Trading pair, e.g. ``"BTCUSDT"``.
        side:       ``"BUY"`` or ``"SELL"``.
        order_type: ``"MARKET"``, ``"LIMIT"``, or ``"STOP_LIMIT"``.
        quantity:   Number of contracts (strictly positive float).
        price:      Limit price in USDT.  Required for LIMIT / STOP_LIMIT.
        stop_price: Stop price in USDT.  Required for STOP_LIMIT.

    Raises:
        ValidationException: On the first parameter that fails validation.

    Example::

        from bot.validators import validate_order_params

        validate_order_params(
            symbol="BTCUSDT",
            side="BUY",
            order_type="LIMIT",
            quantity=0.001,
            price=65_000.0,
        )
    """
    logger.debug(
        "Validating order params -- symbol=%s side=%s type=%s qty=%s price=%s stop_price=%s",
        symbol, side, order_type, quantity, price, stop_price,
    )

    validate_symbol(symbol)
    validate_side(side)
    validate_order_type(order_type)
    validate_quantity(quantity)
    validate_price(price, order_type)
    validate_stop_price(stop_price, order_type)

    logger.debug("All order params valid.")
