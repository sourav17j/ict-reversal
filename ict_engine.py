"""Deterministic OHLCV ICT-style detectors. Findings are heuristic, not trading advice."""
from __future__ import annotations
import numpy as np
import pandas as pd

REQUIRED = {"open", "high", "low", "close"}

def normalize_ohlcv(data: pd.DataFrame) -> pd.DataFrame:
    df = data.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    missing = REQUIRED - set(df.columns)
    if missing: raise ValueError(f"Missing OHLC columns: {', '.join(sorted(missing))}")
    for c in REQUIRED | ({"volume"} if "volume" in df else set()): df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=list(REQUIRED)).reset_index(drop=True)
    if len(df) < 5: raise ValueError("At least five valid candles are required.")
    if (df.high < df.low).any() or (df[["open", "close"]].lt(df.low, axis=0).any(axis=None)) or (df[["open", "close"]].gt(df.high, axis=0).any(axis=None)):
        raise ValueError("Invalid OHLC candle ranges.")
    return df

def swings(df, left=2, right=2):
    d = normalize_ohlcv(df); highs=[]; lows=[]
    for i in range(left, len(d)-right):
        if d.high.iloc[i] >= d.high.iloc[i-left:i+right+1].max(): highs.append((i, float(d.high.iloc[i])))
        if d.low.iloc[i] <= d.low.iloc[i-left:i+right+1].min(): lows.append((i, float(d.low.iloc[i])))
    return {"highs": highs, "lows": lows}

def liquidity_levels(df, tolerance=0.0005):
    d=normalize_ohlcv(df); sw=swings(d); highs=sw["highs"]; lows=sw["lows"]
    def equal(points):
        vals=[]
        for i,(idx,p) in enumerate(points):
            for j,q in points[i+1:]:
                if abs(p-q) <= max(abs(p),1e-9)*tolerance: vals.append({"level":(p+q)/2,"indices":[idx,j]})
        return vals
    return {"BSL": max((p for _,p in highs), default=None), "SSL": min((p for _,p in lows), default=None),
            "equal_highs": equal(highs), "equal_lows": equal(lows), "swings": sw}

def detect_sweep(df, lookback=20):
    d=normalize_ohlcv(df)
    if len(d)<lookback+1: return {"bullish":False,"bearish":False,"reason":"Insufficient lookback"}
    prior=d.iloc[-lookback-1:-1]; last=d.iloc[-1]
    bsl=float(prior.high.max()); ssl=float(prior.low.min())
    bearish=last.high>bsl and last.close<bsl
    bullish=last.low<ssl and last.close>ssl
    return {"bullish":bool(bullish),"bearish":bool(bearish),"BSL":bsl,"SSL":ssl,
            "reason":"Wick beyond prior range and close back inside" if bullish or bearish else "No confirmed close-back liquidity sweep"}

def detect_mss(df, direction=None, lookback=12):
    d=normalize_ohlcv(df)
    if len(d)<lookback+2: return {"bullish":False,"bearish":False,"reason":"Insufficient structure history"}
    prev=d.iloc[-lookback-1:-1]; last=d.iloc[-1]
    bull=float(last.close)>float(prev.high.max())
    bear=float(last.close)<float(prev.low.min())
    if direction=="bullish": bear=False
    if direction=="bearish": bull=False
    return {"bullish":bool(bull),"bearish":bool(bear),"broken_high":float(prev.high.max()),"broken_low":float(prev.low.min()),
            "reason":"Close broke prior lookback extreme" if bull or bear else "No close-confirmed structure break"}

def detect_fvg(df):
    d=normalize_ohlcv(df); out=[]
    for i in range(2,len(d)):
        # Three-candle ICT imbalance: candle 1 wick does not overlap candle 3 wick.
        if d.low.iloc[i] > d.high.iloc[i-2]: out.append({"type":"bullish","low":float(d.high.iloc[i-2]),"high":float(d.low.iloc[i]),"index":i})
        if d.high.iloc[i] < d.low.iloc[i-2]: out.append({"type":"bearish","low":float(d.high.iloc[i]),"high":float(d.low.iloc[i-2]),"index":i})
    return out

