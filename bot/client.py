"""
client.py
=========
Binance Futures client factory.

Responsibilities:
    - Load configuration via the centralised ``bot.config`` module.
    - Construct and return an authenticated ``Client`` instance.
    - Centralise all SDK-level connection setup.

Usage:
    from bot.client import get_futures_client

    client = get_futures_client()
"""

from __future__ import annotations

from binance import Client
from binance.exceptions import BinanceAPIException, BinanceRequestException

from bot.config import load_config
from bot.exceptions import BinanceConnectionException
from bot.logging_config import get_logger

logger = get_logger(__name__)


def get_futures_client() -> Client:
    """
    Create and return an authenticated Binance Futures client.

    Reads credentials and environment mode (Testnet/Production) from the
    centralised config module.

    Returns:
        binance.Client: A configured and connected client.

    Raises:
        ConfigurationException: If credentials are missing.
        BinanceConnectionException: If the connection to Binance fails.
    """
    config = load_config()

    logger.debug(
        "Initialising Binance client (Production mode: %s)",
        config.is_production,
    )
    try:
        # Note: python-binance uses `testnet=True` to route to the Testnet URLs.
        client = Client(
            config.api_key,
            config.api_secret,
            testnet=not config.is_production,
        )
        # Ping the server to ensure connectivity before returning
        client.futures_ping()
        logger.info("Binance client successfully initialised and connected.")
        return client
    except (BinanceAPIException, BinanceRequestException) as exc:
        logger.error("Failed to connect to Binance API: %s", exc)
        raise BinanceConnectionException(
            f"Failed to connect to Binance API: {exc}",
            detail={"error": str(exc)},
        ) from exc
    except Exception as exc:
        logger.error("Unexpected error initialising Binance client: %s", exc)
        raise BinanceConnectionException(
            f"Unexpected error initialising Binance client: {exc}",
            detail={"error": str(exc)},
        ) from exc
