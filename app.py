import os
from datetime import datetime, timedelta, timezone
import numpy as np
import pandas as pd
import requests
import streamlit as st
import yfinance as yf

st.set_page_config(page_title="Nikhil Scalp Pro", page_icon="⚡", layout="wide")
IST = timezone(timedelta(hours=5, minutes=30))

st.markdown("""<style>
.block-container{padding:.45rem .65rem 1rem!important;max-width:1100px!important}
header[data-testid="stHeader"],footer{display:none!important}
div[data-testid="stVerticalBlock"]{gap:.38rem!important}
.stTabs [data-baseweb="tab-list"]{gap:4px!important;margin-bottom:2px!important}
.stTabs [data-baseweb="tab"]{padding:4px 10px!important;font-size:12px!important}
.bar{display:flex;justify-content:space-between;align-items:center;font-size:11px;color:#cbd5e1;background:#111827;border:1px solid #1f2937;border-radius:8px;padding:5px 9px}
.bar a{color:#60a5fa;text-decoration:none;font-weight:600}
.dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:#22c55e;margin-right:5px}
.g4{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin-top:4px}
.g3{display:grid;grid-template-columns:repeat(3,1fr);gap:5px;margin-top:4px}
.cd{background:#0f172a;border:1px solid #1e293b;border-radius:9px;padding:6px 8px}
.lb{font-size:10px;color:#94a3b8;font-weight:600;letter-spacing:.2px}
.vl{font-size:15px;font-weight:700;color:#f8fafc;line-height:1.25}
.sb{font-size:10px;color:#cbd5e1;line-height:1.25}
.b-buy{color:#052e16;background:#22c55e;border-radius:5px;padding:1px 7px;font-size:11px;font-weight:800}
.b-sell{color:#450a0a;background:#ef4444;border-radius:5px;padding:1px 7px;font-size:11px;font-weight:800}
.b-wait{color:#422006;background:#facc15;border-radius:5px;padding:1px 7px;font-size:11px;font-weight:800}
.pv{border-radius:6px;padding:5px 3px;text-align:center;font-size:11px;font-weight:700;line-height:1.25}
.pr{background:#3b1116;color:#fca5a5;border:1px solid #7f1d1d}
.pp{background:#332a0d;color:#fde047;border:1px solid #854d0e;margin-top:4px}
.ps{background:#0c2e1c;color:#86efac;border:1px solid #14532d}
.pm{background:#111827;color:#e2e8f0;border:1px solid #1f2937}
.gl{background:#0b1220;border:1px solid #1e293b;border-radius:9px;padding:8px 10px;margin-top:6px;font-size:10.5px;color:#cbd5e1}
.gl-t{font-size:11px;font-weight:700;color:#f8fafc;margin-bottom:5px}
.gl-g{display:grid;grid-template-columns:repeat(3,1fr);gap:4px 10px;line-height:1.35}
.gl-g b{color:#93c5fd}
@media(max-width:720px){.g4{grid-template-columns:repeat(2,1fr)}.gl-g{grid-template-columns:repeat(2,1fr)}.vl{font-size:14px}}
</style>""", unsafe_allow_html=True)

for k, v in (("oi_cw", 0.0), ("oi_pw", 0.0), ("oi_pcr", 0.0), ("risk_rs", 1000)):
    st.session_state.setdefault(k, v)

def get_secret(k):
    try:
        if k in st.secrets: return str(st.secrets[k]).strip()
    except Exception: pass
    return os.environ.get(k, "").strip()

GEM_KEY = get_secret("GEMINI_API_KEY")
GEM_MOD = get_secret("GEMINI_MODEL") or "gemini-3.5-flash-lite"
TG_TOK, TG_ID = get_secret("TELEGRAM_BOT_TOKEN"), get_secret("TELEGRAM_CHAT_ID")

def send_tg(msg):
    if not TG_TOK or not TG_ID: return False, "Telegram Secrets missing."
    try:
        r = requests.post(f"https://api.telegram.org/bot{TG_TOK}/sendMessage", json={"chat_id": TG_ID, "text": msg}, timeout=12).json()
        return (True, "Telegram par bhej diya!") if r.get("ok") else (False, r.get("description", "Error"))
    except Exception as e: return False, str(e)

