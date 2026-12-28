import base64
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

for k, v in (("oi_cw", 0.0), ("oi_pw", 0.0), ("oi_pcr", 0.0), ("oi_src", "Manual"), ("risk_rs", 1000), ("page", "Terminal")):
    st.session_state.setdefault(k, v)

def get_bg_css():
    for fn in ("bg.jpg", "bg.jpeg", "bg.png", "bg.webp"):
        if os.path.exists(fn):
            ext = fn.split(".")[-1].replace("jpg", "jpeg")
            b64 = base64.b64encode(open(fn, "rb").read()).decode()
            return f'.stApp{{background:linear-gradient(rgba(5,9,18,.76),rgba(5,9,18,.88)),url("data:image/{ext};base64,{b64}") center/cover fixed no-repeat!important}}'
    return '.stApp{background:#060a14!important}'

st.markdown(f"""<style>
{get_bg_css()}
.block-container{{padding:.45rem .65rem 4.6rem!important;max-width:1050px!important}}
header[data-testid="stHeader"],footer{{display:none!important}}
div[data-testid="stVerticalBlock"]{{gap:.35rem!important}}
div[data-testid="stSelectbox"] label{{display:none!important}}
div[data-baseweb="select"]>div{{background:#0f1629!important;border:1px solid #1e293b!important;border-radius:10px!important;min-height:36px!important;font-size:12.5px!important}}
.bar{{display:flex;justify-content:space-between;align-items:center;font-size:11px;color:#cbd5e1;background:rgba(15,22,41,.82);border-radius:10px;padding:6px 10px;backdrop-filter:blur(8px)}}
.bar a{{color:#60a5fa;text-decoration:none;font-weight:600}}
.pulse{{display:inline-block;width:7px;height:7px;border-radius:50%;background:#22c55e;margin-right:6px;box-shadow:0 0 8px #22c55e;animation:pl 1.4s infinite}}
@keyframes pl{{0%{{opacity:1;transform:scale(1)}}50%{{opacity:.35;transform:scale(.8)}}100%{{opacity:1;transform:scale(1)}}}}
.g2{{display:grid;grid-template-columns:1fr 1fr;gap:7px;margin-top:4px}}
.g3{{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-top:4px}}
.cd{{background:rgba(15,22,41,.78);border-radius:12px;padding:9px 11px;backdrop-filter:blur(8px)}}
.lb{{font-size:10px;color:#94a3b8;font-weight:600;letter-spacing:.3px;text-transform:uppercase}}
.vl{{font-size:17px;font-weight:700;color:#f8fafc;line-height:1.25;margin-top:1px}}
.sb{{font-size:10.5px;color:#94a3b8;margin-top:2px;line-height:1.25}}
.b-buy{{color:#052e16;background:#22c55e;border-radius:6px;padding:2px 9px;font-size:12px;font-weight:800}}
.b-sell{{color:#450a0a;background:#ef4444;border-radius:6px;padding:2px 9px;font-size:12px;font-weight:800}}
.b-wait{{color:#422006;background:#facc15;border-radius:6px;padding:2px 9px;font-size:12px;font-weight:800}}
.lv{{border-radius:9px;padding:6px 4px;text-align:center;font-size:11px;font-weight:700;line-height:1.25}}
.lr{{background:rgba(127,29,29,.42);color:#fca5a5}}
.lp{{background:rgba(133,77,14,.38);color:#fde047;margin-top:4px}}
.ls{{background:rgba(20,83,45,.42);color:#86efac}}
.lm{{background:rgba(15,22,41,.78);color:#e2e8f0}}
.nav-wrap{{position:fixed;bottom:0;left:0;right:0;z-index:999;background:rgba(6,10,20,.92);backdrop-filter:blur(12px);border-top:1px solid #1e293b;padding:6px 10px 8px}}
div.stButton>button{{border-radius:10px!important;background:#0f1629!important;border:1px solid #1e293b!important;color:#cbd5e1!important;font-size:12px!important;font-weight:600!important;padding:6px 8px!important;min-height:36px!important}}
div.stButton>button:hover{{border-color:#3b82f6!important;color:#fff!important}}
.gl-g{{display:grid;grid-template-columns:repeat(2,1fr);gap:4px 12px;font-size:10.5px;color:#cbd5e1;line-height:1.4}}
.gl-g b{{color:#93c5fd}}
</style>""", unsafe_allow_html=True)

