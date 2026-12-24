"""Market-data adapters. No provider is queried unless explicitly configured."""
from __future__ import annotations
import pandas as pd

class MarketDataError(RuntimeError): pass

class CSVAdapter:
    name="Uploaded CSV"
    def load(self, file) -> pd.DataFrame:
        try: df=pd.read_csv(file)
        except Exception as e: raise MarketDataError(f"Could not read CSV: {e}") from e
        df.columns=[str(c).strip().lower() for c in df.columns]
        if "timestamp" in df.columns:
            df["timestamp"]=pd.to_datetime(df.timestamp,utc=True,errors="coerce")
            df=df.dropna(subset=["timestamp"]).sort_values("timestamp")
        return df

class CCXTAdapter:
    """Optional exchange adapter; only fetches when ccxt is installed and user requests it."""
    def __init__(self, exchange_id="binance", market_type="spot"):
        self.exchange_id=exchange_id; self.market_type=market_type
    def available_symbols(self):
        try: import ccxt
        except ImportError as e: raise MarketDataError("Install ccxt to use exchange market data.") from e
        exchange=getattr(ccxt,self.exchange_id)({"enableRateLimit":True,"options":{"defaultType":self.market_type}})
        return exchange.load_markets().keys()
    def fetch_ohlcv(self,symbol,timeframe="1h",limit=500):
        try: import ccxt
        except ImportError as e: raise MarketDataError("Install ccxt to use exchange market data.") from e
        ex_cls=getattr(ccxt,self.exchange_id,None)
        if ex_cls is None: raise MarketDataError("Unknown exchange ID.")
        ex=ex_cls({"enableRateLimit":True,"options":{"defaultType":self.market_type}})
        markets=ex.load_markets()
        if symbol not in markets: raise MarketDataError(f"{symbol} is not listed by {self.exchange_id} ({self.market_type}).")
        rows=ex.fetch_ohlcv(symbol,timeframe=timeframe,limit=limit)
        return pd.DataFrame(rows,columns=["timestamp_ms","open","high","low","close","volume"]).assign(timestamp=lambda x:pd.to_datetime(x.timestamp_ms,unit="ms",utc=True)).drop(columns="timestamp_ms")
