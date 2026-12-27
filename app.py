import os
from datetime import datetime, timedelta, timezone
import numpy as np
import pandas as pd
import requests
import streamlit as st
import yfinance as yf

st.set_page_config(page_title="Nikhil AI Trade Pro", page_icon="📊", layout="wide")
IST = timezone(timedelta(hours=5, minutes=30))

def get_secret(key: str) -> str:
    try:
        if key in st.secrets:
            return str(st.secrets[key]).strip()
    except Exception:
        pass
    return os.environ.get(key, "").strip()

GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
GEMINI_MODEL = get_secret("GEMINI_MODEL") or "gemini-2.5-flash"
TELEGRAM_BOT_TOKEN = get_secret("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = get_secret("TELEGRAM_CHAT_ID")

def send_telegram(message: str):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return False, "Telegram Bot Token ya Chat ID Secrets mein missing hai."
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    try:
        res = requests.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": message}, timeout=15)
        data = res.json()
        if res.status_code == 200 and data.get("ok"):
            return True, "Telegram par message bhej diya gaya!"
        return False, f"Telegram Error: {data.get('description', res.text)}"
    except Exception as e:
        return False, f"Connection Error: {e}"

def ask_gemini(prompt: str) -> str:
    if not GEMINI_API_KEY:
        return "GEMINI_API_KEY Secrets mein missing hai."
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}"
    try:
        res = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=30)
        data = res.json()
        if res.status_code != 200:
            err = data.get("error", {}).get("message", res.text)
            return f"Gemini Error ({GEMINI_MODEL}): {err}"
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as e:
        return f"Gemini Connection Error: {e}"

@st.cache_data(ttl=30)
def fetch_data(symbol: str, period: str, interval: str) -> pd.DataFrame:
    try:
        df = yf.download(symbol, period=period, interval=interval, progress=False, auto_adjust=False)
        if df is None or df.empty:
            return pd.DataFrame()
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df.dropna(subset=["Open", "High", "Low", "Close"]).copy()
        df = df[~df.index.duplicated(keep="last")].sort_index()
        if df.index.tz is None:
            df.index = df.index.tz_localize("UTC").tz_convert("Asia/Kolkata")
        else:
            df.index = df.index.tz_convert("Asia/Kolkata")
        return df
    except Exception:
        return pd.DataFrame()

def analyze_df(df: pd.DataFrame, is_intraday: bool = True) -> dict:
    if df.empty or len(df) < 15:
        return {}
    close, high, low = df["Close"].astype(float), df["High"].astype(float), df["Low"].astype(float)
    ema9 = float(close.ewm(span=9, adjust=False).mean().iloc[-1])
    ema21 = float(close.ewm(span=21, adjust=False).mean().iloc[-1])
    delta = close.diff()
    g_last = float(delta.clip(lower=0).rolling(14).mean().iloc[-1])
    l_last = float((-delta.clip(upper=0)).rolling(14).mean().iloc[-1])
    if np.isnan(g_last) or np.isnan(l_last):
        rsi = 50.0
    elif l_last == 0:
        rsi = 100.0 if g_last > 0 else 50.0
    else:
        rsi = 100.0 - (100.0 / (1.0 + g_last / l_last))

    tr = pd.concat([high - low, (high - close.shift()).abs(), (low - close.shift()).abs()], axis=1).max(axis=1)
    atr_s = tr.rolling(14).mean().dropna()
    price = float(close.iloc[-1])
    atr = float(atr_s.iloc[-1]) if not atr_s.empty else price * 0.004
    prev_c = float(close.iloc[-2]) if len(close) >= 2 else price
    chg_pct = ((price - prev_c) / prev_c * 100.0) if prev_c else 0.0

    vwap, vol_ratio = None, None
    if "Volume" in df and df["Volume"].sum() > 0:
        vol = df["Volume"].astype(float)
        avg_v = float(vol.tail(20).mean())
        if avg_v > 0:
            vol_ratio = round(float(vol.iloc[-1]) / avg_v, 2)
        if is_intraday:
            td = df[df.index.date == df.index[-1].date()]
            if td["Volume"].sum() > 0:
                tp = (td["High"].astype(float) + td["Low"].astype(float) + td["Close"].astype(float)) / 3.0
                vwap = float((tp * td["Volume"].astype(float)).sum() / td["Volume"].astype(float).sum())

    score = 1 if ema9 > ema21 else -1
    if vwap is not None:
        score += 1 if price > vwap else -1
    if rsi >= 55:
        score += 1
    elif rsi <= 45:
        score -= 1
    sig = "BUY" if score >= 2 else ("SELL" if score <= -2 else "WAIT")
    win = min(30, len(df))
    return {
        "price": price, "chg_pct": chg_pct, "ema9": ema9, "ema21": ema21,
        "rsi": rsi, "atr": atr, "vwap": vwap, "vol_ratio": vol_ratio,
        "sig": sig, "sup": float(low.tail(win).min()), "res": float(high.tail(win).max()),
        "last_time": df.index[-1].strftime("%d-%b %H:%M" if is_intraday else "%d-%b-%y"),
    }