def get_secret(k):
    try:
        if k in st.secrets: return str(st.secrets[k]).strip()
    except Exception: pass
    return os.environ.get(k, "").strip()

UP_TOK = get_secret("UPSTOX_ANALYTICS_TOKEN")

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
        if r.status_code != 200: return pd.DataFrame(), 0.0, "", f"Upstox Error {r.status_code}"
        raw = r.json().get("data") or []
        if not raw: return pd.DataFrame(), 0.0, "", "Option chain khaali hai."
        spot, exp_lbl, recs = float(raw[0].get("underlying_spot_price") or 0), str(raw[0].get("expiry") or exp_date), []
        for x in raw:
            cm, pm = (x.get("call_options") or {}).get("market_data") or {}, (x.get("put_options") or {}).get("market_data") or {}
            cg, pg = (x.get("call_options") or {}).get("option_greeks") or {}, (x.get("put_options") or {}).get("option_greeks") or {}
            co, cp, po, pp = float(cm.get("oi") or 0), float(cm.get("prev_oi") or 0), float(pm.get("oi") or 0), float(pm.get("prev_oi") or 0)
            recs.append({"Strike": float(x["strike_price"]), "CE OI": co, "CE Chg": co - cp, "CE LTP": float(cm.get("ltp") or 0), "CE IV": float(cg.get("iv") or 0), "CE Δ": float(cg.get("delta") or 0), "PE Δ": float(pg.get("delta") or 0), "PE IV": float(pg.get("iv") or 0), "PE LTP": float(pm.get("ltp") or 0), "PE Chg": po - pp, "PE OI": po})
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

# Compact Top Control Strip + Instant Auto-Refresh Button
c1, c2, c3, c4, c5 = st.columns([1.2, 1.5, 0.8, 1.0, 0.55])
folder = c1.selectbox("Folder", list(FOLDERS.keys()), label_visibility="collapsed")
pick = c2.selectbox("Asset", list(FOLDERS[folder].keys()), label_visibility="collapsed")
symbol = FOLDERS[folder][pick]
if not symbol:
    hint = "INFY.NS" if folder == "India" else ("NZDUSD=X" if folder == "Forex" else ("LINK-USD" if folder == "Crypto" else "HO=F"))
    symbol = st.text_input("Custom Ticker", value=hint, label_visibility="collapsed").strip().upper()
exec_tf = c3.selectbox("TF", ["1m","2m","5m","15m","1h","1d"], index=2, label_visibility="collapsed")
ref_opt = c4.selectbox("Auto", ["⚡ 15s","⚡ 30s","⚡ 60s","Off"], index=0, label_visibility="collapsed")
if c5.button("⟳", help="Instant Live Refresh"):
    st.cache_data.clear()
    st.rerun()
ref_sec = {"⚡ 15s": "15s", "⚡ 30s": "30s", "⚡ 60s": "60s", "Off": None}[ref_opt]
if not symbol: st.stop()

