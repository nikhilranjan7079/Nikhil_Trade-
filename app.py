import os
from datetime import datetime, timedelta, timezone
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
import yfinance as yf

st.set_page_config(page_title="Nikhil Scalp Pro", page_icon="⚡", layout="wide")
IST = timezone(timedelta(hours=5, minutes=30))

st.markdown("""<style>
.block-container{padding:.45rem .65rem 1rem!important;max-width:1100px!important}
header[data-testid="stHeader"],footer{display:none!important}
div[data-testid="stVerticalBlock"]{gap:.38rem!important}
.bar{display:flex;justify-content:space-between;align-items:center;font-size:11px;color:#cbd5e1;background:#111827;border:1px solid #1f2937;border-radius:8px;padding:5px 9px}
.bar a{color:#60a5fa;text-decoration:none;font-weight:600}
.dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:#22c55e;margin-right:5px}
.g4{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin-top:4px}
.g3{display:grid;grid-template-columns:repeat(3,1fr);gap:5px;margin-top:4px}
.cd{background:#0f172a;border:1px solid #1e293b;border-radius:9px;padding:6px 8px}
.lb{font-size:10px;color:#94a3b8;font-weight:600}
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
.gl-g{display:grid;grid-template-columns:repeat(3,1fr);gap:4px 10px;line-height:1.35}
.gl-g b{color:#93c5fd}
@media(max-width:720px){.g4{grid-template-columns:repeat(2,1fr)}.gl-g{grid-template-columns:repeat(2,1fr)}.vl{font-size:14px}}
</style>""", unsafe_allow_html=True)

for k, v in (("oi_cw", 0.0), ("oi_pw", 0.0), ("oi_pcr", 0.0), ("oi_src", "Manual"), ("risk_rs", 1000), ("last_sum", ""), ("last_snap", "")):
    st.session_state.setdefault(k, v)

def get_secret(k):
    try:
        if k in st.secrets: return str(st.secrets[k]).strip()
    except Exception: pass
    return os.environ.get(k, "").strip()

GEM_KEY = get_secret("GEMINI_API_KEY")
GEM_MOD = get_secret("GEMINI_MODEL") or "gemini-3.5-flash-lite"
TG_TOK, TG_ID = get_secret("TELEGRAM_BOT_TOKEN"), get_secret("TELEGRAM_CHAT_ID")
UP_TOK = get_secret("UPSTOX_ANALYTICS_TOKEN")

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
UP_IDX = {
    "NIFTY 50": ("NSE_INDEX|Nifty 50", "current_week", 50, "^NSEI"),
    "BANKNIFTY": ("NSE_INDEX|Nifty Bank", "current_month", 100, "^NSEBANK"),
    "FINNIFTY": ("NSE_INDEX|Nifty Fin Service", "current_month", 50, "NIFTY_FIN_SERVICE.NS"),
    "MIDCPNIFTY": ("NSE_INDEX|NIFTY MID SELECT", "current_month", 25, "NIFTY_MID_SELECT.NS"),
    "SENSEX": ("BSE_INDEX|SENSEX", "current_week", 100, "^BSESN"),
}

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

@st.cache_data(ttl=12)
def fetch_oi(ikey, exp_date):
    if not UP_TOK: return pd.DataFrame(), 0.0, "", "Token missing"
    hdr = {"Accept": "application/json", "Authorization": f"Bearer {UP_TOK}"}
    try:
        r = requests.get("https://api.upstox.com/v2/option/chain", params={"instrument_key": ikey, "expiry_date": exp_date}, headers=hdr, timeout=15)
        if r.status_code != 200: return pd.DataFrame(), 0.0, "", f"Upstox Error {r.status_code}: {r.text[:160]}"
        raw = r.json().get("data") or []
        if not raw: return pd.DataFrame(), 0.0, "", "Option chain khaali aayi (expiry/key check karein)."
        spot = float(raw[0].get("underlying_spot_price") or 0)
        exp_lbl = str(raw[0].get("expiry") or exp_date)
        recs = []
        for x in raw:
            cm = (x.get("call_options") or {}).get("market_data") or {}
            pm = (x.get("put_options") or {}).get("market_data") or {}
            cg = (x.get("call_options") or {}).get("option_greeks") or {}
            pg = (x.get("put_options") or {}).get("option_greeks") or {}
            co, cp = float(cm.get("oi") or 0), float(cm.get("prev_oi") or 0)
            po, pp = float(pm.get("oi") or 0), float(pm.get("prev_oi") or 0)
            recs.append({
                "Strike": float(x["strike_price"]),
                "CE OI": co, "CE Chg": co - cp, "CE LTP": float(cm.get("ltp") or 0), "CE IV": float(cg.get("iv") or 0), "CE Δ": float(cg.get("delta") or 0),
                "PE Δ": float(pg.get("delta") or 0), "PE IV": float(pg.get("iv") or 0), "PE LTP": float(pm.get("ltp") or 0), "PE Chg": po - pp, "PE OI": po,
            })
        return pd.DataFrame(recs).sort_values("Strike").reset_index(drop=True), spot, exp_lbl, ""
    except Exception as e:
        return pd.DataFrame(), 0.0, "", f"Connection Error: {e}"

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