def detect_displacement(df, body_multiple=1.5, window=10):
    d=normalize_ohlcv(df); body=(d.close-d.open).abs(); baseline=float(body.iloc[-window-1:-1].median()) if len(d)>window else 0
    if baseline<=0: return {"bullish":False,"bearish":False,"body_ratio":None}
    last=float(body.iloc[-1]); ratio=last/baseline
    return {"bullish":bool(d.close.iloc[-1]>d.open.iloc[-1] and ratio>=body_multiple),
            "bearish":bool(d.close.iloc[-1]<d.open.iloc[-1] and ratio>=body_multiple),"body_ratio":ratio}

def premium_discount(df):
    d=normalize_ohlcv(df); hi=float(d.high.max()); lo=float(d.low.min()); eq=(hi+lo)/2; close=float(d.close.iloc[-1])
    return {"high":hi,"low":lo,"equilibrium":eq,"location":"premium" if close>eq else "discount" if close<eq else "equilibrium"}

def detect_order_block(df, direction):
    d=normalize_ohlcv(df)
    for i in range(len(d)-2, max(-1,len(d)-12), -1):
        o,c=float(d.open.iloc[i]),float(d.close.iloc[i])
        if direction=="bullish" and c<o and float(d.close.iloc[-1])>float(d.high.iloc[i]): return {"low":float(d.low.iloc[i]),"high":float(d.high.iloc[i]),"index":i}
        if direction=="bearish" and c>o and float(d.close.iloc[-1])<float(d.low.iloc[i]): return {"low":float(d.low.iloc[i]),"high":float(d.high.iloc[i]),"index":i}
    return None

def verify_htf_alignment(data, direction):
    """Confirm HTF directional alignment from supplied HTF OHLCV MSS + displacement."""
    d=normalize_ohlcv(data)
    mss=detect_mss(d, direction=direction)
    disp=detect_displacement(d)
    return {"aligned":bool(mss[direction] and disp[direction]),"mss":bool(mss[direction]),"displacement":bool(disp[direction]),"direction":direction}

def a_plus_gate(evidence, min_rr=3.0):
    required=["liquidity_target","liquidity_raid","displacement","mss","valid_zone","htf_alignment","defined_stop"]
    missing=[k for k in required if not bool(evidence.get(k))]
    rr=evidence.get("risk_reward")
    if rr is None or float(rr)<min_rr: missing.append(f"risk_reward>={min_rr:g}")
    return {"passed":not missing,"status":"A+" if not missing else "NO TRADE – A+ CONDITIONS NOT COMPLETE","missing":missing}

def analyze_ohlcv(data, htf_aligned=False, min_rr=3.0):
    d=normalize_ohlcv(data); sw=detect_sweep(d); mss=detect_mss(d); disp=detect_displacement(d); fvgs=detect_fvg(d); pdz=premium_discount(d)
    bull_ob=detect_order_block(d,"bullish"); bear_ob=detect_order_block(d,"bearish")
    bull_fvg=any(x["type"]=="bullish" for x in fvgs); bear_fvg=any(x["type"]=="bearish" for x in fvgs)
    bull_zone=bull_fvg or bool(bull_ob); bear_zone=bear_fvg or bool(bear_ob)
    # Price-based illustrative plan, only generated when stop geometry is derivable.
    close=float(d.close.iloc[-1]); atr=float((d.high-d.low).rolling(14).mean().iloc[-1] or 0)
    bull_stop=float(d.low.tail(5).min()); bear_stop=float(d.high.tail(5).max())
    bull_rr=((close+3*(close-bull_stop)-close)/(close-bull_stop)) if close>bull_stop else None
    bear_rr=((bear_stop-3*(bear_stop-close))/(bear_stop-close)) if bear_stop>close else None
    bull_htf=bool(htf_aligned.get("bullish",False)) if isinstance(htf_aligned,dict) else bool(htf_aligned)
    bear_htf=bool(htf_aligned.get("bearish",False)) if isinstance(htf_aligned,dict) else bool(htf_aligned)
    bull=a_plus_gate({"liquidity_target":sw.get("SSL") is not None,"liquidity_raid":sw["bullish"],"displacement":disp["bullish"],"mss":mss["bullish"],"valid_zone":bull_zone,"htf_alignment":bull_htf,"defined_stop":close>bull_stop,"risk_reward":bull_rr},min_rr)
    bear=a_plus_gate({"liquidity_target":sw.get("BSL") is not None,"liquidity_raid":sw["bearish"],"displacement":disp["bearish"],"mss":mss["bearish"],"valid_zone":bear_zone,"htf_alignment":bear_htf,"defined_stop":bear_stop>close,"risk_reward":bear_rr},min_rr)
    return {"sweep":sw,"mss":mss,"displacement":disp,"fvgs":fvgs,"premium_discount":pdz,"order_blocks":{"bullish":bull_ob,"bearish":bear_ob},
            "bullish_gate":bull,"bearish_gate":bear,"data_candles":len(d),"last_close":close,"atr_estimate":atr,
            "probability_estimates":{"bullish":round(50+10*(sw['bullish']+mss['bullish']+disp['bullish']+bull_zone),1),"bearish":round(50+10*(sw['bearish']+mss['bearish']+disp['bearish']+bear_zone),1)},
            "disclaimer":"Heuristic evidence score; probabilities are not calibrated win rates."}