def render_terminal():
    tf_plan = [("1m","2d",True,"Scalp"),("2m","5d",True,"Fast"),("5m","5d",True,"Entry*"),("15m","1mo",True,"S/R*"),("1h","3mo",True,"Trend"),("1d","6mo",False,"Levels")]
    dfs, infos, rows, bc, sc = {}, {}, [], 0, 0
    for tf, per, intra, bf in tf_plan:
        df = fetch(symbol, per, tf); dfs[tf] = df
        inf = analyze(df, intra); infos[tf] = inf
        if not inf: continue
        bc += inf["sig"] == "BUY"; sc += inf["sig"] == "SELL"
        rows.append({"TF": tf, "Role": bf, "Signal": inf["sig"], "LTP": fp(inf["p"], symbol), "Chg%": f"{inf['chg']:+.2f}%", "Trend": "UP ↑" if inf["e9"] > inf["e21"] else "DN ↓", "RSI": round(inf["rsi"], 1), "VWAP": fp(inf["vwap"], symbol), "ATR": fp(inf["atr"], symbol)})
    cur = infos.get(exec_tf) or {}
    now_s = datetime.now(IST).strftime("%H:%M:%S IST")
    tv_s = TV_MAP.get(symbol, ("NSE:" + symbol.replace(".NS","") if symbol.endswith(".NS") else ""))
    tv_lnk = f'<a href="https://www.tradingview.com/chart/?symbol={tv_s}" target="_blank">Chart ↗</a>' if tv_s else '<a href="https://www.tradingview.com/chart/" target="_blank">TV ↗</a>'
    dot = '<span class="pulse"></span>' if ref_sec else ''
    st.markdown(f'<div class="bar"><span>{dot}<b>{pick}</b> · {exec_tf} · {now_s} ({ref_opt})</span>{tv_lnk}</div>', unsafe_allow_html=True)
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
    risk_rs = st.session_state["risk_rs"]
    sl_d = max(atr * (1.7 if v_tag == "HIGH" else 1.3), p * 0.0012)
    qty = max(0, int(risk_rs / sl_d)) if sl_d > 0 else 0
    sl, t1, t2 = (p + sl_d, p - sl_d * 1.5, p - sl_d * 2.5) if sig == "SELL" else (p - sl_d, p + sl_d * 1.5, p + sl_d * 2.5)
    anc = cur["vwap"] if cur["vwap"] is not None else cur["e21"]
    mult = 1.15 if v_tag == "HIGH" else (0.85 if v_tag == "LOW" else 1.0)
    dr1, ds1 = anc + atr * mult, anc - atr * mult
    vol_txt = f"{cur['vr']}x" if cur["vr"] is not None else "N/A"

    if symbol in STEPS:
        step = STEPS[symbol]; atm = int(round(p / step) * step); hv = v_tag == "HIGH"
        if sig == "BUY":
            safe_sk, spike_sk = (f"{atm-step} CE" if hv else f"{atm} CE"), (f"{atm+step} CE" if (bc >= 4 and not hv) else f"{atm} CE")
            sp_n = "OTM-1 Spike" if (bc >= 4 and not hv) else "ATM Gamma"
        elif sig == "SELL":
            safe_sk, spike_sk = (f"{atm+step} PE" if hv else f"{atm} PE"), (f"{atm-step} PE" if (sc >= 4 and not hv) else f"{atm} PE")
            sp_n = "OTM-1 Spike" if (sc >= 4 and not hv) else "ATM Gamma"
        else: safe_sk, spike_sk, sp_n = f"{atm} CE/PE", "Wait", "Sideways"
        c4_h = f'<div class="lb">Spike Strike</div><div class="vl" style="color:#fde047">{spike_sk}</div><div class="sb">Safe: {safe_sk} · {sp_n}</div>'
    else:
        c4_h = f'<div class="lb">Position Qty (₹{int(risk_rs)})</div><div class="vl">{qty}</div><div class="sb">SL Dist: {fp(sl_d, symbol)}</div>'

    c3_l = f"VIX {vix_val:.2f}" if vix_val is not None else f"ATR {fp(atr, symbol)}"
    st.markdown(
        f'<div class="g2">'
        f'<div class="cd"><div class="lb">LTP ({exec_tf})</div><div class="vl">{fp(p, symbol)}</div><div class="sb">{cur["chg"]:+.2f}% · H:{fp(cur["dh"], symbol)} L:{fp(cur["dl"], symbol)}</div></div>'
        f'<div class="cd"><div class="lb">Signal · MTF ({bc}B / {sc}S)</div><div class="vl"><span class="{bc_cls}">{sig}</span></div><div class="sb">Trend: {"UP ↑" if cur["e9"]>cur["e21"] else "DOWN ↓"} · RSI {cur["rsi"]:.1f}</div></div></div>'
        f'<div class="g2">'
        f'<div class="cd"><div class="lb">Volatility · {v_tag}</div><div class="vl">{c3_l}</div><div class="sb">ATR%: {ap:.2f}% · Vol: {vol_txt}</div></div>'
        f'<div class="cd">{c4_h}</div></div>'
        f'<div class="g2">'
        f'<div class="cd"><div class="lb">Entry</div><div class="vl" style="color:#38bdf8">{fp(p, symbol)}</div><div class="sb">VWAP: {fp(cur["vwap"], symbol)}</div></div>'
        f'<div class="cd"><div class="lb">Stop Loss (SL)</div><div class="vl" style="color:#f87171">{fp(sl, symbol)}</div><div class="sb">Risk: ₹{int(risk_rs)}</div></div></div>'
        f'<div class="g2">'
        f'<div class="cd"><div class="lb">Target 1 (1:1.5)</div><div class="vl" style="color:#4ade80">{fp(t1, symbol)}</div><div class="sb">Dyn R1: {fp(dr1, symbol)}</div></div>'
        f'<div class="cd"><div class="lb">Target 2 (1:2.5)</div><div class="vl" style="color:#22c55e">{fp(t2, symbol)}</div><div class="sb">Dyn S1: {fp(ds1, symbol)}</div></div></div>'
        f'<div class="g3"><div class="lv lr">R1<br>{fp(r1, symbol)}</div><div class="lv lr">R2<br>{fp(r2, symbol)}</div><div class="lv lr">R3<br>{fp(r3, symbol)}</div></div>'
        f'<div class="lv lp">Pivot: {fp(pp, symbol)} &nbsp;|&nbsp; PDH: {fp(pdh, symbol)} &nbsp;|&nbsp; PDL: {fp(pdl, symbol)}</div>'
        f'<div class="g3"><div class="lv ls">S1<br>{fp(s1, symbol)}</div><div class="lv ls">S2<br>{fp(s2, symbol)}</div><div class="lv ls">S3<br>{fp(s3, symbol)}</div></div>', unsafe_allow_html=True
    )
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)

