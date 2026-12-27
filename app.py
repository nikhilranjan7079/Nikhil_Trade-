import os
import requests
import numpy as np
import pandas as pd
import yfinance as yf
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Nikhil AI Trade Pro", page_icon="📈", layout="wide")

def get_secret(key: str) -> str:
    try:
        if key in st.secrets:
            return str(st.secrets[key]).strip()
    except Exception:
        pass
    return os.environ.get(key, "").strip()

GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
TELEGRAM_BOT_TOKEN = get_secret("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = get_secret("TELEGRAM_CHAT_ID")

def send_telegram(message: str):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return False, "Telegram Bot Token ya Chat ID Secrets mein missing hai."
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    try:
        res = requests.post(
            url,
            json={"chat_id": TELEGRAM_CHAT_ID, "text": message},
            timeout=15,
        )
        data = res.json()
        if res.status_code == 200 and data.get("ok"):
            return True, "Telegram par message bhej diya gaya!"
        return False, f"Telegram Error: {data.get('description', res.text)}"
    except Exception as e:
        return False, f"Connection Error: {e}"

@st.cache_data(ttl=60)
def fetch_data(symbol: str, period: str, interval: str) -> pd.DataFrame:
    df = yf.download(symbol, period=period, interval=interval, progress=False)
    if df is None or df.empty:
        return pd.DataFrame()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.dropna().copy()
    return df

def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df["EMA9"] = df["Close"].ewm(span=9, adjust=False).mean()
    df["EMA21"] = df["Close"].ewm(span=21, adjust=False).mean()
    delta = df["Close"].diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0, np.nan)
    df["RSI"] = 100 - (100 / (1 + rs))
    high_low = df["High"] - df["Low"]
    high_close = (df["High"] - df["Close"].shift()).abs()
    low_close = (df["Low"] - df["Close"].shift()).abs()
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    df["ATR"] = tr.rolling(14).mean()
    return df

def ask_gemini(prompt: str):
    if not GEMINI_API_KEY:
        return "API Key Streamlit Secrets mein set nahi hai."
    key = GEMINI_API_KEY.strip()
    if key.startswith("Gsk_"):
        key = "g" + key[1:]
    try:
        import requests
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        models_resp = requests.get("https://api.groq.com/openai/v1/models", headers=headers, timeout=15)
        if models_resp.status_code != 200:
            return f"Groq Models Error {models_resp.status_code}: {models_resp.text}"
        all_models = [
            m["id"] for m in models_resp.json().get("data", [])
            if m.get("active", True) and "id" in m
        ]
        skip = ("whisper", "guard", "tts", "orpheus", "playai", "embed", "rerank", "audio", "speech", "moderation")
        chat_models = [m for m in all_models if not any(s in m.lower() for s in skip)]
        chat_models.sort(key=lambda m: (0 if any(k in m.lower() for k in ("llama", "qwen", "gpt", "gemma", "deepseek")) else 1, m))
        last_err = ""
        for model_name in chat_models[:8]:
            r = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers=headers,
                json={"model": model_name, "messages": [{"role": "user", "content": prompt}]},
                timeout=30,
            )
            if r.status_code == 200:
                return r.json()["choices"][0]["message"]["content"]
            last_err = f"{model_name} ({r.status_code}): {r.text}"
        return f"AI Error: {last_err} | Available: {chat_models[:8] or all_models[:8]}"
    except Exception as e:
        return f"AI Library Error: {e}"



st.title("📈 Nikhil AI Trade Pro")
st.caption("Live Market Chart, Support/Resistance, AI Setup & Telegram Alerts")

PRESETS = {
    "NIFTY 50": "^NSEI",
    "BANK NIFTY": "^NSEBANK",
    "RELIANCE": "RELIANCE.NS",
    "HDFC BANK": "HDFCBANK.NS",
    "TCS": "TCS.NS",
    "BTC / USD": "BTC-USD",
    "GOLD": "GC=F",
    "Custom Symbol": "CUSTOM",
}

