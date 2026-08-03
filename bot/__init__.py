"""
bot package
===========
Core business logic for the Binance USDT-M Futures Testnet trading bot.

Modules:
    client         -- Authenticated Binance Futures client factory.
    orders         -- Order placement and result types (OrderManager, OrderResult).
    validators     -- Pure input validation functions.
    logging_config -- Centralised rotating-file + console logging.
    exceptions     -- Custom exception hierarchy (TradingBotException and subclasses).
"""
