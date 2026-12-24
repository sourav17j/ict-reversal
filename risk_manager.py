from dataclasses import dataclass

@dataclass
class RiskResult:
    risk_amount: float
    stop_distance: float
    position_size: float
    rr: float
    tp_prices: list

def calculate_position_size(balance, risk_percent, entry, stop, direction="long", market="crypto", pip_size=None, pip_value_per_lot=10.0, contract_size=1.0, spread=0.0, fee_rate=0.0, targets_r=(1,2,3)):
    vals=[balance,risk_percent,entry,stop]
    if any(float(x)<=0 for x in vals): raise ValueError("Balance, risk %, entry and stop must be positive.")
    if risk_percent>100: raise ValueError("Risk percentage cannot exceed 100%.")
    if direction not in ("long","short"): raise ValueError("direction must be long or short")
    dist=abs(entry-stop)
    if (direction=="long" and stop>=entry) or (direction=="short" and stop<=entry): raise ValueError("Stop-loss is on the wrong side of entry.")
    risk=balance*risk_percent/100
    friction=max(0,float(spread))+max(0,float(entry)*float(fee_rate)*2)
    effective=dist+friction
    if market.lower()=="forex":
        if not pip_size or pip_size<=0: pip_size=0.0001
        pips=effective/pip_size
        size=risk/(pips*pip_value_per_lot) if pips else 0
    else:
        size=risk/(effective*contract_size) if effective else 0
    sign=1 if direction=="long" else -1
    tps=[entry+sign*dist*r for r in targets_r]
    return RiskResult(risk,dist,size,dist and dist/dist, tps)
