from __future__ import annotations
import json, os
from io import BytesIO
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from config import *
from pair_manager import list_pairs, market_category, UnsupportedSymbolError
from market_data import CSVAdapter, CCXTAdapter, MarketDataError
from ict_engine import analyze_ohlcv, market_maker_model, ICT_MODELS, a_plus_gate, verify_htf_alignment
from risk_manager import calculate_position_size
from session_manager import session_status
from scanner import scan_frames
from computer_vision import inspect_chart
from gemini_client import GeminiClient, GeminiError, GeminiAuthError, GeminiQuotaError
from report_generator import build_report, report_markdown, to_json

st.set_page_config(page_title=APP_NAME,page_icon="📉",layout="wide",initial_sidebar_state="expanded")
st.markdown("""<style>
:root{color-scheme:dark} .stApp{background:#0b1118;color:#e6edf3}.block-container{padding-top:1.2rem;max-width:1400px}
[data-testid="stMetric"]{background:#121d29;border:1px solid #243447;padding:12px;border-radius:12px}
section[data-testid="stSidebar"]{background:#101923}.stButton>button{border-radius:9px;min-height:42px}
[data-testid="stFileUploader"]{border:1px dashed #41556b;border-radius:12px;padding:8px}
@media(max-width:700px){.block-container{padding:1rem .7rem}.stMetric{padding:8px}}
</style>""",unsafe_allow_html=True)

if "chat" not in st.session_state: st.session_state.chat=[]
if "analysis" not in st.session_state: st.session_state.analysis=None
if "frames" not in st.session_state: st.session_state.frames={}

with st.sidebar:
    st.title("ICT REVERSAL AI")
    page=st.radio("Workspace",["Dashboard","ICT Chart Analyzer","Multi-Pair Scanner","Liquidity Map","Reversal Models","Risk Manager","AI Trading Assistant","Settings"],label_visibility="collapsed")
    st.divider(); st.caption("Market evidence engine · No auto execution")
    st.caption("Display timezone: Asia/Kolkata")

def get_secret(name, default=""):
    try: return st.secrets.get(name,default)
    except Exception: return os.getenv(name,default)

def make_client():
    models=[st.session_state.get("model_0",GEMINI_DEFAULTS[0]),st.session_state.get("model_1",GEMINI_DEFAULTS[1]),st.session_state.get("model_2",GEMINI_DEFAULTS[2]),st.session_state.get("model_3",GEMINI_DEFAULTS[3])]
    return GeminiClient(api_key=get_secret("GEMINI_API_KEY",os.getenv("GEMINI_API_KEY","")),models=models)

def load_csv(upload):
    if upload is None: return None
    if upload.size>MAX_CSV_MB*1024*1024: st.error("CSV exceeds 20 MB upload limit."); return None
    try:
        df=CSVAdapter().load(upload)
        from ict_engine import normalize_ohlcv
        return normalize_ohlcv(df)
    except Exception as e: st.error(f"CSV validation failed: {e}"); return None

def show_analysis(symbol, tf, df, htf_alignment=None):
    htf_alignment=htf_alignment or {"bullish":False,"bearish":False}
    a=analyze_ohlcv(df,htf_aligned=htf_alignment,min_rr=float(st.session_state.get("min_rr",3)))
    st.session_state.analysis={"symbol":symbol,"timeframe":tf,"result":a,"data":df,"htf_alignment":htf_alignment}
    return a

def render_summary(a):
    c=st.columns(4)
    c[0].metric("Last close",f"{a['last_close']:.6g}")
    c[1].metric("Bullish estimate",f"{a['probability_estimates']['bullish']}%")
    c[2].metric("Bearish estimate",f"{a['probability_estimates']['bearish']}%")
    c[3].metric("Candle count",a["data_candles"])
    c1,c2=st.columns(2)
    for col,key,label in [(c1,"bullish_gate","Bullish A+ gate"),(c2,"bearish_gate","Bearish A+ gate")]:
        with col:
            st.subheader(label); g=a[key]
            st.success("A+ evidence complete") if g["passed"] else st.error(g["status"])
            if g["missing"]: st.write("Missing: "+", ".join(g["missing"]))
    with st.expander("Technical evidence"):
        st.json({k:v for k,v in a.items() if k not in ("probability_estimates",)})
    st.caption(a["disclaimer"])