st.title("📊 Nikhil AI Trade Pro (Data Mode)")
PRESETS = {"NIFTY 50": "^NSEI", "BANKNIFTY": "^NSEBANK", "SENSEX": "^BSESN", "RELIANCE": "RELIANCE.NS", "HDFCBANK": "HDFCBANK.NS", "Custom Ticker": ""}
c1, c2, c3, c4 = st.columns([2, 1.4, 1.2, 1])
choice = c1.selectbox("Symbol", list(PRESETS.keys()), index=1)
symbol = c1.text_input("Ticker (e.g. TCS.NS)", value="INFY.NS").strip().upper() if choice == "Custom Ticker" else PRESETS[choice]
exec_tf = c2.selectbox("Setup Timeframe", ["1m", "2m", "5m", "15m", "1h", "1d"], index=2)
risk_rs = c3.number_input("Risk (₹)", min_value=100, value=1000, step=100)
if c4.button("🔄 Refresh"):
    st.cache_data.clear()
    st.rerun()
if not symbol:
    st.stop()

TF_PLAN = [
    ("1m", "2d", True, "Quick Scalp / Flow"),
    ("2m", "5d", True, "Micro Momentum"),
    ("5m", "5d", True, "Intraday Entry (Best)"),
    ("15m", "1mo", True, "Structure / S-R (Best)"),
    ("1h", "3mo", True, "Trend Bias"),
    ("1d", "6mo", False, "Major Levels / Swing"),
]
tv_sym = "NSE:NIFTY" if symbol == "^NSEI" else ("NSE:BANKNIFTY" if symbol == "^NSEBANK" else ("BSE:SENSEX" if symbol == "^BSESN" else ("NSE:" + symbol.replace(".NS", "") if symbol.endswith(".NS") else symbol)))
st.caption(f"{symbol} | {datetime.now(IST).strftime('%d-%b %I:%M:%S %p IST')} | [Open {tv_sym} Chart ↗](https://www.tradingview.com/chart/?symbol={tv_sym})")

mtf_dfs, mtf_info, mtf_rows, buy_cnt, sell_cnt = {}, {}, [], 0, 0
for tf, per, intra, best_for in TF_PLAN:
    d = fetch_data(symbol, per, tf)
    mtf_dfs[tf] = d
    info = analyze_df(d, is_intraday=intra)
    mtf_info[tf] = info
    if not info:
        continue
    if info["sig"] == "BUY": buy_cnt += 1
    elif info["sig"] == "SELL": sell_cnt += 1
    mtf_rows.append({
        "TF": tf, "Best For": best_for, "Signal": info["sig"],
        "LTP": round(info["price"], 2), "Chg%": f"{info['chg_pct']:+.2f}%",
        "Trend": "UP" if info["ema9"] > info["ema21"] else "DOWN",
        "RSI(14)": round(info["rsi"], 1),
        "VWAP": round(info["vwap"], 2) if info["vwap"] is not None else "N/A",
        "Vol x": info["vol_ratio"] if info["vol_ratio"] is not None else "N/A",
        "ATR": round(info["atr"], 2), "Last Bar": info["last_time"],
    })

ddf = mtf_dfs.get("1d", pd.DataFrame())
vix_df = fetch_data("^INDIAVIX", "5d", "1d")
vix_txt = f"{float(vix_df['Close'].iloc[-1]):.2f}" if not vix_df.empty else "N/A"
pdh = pdl = pdc = piv_p = r1 = r2 = r3 = s1 = s2 = s3 = None
if not ddf.empty:
    prev = ddf.iloc[-2] if (ddf.index[-1].date() == datetime.now(IST).date() and len(ddf) >= 2) else ddf.iloc[-1]
    pdh, pdl, pdc = float(prev["High"]), float(prev["Low"]), float(prev["Close"])
    piv_p = (pdh + pdl + pdc) / 3.0
    r1, s1 = 2 * piv_p - pdl, 2 * piv_p - pdh
    r2, s2 = piv_p + (pdh - pdl), piv_p - (pdh - pdl)
    r3, s3 = pdh + 2 * (piv_p - pdl), pdl - 2 * (pdh - piv_p)

