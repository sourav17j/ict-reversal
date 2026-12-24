import json
from datetime import datetime, timezone

def build_report(symbol, timeframe, analysis, extra=None):
    return {"generated_at":datetime.now(timezone.utc).isoformat(),"symbol":symbol,"timeframe":timeframe,"data_source":"user-provided OHLCV unless otherwise stated","analysis":analysis,"extra":extra or {},
            "disclaimer":"Educational technical-analysis aid only. No guaranteed outcomes; estimates are not win rates. Verify all market data and risk independently."}

def report_markdown(report):
    a=report["analysis"]
    return f"# ICT Analysis — {report['symbol']} ({report['timeframe']})\n\nGenerated: {report['generated_at']}\n\n- Last close: {a.get('last_close')}\n- Bullish A+ gate: {a.get('bullish_gate',{}).get('status')}\n- Bearish A+ gate: {a.get('bearish_gate',{}).get('status')}\n- Bullish missing evidence: {', '.join(a.get('bullish_gate',{}).get('missing',[]))}\n- Bearish missing evidence: {', '.join(a.get('bearish_gate',{}).get('missing',[]))}\n\n{report['disclaimer']}\n"

def to_json(report): return json.dumps(report,indent=2,default=str)