def show_mm_panels(df, htf):
    htf=htf or {}
    bull=market_maker_model(df,"bullish",bool(htf.get("bullish",False))); bear=market_maker_model(df,"bearish",bool(htf.get("bearish",False)))
    cols=st.columns(2)
    for col,obj,title in [(cols[0],bear,"MMSM · Market Maker Sell Model"),(cols[1],bull,"MMBM · Market Maker Buy Model")]:
        with col:
            st.subheader(title); st.metric("Status",obj["status"]); st.metric("Setup score",f"{obj['score']:.0f}/100")
            for key,label in [("accumulation","Accumulation"),("liquidity_raid","Liquidity raid"),("manipulation","Manipulation"),("displacement","Displacement"),("mss","MSS"),("fvg","FVG"),("order_block","Order Block"),("premium_discount_valid","Premium/Discount location")]:
                st.write(("✅ " if obj[key] else "— ")+label)
            st.write("Entry zone:",obj["entry_zone"] or "Not identified")
            st.write("SL:",obj["stop_loss"]); st.write("TP1 / TP2 / TP3:",obj["targets"])
            st.caption(obj["note"])
    if not bull["entry_ready"] and not bear["entry_ready"]: st.warning("NO CONFIRMED MARKET MAKER MODEL – WAIT")
    st.subheader("MMSM vs MMBM comparison")
    st.dataframe(pd.DataFrame([{"Evidence":"Liquidity raid","MMSM":bear["liquidity_raid"],"MMBM":bull["liquidity_raid"]},{"Evidence":"Displacement","MMSM":bear["displacement"],"MMBM":bull["displacement"]},{"Evidence":"MSS","MMSM":bear["mss"],"MMBM":bull["mss"]},{"Evidence":"Entry ready","MMSM":bear["entry_ready"],"MMBM":bull["entry_ready"]},{"Evidence":"Score","MMSM":bear["score"],"MMBM":bull["score"]}]),use_container_width=True,hide_index=True)
    return bear,bull

st.title("📉 ICT Reversal AI Detector V2")
st.caption("Evidence-first chart analysis · Forex & crypto · Android-friendly layout")

if page=="Dashboard":
    st.info("Data is not live until you connect a provider or upload OHLCV. No prices are fabricated.")
    if st.session_state.analysis:
        state=st.session_state.analysis; st.subheader(f"{state['symbol']} · {state['timeframe']}"); render_summary(state["result"]); show_mm_panels(state["data"],False)
    else:
        st.markdown("### Start with chart data")
        st.write("Open **ICT Chart Analyzer** and upload chart screenshots for Gemini vision analysis. For numeric confirmations, use the optional OHLCV section.")
    st.subheader("Session clock")
    s=session_status(display_timezone=DEFAULT_TIMEZONE); st.write(f"UTC: {s['utc']} · Local: {s['local']}")
    st.write(" · ".join(f"{k}: {'ACTIVE' if v else 'inactive'}" for k,v in s["sessions"].items()))
    st.subheader("Gemini status"); st.write("Configured" if get_secret("GEMINI_API_KEY") else "Not configured — deterministic analysis remains available")
    st.caption("No trade is automatically executed. Estimates are not calibrated win rates.")