tab1, tab2 = st.tabs(["📡 Live Data & Setups", "🤖 AI Market View"])
with tab1:
    cur = mtf_info.get(exec_tf) or {}
    if not cur:
        st.error(f"{symbol} ({exec_tf}) ka data abhi available nahi hai.")
        summary_text = f"No data for {symbol} ({exec_tf})"
    else:
        price, atr, sig = cur["price"], cur["atr"], cur["sig"]
        sl_dist = max(atr * 1.5, price * 0.0015)
        qty = max(0, int(risk_rs / sl_dist)) if sl_dist > 0 else 0
        sl, t1, t2 = (price + sl_dist, price - sl_dist * 1.5, price - sl_dist * 2.5) if sig == "SELL" else (price - sl_dist, price + sl_dist * 1.5, price + sl_dist * 2.5)

        m1, m2, m3, m4 = st.columns(4)
        m1.metric(f"LTP ({exec_tf})", f"{price:.2f}", f"{cur['chg_pct']:+.2f}%")
        m2.metric("Signal", sig, f"MTF: {buy_cnt}B / {sell_cnt}S")
        m3.metric("India VIX", vix_txt, f"RSI: {cur['rsi']:.1f}")
        m4.metric(f"Qty (₹{int(risk_rs)} risk)", qty, f"SL: {sl_dist:.1f} pts")

        vwap_txt = f"{cur['vwap']:.2f}" if cur["vwap"] is not None else "N/A"
        vol_txt = f"{cur['vol_ratio']}x" if cur["vol_ratio"] is not None else "N/A"
        pdh_txt, pdl_txt = (f"{pdh:.2f}", f"{pdl:.2f}") if pdh is not None else ("N/A", "N/A")
        st.write(f"**PDH:** {pdh_txt} | **PDL:** {pdl_txt} | **VWAP:** {vwap_txt} | **Vol:** {vol_txt} | **Sup:** {cur['sup']:.2f} | **Res:** {cur['res']:.2f}")

        if piv_p is not None:
            st.dataframe(pd.DataFrame([
                {"Type": "Resistance", "L1": f"R1: {r1:.2f}", "L2": f"R2: {r2:.2f}", "L3": f"R3: {r3:.2f}"},
                {"Type": "Pivot", "L1": f"P: {piv_p:.2f}", "L2": "-", "L3": "-"},
                {"Type": "Support", "L1": f"S1: {s1:.2f}", "L2": f"S2: {s2:.2f}", "L3": f"S3: {s3:.2f}"},
            ]), hide_index=True, use_container_width=True)

        st.subheader("All Timeframes Scanner (1m → 1d)")
        st.dataframe(pd.DataFrame(mtf_rows), hide_index=True, use_container_width=True)

        st.subheader(f"Recent 12 Candles ({exec_tf} - IST)")
        raw_df = mtf_dfs[exec_tf].tail(12).copy().sort_index(ascending=False)
        st.dataframe(pd.DataFrame({
            "Time (IST)": raw_df.index.strftime("%d-%b %H:%M" if exec_tf != "1d" else "%d-%b-%y"),
            "Open": raw_df["Open"].astype(float).round(2).values,
            "High": raw_df["High"].astype(float).round(2).values,
            "Low": raw_df["Low"].astype(float).round(2).values,
            "Close": raw_df["Close"].astype(float).round(2).values,
            "Range": (raw_df["High"].astype(float) - raw_df["Low"].astype(float)).round(2).values,
            "Volume": raw_df["Volume"].fillna(0).astype(int).values if "Volume" in raw_df else 0,
        }), hide_index=True, use_container_width=True)

        lbl = "Bullish" if sig == "BUY" else ("Bearish" if sig == "SELL" else "Neutral / Wait (Ref Long)")
        summary_text = (
            f"Nikhil AI Trade Pro Alert\nSymbol: {symbol} ({exec_tf})\n"
            f"Price: {price:.2f} | VIX: {vix_txt}\nSignal: {sig} ({lbl}) | MTF: {buy_cnt}B/{sell_cnt}S\n"
            f"RSI(14): {cur['rsi']:.1f} | EMA9: {cur['ema9']:.2f} | EMA21: {cur['ema21']:.2f}\n"
            f"VWAP: {vwap_txt} | PDH: {pdh_txt} | PDL: {pdl_txt}\n"
            f"Support: {cur['sup']:.2f} | Resistance: {cur['res']:.2f}\n"
            f"Entry: {price:.2f} | SL: {sl:.2f} ({sl_dist:.1f} pts) | Qty: {qty}\n"
            f"Target 1: {t1:.2f} | Target 2: {t2:.2f}"
        )
        st.subheader("Trade Setup Summary")
        st.code(summary_text)
        if st.button("Send Summary to Telegram"):
            ok, msg = send_telegram(summary_text)
            st.success(msg) if ok else st.error(msg)

with tab2:
    st.subheader("Gemini AI Market View")
    if st.button("Generate AI Analysis"):
        with st.spinner("AI data analyze kar raha hai..."):
            mtf_snap = "\n".join([f"{r['TF']} ({r['Best For']}): {r['Signal']} | LTP {r['LTP']} | RSI {r['RSI(14)']} | Trend {r['Trend']}" for r in mtf_rows])
            prompt = f"Tum ek disciplined Indian stock/market analyst ho. Is multi-timeframe data ke basis par Hinglish mein short, clear view do (Trend, Best Timeframe Setup, Key Levels, Risk Warning):\n{summary_text}\n\n{mtf_snap}"
            st.session_state["last_ai"] = ask_gemini(prompt)
    if "last_ai" in st.session_state:
        st.write(st.session_state["last_ai"])
        if st.button("Send AI Analysis to Telegram"):
            ok, msg = send_telegram(f"AI Analysis ({symbol}):\n\n{st.session_state['last_ai'][:3500]}")
            st.success(msg) if ok else st.error(msg)
