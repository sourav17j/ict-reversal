import pandas as pd
from ict_engine import analyze_ohlcv

def scan_frames(frames: dict, htf_alignment: dict | None=None, min_rr=3.0):
    rows=[]; htf_alignment=htf_alignment or {}
    for symbol,frame in frames.items():
        try:
            a=analyze_ohlcv(frame,htf_aligned=bool(htf_alignment.get(symbol,False)),min_rr=min_rr)
            bull=a["bullish_gate"]["passed"]; bear=a["bearish_gate"]["passed"]
            grade="A+" if bull or bear else "Incomplete"
            rows.append({"symbol":symbol,"grade":grade,"bias":"Bullish" if bull else "Bearish" if bear else "Unconfirmed",
                         "liquidity_raid":a["sweep"]["bullish"] or a["sweep"]["bearish"],"MSS":a["mss"]["bullish"] or a["mss"]["bearish"],
                         "FVG":len(a["fvgs"])>0,"HTF alignment":bool(htf_alignment.get(symbol,False)),"last_close":a["last_close"],
                         "missing":"; ".join((a["bullish_gate"] if a["bullish_gate"]["passed"] else a["bearish_gate"])["missing"]) if grade!="A+" else ""})
        except Exception as e: rows.append({"symbol":symbol,"grade":"Incomplete","bias":"Unavailable","error":str(e)})
    return pd.DataFrame(rows)