elif page=="ICT Chart Analyzer":
    st.subheader("Screenshot-first ICT vision analyzer")
    st.info("Upload chart screenshots directly. Gemini vision can describe visible structure; OpenCV adds experimental image-quality and color cues. Screenshot pixels cannot verify exact prices, precise FVG boundaries, or an A+ setup.")
    c1,c2,c3=st.columns(3)
    category=c1.selectbox("Market",["Forex","Crypto"])
    symbols=list_pairs(category)
    symbol=c2.selectbox("Symbol",symbols,index=0)
    tf=c3.selectbox("Screenshot timeframe",TIMEFRAMES,index=6)
    screenshots=st.file_uploader("Upload chart screenshot(s) — PNG, JPG or WEBP",type=["png","jpg","jpeg","webp"],accept_multiple_files=True,key="vision_charts")
    htf_screens=st.file_uploader("Optional higher-timeframe screenshot(s) — for visual context only",type=["png","jpg","jpeg","webp"],accept_multiple_files=True,key="vision_htf")
    if st.button("Analyze uploaded chart images",type="primary",use_container_width=True):
        if not screenshots:
            st.warning("Upload at least one chart screenshot first.")
        else:
            client=make_client()
            vision_items=[]
            for idx,img in enumerate(screenshots):
                try:
                    raw=img.getvalue()
                    cv=inspect_chart(raw)
                    mime=img.type or "image/png"
                    prompt=(
                        "You are an ICT chart-reading assistant. Inspect only what is visibly present in this screenshot. "
                        f"Instrument selected by user: {symbol}. User-supplied timeframe label: {tf}. "
                        "Return sections: (1) visible chart context and screenshot quality, (2) apparent swing highs/lows and visible liquidity candidates, "
                        "(3) possible sweep/raid evidence, (4) possible displacement/MSS/BOS evidence, (5) possible FVG/IFVG/OB zones, "
                        "(6) bullish and bearish scenario, (7) what cannot be verified. "
                        "For every technical observation use one of: VISUALLY SUGGESTED, NOT VISIBLE, or CANNOT VERIFY. "
                        "Do not invent prices, candle values, timestamps, session highs/lows, HTF alignment, or confirmation. "
                        "Do not call a setup A+ or ENTRY READY from an image alone. Explain that exact levels require calibrated price axis or OHLCV data."
                    )
                    try:
                        result=client.generate_image(prompt,raw,mime_type=mime)
                        analysis_text=result.text
                        model_used=result.model
                    except GeminiError as e:
                        analysis_text=f"Gemini vision unavailable: {e}. OpenCV-only inspection is shown; no ICT conditions can be confirmed from this fallback."
                        model_used="Unavailable"
                    vision_items.append({"name":img.name,"timeframe":tf,"vision":analysis_text,"model":model_used,"cv":{k:v for k,v in cv.items() if k not in ("image","annotated")}})
                    with st.expander(f"{img.name} · {tf}",expanded=True):
                        st.image(cv["image"],caption=f"Original screenshot · {cv['quality']}",use_container_width=True)
                        st.markdown(analysis_text)
                        st.caption(f"Vision model: {model_used} · CV quality: {cv['quality']} · {cv['warning']}")
                except Exception as e:
                    st.error(f"Could not inspect {img.name}: {e}")
            for idx,img in enumerate(htf_screens or []):
                try:
                    cv=inspect_chart(img.getvalue())
                    st.image(cv["image"],caption=f"HTF visual context only · {img.name}",use_container_width=True)
                    vision_items.append({"name":img.name,"timeframe":"HTF (user supplied)","vision":"Higher-timeframe screenshot supplied as visual context only. Numeric HTF alignment is NOT VERIFIED.","model":"Not analyzed","cv":{k:v for k,v in cv.items() if k not in ("image","annotated")}})
                except Exception as e: st.error(f"Could not inspect HTF image {img.name}: {e}")
            if vision_items:
                st.session_state.chart_vision={"symbol":symbol,"timeframe":tf,"items":vision_items}
                st.success(f"Inspected {len(vision_items)} screenshot(s). Visual observations are not numeric confirmations.")
                st.warning("NO TRADE – A+ CONDITIONS NOT COMPLETE. Image-only analysis cannot verify exact entry, stop, targets, risk/reward, or numeric higher-timeframe alignment.")
                st.download_button("Download image analysis JSON",json.dumps(st.session_state.chart_vision,indent=2,default=str),file_name=f"{symbol}_{tf}_vision_analysis.json",mime="application/json",use_container_width=True)
    if st.session_state.get("chart_vision"):
        st.subheader("Latest screenshot analysis")
        st.caption(f"{st.session_state.chart_vision['symbol']} · {len(st.session_state.chart_vision['items'])} image(s)")
        for item in st.session_state.chart_vision["items"]:
            with st.expander(f"{item['name']} · {item['timeframe']}"):
                st.markdown(item["vision"])
                st.json(item["cv"])
    with st.expander("Advanced numeric mode — optional OHLCV CSV"):
        st.caption("Use this only when you have real candle data. Numeric ICT detectors and the A+ gate run on OHLCV, not screenshot pixels.")
        upload=st.file_uploader("OHLCV CSV (timestamp, open, high, low, close, optional volume)",type=["csv"],key="numeric_ohlcv")
        htf_upload=st.file_uploader("Optional higher-timeframe OHLCV CSV (required for numeric HTF alignment)",type=["csv"],key="numeric_htf_csv")
        df=load_csv(upload); htf_df=load_csv(htf_upload) if htf_upload else None
        htf_alignment={"bullish":False,"bearish":False}
        if htf_df is not None:
            try:
                htf_alignment={"bullish":verify_htf_alignment(htf_df,"bullish")["aligned"],"bearish":verify_htf_alignment(htf_df,"bearish")["aligned"]}
                st.caption(f"Numeric HTF evidence: bullish={htf_alignment['bullish']} · bearish={htf_alignment['bearish']}")
            except Exception as e: st.warning(f"HTF evidence unavailable: {e}")
        if df is not None and st.button("Run numeric OHLCV analysis",key="run_numeric_analysis",use_container_width=True):
            try:
                a=show_analysis(symbol,tf,df,htf_alignment); st.success("Numeric analysis complete")
                render_summary(a)
                fig=go.Figure(data=[go.Candlestick(open=df.open,high=df.high,low=df.low,close=df.close,name=symbol)])
                fig.update_layout(template="plotly_dark",height=420,xaxis_rangeslider_visible=False,margin=dict(l=8,r=8,t=25,b=8))
                st.plotly_chart(fig,use_container_width=True); show_mm_panels(df,htf_alignment)
                rep=build_report(symbol,tf,a)
                st.download_button("Download numeric JSON report",to_json(rep),file_name=f"{symbol}_{tf}_ict_report.json",mime="application/json")
            except Exception as e: st.error(str(e))