page = st.radio("Page", ["1. Scalp Terminal", "2. Live OI Chart & S/R", "3. AI & Setup"], horizontal=True, label_visibility="collapsed")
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

def render_p1():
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
    tv_lnk = f'<a href="https://www.tradingview.com/chart/?symbol={tv_s}" target="_blank">Chart ↗</a>' if tv_s else '<a href="https://www.tradingview.com/chart/" target="_blank">TV ↗</a>'
    dot = '<span class="dot"></span>' if ref_sec else ''
    st.markdown(f'<div class="bar"><span>{dot}<b>{pick}</b> ({symbol}) · {exec_tf} · {now_s} ({ref_opt})</span>{tv_lnk}</div>', unsafe_allow_html=True)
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

    vix_val = float(fetch("^INDIAVIX", "5d", "1d")["Close"].iloc[-1]) if (folder == "India" and not fetch("^INDIAVIX", "5d", "1d").empty) else None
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

    if symbol in STEPS:
        step = STEPS[symbol]; atm = int(round(p / step) * step); hv = v_tag == "HIGH"
        if sig == "BUY":
            safe_sk, spike_sk = (f"{atm-step} CE" if hv else f"{atm} CE"), (f"{atm+step} CE" if (bc >= 4 and not hv) else f"{atm} CE")
            sp_n = "OTM-1 Spike" if (bc >= 4 and not hv) else "ATM Gamma"
        elif sig == "SELL":
            safe_sk, spike_sk = (f"{atm+step} PE" if hv else f"{atm} PE"), (f"{atm-step} PE" if (sc >= 4 and not hv) else f"{atm} PE")
            sp_n = "OTM-1 Spike" if (sc >= 4 and not hv) else "ATM Gamma"
        else: safe_sk, spike_sk, sp_n = f"{atm} CE/PE", "Wait", "Sideways"
        oi_s = f"PCR {pcr:.2f}" if pcr > 0 else "Page 2 OI"
        c4_h = f'<div class="lb">Best Strike · High Spike</div><div class="vl">{spike_sk}</div><div class="sb">Safe: {safe_sk} · {sp_n} · {oi_s}</div>'
        plan_txt = f"Safe:{safe_sk} | Spike:{spike_sk} ({sp_n})"
    else:
        c4_h = f'<div class="lb">Trade Plan (Risk ₹{int(risk_rs)})</div><div class="vl">SL {fp(sl, symbol)}</div><div class="sb">Target 1: {fp(t1, symbol)} · Qty: {qty}</div>'
        plan_txt = f"SL:{fp(sl, symbol)} T1:{fp(t1, symbol)} Qty:{qty}"

    c3_l = f"India VIX {vix_val:.2f}" if vix_val is not None else f"ATR {fp(atr, symbol)}"
    st.markdown(
        f'<div class="g4">'
        f'<div class="cd"><div class="lb">Last Price (LTP · {exec_tf})</div><div class="vl">{fp(p, symbol)}</div><div class="sb">{cur["chg"]:+.2f}% · H:{fp(cur["dh"], symbol)} L:{fp(cur["dl"], symbol)}</div></div>'
        f'<div class="cd"><div class="lb">Signal · Multi-TF ({bc}B / {sc}S)</div><div class="vl"><span class="{bc_cls}">{sig}</span></div><div class="sb">Trend: {"UP ↑" if cur["e9"]>cur["e21"] else "DOWN ↓"} · RSI: {cur["rsi"]:.1f}</div></div>'
        f'<div class="cd"><div class="lb">Volatility · {v_tag}</div><div class="vl">{c3_l}</div><div class="sb">ATR%: {ap:.2f}% · Vol: {vol_txt}</div></div>'
        f'<div class="cd">{c4_h}</div></div>'
        f'<div class="g3"><div class="pv pr">Resistance 1 (R1)<br>{fp(r1, symbol)}</div><div class="pv pr">Resistance 2 (R2)<br>{fp(r2, symbol)}</div><div class="pv pr">Resistance 3 (R3)<br>{fp(r3, symbol)}</div></div>'
        f'<div class="pv pp">Central Pivot (P): {fp(pp, symbol)} &nbsp;|&nbsp; Prev Day High: {fp(pdh, symbol)} &nbsp;|&nbsp; Prev Day Low: {fp(pdl, symbol)}</div>'
        f'<div class="g3"><div class="pv ps">Support 1 (S1)<br>{fp(s1, symbol)}</div><div class="pv ps">Support 2 (S2)<br>{fp(s2, symbol)}</div><div class="pv ps">Support 3 (S3)<br>{fp(s3, symbol)}</div></div>'
        f'<div class="g3"><div class="pv pm">Dynamic Res 1<br>{fp(dr1, symbol)}</div><div class="pv pm">Dynamic Res 2<br>{fp(dr2, symbol)}</div><div class="pv pm">Intraday VWAP<br>{fp(cur["vwap"], symbol)}</div></div>'
        f'<div class="g3"><div class="pv pm">Dynamic Sup 1<br>{fp(ds1, symbol)}</div><div class="pv pm">Dynamic Sup 2<br>{fp(ds2, symbol)}</div><div class="pv pm">Candle Avg (ATR)<br>{fp(atr, symbol)}</div></div>', unsafe_allow_html=True
    )
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    oi_n = f" | Call Wall:{cw:g} Put Wall:{pw:g} PCR:{pcr:.2f} ({st.session_state['oi_src']})" if (cw or pw or pcr) else ""
    st.session_state["last_sum"] = (
        f"Nikhil Scalp Pro | {pick} ({symbol}) {exec_tf}\nLTP:{fp(p,symbol)} | Sig:{sig} | MTF:{bc}B/{sc}S\n"
        f"Vol:{v_tag} (ATR% {ap:.2f}%)" + (f" | VIX:{vix_val:.2f}" if vix_val else "") + f" | RSI:{cur['rsi']:.1f}\n"
        f"R1:{fp(r1,symbol)} R2:{fp(r2,symbol)} R3:{fp(r3,symbol)} | P:{fp(pp,symbol)} | S1:{fp(s1,symbol)} S2:{fp(s2,symbol)} S3:{fp(s3,symbol)}\n"
        f"DR1:{fp(dr1,symbol)} DS1:{fp(ds1,symbol)} | VWAP:{fp(cur['vwap'],symbol)}{oi_n}\nPlan:{plan_txt} | SL:{fp(sl,symbol)} T1:{fp(t1,symbol)} T2:{fp(t2,symbol)}"
    )
    st.session_state["last_snap"] = "\n".join([f"{r['Timeframe']} {r['Signal']} RSI:{r['RSI (14)']} {r['Trend']}" for r in rows])
    st.markdown('<div class="gl"><div class="gl-g">'
        '<div><b>LTP:</b> Abhi ka price</div><div><b>MTF:</b> Multi-Timeframe (1m→1d)</div><div><b>RSI:</b> Momentum (&gt;60 Up, &lt;40 Down)</div>'
        '<div><b>ATR:</b> Avg candle size</div><div><b>VWAP:</b> Intraday fair price</div><div><b>VIX:</b> Market volatility index</div>'
        '<div><b>R1–R3:</b> Resistance levels</div><div><b>S1–S3:</b> Support levels</div><div><b>OI / PCR:</b> Open Interest / Put÷Call</div>'
        '<div><b>CE / PE:</b> Call / Put option</div><div><b>ATM/ITM/OTM:</b> Barabar / Andar / Bahar</div><div><b>PDH/PDL:</b> Prev Day High/Low</div>'
        '</div></div>', unsafe_allow_html=True)

