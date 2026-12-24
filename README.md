# ICT Reversal AI Detector V2 — Advanced Android

A responsive Streamlit application for evidence-based ICT-style OHLCV analysis, market-maker model heuristics (MMSM/MMBM), multi-pair CSV scanning, risk sizing, screenshot inspection experiments, and an optional Gemini conversational assistant.

> **Important:** This is educational analytical software, not financial advice. It does not execute trades, predict guaranteed outcomes, or provide calibrated win rates. Technical detections are heuristic approximations of ICT concepts. A+ status is deliberately blocked whenever required evidence (including explicitly supplied higher-timeframe alignment) is missing. Screenshot CV is experimental and does not infer precise prices from pixels.

## Features

- 28 Forex major/minor pairs (no exotics) and the 33 requested crypto symbols.
- Screenshot-first chart workflow: upload PNG/JPG/WEBP chart images for optional Gemini vision interpretation plus experimental OpenCV image-quality/color cues. Optional CSV OHLCV ingestion remains available for numeric liquidity sweep, MSS, FVG, displacement, swing, order-block and premium/discount detection.
- Strict A+ gate: target, raid, displacement, MSS, valid zone, HTF alignment, stop and configurable minimum R:R.
- Eight separate reversal-model evidence checklists.
- MMSM and MMBM stage/status panels across supplied timeframe datasets; entry-ready is gated by raid, displacement, MSS, PD array and HTF alignment.
- Gemini primary + three backup slots, bounded exponential retries, 429 quota separation, 503 temporary failover, auth error handling and logs.
- Optional CCXT crypto exchange symbol validation and OHLCV adapter; no assumption that every exchange supports every symbol.
- Risk sizing, session clock (IANA zones; DST-aware), JSON/Markdown reports and CSV scanner export.
- OpenCV/Pillow screenshot quality and color/edge heuristic experiment.

## Installation (Python 3.11+)

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux/Android Pydroid/Termux: source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

On Android Chrome, the easiest supported route is to deploy to Streamlit Community Cloud and open the app URL in Chrome. Running Streamlit directly on Android via Termux/Pydroid may be constrained by native OpenCV wheels and device resources; it is not the recommended deployment path.

## Gemini API setup

1. Create an API key in [Google AI Studio](https://aistudio.google.com/app/apikey).
2. For local development, copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and insert the key. Alternatively set `GEMINI_API_KEY` in the environment.
3. On Streamlit Community Cloud, add `GEMINI_API_KEY` in **App → Settings → Secrets**.
4. Configure primary and three backup model IDs in Settings. Defaults are `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`, `gemini-3.8-flash`, and `gemini-3.6-flash`. These are documented model identifiers, not a promise that every project has free-tier entitlement or quota for every model. Confirm availability and limits in the current [model documentation](https://ai.google.dev/gemini-api/docs/models), [pricing/free-tier page](https://ai.google.dev/gemini-api/docs/pricing), and your [AI Studio rate-limit dashboard](https://aistudio.google.com/).
5. The app never displays the API key. Do not commit `.streamlit/secrets.toml` or `.env`.

### 503, 429 and key errors

- HTTP 503/500/502/504 and timeout-like failures receive bounded exponential backoff, then the next configured model is attempted.
- HTTP 429 / quota errors are classified separately and the next configured model is attempted without treating quota as transient overload.
- HTTP 401/403 stops model fallback and asks you to check key permissions/project access.
- If all models fail, deterministic analysis remains available. Check project eligibility and per-model quotas; do not enable billing unless you intend to use paid services.

## Run locally

```bash
streamlit run app.py
```

Open the local URL shown in the terminal. Select **ICT Chart Analyzer**, choose market/symbol/timeframe, upload a CSV with `open, high, low, close` columns (optional `timestamp, volume`), and analyze. Multiple screenshots can be uploaded together and an optional HTF screenshot can be attached for visual context. HTF alignment is not verified by screenshots; use numeric HTF OHLCV candles for that gate.

## OHLCV CSV format

```csv
timestamp,open,high,low,close,volume
2026-01-01T00:00:00Z,1.1000,1.1020,1.0990,1.1010,1234
```

Timestamps are parsed as UTC. At least five valid candles are required. Do not combine different symbols/timeframes in a single file.

## Market data

- **Crypto:** Settings offers optional CCXT exchange metadata checks (Binance, Bybit, OKX, KuCoin) and spot/swap selection. Exchange listing and symbol syntax vary. The adapter validates actual exchange markets before fetching. It does not claim every pair is listed.
- **Forex:** no broker credentials or live Forex feed are bundled. Connect a broker/provider adapter of your choice or upload OHLCV CSV. Never interpret CSV as live unless its source/freshness is known.
- Data status remains uploaded/connected as appropriate; no synthetic price feed is used.

## Scanner

Open **Multi-Pair Scanner**, filter/search supported symbols, select symbols, upload one CSV for each symbol, and run. Export the resulting CSV. It is a file-driven scanner, not a continuous live scanner unless you add and configure a real provider.

## MMSM / MMBM and multi-timeframe

MMSM evaluates bearish BSL raid, bearish displacement, MSS, bearish FVG/OB and premium context. MMBM evaluates bullish SSL raid, bullish displacement, MSS, bullish FVG/OB and discount context. The current UI evaluates the supplied timeframe and does not infer missing Daily/H4/H1/M15/M5/M1 datasets. Entry-ready requires a manually verified HTF alignment input. “Accumulation” is only a narrow-range proxy, not a definitive institutional phase label.

## GitHub and Streamlit Community Cloud

1. Create a private or public GitHub repository.
2. Commit the project files except secrets, `.env`, virtualenv and caches.
3. Push to GitHub.
4. In [Streamlit Community Cloud](https://share.streamlit.io/), create an app, choose repository/branch, and set `app.py` as the main file.
5. Add `GEMINI_API_KEY` under app Secrets if AI is desired. Do not store it in source control.
6. Deploy and open the URL in Android Chrome. The interface uses Streamlit responsive layout and a compact dark theme.

## Testing

```bash
python -m compileall -q .
pytest -q
```

Unit tests cover pair universes and unsupported symbols, A+ evidence gating and missing HTF alignment, liquidity sweep/MSS/FVG detectors, risk sizing, Gemini fallback on mocked 503/429 and auth/quota separation, and timezone/session handling.

## Limitations / extension points

- ICT concepts are discretionary; code definitions are transparent approximations, not canonical universal definitions.
- Equal highs/lows and swing structure are candidates; no tick/order-book liquidity is available from OHLCV alone.
- Previous day/week and session highs/lows require timezone-aware intraday data and are not declared confirmed by the core detector.
- SMT requires two synchronized instruments and is presented as a checklist only until paired data is supplied.
- Screenshot CV does not locate chart axes or produce precise prices. Annotation currently returns the original image pending chart-specific calibration.
- Forex pip value is account-currency and broker dependent; adjust pip value per lot before relying on the calculated size.
- Market data adapter is optional; provider rate limits, symbols, and product types differ.