def ask_ai(prompt):
    if not GEM_KEY: return "GEMINI_API_KEY Secrets mein missing hai."
    try:
        r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{GEM_MOD}:generateContent?key={GEM_KEY}", json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=25)
        d = r.json()
        return d["candidates"][0]["content"]["parts"][0]["text"] if r.status_code == 200 else f"AI Error ({GEM_MOD}): {d.get('error',{}).get('message',r.text)}"
    except Exception as e: return f"AI Connection Error: {e}"

FOLDERS = {
    "India": {
        "NIFTY 50": "^NSEI", "BANKNIFTY": "^NSEBANK", "FINNIFTY": "NIFTY_FIN_SERVICE.NS", "MIDCPNIFTY": "NIFTY_MID_SELECT.NS", "SENSEX": "^BSESN",
        "RELIANCE": "RELIANCE.NS", "HDFCBANK": "HDFCBANK.NS", "ICICIBANK": "ICICIBANK.NS", "SBIN": "SBIN.NS", "INFY": "INFY.NS", "TCS": "TCS.NS",
        "AXISBANK": "AXISBANK.NS", "KOTAKBANK": "KOTAKBANK.NS", "LT": "LT.NS", "BHARTIARTL": "BHARTIARTL.NS", "ITC": "ITC.NS", "BAJFINANCE": "BAJFINANCE.NS",
        "MARUTI": "MARUTI.NS", "SUNPHARMA": "SUNPHARMA.NS", "TATASTEEL": "TATASTEEL.NS", "HINDUNILVR": "HINDUNILVR.NS", "M&M": "M&M.NS", "NTPC": "NTPC.NS",
        "POWERGRID": "POWERGRID.NS", "WIPRO": "WIPRO.NS", "ADANIENT": "ADANIENT.NS", "ADANIPORTS": "ADANIPORTS.NS", "TITAN": "TITAN.NS",
        "BAJAJFINSV": "BAJAJFINSV.NS", "JSWSTEEL": "JSWSTEEL.NS", "HINDALCO": "HINDALCO.NS", "TRENT": "TRENT.NS", "BEL": "BEL.NS", "HAL": "HAL.NS", "TMPV": "TMPV.NS",
        "Custom (.NS/.BO)": "",
    },
    "Forex": {"EUR/USD": "EURUSD=X", "GBP/USD": "GBPUSD=X", "USD/JPY": "USDJPY=X", "USD/INR": "USDINR=X", "AUD/USD": "AUDUSD=X", "USD/CAD": "USDCAD=X", "GBP/INR": "GBPINR=X", "EUR/INR": "EURINR=X", "Custom": ""},
    "Crypto": {"BTC/USD": "BTC-USD", "ETH/USD": "ETH-USD", "SOL/USD": "SOL-USD", "BNB/USD": "BNB-USD", "XRP/USD": "XRP-USD", "DOGE/USD": "DOGE-USD", "ADA/USD": "ADA-USD", "Custom": ""},
    "Oil / Gas / Metals": {"WTI Crude Oil": "CL=F", "Brent Crude": "BZ=F", "Natural Gas": "NG=F", "Gold": "GC=F", "Silver": "SI=F", "Copper": "HG=F", "Custom": ""},
}
STEPS = {"^NSEI": 50, "^NSEBANK": 100, "NIFTY_FIN_SERVICE.NS": 50, "NIFTY_MID_SELECT.NS": 25, "^BSESN": 100}
TV_MAP = {"^NSEI": "NSE:NIFTY", "^NSEBANK": "NSE:BANKNIFTY", "^BSESN": "BSE:SENSEX"}

def fp(v, sym):
    if v is None or (isinstance(v, float) and np.isnan(v)): return "N/A"
    if sym in ("EURUSD=X","GBPUSD=X","AUDUSD=X","USDCAD=X","XRP-USD","DOGE-USD","ADA-USD"): return f"{v:.4f}"
    if sym in ("USDJPY=X","USDINR=X","GBPINR=X","EURINR=X"): return f"{v:.3f}"
    return f"{v:.2f}"

