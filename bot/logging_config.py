"""
logging_config.py
=================
Centralised logging configuration for the Binance USDT-M Futures trading bot.

Public API
----------
setup_logging()
    Initialise the application-wide logger **once** at startup.
    Call this at the top of ``cli.py`` before importing any other bot module.

get_logger(name)
    Return a namespaced ``logging.Logger`` for any module.
    Pass ``__name__`` as the argument; the function ensures the name is
    correctly nested under the ``"trading_bot"`` hierarchy.

get_transaction_logger(order_type)
    Return a dedicated logger that writes raw, multi-line transaction logs
    to either ``logs/market_order.log`` or ``logs/limit_order.log``.

Log destinations
----------------
* **Console** (``StreamHandler`` → stderr):
    Human-readable output at ``INFO`` level and above.

* **Rotating file** (``RotatingFileHandler`` → ``logs/trading_bot.log``):
    Persistent records at ``INFO`` level and above.
    Maximum file size : 2 MB.
    Backup count      : 5  (i.e. up to ~12 MB of rolling history).

Log record format
-----------------
    2024-01-15 09:23:05,123 | INFO     | bot.orders | Order placed successfully.

Environment variables
---------------------
LOG_LEVEL
    Override the default log level (default: ``"INFO"``).
    Accepted values: ``DEBUG``, ``INFO``, ``WARNING``, ``ERROR``, ``CRITICAL``.

Example
-------
    # In cli.py (entry point):
    from bot.logging_config import setup_logging
    setup_logging()

    # In any other module:
    from bot.logging_config import get_logger
    logger = get_logger(__name__)
    logger.info("Order placed: %s", order_id)
"""

from __future__ import annotations

import logging
import logging.handlers
import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Root directory of the project (one level above this file's package).
_PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]

# Directory where log files are written.
LOG_DIR: Path = _PROJECT_ROOT / "logs"

# Path to the primary rotating log file.
LOG_FILE: Path = LOG_DIR / "trading_bot.log"

# Logger hierarchy root — all loggers obtained via get_logger() sit under this.
_LOGGER_ROOT: str = "trading_bot"

# Rotating file handler limits.
_MAX_BYTES: int = 2 * 1024 * 1024  # 2 MB per file
_BACKUP_COUNT: int = 5             # Keep the last 5 rotated files

# Record format: timestamp | padded level | module path | message
_LOG_FORMAT: str = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_DATE_FORMAT: str = "%Y-%m-%d %H:%M:%S"

# Guard flag — prevents re-initialising handlers if setup_logging() is called
# more than once (e.g. in tests or interactive sessions).
_is_configured: bool = False


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def setup_logging() -> None:
    """
    Initialise the application-wide logging configuration.

    Configures two handlers on the ``"trading_bot"`` root logger:

    1. **RotatingFileHandler** — writes to ``logs/trading_bot.log``.
       Rotates at 2 MB and retains the last 5 files.

    2. **StreamHandler** — writes to ``stderr`` for real-time console output.

    Both handlers share the same formatter and emit ``INFO`` level and above.
    The ``LOG_LEVEL`` environment variable overrides the default level.

    This function is **idempotent** — calling it multiple times has no effect
    after the first successful initialisation.

    Raises:
        OSError: If ``logs/`` cannot be created due to a permissions issue.
    """
    global _is_configured

    if _is_configured:
        return

    # ── Resolve effective log level ──────────────────────────────────────────
    raw_level: str = os.environ.get("LOG_LEVEL", "INFO").upper()
    numeric_level: int = getattr(logging, raw_level, logging.INFO)

    # ── Ensure the logs/ directory exists ────────────────────────────────────
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    # ── Shared formatter ─────────────────────────────────────────────────────
    formatter = logging.Formatter(fmt=_LOG_FORMAT, datefmt=_DATE_FORMAT)

    # ── Handler 1: rotating file ─────────────────────────────────────────────
    file_handler = logging.handlers.RotatingFileHandler(
        filename=LOG_FILE,
        mode="a",
        maxBytes=_MAX_BYTES,
        backupCount=_BACKUP_COUNT,
        encoding="utf-8",
        delay=False,
    )
    file_handler.setLevel(numeric_level)
    file_handler.setFormatter(formatter)

    # ── Handler 2: console (stderr) ──────────────────────────────────────────
    console_handler = logging.StreamHandler()
    console_handler.setLevel(numeric_level)
    console_handler.setFormatter(formatter)

    # ── Attach handlers to the "trading_bot" root logger ────────────────────
    root_logger = logging.getLogger(_LOGGER_ROOT)
    root_logger.setLevel(numeric_level)

    # Avoid duplicate handlers if this logger already has some (e.g. in tests).
    if not root_logger.handlers:
        root_logger.addHandler(file_handler)
        root_logger.addHandler(console_handler)

    # Prevent log records from propagating up to the stdlib root logger,
    # which would cause duplicate output when the root logger is also configured.
    root_logger.propagate = False

    _is_configured = True

    # Emit the very first record confirming setup succeeded.
    root_logger.info(
        "Logging initialised -- level=%s, file=%s",
        raw_level,
        LOG_FILE,
    )


