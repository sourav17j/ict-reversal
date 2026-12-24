from config import FOREX_PAIRS, CRYPTO_PAIRS, FOREX_MAJORS, FOREX_MINORS

class UnsupportedSymbolError(ValueError):
    pass

def list_pairs(category="All"):
    if category == "Forex": return list(FOREX_PAIRS)
    if category == "Crypto": return list(CRYPTO_PAIRS)
    return list(FOREX_PAIRS + CRYPTO_PAIRS)

def market_category(symbol: str) -> str:
    s = symbol.upper().replace("/", "").replace(":", "")
    if s in FOREX_PAIRS: return "Forex"
    if s in CRYPTO_PAIRS: return "Crypto"
    raise UnsupportedSymbolError(f"Unsupported symbol: {symbol}. Select a listed pair or validate it against the chosen exchange.")

def validate_exchange_symbol(symbol: str, available_symbols=None):
    s = symbol.upper()
    if available_symbols is None:
        return market_category(s)
    if s not in {x.upper() for x in available_symbols}:
        raise UnsupportedSymbolError(f"{s} is not listed by the selected provider/exchange.")
    return market_category(s) if s in FOREX_PAIRS + CRYPTO_PAIRS else "Provider-listed"
