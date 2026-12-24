"""Central configuration and supported market universes."""
from __future__ import annotations
import os

APP_NAME = "ICT Reversal AI Detector V2"
DEFAULT_TIMEZONE = "Asia/Kolkata"
MAX_UPLOAD_MB = 12
MAX_CSV_MB = 20

FOREX_MAJORS = ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD", "AUDUSD", "NZDUSD"]
FOREX_MINORS = [
    "EURGBP", "EURJPY", "EURCHF", "EURCAD", "EURAUD", "EURNZD",
    "GBPJPY", "GBPCHF", "GBPCAD", "GBPAUD", "GBPNZD",
    "AUDJPY", "AUDCHF", "AUDCAD", "AUDNZD",
    "NZDJPY", "NZDCHF", "NZDCAD", "CADJPY", "CADCHF", "CHFJPY",
]
FOREX_PAIRS = FOREX_MAJORS + FOREX_MINORS
CRYPTO_PAIRS = [
    "BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "ADAUSDT", "DOGEUSDT", "TRXUSDT", "LINKUSDT", "AVAXUSDT",
    "DOTUSDT", "LTCUSDT", "BCHUSDT", "UNIUSDT", "NEARUSDT", "APTUSDT", "ARBUSDT", "OPUSDT", "SUIUSDT", "TONUSDT",
    "ETCUSDT", "FILUSDT", "INJUSDT", "ATOMUSDT", "AAVEUSDT", "ICPUSDT", "XLMUSDT", "HBARUSDT", "SHIBUSDT", "PEPEUSDT",
    "BTCUSD", "ETHUSD", "SOLUSD",
]
TIMEFRAMES = ["1M", "1W", "1D", "4H", "1H", "30m", "15m", "5m", "1m"]
EXECUTION_TIMEFRAMES = ["1D", "4H", "1H", "15m", "5m", "1m"]

# These are real IDs present in Google's current model documentation. Availability
# and quotas are project-specific; users can override all four slots in Settings.
GEMINI_DEFAULTS = [
    os.getenv("GEMINI_PRIMARY_MODEL", "gemini-3.5-flash-lite"),
    os.getenv("GEMINI_BACKUP_1", "gemini-3.1-flash-lite"),
    os.getenv("GEMINI_BACKUP_2", "gemini-3.8-flash"),
    os.getenv("GEMINI_BACKUP_3", "gemini-3.6-flash"),
]
REVERSAL_MODELS = [
    "ICT Liquidity Sweep Reversal", "ICT MSS + FVG Reversal", "ICT Order Block Reversal",
    "ICT IFVG Reversal", "ICT SMT Divergence Reversal", "ICT Judas Swing Reversal",
    "ICT Silver Bullet Reversal", "ICT Model C Reversal",
]