elif page=="Multi-Pair Scanner":
    cat=st.selectbox("Category",["All","Forex","Crypto"]); pairs=list_pairs(cat)
    query=st.text_input("Search symbols").upper().strip(); pairs=[p for p in pairs if query in p]
    selected=st.multiselect("Pairs to scan",pairs,default=pairs[:min(5,len(pairs))])
    st.caption("Upload one OHLCV CSV per selected symbol below. Scanner is not live without a connected data provider.")
    frames={}
    for sym in selected:
        f=st.file_uploader(f"{sym} OHLCV CSV",type=["csv"],key=f"scan_{sym}")
        if f: 
            d=load_csv(f)
            if d is not None: frames[sym]=d
    if st.button("Run scanner",type="primary",use_container_width=True):
        if not frames: st.warning("Upload at least one CSV.")
        else:
            result=scan_frames(frames); st.session_state.scan_result=result; st.dataframe(result,use_container_width=True,hide_index=True)
    if "scan_result" in st.session_state:
        st.download_button("Export scanner CSV",st.session_state.scan_result.to_csv(index=False),"ict_scanner.csv","text/csv",use_container_width=True)

elif page=="Liquidity Map":
    st.subheader("Liquidity levels from latest analyzed dataset")
    if st.session_state.analysis:
        a=st.session_state.analysis["result"]; st.write("BSL candidate:",a["sweep"].get("BSL")); st.write("SSL candidate:",a["sweep"].get("SSL")); st.write("Equal highs/lows:",a["premium_discount"] if "premium_discount" in a else a["premium_discount"] if "premium_discount" in a else "See details")
        st.json(a["premium_discount"])
    else: st.info("Analyze OHLCV first. Liquidity levels are candidates, not guaranteed resting orders.")

elif page=="Reversal Models":
    st.subheader("Eight ICT reversal profiles")
    for name,checks in ICT_MODELS.items():
        with st.expander(name):
            st.write("Evidence checklist")
            for check in checks: st.write("☐ "+check)
            st.caption("Checklist is informational; the A+ gate still requires verified numeric OHLCV evidence and HTF alignment.")
    if st.session_state.analysis:
        state=st.session_state.analysis; df=state["data"]; show_mm_panels(df,state.get("htf_alignment",{}))
    else: st.info("Upload data in Chart Analyzer to evaluate MMSM / MMBM heuristics.")

elif page=="Risk Manager":
    st.subheader("Position sizing calculator")
    c=st.columns(2)
    balance=c[0].number_input("Account balance",min_value=1.0,value=10000.0); risk=c[1].number_input("Risk %",min_value=0.01,max_value=100.0,value=1.0)
    c=st.columns(2); entry=c[0].number_input("Entry",min_value=0.00000001,value=1.1000,format="%.8f"); stop=c[1].number_input("Stop-loss",min_value=0.00000001,value=1.0950,format="%.8f")
    direction=st.selectbox("Direction",["long","short"]); market=st.selectbox("Instrument type",["forex","crypto"]); pip=st.number_input("Forex pip size (ignored for crypto)",min_value=0.00000001,value=0.0001,format="%.8f"); spread=st.number_input("Spread in price units",min_value=0.0,value=0.0); fee=st.number_input("Fee rate per side (e.g. 0.0004)",min_value=0.0,value=0.0,format="%.6f")
    if st.button("Calculate position size",type="primary",use_container_width=True):
        try:
            r=calculate_position_size(balance,risk,entry,stop,direction,market,pip_size=pip,spread=spread,fee_rate=fee)
            st.metric("Risk amount",f"{r.risk_amount:.2f}"); st.metric("Position size (lots for forex / units for crypto)",f"{r.position_size:.6g}"); st.write("Stop distance:",r.stop_distance); st.write("TP1 / TP2 / TP3:",r.tp_prices)
        except Exception as e: st.error(str(e))
    st.caption("Forex pip value varies by pair, quote currency and account currency. Configure broker-specific pip value before using a live order ticket.")