def render_p2():
    if not UP_TOK:
        st.warning("Live OI Chart chalane ke liye FREE 1-year Upstox Analytics Token add karna zaroori hai (no daily login, ₹0 cost).")
        st.markdown(
            "**2 Minute Mein Kaise Chalu Karein:**\n"
            "1. **account.upstox.com/developer/apps** par login karein → **Analytics** tab → **Generate Token** → Copy karein.\n"
            "2. Streamlit Cloud app ke **Manage app → Settings → Secrets** mein yeh line add karein:\n"
            "   `UPSTOX_ANALYTICS_TOKEN = \"apna_token_yahan\"`\n"
            "3. Save karke app **Reboot / Refresh** karein — Page 2 par live OI Charts aur Strong/Weak S/R chalu ho jayenge!\n\n"
            "*Kyun? Free Yahoo feed mein live NSE OI nahi milta aur direct NSE scraping Streamlit Cloud par block hoti hai.*"
        )
        return

    oi_names = list(UP_IDX.keys())
    def_i = oi_names.index(pick) if pick in oi_names else 0
    oc1, oc2 = st.columns([1.4, 1.2])
    idx_name = oc1.selectbox("OI Index", oi_names, index=def_i, key="oi_idx_sel")
    ikey, def_exp, step, yf_s = UP_IDX[idx_name]
    exp_opt = oc2.selectbox("Expiry", [def_exp, "current_month" if def_exp == "current_week" else "current_week", "Custom YYYY-MM-DD"], key="oi_exp_sel")
    exp_val = st.text_input("Expiry Date (YYYY-MM-DD)", value="", key="oi_exp_dt").strip() if exp_opt == "Custom YYYY-MM-DD" else exp_opt
    if not exp_val: st.stop()

    df_oi, spot, exp_lbl, err = fetch_oi(ikey, exp_val)
    if err:
        st.error(err); return
    if spot <= 0:
        yd = fetch(yf_s, "2d", "5m")
        if not yd.empty: spot = float(yd["Close"].iloc[-1])

    atm = int(round(spot / step) * step) if spot > 0 else float(df_oi["Strike"].median())
    up, dn = df_oi[df_oi["Strike"] >= atm], df_oi[df_oi["Strike"] <= atm]
    cw_r = (up if not up.empty else df_oi).sort_values("CE OI", ascending=False).iloc[0]
    pw_r = (dn if not dn.empty else df_oi).sort_values("PE OI", ascending=False).iloc[0]

    c_chg, p_chg = float(cw_r["CE Chg"]), float(pw_r["PE Chg"])
    res_st = "WEAK (Short Cover ↑)" if c_chg < 0 else ("STRONG (Call Write ↓)" if c_chg >= max(float(cw_r["PE Chg"]), 0) * 1.2 else "MODERATE")
    sup_st = "WEAK (Unwinding ↓)" if p_chg < 0 else ("STRONG (Put Write ↑)" if p_chg >= max(float(pw_r["CE Chg"]), 0) * 1.2 else "MODERATE")

    tot_ce, tot_pe = float(df_oi["CE OI"].sum()), float(df_oi["PE OI"].sum())
    tot_cc, tot_pc = float(df_oi["CE Chg"].sum()), float(df_oi["PE Chg"].sum())
    pcr = tot_pe / tot_ce if tot_ce > 0 else 0.0
    chg_pcr = f"{tot_pc / tot_cc:.2f}" if tot_cc > 0 else "N/A"
    stks, cois, pois = df_oi["Strike"].values, df_oi["CE OI"].values, df_oi["PE OI"].values
    max_pain = float(stks[int(np.argmin([np.sum(np.maximum(0, k - stks) * cois) + np.sum(np.maximum(0, stks - k) * pois) for k in stks]))])
    ar = df_oi.iloc[(df_oi["Strike"] - spot).abs().argsort()[:1]].iloc[0]
    strad = float(ar["CE LTP"] + ar["PE LTP"])

    st.session_state["oi_cw"], st.session_state["oi_pw"] = float(cw_r["Strike"]), float(pw_r["Strike"])
    st.session_state["oi_pcr"], st.session_state["oi_src"] = round(pcr, 2), "Upstox Live"

    now_s = datetime.now(IST).strftime("%d-%b %H:%M:%S IST")
    st.markdown(f'<div class="bar"><span><span class="dot"></span><b>{idx_name} LIVE OI</b> · Exp: {exp_lbl} · Spot: {spot:.2f} · {now_s}</span><span>PCR: {pcr:.2f}</span></div>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="g4">'
        f'<div class="cd"><div class="lb">Resistance (Call Wall)</div><div class="vl" style="color:#fca5a5">{cw_r["Strike"]:.0f}</div><div class="sb">{res_st} · {cw_r["CE OI"]/1e5:.2f}L ({c_chg/1e5:+.2f}L)</div></div>'
        f'<div class="cd"><div class="lb">Support (Put Wall)</div><div class="vl" style="color:#86efac">{pw_r["Strike"]:.0f}</div><div class="sb">{sup_st} · {pw_r["PE OI"]/1e5:.2f}L ({p_chg/1e5:+.2f}L)</div></div>'
        f'<div class="cd"><div class="lb">PCR (Total / Chg OI)</div><div class="vl">{pcr:.2f} / {chg_pcr}</div><div class="sb">Calls: {tot_ce/1e5:.1f}L · Puts: {tot_pe/1e5:.1f}L</div></div>'
        f'<div class="cd"><div class="lb">Max Pain · ATM Range</div><div class="vl">{max_pain:.0f}</div><div class="sb">ATM Straddle: ±{strad:.1f} pts</div></div></div>', unsafe_allow_html=True
    )

    sub = df_oi[(df_oi["Strike"] >= atm - 10 * step) & (df_oi["Strike"] <= atm + 10 * step)]
    if sub.empty: sub = df_oi
    f1 = go.Figure([
        go.Bar(name="Call OI (Res)", x=sub["Strike"], y=sub["CE OI"]/1e5, marker_color="#ef4444"),
        go.Bar(name="Put OI (Sup)", x=sub["Strike"], y=sub["PE OI"]/1e5, marker_color="#22c55e"),
    ])
    f1.add_vline(x=spot, line_dash="dash", line_color="#facc15", annotation_text=f"Spot {spot:.0f}")
    f1.update_layout(barmode="group", title="Total Open Interest (Lakhs)", height=250, margin=dict(l=8,r=8,t=32,b=8), paper_bgcolor="#0f172a", plot_bgcolor="#0f172a", font_color="#e2e8f0", legend=dict(orientation="h", y=1.12))
    st.plotly_chart(f1, use_container_width=True, config={"displayModeBar": False})

    f2 = go.Figure([
        go.Bar(name="Call Chg OI", x=sub["Strike"], y=sub["CE Chg"]/1e5, marker_color="#f97316"),
        go.Bar(name="Put Chg OI", x=sub["Strike"], y=sub["PE Chg"]/1e5, marker_color="#14b8a6"),
    ])
    f2.add_hline(y=0, line_color="#64748b")
    f2.add_vline(x=spot, line_dash="dash", line_color="#facc15")
    f2.update_layout(barmode="group", title="Change in OI (Lakhs) — Negative = Weakening / Exit", height=240, margin=dict(l=8,r=8,t=32,b=8), paper_bgcolor="#0f172a", plot_bgcolor="#0f172a", font_color="#e2e8f0", legend=dict(orientation="h", y=1.12))
    st.plotly_chart(f2, use_container_width=True, config={"displayModeBar": False})

    disp = pd.DataFrame({
        "CE OI(L)": (sub["CE OI"]/1e5).round(2), "CE Chg(L)": (sub["CE Chg"]/1e5).round(2),
        "CE LTP": sub["CE LTP"].round(2), "CE IV": sub["CE IV"].round(1), "CE Δ": sub["CE Δ"].round(2),
        "Strike": sub["Strike"].astype(int),
        "PE Δ": sub["PE Δ"].round(2), "PE IV": sub["PE IV"].round(1), "PE LTP": sub["PE LTP"].round(2),
        "PE Chg(L)": (sub["PE Chg"]/1e5).round(2), "PE OI(L)": (sub["PE OI"]/1e5).round(2),
    })
    st.dataframe(disp, hide_index=True, use_container_width=True)
    st.caption("OI units broker app (Upstox) se ek baar cross-check kar lein; order lene se pehle exact bid/ask aur premium terminal par dekhein.")