with st.sidebar:
    st.header("Settings")
    choice = st.selectbox("Market / Stock", list(PRESETS.keys()))
    if PRESETS[choice] == "CUSTOM":
        symbol = st.text_input("Ticker likhein (e.g. SBIN.NS, ETH-USD)", value="SBIN.NS").strip()
    else:
        symbol = PRESETS[choice]
    interval = st.selectbox("Timeframe", ["5m", "15m", "30m", "1h", "1d"], index=1)
    period_map = {"5m": "5d", "15m": "5d", "30m": "1mo", "1h": "1mo", "1d": "6mo"}
    period = period_map[interval]
    if st.button("🔄 Refresh Data"):
        st.cache_data.clear()
        st.rerun()

df = fetch_data(symbol, period, interval)
if df.empty or len(df) < 25:
    st.error(f"'{symbol}' ka data nahi mila. Sahi ticker check karein ya thodi der baad refresh karein.")
    st.stop()

df = add_indicators(df)
latest = df.iloc[-1]
price = float(latest["Close"])
ema9 = float(latest["EMA9"])
ema21 = float(latest["EMA21"])
rsi = float(latest["RSI"]) if not np.isnan(latest["RSI"]) else 50.0
atr = float(latest["ATR"]) if not np.isnan(latest["ATR"]) else price * 0.005

recent = df.tail(30)
support = float(recent["Low"].min())
resistance = float(recent["High"].max())

if ema9 > ema21 and 45 <= rsi <= 70:
    signal = "BUY (Bullish)"
    sl = price - 1.5 * atr
    t1 = price + 1.5 * atr
    t2 = price + 3.0 * atr
elif ema9 < ema21 and 30 <= rsi <= 55:
    signal = "SELL (Bearish)"
    sl = price + 1.5 * atr
    t1 = price - 1.5 * atr
    t2 = price - 3.0 * atr
else:
    signal = "WAIT (Sideways / Overextended)"
    sl = support
    t1 = resistance
    t2 = resistance + atr

summary_text = (
    f"Nikhil AI Trade Pro Alert\n"
    f"Symbol: {symbol} ({interval})\n"
    f"Price: {price:.2f}\n"
    f"Signal: {signal}\n"
    f"RSI(14): {rsi:.1f} | EMA9: {ema9:.2f} | EMA21: {ema21:.2f}\n"
    f"Support: {support:.2f} | Resistance: {resistance:.2f}\n"
    f"Entry: {price:.2f} | SL: {sl:.2f}\n"
    f"Target 1: {t1:.2f} | Target 2: {t2:.2f}"
)

tab1, tab2 = st.tabs(["Live Chart, S&R & Setup", "AI Trade Analysis"])