elif page=="AI Trading Assistant":
    st.subheader("ICT Assistant")
    if st.button("Clear chat"): st.session_state.chat=[]; st.rerun()
    for msg in st.session_state.chat:
        with st.chat_message(msg["role"]): st.markdown(msg["content"])
    prompt=st.chat_input("Ask about liquidity, MSS, FVG, OB, bias, or your uploaded chart…")
    if prompt:
        st.session_state.chat.append({"role":"user","content":prompt})
        context="No chart analysis currently loaded. Do not claim chart evidence."
        if st.session_state.get("chart_vision"):
            context += "\nLatest screenshot vision context (visual suggestions only; not numeric confirmation): " + json.dumps(st.session_state.chart_vision,default=str)
        if st.session_state.analysis:
            state=st.session_state.analysis; context=f"Latest analysis for {state['symbol']} {state['timeframe']}: {json.dumps(state['result'],default=str)}"
        system="You are an educational ICT trading assistant. Explain concepts carefully. Never invent price data, confirmed chart evidence, or HTF alignment. Treat probabilities as heuristic estimates, never win rates. Do not promise profit or execute trades."
        try:
            response=make_client().generate(system+"\nChart context: "+context+"\nConversation: "+"\n".join(x['role']+": "+x['content'] for x in st.session_state.chat[-8:]))
            answer=response.text+f"\n\n_Model: {response.model}_"
        except GeminiAuthError as e: answer=f"Gemini authentication issue: {e}"
        except GeminiQuotaError as e: answer=f"Gemini quota issue: {e}"
        except GeminiError as e: answer=f"Gemini unavailable: {e}\n\nI can still explain general ICT concepts if you ask with no chart-specific assumptions."
        st.session_state.chat.append({"role":"assistant","content":answer}); st.rerun()

elif page=="Settings":
    st.subheader("Provider and model settings")
    st.write("Gemini API key is read from Streamlit Secrets or GEMINI_API_KEY environment variable. It is never displayed.")
    st.markdown("[Create/check a Gemini API key](https://aistudio.google.com/app/apikey) · [Model list](https://ai.google.dev/gemini-api/docs/models) · [Pricing and free tier](https://ai.google.dev/gemini-api/docs/pricing)")
    st.caption("Google's model availability and free-tier quotas can change and may vary by project. Confirm each model in AI Studio before use.")
    for i,label in enumerate(["Primary model","Backup model 1","Backup model 2","Backup model 3"]):
        st.text_input(label,value=st.session_state.get(f"model_{i}",GEMINI_DEFAULTS[i]),key=f"model_{i}")
    st.number_input("Minimum A+ risk/reward",min_value=1.0,max_value=10.0,value=3.0,step=0.25,key="min_rr")
    st.subheader("Optional crypto exchange adapter")
    exchange=st.selectbox("Exchange",["binance","bybit","okx","kucoin"]); market_type=st.selectbox("Market type",["spot","swap"],help="Swap represents perpetual/swap markets when supported by exchange.")
    if st.button("Check exchange availability"):
        try:
            syms=CCXTAdapter(exchange,market_type).available_symbols(); st.success(f"Loaded {len(syms)} exchange symbols. Pair availability is exchange-specific.")
        except Exception as e: st.error(str(e))
    st.info("Forex providers are not bundled with credentials. Connect a broker/data API adapter or use CSV upload. No Forex live data is fabricated.")
    st.write("Gemini key configured:",bool(get_secret("GEMINI_API_KEY")))

st.divider(); st.caption("Educational software only · Not financial advice · No automatic order execution · Verify data, spreads, fees and broker specifications.")