def get_logger(name: str) -> logging.Logger:
    """
    Return a ``logging.Logger`` namespaced under the ``"trading_bot"`` hierarchy.

    Every module in the project should call this function instead of
    ``logging.getLogger(__name__)`` directly.  This guarantees that:

    * All bot loggers share the handlers configured by ``setup_logging()``.
    * Logger names appear as ``"trading_bot.<module_path>"`` in log records,
      making it easy to filter by component.

    Args:
        name: The caller's module name — pass ``__name__`` as the argument.
              For example ``"bot.orders"`` becomes ``"trading_bot.bot.orders"``.
              If ``name`` already starts with ``"trading_bot."`` it is used
              as-is to avoid double-prefixing.

    Returns:
        logging.Logger: A child logger of the ``"trading_bot"`` hierarchy.

    Example::

        from bot.logging_config import get_logger

        logger = get_logger(__name__)
        logger.info("Client initialised.")
        logger.error("Order failed: %s", error_message)
    """
    if name == _LOGGER_ROOT or name.startswith(f"{_LOGGER_ROOT}."):
        # Already correctly namespaced — use as-is.
        qualified_name = name
    else:
        qualified_name = f"{_LOGGER_ROOT}.{name}"

    return logging.getLogger(qualified_name)


def get_transaction_logger(order_type: str) -> logging.Logger:
    """
    Return a logger dedicated to writing multi-line transaction logs for a
    specific order type.

    Routes 'MARKET' orders to ``logs/market_order.log`` and all others
    (LIMIT, STOP_LIMIT) to ``logs/limit_order.log``.

    Args:
        order_type: e.g. "MARKET", "LIMIT", or "STOP_LIMIT"

    Returns:
        logging.Logger: A configured logger with a raw message formatter.
    """
    # Route logic
    normalized_type = order_type.upper()
    if normalized_type == "MARKET":
        filename = "market_order.log"
    else:
        filename = "limit_order.log"

    logger_name = f"transaction_{filename}"
    txn_logger = logging.getLogger(logger_name)

    # Return if already configured
    if txn_logger.handlers:
        return txn_logger

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    file_path = LOG_DIR / filename

    handler = logging.handlers.RotatingFileHandler(
        filename=file_path,
        mode="a",
        maxBytes=_MAX_BYTES,
        backupCount=_BACKUP_COUNT,
        encoding="utf-8",
        delay=False,
    )
    # The transaction logs supply their own multi-line formatting, so we just
    # use %(message)s without the standard timestamps and prefixes.
    handler.setFormatter(logging.Formatter("%(message)s"))
    handler.setLevel(logging.INFO)

    txn_logger.addHandler(handler)
    txn_logger.setLevel(logging.INFO)
    # Prevent these multi-line blocks from propagating to the main trading_bot.log
    txn_logger.propagate = False

    return txn_logger