with tab1:
    risk_rs = st.sidebar.number_input("Max Risk / Trade (₹)", min_value=100, value=1000, step=100)

    @st.fragment(run_every=15)
    def live_dynamic_sr():
        from datetime import datetime, timezone, timedelta
        import yfinance as yf
        if hasattr(fetch_data, "clear"):
            fetch_data.clear()
        ldf = fetch_data(symbol, period, interval)
        if ldf.empty or len(ldf) < 10:
            return
        ldf = add_indicators(ldf)
        last = ldf.iloc[-1]
        cur_p = float(last["Close"])
        e9, e21 = float(last["EMA9"]), float(last["EMA21"])
        r_val = float(last["RSI"]) if not np.isnan(last["RSI"]) else 50.0
        cur_atr = float(last["ATR"]) if not np.isnan(last["ATR"]) else cur_p * 0.005
        sig = "BUY" if (e9 > e21 and 45 <= r_val <= 70) else ("SELL" if (e9 < e21 and 30 <= r_val <= 55) else "WAIT")
        gap = max(cur_atr * 0.5, cur_p * 0.0015)

        highs, lows = ldf["High"].values, ldf["Low"].values
        sw_highs, sw_lows = [], []
        for i in range(2, len(ldf) - 2):
            if highs[i] == np.max(highs[i-2:i+3]):
                sw_highs.append(float(highs[i]))
            if lows[i] == np.min(lows[i-2:i+3]):
                sw_lows.append(float(lows[i]))

        def pick_levels(cands, is_res):
            pts = sorted([x for x in cands if (x > cur_p if is_res else x < cur_p)], reverse=not is_res)
            picked = []
            for p in pts:
                if all(abs(p - x) >= gap for x in picked):
                    picked.append(p)
                if len(picked) == 3:
                    break
            while len(picked) < 3:
                base = picked[-1] if picked else cur_p
                picked.append(base + (cur_atr * 1.5 if is_res else -cur_atr * 1.5))
            return picked

        r1, r2, r3 = pick_levels(sw_highs, True)
        s1, s2, s3 = pick_levels(sw_lows, False)

        # Live S/R Weakness Detector (last 15 candles)
        rec = ldf.tail(15)
        s1_hits = int((rec["Low"] <= s1 * 1.0015).sum())
        r1_hits = int((rec["High"] >= r1 * 0.9985).sum())
        if cur_p <= s1 * 1.002 and (s1_hits >= 2 or r_val < 40):
            sr_status, sr_col = f"⚠️ S1 Weakening ({s1_hits}x tested)", "#ff5252"
        elif cur_p >= r1 * 0.998 and (r1_hits >= 2 or r_val > 60):
            sr_status, sr_col = f"🔥 R1 Weakening ({r1_hits}x tested)", "#00c853"
        elif cur_p <= s1 * 1.003:
            sr_status, sr_col = "🟡 Price Near S1 Support", "#ffb300"
        elif cur_p >= r1 * 0.997:
            sr_status, sr_col = "🟡 Price Near R1 Resistance", "#ffb300"
        else:
            sr_status, sr_col = "✅ S/R Levels Holding", "#8b949e"

        # VWAP & Volume Spike
        vol_sum = float(ldf["Volume"].sum()) if "Volume" in ldf else 0.0
        if vol_sum > 0:
            vwap_val = float((ldf["Close"] * ldf["Volume"]).sum() / vol_sum)
            vwap_txt = f"{vwap_val:.1f} ({'↑' if cur_p > vwap_val else '↓'})"
            avg_vol = float(ldf["Volume"].tail(20).mean())
            cur_vol = float(last["Volume"])
            vol_txt = "HIGH 🔥" if (avg_vol > 0 and cur_vol > avg_vol * 1.5) else "Normal"
        else:
            vwap_txt, vol_txt = "N/A", "N/A"

        # India VIX
        try:
            vdf = yf.download("^INDIAVIX", period="2d", interval="1d", progress=False)
            if isinstance(vdf.columns, pd.MultiIndex):
                vdf.columns = vdf.columns.get_level_values(0)
            vix_txt = f"{float(vdf['Close'].iloc[-1]):.2f}" if not vdf.empty else "N/A"
        except Exception:
            vix_txt = "N/A"

        # PDH / PDL (Previous Day High & Low)
        try:
            ddf = yf.download(symbol, period="5d", interval="1d", progress=False)
            if isinstance(ddf.columns, pd.MultiIndex):
                ddf.columns = ddf.columns.get_level_values(0)
            if len(ddf) >= 2:
                pdh_txt = f"{float(ddf['High'].iloc[-2]):.1f}"
                pdl_txt = f"{float(ddf['Low'].iloc[-2]):.1f}"
            else:
                pdh_txt, pdl_txt = "N/A", "N/A"
        except Exception:
            pdh_txt, pdl_txt = "N/A", "N/A"

        # 1H Multi-Timeframe Trend
        try:
            hdf = yf.download(symbol, period="10d", interval="1h", progress=False)
            if isinstance(hdf.columns, pd.MultiIndex):
                hdf.columns = hdf.columns.get_level_values(0)
            if len(hdf) >= 21:
                h_e9 = float(hdf["Close"].ewm(span=9).mean().iloc[-1])
                h_e21 = float(hdf["Close"].ewm(span=21).mean().iloc[-1])
                mtf_txt = "BULL 🟢" if h_e9 > h_e21 else "BEAR 🔴"
            else:
                mtf_txt = "N/A"
        except Exception:
            mtf_txt = "N/A"

        # Position Size / Qty Calculator
        sl_dist = max(cur_atr * 1.5, cur_p * 0.002)
        qty = max(1, int(risk_rs / sl_dist))

        ist_now = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%I:%M:%S %p")
        sig_col = "#00c853" if sig == "BUY" else ("#ff5252" if sig == "SELL" else "#ffb300")
        box_html = (
            '<div style="background:#161b22;border:1px solid #2d333b;border-radius:10px;padding:10px 12px;margin-bottom:8px;font-family:sans-serif;">'
            '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">'
            f'<div><span style="font-size:18px;font-weight:700;color:#fff;">{cur_p:.2f}</span>'
            f'<span style="background:{sig_col};color:#000;font-size:11px;font-weight:700;padding:2px 7px;border-radius:5px;margin-left:6px;">{sig}</span></div>'
            f'<span style="font-size:11px;color:#8b949e;">15s | {ist_now}</span>'
            '</div>'
            f'<div style="font-size:12px;font-weight:600;color:{sr_col};margin-bottom:6px;">{sr_status}</div>'
            '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:6px;text-align:center;margin-bottom:5px;font-size:11px;background:#0d1117;padding:5px;border-radius:6px;color:#c9d1d9;">'
            f'<div><b>VIX:</b> {vix_txt}</div><div><b>1H:</b> {mtf_txt}</div><div><b>Vol:</b> {vol_txt}</div>'
            '</div>'
            '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:6px;text-align:center;margin-bottom:5px;font-size:11px;background:#0d1117;padding:5px;border-radius:6px;color:#c9d1d9;">'
            f'<div><b>PDH:</b> {pdh_txt}</div><div><b>PDL:</b> {pdl_txt}</div><div><b>VWAP:</b> {vwap_txt}</div>'
            '</div>'
            '<div style="display:flex;justify-content:space-between;font-size:11px;background:#1c2128;padding:5px 8px;border-radius:6px;margin-bottom:6px;color:#e6edf3;">'
            f'<span><b>Qty (₹{risk_rs} risk):</b> {qty}</span><span><b>SL:</b> {sl_dist:.1f} pts</span>'
            '</div>'
            '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:6px;text-align:center;margin-bottom:6px;">'
            f'<div style="background:#261619;border-radius:6px;padding:5px 2px;"><div style="font-size:10px;color:#ff6b6b;">R1</div><div style="font-size:13px;font-weight:700;color:#fff;">{r1:.2f}</div></div>'
            f'<div style="background:#261619;border-radius:6px;padding:5px 2px;"><div style="font-size:10px;color:#ff6b6b;">R2</div><div style="font-size:13px;font-weight:700;color:#fff;">{r2:.2f}</div></div>'
            f'<div style="background:#261619;border-radius:6px;padding:5px 2px;"><div style="font-size:10px;color:#ff6b6b;">R3</div><div style="font-size:13px;font-weight:700;color:#fff;">{r3:.2f}</div></div>'
            '</div>'
                            '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:6px;text-align:center;">'
            f'<div style="background:#13261d;border-radius:6px;padding:5px 2px;"><div style="font-size:10px;color:#26a69a;">S1</div><div style="font-size:13px;font-weight:700;color:#fff;">{s1:.2f}</div></div>'
            f'<div style="background:#13261d;border-radius:6px;padding:5px 2px;"><div style="font-size:10px;color:#26a69a;">S2</div><div style="font-size:13px;font-weight:700;color:#fff;">{s2:.2f}</div></div>'
            f'<div style="background:#13261d;border-radius:6px;padding:5px 2px;"><div style="font-size:10px;color:#26a69a;">S3</div><div style="font-size:13px;font-weight:700;color:#fff;">{s3:.2f}</div></div>'
            '</div></div>'
        )
        st.markdown(box_html, unsafe_allow_html=True)

    live_dynamic_sr()

    import json
    import streamlit.components.v1 as components

    tv_link_sym = "NSE:NIFTY" if symbol == "^NSEI" else ("NSE:BANKNIFTY" if symbol == "^NSEBANK" else ("BSE:SENSEX" if symbol == "^BSESN" else ("NSE:" + symbol.replace(".NS", "") if symbol.endswith(".NS") else symbol)))
    st.markdown(f'<div style="text-align:right;margin-bottom:4px;"><a href="https://www.tradingview.com/chart/?symbol={tv_link_sym}" target="_blank" style="color:#2962ff;font-size:12px;text-decoration:none;font-weight:600;">Open {tv_link_sym} on TradingView ↗</a></div>', unsafe_allow_html=True)

    cdf = fetch_data(symbol, period, interval)
    if not cdf.empty:
        cdf = add_indicators(cdf).copy()
        cdf = cdf[~cdf.index.duplicated(keep="last")].sort_index()
        candles, ema9_data, ema21_data = [], [], []
        for ts, row in cdf.iterrows():
            t = int(pd.Timestamp(ts).timestamp()) + 19800
            candles.append({"time": t, "open": round(float(row["Open"]), 2), "high": round(float(row["High"]), 2), "low": round(float(row["Low"]), 2), "close": round(float(row["Close"]), 2)})
            if "EMA9" in cdf and not np.isnan(row["EMA9"]):
                ema9_data.append({"time": t, "value": round(float(row["EMA9"]), 2)})
            if "EMA21" in cdf and not np.isnan(row["EMA21"]):
                ema21_data.append({"time": t, "value": round(float(row["EMA21"]), 2)})

        tv_lw_html = f"""
        <div id="tvchart" style="width:100%;height:500px;background:#131722;border-radius:8px;overflow:hidden;"></div>
        <script src="https://unpkg.com/lightweight-charts@4.1.3/dist/lightweight-charts.standalone.production.js"></script>
        <script>
          const chart = LightweightCharts.createChart(document.getElementById('tvchart'), {{
            layout: {{ background: {{ color: '#131722' }}, textColor: '#d1d4dc' }},
            grid: {{ vertLines: {{ color: '#1e222d' }}, horzLines: {{ color: '#1e222d' }} }},
            crosshair: {{ mode: LightweightCharts.CrosshairMode.Normal }},
            rightPriceScale: {{ borderColor: '#2a2e39' }},
            timeScale: {{ borderColor: '#2a2e39', timeVisible: true, secondsVisible: false }},
          }});
          const cSeries = chart.addCandlestickSeries({{
            upColor: '#26a69a', downColor: '#ef5350', borderVisible: false,
            wickUpColor: '#26a69a', wickDownColor: '#ef5350'
          }});
          cSeries.setData({json.dumps(candles)});
          const e9 = chart.addLineSeries({{ color: '#2962ff', lineWidth: 1.5 }});
          e9.setData({json.dumps(ema9_data)});
          const e21 = chart.addLineSeries({{ color: '#ff9800', lineWidth: 1.5 }});
          e21.setData({json.dumps(ema21_data)});
          chart.timeScale().fitContent();
          window.addEventListener('resize', () => chart.applyOptions({{ width: document.getElementById('tvchart').clientWidth }}));
        </script>
        """
        components.html(tv_lw_html, height=510)




    st.subheader("Trade Setup Summary")
    st.code(summary_text)

    if st.button("📩 Test / Send Summary to Telegram"):
        ok, msg = send_telegram(summary_text)
        if ok:
            st.success(msg)
        else:
            st.error(msg)

with tab2:
    st.subheader("Gemini AI Market View")
    if st.button("🤖 Generate AI Analysis"):
        with st.spinner("AI chart analyze kar raha hai..."):
            prompt = (
                f"Tum ek disciplined Indian stock/market technical analyst ho. "
                f"Is data ke basis par Hinglish mein short, clear analysis do "
                f"(Trend, Key Levels, Risk Warning):\n{summary_text}"
            )
            ai_reply = ask_gemini(prompt)
            st.session_state["last_ai"] = ai_reply

    if "last_ai" in st.session_state:
        st.write(st.session_state["last_ai"])
        if st.button("📩 Send AI Analysis to Telegram"):
            ok, msg = send_telegram(f"AI Analysis ({symbol}):\n\n{st.session_state['last_ai'][:3500]}")
            if ok:
                st.success(msg)
            else:
                st.error(msg)