@st.cache_data(ttl=10)
def fetch(sym, per, itv):
    try:
        df = yf.download(sym, period=per, interval=itv, progress=False, auto_adjust=False)
        if df is None or df.empty: return pd.DataFrame()
        if isinstance(df.columns, pd.MultiIndex): df.columns = df.columns.get_level_values(0)
        df = df.dropna(subset=["Open","High","Low","Close"]).copy()
        df = df[~df.index.duplicated(keep="last")].sort_index()
        df.index = df.index.tz_localize("UTC").tz_convert("Asia/Kolkata") if df.index.tz is None else df.index.tz_convert("Asia/Kolkata")
        return df
    except Exception: return pd.DataFrame()

def analyze(df, intra=True):
    if df.empty or len(df) < 15: return {}
    c, h, l = df["Close"].astype(float), df["High"].astype(float), df["Low"].astype(float)
    e9, e21 = float(c.ewm(span=9, adjust=False).mean().iloc[-1]), float(c.ewm(span=21, adjust=False).mean().iloc[-1])
    d = c.diff()
    gl, ll = float(d.clip(lower=0).rolling(14).mean().iloc[-1]), float((-d.clip(upper=0)).rolling(14).mean().iloc[-1])
    rsi = 50.0 if (np.isnan(gl) or np.isnan(ll)) else (100.0 if (ll == 0 and gl > 0) else (50.0 if ll == 0 else 100 - 100 / (1 + gl / ll)))
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    p = float(c.iloc[-1])
    atr_s = tr.rolling(14).mean().dropna()
    atr = float(atr_s.iloc[-1]) if not atr_s.empty else p * 0.004
    pc = float(c.iloc[-2]) if len(c) >= 2 else p
    chg = ((p - pc) / pc * 100) if pc else 0.0
    vwap = vr = None
    if "Volume" in df and df["Volume"].fillna(0).sum() > 0:
        v = df["Volume"].fillna(0).astype(float)
        av = float(v.tail(20).mean())
        vr = round(float(v.iloc[-1]) / av, 2) if av > 0 else None
        if intra:
            td = df[df.index.date == df.index[-1].date()]
            tv_v = td["Volume"].fillna(0).astype(float)
            if tv_v.sum() > 0:
                tp = (td["High"].astype(float) + td["Low"].astype(float) + td["Close"].astype(float)) / 3
                vwap = float((tp * tv_v).sum() / tv_v.sum())
    sc = (1 if e9 > e21 else -1) + (0 if vwap is None else (1 if p > vwap else -1)) + (1 if rsi >= 55 else (-1 if rsi <= 45 else 0))
    sig = "BUY" if sc >= 2 else ("SELL" if sc <= -2 else "WAIT")
    td = df[df.index.date == df.index[-1].date()] if intra else df.tail(1)
    return {"p": p, "chg": chg, "e9": e9, "e21": e21, "rsi": rsi, "atr": atr, "ap": (atr / p * 100) if p else 0, "vwap": vwap, "vr": vr, "sig": sig, "dh": float(td["High"].max()), "dl": float(td["Low"].min()), "lt": df.index[-1].strftime("%d-%b %H:%M" if intra else "%d-%b")}

r1c1, r1c2, r1c3, r1c4 = st.columns([1.2, 1.4, 0.9, 1.1])
folder = r1c1.selectbox("Market Folder", list(FOLDERS.keys()), label_visibility="collapsed")
pick = r1c2.selectbox("Stock / Index", list(FOLDERS[folder].keys()), label_visibility="collapsed")
symbol = FOLDERS[folder][pick]
if not symbol:
    hint = "INFY.NS" if folder == "India" else ("NZDUSD=X" if folder == "Forex" else ("LINK-USD" if folder == "Crypto" else "HO=F"))
    symbol = st.text_input("Custom Ticker", value=hint, label_visibility="collapsed").strip().upper()
exec_tf = r1c3.selectbox("Timeframe", ["1m","2m","5m","15m","1h","1d"], index=2, label_visibility="collapsed")
ref_opt = r1c4.selectbox("Auto Refresh", ["Live 15s","Live 30s","Live 60s","Off"], index=0, label_visibility="collapsed")
ref_sec = {"Live 15s": "15s", "Live 30s": "30s", "Live 60s": "60s", "Off": None}[ref_opt]
if not symbol: st.stop()