ICT_MODELS = {
 "ICT Liquidity Sweep Reversal": ["Liquidity pool identified","Wick raids pool and closes back inside","Opposing displacement","MSS confirmation","Entry zone and invalidation defined"],
 "ICT MSS + FVG Reversal": ["Liquidity context","Displacement candle","Close-confirmed MSS","Three-candle FVG","Retracement into FVG"],
 "ICT Order Block Reversal": ["Liquidity context","Opposing displacement","Last opposing candle identified","Structure break through block","Retest and invalidation defined"],
 "ICT IFVG Reversal": ["Original FVG identified","Price closes through FVG","Role reversal confirmed","Retest from opposite side","Invalidation defined"],
 "ICT SMT Divergence Reversal": ["Two correlated instruments supplied","Comparable swing points aligned in time","One instrument sweeps while other does not","Structure confirms divergence"],
 "ICT Judas Swing Reversal": ["Session window configured","Initial session expansion identified","Opposing liquidity raid","Reversal displacement and MSS"],
 "ICT Silver Bullet Reversal": ["Timezone-aware Silver Bullet window configured","Liquidity objective identified","Raid and displacement","MSS and FVG","Entry inside window"],
 "ICT Model C Reversal": ["Higher-timeframe narrative supplied","Liquidity raid","Displacement","MSS","Entry PD array and invalidation"],
}

def market_maker_model(data, direction, htf_aligned=False):
    d=normalize_ohlcv(data); sweep=detect_sweep(d); disp=detect_displacement(d); mss=detect_mss(d); fvg=detect_fvg(d); ob=detect_order_block(d,direction)
    raid=sweep["bullish"] if direction=="bullish" else sweep["bearish"]
    displacement=disp[direction]; structure=mss[direction]
    zone=any(x["type"]==direction for x in fvg) or bool(ob)
    pdz=premium_discount(d); location=pdz["location"]==("discount" if direction=="bullish" else "premium")
    accumulation=len(d)>=20 and float((d.high.tail(20).max()-d.low.tail(20).min())/max(abs(d.close.tail(20).mean()),1e-9))<0.025
    # Stages are only asserted from explicit measurable evidence.
    manipulation=bool(raid); distribution=bool(displacement and structure)
    entry_ready=bool(raid and displacement and structure and zone and htf_aligned and location)
    if entry_ready: status="ENTRY READY"
    elif structure and raid and displacement: status="MSS CONFIRMED"
    elif raid: status="LIQUIDITY RAIDED"
    elif accumulation: status="FORMING"
    else: status="NOT DETECTED"
    close=float(d.close.iloc[-1]); prior=d.iloc[-6:-1]
    sl=float(prior.low.min()) if direction=="bullish" else float(prior.high.max())
    risk=abs(close-sl); sign=1 if direction=="bullish" else -1
    invalidated=bool(close<sl) if direction=="bullish" else bool(close>sl)
    if invalidated: status="INVALIDATED"
    targets=[close+sign*risk*x for x in (1,2,3)] if risk else [None]*3
    return {"direction":direction,"status":status,"accumulation":bool(accumulation),"liquidity_raid":bool(raid),"manipulation":manipulation,
            "displacement":bool(displacement),"mss":bool(structure),"fvg":any(x["type"]==direction for x in fvg),"order_block":bool(ob),
            "premium_discount_valid":bool(location),"entry_ready":entry_ready,"entry_zone":ob or next((x for x in reversed(fvg) if x["type"]==direction),None),
            "stop_loss":sl if risk else None,"targets":targets,"score":sum([raid,displacement,structure,zone,location,htf_aligned])*100/6,
            "invalidated":invalidated,
            "note":"Accumulation is a narrow-range heuristic; model phases are not inferred from missing data."}
