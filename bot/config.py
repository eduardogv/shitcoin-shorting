import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv(override=True)

# 1. Binance Config
BINANCE_API_KEY = os.getenv("BINANCE_API_KEY", "").strip()
BINANCE_API_SECRET = os.getenv("BINANCE_API_SECRET", "").strip()

# 2. Hyperliquid Config
HYPERLIQUID_WALLET_ADDRESS = os.getenv("HYPERLIQUID_WALLET_ADDRESS", "").strip()
HYPERLIQUID_SECRET_KEY = os.getenv("HYPERLIQUID_SECRET_KEY", "").strip()

# 3. Scheduler Config (UTC time to run the daily scan in HH:MM format)
SCAN_TIME_UTC = os.getenv("SCAN_TIME_UTC", "22:58").strip()
CLOSE_TIME_UTC = os.getenv("CLOSE_TIME_UTC", "01:00").strip()

# 4. Trading Execution Config
POSITION_SIZE_PCT = float(os.getenv("POSITION_SIZE_PCT", "0.05").strip())
ENTRY_ORDER_TYPE = os.getenv("ENTRY_ORDER_TYPE", "MARKET").strip().upper()
DEFAULT_LEVERAGE = int(os.getenv("DEFAULT_LEVERAGE", "5").strip())

def _parse_bool(value):
    if not value:
        return False
    return value.strip().lower() in ("true", "yes", "1", "on", "y")

AUTO_ENTRY_BINANCE = _parse_bool(os.getenv("AUTO_ENTRY_BINANCE", "False"))
AUTO_ENTRY_HYPERLIQUID = _parse_bool(os.getenv("AUTO_ENTRY_HYPERLIQUID", "False"))

# 5. Telegram Bot Config


TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_USER_ID = os.getenv("TELEGRAM_USER_ID", "").strip()



def _is_placeholder(value):
    """
    Checks if a configuration value is empty or contains default template placeholders.
    """
    if not value:
        return True
    
    placeholders = [
        "tu_binance_api_key_aqui",
        "tu_binance_api_secret_aqui",
        "tu_direccion_publica_de_wallet_aqui",
        "tu_clave_privada_aqui",
        "tu_api_key_real_de_binance",
        "tu_api_secret_real_de_binance",
        "tu_clave_privada_secundaria_o_principal",
        "tu_token_de_telegram_aqui",
        "tu_telegram_user_id_aqui"
    ]
    return value in placeholders

def is_configured():
    """
    Returns a status dict showing which exchanges and components are configured, ignoring placeholders.
    """
    has_binance = not _is_placeholder(BINANCE_API_KEY) and not _is_placeholder(BINANCE_API_SECRET)
    has_hyperliquid = not _is_placeholder(HYPERLIQUID_WALLET_ADDRESS) and not _is_placeholder(HYPERLIQUID_SECRET_KEY)
    has_telegram = not _is_placeholder(TELEGRAM_BOT_TOKEN) and not _is_placeholder(TELEGRAM_USER_ID)
    
    return {
        "binance": has_binance,
        "hyperliquid": has_hyperliquid,
        "telegram": has_telegram
    }

