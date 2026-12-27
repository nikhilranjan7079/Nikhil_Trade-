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

        # 15 Indicators Calculation
        cdf["EMA50"] = cdf["Close"].ewm(span=50, adjust=False).mean()
        cdf["EMA200"] = cdf["Close"].ewm(span=200, adjust=False).mean()
        cdf["SMA20"] = cdf["Close"].rolling(20).mean()
        cdf["SMA50"] = cdf["Close"].rolling(50).mean()
        std20 = cdf["Close"].rolling(20).std()
        cdf["BB_UP"] = cdf["SMA20"] + 2 * std20
        cdf["BB_DN"] = cdf["SMA20"] - 2 * std20

        tr = pd.concat([
            cdf["High"] - cdf["Low"],
            (cdf["High"] - cdf["Close"].shift()).abs(),
            (cdf["Low"] - cdf["Close"].shift()).abs()
        ], axis=1).max(axis=1)
        atr10 = tr.rolling(10).mean()
        atr20 = tr.rolling(20).mean()
        last_atr = float(atr10.dropna().iloc[-1]) if not atr10.dropna().empty else float(cdf["Close"].iloc[-1]) * 0.005

        # Supertrend (10, 3)
        hl2 = (cdf["High"].values + cdf["Low"].values) / 2.0
        cl_arr = cdf["Close"].values
        a10_arr = atr10.values
        st_val = np.full(len(cl_arr), np.nan)
        st_dir = np.ones(len(cl_arr))
        ub = hl2 + 3.0 * a10_arr
        lb = hl2 - 3.0 * a10_arr
        for idx in range(1, len(cl_arr)):
            if np.isnan(a10_arr[idx]):
                continue
            if not np.isnan(ub[idx - 1]):
                ub[idx] = ub[idx] if (ub[idx] < ub[idx - 1] or cl_arr[idx - 1] > ub[idx - 1]) else ub[idx - 1]
                lb[idx] = lb[idx] if (lb[idx] > lb[idx - 1] or cl_arr[idx - 1] < lb[idx - 1]) else lb[idx - 1]
            if st_dir[idx - 1] == 1:
                st_dir[idx] = -1 if cl_arr[idx] < lb[idx] else 1
            else:
                st_dir[idx] = 1 if cl_arr[idx] > ub[idx] else -1
            st_val[idx] = lb[idx] if st_dir[idx] == 1 else ub[idx]
        cdf["ST_VAL"] = st_val
        cdf["ST_DIR"] = st_dir

        # Donchian & Keltner Channels
        cdf["DC_UP"] = cdf["High"].rolling(20).max()
        cdf["DC_DN"] = cdf["Low"].rolling(20).min()
        kc_m = cdf["Close"].ewm(span=20, adjust=False).mean()
        cdf["KC_UP"] = kc_m + 1.5 * atr20
        cdf["KC_DN"] = kc_m - 1.5 * atr20

        # VWAP
        if "Volume" in cdf and cdf["Volume"].sum() > 0:
            tp = (cdf["High"] + cdf["Low"] + cdf["Close"]) / 3
            cdf["VWAP_C"] = (tp * cdf["Volume"]).cumsum() / cdf["Volume"].replace(0, np.nan).cumsum()
        else:
            cdf["VWAP_C"] = np.nan

        # RSI 14 & MACD (12, 26, 9)
        delta = cdf["Close"].diff()
        gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
        loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
        cdf["RSI14"] = 100 - (100 / (1 + gain / loss.replace(0, np.nan)))
        m_fast = cdf["Close"].ewm(span=12, adjust=False).mean()
        m_slow = cdf["Close"].ewm(span=26, adjust=False).mean()
        cdf["MACD_L"] = m_fast - m_slow
        cdf["MACD_S"] = cdf["MACD_L"].ewm(span=9, adjust=False).mean()
        cdf["MACD_H"] = cdf["MACD_L"] - cdf["MACD_S"]

        # Pivot Points (Classic)
        p_hi, p_lo, p_cl = float(cdf["High"].tail(30).max()), float(cdf["Low"].tail(30).min()), float(cdf["Close"].iloc[-1])
        piv_p = round((p_hi + p_lo + p_cl) / 3, 2)
        piv_r1 = round(2 * piv_p - p_lo, 2)
        piv_s1 = round(2 * piv_p - p_hi, 2)

        candles, e9_d, e21_d, e50_d, e200_d, s20_d, s50_d = [], [], [], [], [], [], []
        bbu_d, bbd_d, st_d, dcu_d, dcd_d, kcu_d, kcd_d, vwap_d, vol_d = [], [], [], [], [], [], [], [], []
        rsi_d, ml_d, ms_d, mh_d = [], [], [], []

        for ts, row in cdf.iterrows():
            t = int(pd.Timestamp(ts).timestamp()) + 19800
            o, h, l, c = round(float(row["Open"]), 2), round(float(row["High"]), 2), round(float(row["Low"]), 2), round(float(row["Close"]), 2)
            candles.append({"time": t, "open": o, "high": h, "low": l, "close": c})
            if "EMA9" in cdf and not np.isnan(row["EMA9"]): e9_d.append({"time": t, "value": round(float(row["EMA9"]), 2)})
            if "EMA21" in cdf and not np.isnan(row["EMA21"]): e21_d.append({"time": t, "value": round(float(row["EMA21"]), 2)})
            if not np.isnan(row["EMA50"]): e50_d.append({"time": t, "value": round(float(row["EMA50"]), 2)})
            if not np.isnan(row["EMA200"]): e200_d.append({"time": t, "value": round(float(row["EMA200"]), 2)})
            if not np.isnan(row["SMA20"]): s20_d.append({"time": t, "value": round(float(row["SMA20"]), 2)})
            if not np.isnan(row["SMA50"]): s50_d.append({"time": t, "value": round(float(row["SMA50"]), 2)})
            if not np.isnan(row["BB_UP"]): bbu_d.append({"time": t, "value": round(float(row["BB_UP"]), 2)})
            if not np.isnan(row["BB_DN"]): bbd_d.append({"time": t, "value": round(float(row["BB_DN"]), 2)})
            if not np.isnan(row["ST_VAL"]): st_d.append({"time": t, "value": round(float(row["ST_VAL"]), 2), "color": "#26a69a" if row["ST_DIR"] == 1 else "#ef5350"})
            if not np.isnan(row["DC_UP"]): dcu_d.append({"time": t, "value": round(float(row["DC_UP"]), 2)})
            if not np.isnan(row["DC_DN"]): dcd_d.append({"time": t, "value": round(float(row["DC_DN"]), 2)})
            if not np.isnan(row["KC_UP"]): kcu_d.append({"time": t, "value": round(float(row["KC_UP"]), 2)})
            if not np.isnan(row["KC_DN"]): kcd_d.append({"time": t, "value": round(float(row["KC_DN"]), 2)})
            if not np.isnan(row["VWAP_C"]): vwap_d.append({"time": t, "value": round(float(row["VWAP_C"]), 2)})
            if "Volume" in cdf and not np.isnan(row["Volume"]) and float(row["Volume"]) > 0:
                vol_d.append({"time": t, "value": float(row["Volume"]), "color": "rgba(38,166,154,0.45)" if c >= o else "rgba(239,83,80,0.45)"})
            if not np.isnan(row["RSI14"]): rsi_d.append({"time": t, "value": round(float(row["RSI14"]), 2)})
            if not np.isnan(row["MACD_L"]): ml_d.append({"time": t, "value": round(float(row["MACD_L"]), 2)})
            if not np.isnan(row["MACD_S"]): ms_d.append({"time": t, "value": round(float(row["MACD_S"]), 2)})
            if not np.isnan(row["MACD_H"]): mh_d.append({"time": t, "value": round(float(row["MACD_H"]), 2), "color": "#26a69a" if row["MACD_H"] >= 0 else "#ef5350"})

        tv_lw_html = f"""
        <style>
          * {{ box-sizing:border-box; }}
          body {{ margin:0; padding:0; background:#131722; font-family:-apple-system,BlinkMacSystemFont,sans-serif; color:#d1d4dc; }}
          .topbar {{ display:flex; align-items:center; gap:5px; padding:5px 8px; background:#1e222d; border-bottom:1px solid #2a2e39; flex-wrap:wrap; position:relative; }}
          .ibtn {{ background:#2a2e39; color:#d1d4dc; border:none; border-radius:4px; padding:4px 8px; font-size:11px; cursor:pointer; font-weight:600; }}
          .ibtn.on {{ background:#2962ff; color:#fff; }}
          .drop {{ position:relative; display:inline-block; }}
          .dmenu {{ display:none; position:absolute; top:28px; left:0; background:#1e222d; border:1px solid #363a45; border-radius:6px; padding:6px; z-index:99; width:210px; max-height:280px; overflow-y:auto; box-shadow:0 6px 18px rgba(0,0,0,0.6); }}
          .dmenu.show {{ display:block; }}
          .ditem {{ display:flex; align-items:center; justify-content:space-between; padding:5px 6px; font-size:12px; cursor:pointer; border-radius:4px; }}
          .ditem:hover {{ background:#2a2e39; }}
          .ditem input {{ accent-color:#2962ff; }}
          #hint {{ font-size:11px; color:#ffeb3b; margin-left:auto; font-weight:600; }}
          .wrap {{ display:flex; width:100%; }}
          .lbar {{ width:36px; background:#1e222d; border-right:1px solid #2a2e39; display:flex; flex-direction:column; align-items:center; padding:4px 0; gap:4px; flex-shrink:0; }}
          .tbtn {{ width:28px; height:28px; background:transparent; color:#b2b5be; border:none; border-radius:4px; font-size:14px; cursor:pointer; display:flex; align-items:center; justify-content:center; }}
          .tbtn:hover {{ background:#2a2e39; color:#fff; }}
          .tbtn.on {{ background:#2962ff; color:#fff; }}
          .tbtn.del {{ color:#ff5252; }}
          .charts {{ flex:1; min-width:0; display:flex; flex-direction:column; }}
          #tvchart {{ width:100%; height:450px; }}
          .subpane {{ width:100%; height:110px; border-top:1px solid #2a2e39; display:none; position:relative; }}
          .plbl {{ position:absolute; top:2px; left:6px; font-size:10px; color:#9598a1; z-index:5; pointer-events:none; }}
        </style>

        <div class="topbar">
          <div class="drop">
            <button class="ibtn on" onclick="togMenu()">ƒx Indicators (15) ▾</button>
            <div class="dmenu" id="indMenu">
              <label class="ditem"><span>EMA 9 (Blue)</span><input type="checkbox" checked onchange="togS('e9',this.checked)"></label>
              <label class="ditem"><span>EMA 21 (Orange)</span><input type="checkbox" checked onchange="togS('e21',this.checked)"></label>
              <label class="ditem"><span>EMA 50 (Purple)</span><input type="checkbox" onchange="togS('e50',this.checked)"></label>
              <label class="ditem"><span>EMA 200 (White)</span><input type="checkbox" onchange="togS('e200',this.checked)"></label>
              <label class="ditem"><span>SMA 20 (Cyan)</span><input type="checkbox" onchange="togS('s20',this.checked)"></label>
              <label class="ditem"><span>SMA 50 (Lime)</span><input type="checkbox" onchange="togS('s50',this.checked)"></label>
              <label class="ditem"><span>VWAP (Yellow)</span><input type="checkbox" onchange="togS('vw',this.checked)"></label>
              <label class="ditem"><span>Bollinger Bands</span><input type="checkbox" onchange="togPair('bbu','bbd',this.checked)"></label>
              <label class="ditem"><span>Supertrend (10,3)</span><input type="checkbox" onchange="togS('st',this.checked)"></label>
              <label class="ditem"><span>Donchian Channel</span><input type="checkbox" onchange="togPair('dcu','dcd',this.checked)"></label>
              <label class="ditem"><span>Keltner Channel</span><input type="checkbox" onchange="togPair('kcu','kcd',this.checked)"></label>
              <label class="ditem"><span>Pivot Points (P/R1/S1)</span><input type="checkbox" onchange="togPivot(this.checked)"></label>
              <label class="ditem"><span>Volume</span><input type="checkbox" checked onchange="togS('vol',this.checked)"></label>
              <label class="ditem"><span>RSI (14) Pane</span><input type="checkbox" onchange="togPane('rsiPane',this.checked)"></label>
              <label class="ditem"><span>MACD (12,26,9) Pane</span><input type="checkbox" onchange="togPane('macdPane',this.checked)"></label>
            </div>
          </div>
          <button class="ibtn" id="qST" onclick="quickT('st','qST')">Supertrend</button>
          <button class="ibtn" id="qVW" onclick="quickT('vw','qVW')">VWAP</button>
          <button class="ibtn" id="qRSI" onclick="quickPane('rsiPane','qRSI')">RSI</button>
          <button class="ibtn" id="qMACD" onclick="quickPane('macdPane','qMACD')">MACD</button>
          <span id="hint">Cursor</span>
        </div>

        <div class="wrap">
          <div class="lbar">
            <button class="tbtn on" id="m_none" title="Cursor" onclick="setMode(null)">⌖</button>
            <button class="tbtn" id="m_trend" title="Trendline" onclick="setMode('trend')">╱</button>
            <button class="tbtn" id="m_ray" title="Ray" onclick="setMode('ray')">↗</button>
            <button class="tbtn" id="m_hline" title="Horizontal Line" onclick="setMode('hline')">─</button>
            <button class="tbtn" id="m_fib" title="Fib Retracement" onclick="setMode('fib')">≡</button>
            <button class="tbtn" id="m_chan" title="Parallel Channel" onclick="setMode('chan')">⫽</button>
            <button class="tbtn" id="m_long" title="Long Position" onclick="setMode('long')" style="color:#26a69a;">▲</button>
            <button class="tbtn" id="m_short" title="Short Position" onclick="setMode('short')" style="color:#ef5350;">▼</button>
            <button class="tbtn" id="m_meas" title="Measure" onclick="setMode('meas')">📏</button>
            <button class="tbtn" id="m_mark" title="Pin Marker" onclick="setMode('mark')">📍</button>
            <button class="tbtn" title="Undo" onclick="undoDraw()">↩</button>
            <button class="tbtn del" title="Clear All" onclick="clearAll()">🗑</button>
          </div>
          <div class="charts">
            <div id="tvchart"></div>
            <div class="subpane" id="rsiPane"><div class="plbl">RSI (14)</div></div>
            <div class="subpane" id="macdPane"><div class="plbl">MACD (12, 26, 9)</div></div>
          </div>
        </div>

        <script src="https://unpkg.com/lightweight-charts@4.1.3/dist/lightweight-charts.standalone.production.js"></script>
        <script>
          const candles = {json.dumps(candles)};
          const lastAtr = {round(last_atr, 2)};
          const baseOpts = {{
            layout: {{ background: {{ color: '#131722' }}, textColor: '#d1d4dc' }},
            grid: {{ vertLines: {{ color: '#1e222d' }}, horzLines: {{ color: '#1e222d' }} }},
            crosshair: {{ mode: LightweightCharts.CrosshairMode.Normal }},
            rightPriceScale: {{ borderColor: '#2a2e39' }},
            timeScale: {{ borderColor: '#2a2e39', timeVisible: true, secondsVisible: false }}
          }};

          const chart = LightweightCharts.createChart(document.getElementById('tvchart'), baseOpts);
          const cSeries = chart.addCandlestickSeries({{
            upColor: '#26a69a', downColor: '#ef5350', borderVisible: false,
            wickUpColor: '#26a69a', wickDownColor: '#ef5350'
          }});
          cSeries.setData(candles);

          const S = {{}};
          const addL = (d, col, w, vis, st=0) => {{
            const s = chart.addLineSeries({{ color: col, lineWidth: w, visible: vis, lineStyle: st, priceLineVisible: false, lastValueVisible: false }});
            s.setData(d); return s;
          }};
          S.e9 = addL({json.dumps(e9_d)}, '#2962ff', 1.5, true);
          S.e21 = addL({json.dumps(e21_d)}, '#ff9800', 1.5, true);
          S.e50 = addL({json.dumps(e50_d)}, '#ab47bc', 1.5, false);
          S.e200 = addL({json.dumps(e200_d)}, '#e0e0e0', 2, false);
          S.s20 = addL({json.dumps(s20_d)}, '#00bcd4', 1.5, false, 2);
          S.s50 = addL({json.dumps(s50_d)}, '#8bc34a', 1.5, false, 2);
          S.vw = addL({json.dumps(vwap_d)}, '#ffeb3b', 1.5, false);
          S.bbu = addL({json.dumps(bbu_d)}, 'rgba(0,188,212,0.7)', 1, false);
          S.bbd = addL({json.dumps(bbd_d)}, 'rgba(0,188,212,0.7)', 1, false);
          S.st = addL({json.dumps(st_d)}, '#26a69a', 2, false);
          S.dcu = addL({json.dumps(dcu_d)}, '#f06292', 1, false, 2);
          S.dcd = addL({json.dumps(dcd_d)}, '#f06292', 1, false, 2);
          S.kcu = addL({json.dumps(kcu_d)}, '#64b5f6', 1, false, 1);
          S.kcd = addL({json.dumps(kcd_d)}, '#64b5f6', 1, false, 1);
          S.vol = chart.addHistogramSeries({{ priceFormat: {{ type: 'volume' }}, priceScaleId: '', visible: true }});
          S.vol.priceScale().applyOptions({{ scaleMargins: {{ top: 0.82, bottom: 0 }} }});
          S.vol.setData({json.dumps(vol_d)});

          // Sub-charts: RSI & MACD
          const rsiChart = LightweightCharts.createChart(document.getElementById('rsiPane'), baseOpts);
          const rsiS = rsiChart.addLineSeries({{ color: '#ab47bc', lineWidth: 1.5 }});
          rsiS.setData({json.dumps(rsi_d)});
          rsiS.createPriceLine({{ price: 70, color: '#ef5350', lineWidth: 1, lineStyle: 2, axisLabelVisible: false }});
          rsiS.createPriceLine({{ price: 30, color: '#26a69a', lineWidth: 1, lineStyle: 2, axisLabelVisible: false }});

          const macdChart = LightweightCharts.createChart(document.getElementById('macdPane'), baseOpts);
          const mhS = macdChart.addHistogramSeries({{ priceLineVisible: false }}); mhS.setData({json.dumps(mh_d)});
          const mlS = macdChart.addLineSeries({{ color: '#2962ff', lineWidth: 1.5, priceLineVisible: false }}); mlS.setData({json.dumps(ml_d)});
          const msS = macdChart.addLineSeries({{ color: '#ff9800', lineWidth: 1.5, priceLineVisible: false }}); msS.setData({json.dumps(ms_d)});

          chart.timeScale().subscribeVisibleLogicalRangeChange(r => {{
            if (r) {{
              rsiChart.timeScale().setVisibleLogicalRange(r);
              macdChart.timeScale().setVisibleLogicalRange(r);
            }}
          }});

          function togMenu() {{ document.getElementById('indMenu').classList.toggle('show'); }}
          function togS(k, v) {{ S[k].applyOptions({{ visible: v }}); }}
          function togPair(a, b, v) {{ S[a].applyOptions({{ visible: v }}); S[b].applyOptions({{ visible: v }}); }}
          function quickT(k, id) {{
            const b = document.getElementById(id); const v = !b.classList.contains('on');
            b.classList.toggle('on', v); S[k].applyOptions({{ visible: v }});
          }}
          function togPane(id, v) {{
            const el = document.getElementById(id);
            el.style.display = v ? 'block' : 'none';
            if (v) {{
              const w = document.getElementById('tvchart').clientWidth;
              if (id === 'rsiPane') {{ rsiChart.applyOptions({{ width: w, height: 110 }}); rsiChart.timeScale().fitContent(); }}
              if (id === 'macdPane') {{ macdChart.applyOptions({{ width: w, height: 110 }}); macdChart.timeScale().fitContent(); }}
            }}
          }}
          function quickPane(id, bid) {{
            const b = document.getElementById(bid); const v = !b.classList.contains('on');
            b.classList.toggle('on', v); togPane(id, v);
          }}

          let pivLines = [];
          function togPivot(v) {{
            pivLines.forEach(l => cSeries.removePriceLine(l)); pivLines = [];
            if (v) {{
              pivLines.push(cSeries.createPriceLine({{ price: {piv_r1}, color: '#ef5350', lineWidth: 1, lineStyle: 2, title: 'R1' }}));
              pivLines.push(cSeries.createPriceLine({{ price: {piv_p}, color: '#ffeb3b', lineWidth: 1, lineStyle: 2, title: 'P' }}));
              pivLines.push(cSeries.createPriceLine({{ price: {piv_s1}, color: '#26a69a', lineWidth: 1, lineStyle: 2, title: 'S1' }}));
            }}
          }}

          // 10 Drawing Tools Logic
          let mode = null, pt1 = null, stack = [], markers = [];
          const hints = {{
            trend: 'Trendline: Tap 2 pts', ray: 'Ray: Tap 2 pts', hline: 'H-Line: Tap chart',
            fib: 'Fib: Tap High & Low', chan: 'Channel: Tap 2 pts', long: 'Long: Tap Entry',
            short: 'Short: Tap Entry', meas: 'Measure: Tap 2 pts', mark: 'Marker: Tap candle'
          }};
          function setMode(m) {{
            mode = m; pt1 = null;
            document.querySelectorAll('.lbar .tbtn').forEach(b => b.classList.remove('on'));
            const active = document.getElementById('m_' + (m || 'none'));
            if (active) active.classList.add('on');
            document.getElementById('hint').innerText = m ? hints[m] : 'Cursor';
          }}

          function undoDraw() {{
            if (!stack.length) return;
            const last = stack.pop();
            if (last.t === 'pl') last.items.forEach(l => cSeries.removePriceLine(l));
            else if (last.t === 'sr') last.items.forEach(s => chart.removeSeries(s));
            else if (last.t === 'mk') {{ markers.pop(); cSeries.setMarkers(markers); }}
          }}
          function clearAll() {{
            while (stack.length) undoDraw();
            setMode(null);
          }}

          chart.subscribeClick(param => {{
            if (!mode || !param.point) return;
            const price = cSeries.coordinateToPrice(param.point.y);
            if (price === null) return;

            if (mode === 'hline') {{
              const pl = cSeries.createPriceLine({{ price, color: '#ffeb3b', lineWidth: 1.5, lineStyle: 2, axisLabelVisible: true, title: 'S/R' }});
              stack.push({{ t: 'pl', items: [pl] }}); setMode(null);
            }} else if (mode === 'long' || mode === 'short') {{
              const isL = mode === 'long';
              const sl = isL ? price - 1.5 * lastAtr : price + 1.5 * lastAtr;
              const tg = isL ? price + 3.0 * lastAtr : price - 3.0 * lastAtr;
              const p1 = cSeries.createPriceLine({{ price, color: '#9e9e9e', lineWidth: 1.5, title: isL ? 'LONG' : 'SHORT' }});
              const p2 = cSeries.createPriceLine({{ price: tg, color: '#26a69a', lineWidth: 1.5, lineStyle: 2, title: 'TARGET' }});
              const p3 = cSeries.createPriceLine({{ price: sl, color: '#ef5350', lineWidth: 1.5, lineStyle: 2, title: 'SL' }});
              stack.push({{ t: 'pl', items: [p1, p2, p3] }}); setMode(null);
            }} else if (mode === 'mark' && param.time) {{
              markers.push({{ time: param.time, position: 'aboveBar', color: '#ffeb3b', shape: 'arrowDown', text: 'Note' }});
              markers.sort((a, b) => a.time - b.time);
              cSeries.setMarkers(markers);
              stack.push({{ t: 'mk' }}); setMode(null);
            }} else if (['trend', 'ray', 'fib', 'chan', 'meas'].includes(mode) && param.time) {{
              if (!pt1) {{
                pt1 = {{ time: param.time, value: price }};
                document.getElementById('hint').innerText = 'Now tap 2nd point';
              }} else {{
                const pt2 = {{ time: param.time, value: price }};
                if (mode === 'fib') {{
                  const diff = pt1.value - pt2.value;
                  const lvls = [[0,'#787b86'],[0.236,'#ef5350'],[0.382,'#ff9800'],[0.5,'#4caf50'],[0.618,'#00bcd4'],[0.786,'#2962ff'],[1,'#787b86']];
                  const pls = lvls.map(([r, col]) => cSeries.createPriceLine({{
                    price: pt2.value + diff * r, color: col, lineWidth: 1, lineStyle: 2, title: (r * 100).toFixed(1) + '%'
                  }}));
                  stack.push({{ t: 'pl', items: pls }}); setMode(null);
                }} else {{
                  const pts = [pt1, pt2].sort((a, b) => a.time - b.time);
                  if (pts[0].time !== pts[1].time) {{
                    let linePts = pts;
                    if (mode === 'ray') {{
                      const endT = candles[candles.length - 1].time;
                      const slope = (pts[1].value - pts[0].value) / (pts[1].time - pts[0].time);
                      linePts = [pts[0], {{ time: endT, value: pts[0].value + slope * (endT - pts[0].time) }}];
                    }}
                    const ls = chart.addLineSeries({{ color: mode === 'meas' ? '#00bcd4' : '#ffeb3b', lineWidth: 2, lineStyle: mode === 'meas' ? 2 : 0, priceLineVisible: false, lastValueVisible: false }});
                    ls.setData(linePts);
                    const sList = [ls];
                    if (mode === 'chan') {{
                      const off = Math.max(Math.abs(pts[1].value - pts[0].value) * 0.4, lastAtr * 2);
                      const ls2 = chart.addLineSeries({{ color: '#2962ff', lineWidth: 1.5, lineStyle: 2, priceLineVisible: false, lastValueVisible: false }});
                      ls2.setData(pts.map(p => ({{ time: p.time, value: p.value + off }})));
                      sList.push(ls2);
                    }}
                    stack.push({{ t: 'sr', items: sList }});
                    if (mode === 'meas') {{
                      const dp = (pt2.value - pt1.value).toFixed(2);
                      const pct = (((pt2.value - pt1.value) / pt1.value) * 100).toFixed(2);
                      setMode(null);
                      document.getElementById('hint').innerText = `Range: ${{dp}} pts (${{pct}}%)`;
                      return;
                    }}
                  }}
                  setMode(null);
                }}
              }}
            }}
          }});

          chart.timeScale().fitContent();
          window.addEventListener('resize', () => {{
            const w = document.getElementById('tvchart').clientWidth;
            chart.applyOptions({{ width: w }});
            rsiChart.applyOptions({{ width: w }});
            macdChart.applyOptions({{ width: w }});
          }});
        </script>
        """
        components.html(tv_lw_html, height=720)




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