def render_terminal():
    tf_plan = [("1m","2d",True,"Quick Scalp"),("2m","5d",True,"Fast Move"),("5m","5d",True,"Best Entry*"),("15m","1mo",True,"Best S/R*"),("1h","3mo",True,"Main Trend"),("1d","6mo",False,"Major Levels")]
    dfs, infos, rows, bc, sc = {}, {}, [], 0, 0
    for tf, per, intra, bf in tf_plan:
        df = fetch(symbol, per, tf); dfs[tf] = df
        inf = analyze(df, intra); infos[tf] = inf
        if not inf: continue
        bc += inf["sig"] == "BUY"; sc += inf["sig"] == "SELL"
        rows.append({"Timeframe": tf, "Best For": bf, "Signal": inf["sig"], "Price (LTP)": fp(inf["p"], symbol), "Change %": f"{inf['chg']:+.2f}%", "Trend": "UP ↑" if inf["e9"] > inf["e21"] else "DOWN ↓", "RSI (14)": round(inf["rsi"], 1), "VWAP": fp(inf["vwap"], symbol), "ATR": fp(inf["atr"], symbol), "Last Candle": inf["lt"]})
    cur = infos.get(exec_tf) or {}
    now_s = datetime.now(IST).strftime("%d-%b %H:%M:%S IST")
    tv_s = TV_MAP.get(symbol, ("NSE:" + symbol.replace(".NS","") if symbol.endswith(".NS") else ""))
    tv_lnk = f'<a href="https://www.tradingview.com/chart/?symbol={tv_s}" target="_blank">Open Chart ↗</a>' if tv_s else '<a href="https://www.tradingview.com/chart/" target="_blank">TradingView ↗</a>'
    live_dot = '<span class="dot"></span>' if ref_sec else ''
    st.markdown(f'<div class="bar"><span>{live_dot}<b>{pick}</b> ({symbol}) · {exec_tf} · {now_s} ({ref_opt})</span>{tv_lnk}</div>', unsafe_allow_html=True)
    if not cur:
        st.error(f"{symbol} ({exec_tf}) ka data abhi unavailable hai — 15m ya 1d try karein."); return

    ddf = dfs.get("1d", pd.DataFrame())
    pdh = pdl = pp = r1 = r2 = r3 = s1 = s2 = s3 = None
    if not ddf.empty:
        pv = ddf.iloc[-2] if (ddf.index[-1].date() == datetime.now(IST).date() and len(ddf) >= 2) else ddf.iloc[-1]
        pdh, pdl, pdc = float(pv["High"]), float(pv["Low"]), float(pv["Close"])
        pp = (pdh + pdl + pdc) / 3
        r1, s1 = 2 * pp - pdl, 2 * pp - pdh
        r2, s2 = pp + (pdh - pdl), pp - (pdh - pdl)
        r3, s3 = pdh + 2 * (pp - pdl), pdl - 2 * (pdh - pp)

    vix_val = None
    if folder == "India":
        vdf = fetch("^INDIAVIX", "5d", "1d")
        if not vdf.empty: vix_val = float(vdf["Close"].iloc[-1])

    p, atr, ap, sig = cur["p"], cur["atr"], cur["ap"], cur["sig"]
    lo_t, hi_t = (0.05, 0.15) if folder == "Forex" else ((0.3, 0.9) if folder == "Crypto" else ((0.2, 0.55) if "Oil" in folder else (0.15, 0.45)))
    v_tag = "HIGH" if ((vix_val is not None and vix_val >= 18) or ap >= hi_t) else ("LOW" if ((vix_val is not None and vix_val <= 12 and ap < hi_t) or ap <= lo_t) else "NORMAL")
    bc_cls = "b-buy" if sig == "BUY" else ("b-sell" if sig == "SELL" else "b-wait")
    anc = cur["vwap"] if cur["vwap"] is not None else cur["e21"]
    mult = 1.15 if v_tag == "HIGH" else (0.85 if v_tag == "LOW" else 1.0)
    dr1, ds1, dr2, ds2 = anc + atr * mult, anc - atr * mult, anc + 2 * atr * mult, anc - 2 * atr * mult

    cw, pw, pcr, risk_rs = st.session_state["oi_cw"], st.session_state["oi_pw"], st.session_state["oi_pcr"], st.session_state["risk_rs"]
    vol_txt = f"{cur['vr']}x" if cur["vr"] is not None else "N/A"
    sl_d = max(atr * (1.7 if v_tag == "HIGH" else 1.3), p * 0.0012)
    qty = max(0, int(risk_rs / sl_d)) if sl_d > 0 else 0
    sl, t1, t2 = (p + sl_d, p - sl_d * 1.5, p - sl_d * 2.5) if sig == "SELL" else (p - sl_d, p + sl_d * 1.5, p + sl_d * 2.5)

    strike_rows = []
    if symbol in STEPS:
        step = STEPS[symbol]
        atm = int(round(p / step) * step)
        hv = v_tag == "HIGH"
        if sig == "BUY":
            safe_sk, spike_sk = (f"{atm - step} CE" if hv else f"{atm} CE"), (f"{atm + step} CE" if (bc >= 4 and not hv) else f"{atm} CE")
            sp_note = "Max % Spike (OTM-1)" if (bc >= 4 and not hv) else "Max Gamma (ATM)"
            strike_rows = [
                {"Type": "ITM-1 (Safe)", "Strike": f"{atm - step} CE", "Est. Delta": "~0.65", "Est. Move (T1)": f"~{sl_d*1.5*0.65:.1f} pts", "Best Use": "High Vol / Slow Decay"},
                {"Type": "ATM (Fast)", "Strike": f"{atm} CE", "Est. Delta": "~0.50", "Est. Move (T1)": f"~{sl_d*1.5*0.50:.1f} pts", "Best Use": "Balanced Scalp"},
                {"Type": "OTM-1 (Spike)", "Strike": f"{atm + step} CE", "Est. Delta": "~0.35", "Est. Move (T1)": f"~{sl_d*1.5*0.35:.1f} pts", "Best Use": "Strong Breakout Only"},
            ]
        elif sig == "SELL":
            safe_sk, spike_sk = (f"{atm + step} PE" if hv else f"{atm} PE"), (f"{atm - step} PE" if (sc >= 4 and not hv) else f"{atm} PE")
            sp_note = "Max % Spike (OTM-1)" if (sc >= 4 and not hv) else "Max Gamma (ATM)"
            strike_rows = [
                {"Type": "ITM-1 (Safe)", "Strike": f"{atm + step} PE", "Est. Delta": "~0.65", "Est. Move (T1)": f"~{sl_d*1.5*0.65:.1f} pts", "Best Use": "High Vol / Slow Decay"},
                {"Type": "ATM (Fast)", "Strike": f"{atm} PE", "Est. Delta": "~0.50", "Est. Move (T1)": f"~{sl_d*1.5*0.50:.1f} pts", "Best Use": "Balanced Scalp"},
                {"Type": "OTM-1 (Spike)", "Strike": f"{atm - step} PE", "Est. Delta": "~0.35", "Est. Move (T1)": f"~{sl_d*1.5*0.35:.1f} pts", "Best Use": "Strong Breakdown Only"},
            ]
        else:
            safe_sk, spike_sk, sp_note = f"{atm} CE/PE", "Wait Breakout", "Sideways: Theta Risk"
        oi_s = f"PCR {pcr:.2f}" if pcr > 0 else "OI: Manual"
        c4_h = f'<div class="lb">Best Strike · High Spike</div><div class="vl">Spike: {spike_sk}</div><div class="sb">Safe: {safe_sk} · {sp_note} · {oi_s}</div>'
        plan_txt = f"Safe:{safe_sk} | Spike:{spike_sk} ({sp_note})"
    else:
        c4_h = f'<div class="lb">Trade Plan (Risk ₹{int(risk_rs)})</div><div class="vl">SL {fp(sl, symbol)}</div><div class="sb">Target 1: {fp(t1, symbol)} · Qty: {qty}</div>'
        plan_txt = f"SL:{fp(sl, symbol)} T1:{fp(t1, symbol)} Qty:{qty}"

    c3_l = f"India VIX {vix_val:.2f}" if vix_val is not None else f"ATR {fp(atr, symbol)}"
    st.markdown(
        f'<div class="g4">'
        f'<div class="cd"><div class="lb">Last Price (LTP · {exec_tf})</div><div class="vl">{fp(p, symbol)}</div><div class="sb">{cur["chg"]:+.2f}% · High: {fp(cur["dh"], symbol)} · Low: {fp(cur["dl"], symbol)}</div></div>'
        f'<div class="cd"><div class="lb">Signal · Multi-TF ({bc} Buy / {sc} Sell)</div><div class="vl"><span class="{bc_cls}">{sig}</span></div><div class="sb">Trend: {"UP ↑" if cur["e9"]>cur["e21"] else "DOWN ↓"} · RSI: {cur["rsi"]:.1f}</div></div>'
        f'<div class="cd"><div class="lb">Volatility · {v_tag}</div><div class="vl">{c3_l}</div><div class="sb">ATR%: {ap:.2f}% · Volume: {vol_txt}</div></div>'
        f'<div class="cd">{c4_h}</div></div>', unsafe_allow_html=True
    )

    st.markdown(
        f'<div class="g3">'
        f'<div class="pv pr">Resistance 1 (R1)<br>{fp(r1, symbol)}</div><div class="pv pr">Resistance 2 (R2)<br>{fp(r2, symbol)}</div><div class="pv pr">Resistance 3 (R3)<br>{fp(r3, symbol)}</div></div>'
        f'<div class="pv pp">Central Pivot Point (P): {fp(pp, symbol)} &nbsp;|&nbsp; Prev Day High: {fp(pdh, symbol)} &nbsp;|&nbsp; Prev Day Low: {fp(pdl, symbol)}</div>'
        f'<div class="g3">'
        f'<div class="pv ps">Support 1 (S1)<br>{fp(s1, symbol)}</div><div class="pv ps">Support 2 (S2)<br>{fp(s2, symbol)}</div><div class="pv ps">Support 3 (S3)<br>{fp(s3, symbol)}</div></div>'
        f'<div class="g3">'
        f'<div class="pv pm">Dynamic Res 1<br>{fp(dr1, symbol)}</div><div class="pv pm">Dynamic Res 2<br>{fp(dr2, symbol)}</div><div class="pv pm">Intraday VWAP<br>{fp(cur["vwap"], symbol)}</div></div>'
        f'<div class="g3">'
        f'<div class="pv pm">Dynamic Sup 1<br>{fp(ds1, symbol)}</div><div class="pv pm">Dynamic Sup 2<br>{fp(ds2, symbol)}</div><div class="pv pm">Candle Avg (ATR)<br>{fp(atr, symbol)}</div></div>', unsafe_allow_html=True
    )

    oi_note = f" | Call Wall:{cw:g} Put Wall:{pw:g} PCR:{pcr:.2f}" if (cw or pw or pcr) else ""
    summary = (f"Nikhil Scalp Pro | {pick} ({symbol}) {exec_tf}\nLTP: {fp(p,symbol)} | Signal: {sig} | Multi-TF: {bc} Buy / {sc} Sell\n"
               f"Volatility: {v_tag} (ATR% {ap:.2f}%)" + (f" | VIX: {vix_val:.2f}" if vix_val else "") + f" | RSI: {cur['rsi']:.1f}\n"
               f"R1:{fp(r1,symbol)} R2:{fp(r2,symbol)} R3:{fp(r3,symbol)} | Pivot:{fp(pp,symbol)} | S1:{fp(s1,symbol)} S2:{fp(s2,symbol)} S3:{fp(s3,symbol)}\n"
               f"Dynamic R1:{fp(dr1,symbol)} S1:{fp(ds1,symbol)} | VWAP:{fp(cur['vwap'],symbol)}{oi_note}\n"
               f"Strike/Plan: {plan_txt} | Entry:{fp(p,symbol)} SL:{fp(sl,symbol)} T1:{fp(t1,symbol)} T2:{fp(t2,symbol)}")

    t_mtf, t_oi, t_ai = st.tabs(["Multi-Timeframe (1m→1d)", "OI, Strike & Trade Setup", "AI Scalp View"])
    with t_mtf:
        st.dataframe(pd.DataFrame(rows), hide_index=True)
    with t_oi:
        if strike_rows:
            st.caption("Estimated spike comparison (spot trend + volatility ke basis par; exact live premium/IV/Greeks broker chain se verify karein):")
            st.dataframe(pd.DataFrame(strike_rows), hide_index=True)
        oc1, oc2, oc3, oc4 = st.columns(4)
        oc1.number_input("Call OI Wall", min_value=0.0, step=50.0, key="oi_cw")
        oc2.number_input("Put OI Wall", min_value=0.0, step=50.0, key="oi_pw")
        oc3.number_input("PCR (Put/Call)", min_value=0.0, step=0.05, key="oi_pcr")
        oc4.number_input("Max Risk (₹)", min_value=100, step=100, key="risk_rs")
        st.caption("Free Yahoo feed mein live NSE OI/PCR aur Option Premium nahi milta; broker app se upar fill karke Summary/AI mein use karein.")
        st.code(summary)
        if st.button("Send Summary to Telegram"):
            ok, msg = send_tg(summary); (st.success(msg) if ok else st.error(msg))
    with t_ai:
        if st.button("Generate AI Scalp View"):
            with st.spinner("Analyzing..."):
                snap = "\n".join([f"{r['Timeframe']} {r['Signal']} RSI:{r['RSI (14)']} Trend:{r['Trend']}" for r in rows])
                st.session_state["last_ai"] = ask_ai(f"Hinglish mein short, clear scalping view do (Trend, Best Spike Strike/Entry, Key S/R, Risk):\n{summary}\n{snap}")
        if "last_ai" in st.session_state:
            st.write(st.session_state["last_ai"])
            if st.button("Send AI to Telegram"):
                ok, msg = send_tg(f"AI Scalp ({pick}):\n\n{st.session_state['last_ai'][:3500]}"); (st.success(msg) if ok else st.error(msg))

    st.markdown(
        '<div class="gl"><div class="gl-t">Full Forms & Short Meaning Guide</div><div class="gl-g">'
        '<div><b>LTP:</b> Last Traded Price (abhi ka live price)</div>'
        '<div><b>MTF / Multi-TF:</b> Multiple Timeframes (1m se 1d tak signal count)</div>'
        '<div><b>RSI (14):</b> Relative Strength Index (&gt;60 strong up, &lt;40 weak down)</div>'
        '<div><b>ATR / ATR%:</b> Average True Range (average candle size / volatility)</div>'
        '<div><b>VWAP:</b> Volume Weighted Average Price (intraday fair price)</div>'
        '<div><b>India VIX:</b> Volatility Index (zyada VIX = bade aur tez moves)</div>'
        '<div><b>R1, R2, R3:</b> Resistance 1, 2, 3 (upar rukawat wale levels)</div>'
        '<div><b>S1, S2, S3:</b> Support 1, 2, 3 (niche sahare wale levels)</div>'
        '<div><b>Pivot (P):</b> Central Pivot Point (balance / deciding level)</div>'
        '<div><b>Dynamic Res/Sup:</b> ATR aur VWAP se live badalne wale levels</div>'
        '<div><b>PDH / PDL:</b> Previous Day High / Low (pichle din ka high/low)</div>'
        '<div><b>OI:</b> Open Interest (kitne option contracts open hain)</div>'
        '<div><b>PCR:</b> Put-Call Ratio (Put OI ÷ Call OI; &gt;1 support, &lt;0.7 weak)</div>'
        '<div><b>CE / PE:</b> Call Option (tezi) / Put Option (mandi)</div>'
        '<div><b>ATM / ITM-1 / OTM-1:</b> Spot ke barabar / andar / 1 strike bahar</div>'
        '<div><b>Delta / Gamma:</b> Option kitna chalega / kitni tez spike aayega</div>'
        '<div><b>SL / T1 / T2:</b> Stop Loss / Target 1 / Target 2</div>'
        '<div><b>TF / Vol:</b> Timeframe / Volume (kitni kharid-bikri hui)</div>'
        '</div></div>', unsafe_allow_html=True
    )

if hasattr(st, "fragment") and ref_sec:
    st.fragment(run_every=ref_sec)(render_terminal)()
else:
    render_terminal()