def render_oi():
    if not UP_TOK:
        st.warning("Live OI Chart ke liye FREE 1-year Upstox Analytics Token Streamlit Secrets mein add karein (`UPSTOX_ANALYTICS_TOKEN`).")
        st.caption("Jab tak Upstox reactivate nahi hota, neeche `Levels` tab se manual Call/Put Wall aur PCR note kar sakte hain.")
        return
    oi_names = list(UP_IDX.keys())
    def_i = oi_names.index(pick) if pick in oi_names else 0
    oc1, oc2 = st.columns([1.4, 1.2])
    idx_name = oc1.selectbox("OI Index", oi_names, index=def_i, key="oi_idx_sel")
    ikey, def_exp, step, yf_s = UP_IDX[idx_name]
    exp_opt = oc2.selectbox("Expiry", [def_exp, "current_month" if def_exp == "current_week" else "current_week", "Custom YYYY-MM-DD"], key="oi_exp_sel")
    exp_val = st.text_input("Expiry Date", value="", key="oi_exp_dt").strip() if exp_opt == "Custom YYYY-MM-DD" else exp_opt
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
    tot_ce, tot_pe = float(df_oi["CE OI"].sum()), float(df_oi["PE OI"].sum())
    pcr = tot_pe / tot_ce if tot_ce > 0 else 0.0
    st.session_state["oi_cw"], st.session_state["oi_pw"], st.session_state["oi_pcr"], st.session_state["oi_src"] = float(cw_r["Strike"]), float(pw_r["Strike"]), round(pcr, 2), "Upstox Live"
    st.markdown(f'<div class="bar"><span><span class="pulse"></span><b>{idx_name} LIVE OI</b> · {exp_lbl} · Spot: {spot:.2f}</span><span>PCR {pcr:.2f}</span></div>'
                f'<div class="g2"><div class="cd"><div class="lb">Resistance (Call Wall)</div><div class="vl" style="color:#fca5a5">{cw_r["Strike"]:.0f}</div><div class="sb">{"WEAK (Short Cover)" if c_chg<0 else "STRONG (Call Write)"} · {cw_r["CE OI"]/1e5:.2f}L ({c_chg/1e5:+.2f}L)</div></div>'
                f'<div class="cd"><div class="lb">Support (Put Wall)</div><div class="vl" style="color:#86efac">{pw_r["Strike"]:.0f}</div><div class="sb">{"WEAK (Unwinding)" if p_chg<0 else "STRONG (Put Write)"} · {pw_r["PE OI"]/1e5:.2f}L ({p_chg/1e5:+.2f}L)</div></div></div>', unsafe_allow_html=True)
    sub = df_oi[(df_oi["Strike"] >= atm - 10 * step) & (df_oi["Strike"] <= atm + 10 * step)]
    if sub.empty: sub = df_oi
    f1 = go.Figure([go.Bar(name="Call OI", x=sub["Strike"], y=sub["CE OI"]/1e5, marker_color="#ef4444"), go.Bar(name="Put OI", x=sub["Strike"], y=sub["PE OI"]/1e5, marker_color="#22c55e")])
    f1.add_vline(x=spot, line_dash="dash", line_color="#facc15")
    f1.update_layout(barmode="group", title="Open Interest (Lakhs)", height=250, margin=dict(l=8,r=8,t=30,b=8), paper_bgcolor="#0f1629", plot_bgcolor="#0f1629", font_color="#e2e8f0", legend=dict(orientation="h", y=1.12))
    st.plotly_chart(f1, use_container_width=True, config={"displayModeBar": False})
    f2 = go.Figure([go.Bar(name="Call Chg", x=sub["Strike"], y=sub["CE Chg"]/1e5, marker_color="#f97316"), go.Bar(name="Put Chg", x=sub["Strike"], y=sub["PE Chg"]/1e5, marker_color="#14b8a6")])
    f2.add_hline(y=0, line_color="#64748b"); f2.add_vline(x=spot, line_dash="dash", line_color="#facc15")
    f2.update_layout(barmode="group", title="Change in OI (Lakhs)", height=230, margin=dict(l=8,r=8,t=30,b=8), paper_bgcolor="#0f1629", plot_bgcolor="#0f1629", font_color="#e2e8f0", legend=dict(orientation="h", y=1.12))
    st.plotly_chart(f2, use_container_width=True, config={"displayModeBar": False})