def render_p3():
    st.number_input("Max Risk per Trade (₹)", min_value=100, step=100, key="risk_rs")
    if not st.session_state["last_sum"]:
        st.info("Summary generate karne ke liye pehle **1. Scalp Terminal** page open karein.")
        return
    st.code(st.session_state["last_sum"])
    c_t, c_a = st.columns(2)
    if c_t.button("Send Summary to Telegram"):
        ok, msg = send_tg(st.session_state["last_sum"]); (st.success(msg) if ok else st.error(msg))
    if c_a.button("Generate AI Scalp View"):
        with st.spinner("Analyzing..."):
            st.session_state["last_ai"] = ask_ai(f"Hinglish mein short, clear scalping view do (Trend, Best Spike Strike, Strong/Weak S/R, Risk):\n{st.session_state['last_sum']}\n{st.session_state['last_snap']}")
    if "last_ai" in st.session_state:
        st.write(st.session_state["last_ai"])
        if st.button("Send AI to Telegram"):
            ok, msg = send_tg(f"AI Scalp ({pick}):\n\n{st.session_state['last_ai'][:3500]}"); (st.success(msg) if ok else st.error(msg))

if page == "1. Scalp Terminal":
    st.fragment(run_every=ref_sec)(render_p1)() if (hasattr(st, "fragment") and ref_sec) else render_p1()
elif page == "2. Live OI Chart & S/R":
    st.fragment(run_every=ref_sec)(render_p2)() if (hasattr(st, "fragment") and ref_sec) else render_p2()
else:
    render_p3()
