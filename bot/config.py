"""
config.py
=========
Centralized configuration module for the Binance USDT-M Futures trading bot.

Responsibilities:
    - Load environment variables from ``.env``.
    - Validate required credentials on startup.
    - Store Binance API base URLs.
    - Expose a strongly-typed ``Config`` dataclass.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

from dotenv import load_dotenv

from bot.exceptions import ConfigurationException
from bot.logging_config import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Binance Base URLs
# ---------------------------------------------------------------------------

BINANCE_TESTNET_URL: str = "https://testnet.binancefuture.com"
BINANCE_PRODUCTION_URL: str = "https://fapi.binance.com"


# ---------------------------------------------------------------------------
# Configuration Container
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Config:
    """
    Immutable representation of the application's configuration state.
    """
    api_key: str
    api_secret: str
    is_production: bool
    base_url: str


# Singleton cache to prevent redundant loading and validation.
_config_cache: Config | None = None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def load_config() -> Config:
    """
    Load, validate, and return the application configuration.

    Reads from the environment (and ``.env`` via python-dotenv).
    This function is idempotent — subsequent calls return a cached instance.

    Returns:
        Config: The typed configuration.

    Raises:
        ConfigurationException: If required environment variables are missing.
    """
    global _config_cache
    if _config_cache is not None:
        return _config_cache

    load_dotenv()

    # ── Read Environment Variables ──────────────────────────────────────────
    api_key = os.environ.get("BINANCE_API_KEY")
    api_secret = os.environ.get("BINANCE_API_SECRET")
    use_prod_str = os.environ.get("USE_PRODUCTION", "false").strip().lower()

    # ── Parse Boolean Flags ─────────────────────────────────────────────────
    is_production = use_prod_str in ("true", "1", "yes", "y")

    # ── Validate Required Fields ─────────────────────────────────────────────
    if not api_key:
        raise ConfigurationException(
            "BINANCE_API_KEY is not set. Copy .env.example to .env and add your key.",
            detail={"missing_var": "BINANCE_API_KEY"},
        )
    if not api_secret:
        raise ConfigurationException(
            "BINANCE_API_SECRET is not set. Copy .env.example to .env and add your secret.",
            detail={"missing_var": "BINANCE_API_SECRET"},
        )

    # ── Determine Context ────────────────────────────────────────────────────
    base_url = BINANCE_PRODUCTION_URL if is_production else BINANCE_TESTNET_URL

    logger.debug(
        "Configuration loaded successfully (Production mode: %s)",
        is_production,
    )

    _config_cache = Config(
        api_key=api_key,
        api_secret=api_secret,
        is_production=is_production,
        base_url=base_url,
    )

    return _config_cache