def render_setup():
    st.markdown('<div class="cd"><div class="lb">Risk & Manual OI Levels</div></div>', unsafe_allow_html=True)
    c_r, c_p = st.columns(2)
    c_r.number_input("Max Risk per Trade (₹)", min_value=100, step=100, key="risk_rs")
    c_p.number_input("Manual PCR", min_value=0.0, step=0.05, key="oi_pcr")
    c_cw, c_pw = st.columns(2)
    c_cw.number_input("Manual Call OI Wall", min_value=0.0, step=50.0, key="oi_cw")
    c_pw.number_input("Manual Put OI Wall", min_value=0.0, step=50.0, key="oi_pw")
    with st.expander("Full Forms & Short Meaning Guide"):
        st.markdown('<div class="gl-g">'
            '<div><b>LTP:</b> Last Traded Price</div><div><b>MTF:</b> Multi-Timeframe (1m→1d)</div>'
            '<div><b>RSI:</b> Relative Strength Index</div><div><b>ATR:</b> Avg Candle Size</div>'
            '<div><b>VWAP:</b> Intraday Fair Price</div><div><b>VIX:</b> Volatility Index</div>'
            '<div><b>R1–R3:</b> Resistance Levels</div><div><b>S1–S3:</b> Support Levels</div>'
            '<div><b>OI / PCR:</b> Open Interest / Put÷Call</div><div><b>CE / PE:</b> Call / Put Option</div>'
            '<div><b>ATM/ITM/OTM:</b> Barabar / Andar / Bahar</div><div><b>PDH / PDL:</b> Prev Day High / Low</div>'
            '</div>', unsafe_allow_html=True)

pg = st.session_state["page"]
if pg == "Terminal":
    st.fragment(run_every=ref_sec)(render_terminal)() if (hasattr(st, "fragment") and ref_sec) else render_terminal()
elif pg == "OI Chart":
    st.fragment(run_every=ref_sec)(render_oi)() if (hasattr(st, "fragment") and ref_sec) else render_oi()
else:
    render_setup()

# Fixed Bottom Navigation Bar
st.markdown('<div class="nav-wrap">', unsafe_allow_html=True)
n1, n2, n3 = st.columns(3)
if n1.button("⚡ Terminal", use_container_width=True):
    st.session_state["page"] = "Terminal"; st.rerun()
if n2.button("📊 OI Chart", use_container_width=True):
    st.session_state["page"] = "OI Chart"; st.rerun()
if n3.button("⚙️ Levels", use_container_width=True):
    st.session_state["page"] = "Setup"; st.rerun()
st.markdown('</div>', unsafe_allow_html=True)
