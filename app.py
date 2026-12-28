import base64
import csv
import io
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

for k, v in (
    ("oi_cw", 0.0), ("oi_pw", 0.0), ("oi_pcr", 0.0), ("oi_src", "Manual"),
    ("risk_rs", 1000), ("target_rs", 2000), ("max_trades_day", 5),
    ("max_loss_day", 3000), ("auto_log_5m", True), ("page", "Terminal"),
    ("trades", []), ("last_5m_sig", ""), ("sheets_synced_ids", []),
):
    st.session_state.setdefault(k, v)

LOT_SIZE = {
    "^NSEI": 75,
    "^NSEBANK": 30,
    "NIFTY_FIN_SERVICE.NS": 65,
    "NIFTY_MID_SELECT.NS": 120,
    "^BSESN": 20,
}

def get_bg_css():
    for fn in ("bg.jpg", "bg.jpeg", "bg.png", "bg.webp"):
        if os.path.exists(fn):
            ext = fn.split(".")[-1].replace("jpg", "jpeg")
            with open(fn, "rb") as f:
                b64 = base64.b64encode(f.read()).decode()
            return (
                f'.stApp{{background:linear-gradient(rgba(5,9,18,.76),rgba(5,9,18,.88)),'
                f'url("data:image/{ext};base64,{b64}") center/cover fixed no-repeat!important}}'
            )
    return ".stApp{background:#060a14!important}"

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
.g4{{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin-top:4px}}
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
.nav-wrap{{position:fixed;bottom:0;left:0;right:0;z-index:999;background:rgba(6,10,20,.92);backdrop-filter:blur(12px);border-top:1px solid #1e293b;padding:6px 10px 8px}}
div.stButton>button{{border-radius:10px!important;background:#0f1629!important;border:1px solid #1e293b!important;color:#cbd5e1!important;font-size:11.5px!important;font-weight:600!important;padding:6px 6px!important;min-height:36px!important}}
div.stButton>button:hover{{border-color:#3b82f6!important;color:#fff!important}}
@media(max-width:720px){{.g4{{grid-template-columns:repeat(2,1fr)}}}}
</style>""", unsafe_allow_html=True)

def get_secret(k):
    try:
        if k in st.secrets:
            return str(st.secrets[k]).strip()
    except Exception:
        pass
    return os.environ.get(k, "").strip()

UP_TOK = get_secret("UPSTOX_ANALYTICS_TOKEN")
GSHEET_WEBHOOK = get_secret("GSHEET_WEBHOOK_URL")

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
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "N/A"
    if sym in ("EURUSD=X", "GBPUSD=X", "AUDUSD=X", "USDCAD=X", "XRP-USD", "DOGE-USD", "ADA-USD"):
        return f"{v:.4f}"
    if sym in ("USDJPY=X", "USDINR=X", "GBPINR=X", "EURINR=X"):
        return f"{v:.3f}"
    return f"{v:.2f}"

def est_option_capital(sym, spot, atr, vix_val=None):
    lot = LOT_SIZE.get(sym, 1)
    if sym not in LOT_SIZE:
        return round(float(spot or 0), 2), round(float(spot or 0), 0)
    vol_mult = 1.25 if (vix_val is not None and vix_val >= 18) else (0.85 if (vix_val is not None and vix_val <= 12) else 1.0)
    est_prem = max(25.0, round((float(atr or 0) * 6.5 + float(spot or 0) * 0.0012) * vol_mult, 1))
    return est_prem, round(est_prem * lot, 0)

def sync_trade_to_sheet(trade):
    if not GSHEET_WEBHOOK:
        return
    tag = f"{trade['id']}:{trade['status']}"
    if tag in st.session_state["sheets_synced_ids"]:
        return
    try:
        r = requests.post(GSHEET_WEBHOOK, json=trade, timeout=8)
        if r.status_code in (200, 201, 204):
            st.session_state["sheets_synced_ids"].append(tag)
    except Exception:
        pass

@st.cache_data(ttl=10)
def fetch(sym, per, itv):
    try:
        df = yf.download(sym, period=per, interval=itv, progress=False, auto_adjust=False)
        if df is None or df.empty:
            return pd.DataFrame()
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df.dropna(subset=["Open", "High", "Low", "Close"]).copy()
        df = df[~df.index.duplicated(keep="last")].sort_index()
        df.index = df.index.tz_localize("UTC").tz_convert("Asia/Kolkata") if df.index.tz is None else df.index.tz_convert("Asia/Kolkata")
        return df
    except Exception:
        return pd.DataFrame()

@st.cache_data(ttl=12)
def fetch_oi(ikey, exp_date):
    if not UP_TOK:
        return pd.DataFrame(), 0.0, "", "Token missing"
    hdr = {"Accept": "application/json", "Authorization": f"Bearer {UP_TOK}"}
    try:
        r = requests.get("https://api.upstox.com/v2/option/chain", params={"instrument_key": ikey, "expiry_date": exp_date}, headers=hdr, timeout=15)
        if r.status_code != 200:
            return pd.DataFrame(), 0.0, "", f"Upstox Error {r.status_code}"
        raw = r.json().get("data") or []
        if not raw:
            return pd.DataFrame(), 0.0, "", "Option chain khaali hai."
        spot, exp_lbl, recs = float(raw[0].get("underlying_spot_price") or 0), str(raw[0].get("expiry") or exp_date), []
        for x in raw:
            cm, pm = (x.get("call_options") or {}).get("market_data") or {}, (x.get("put_options") or {}).get("market_data") or {}
            co, cp, po, pp = float(cm.get("oi") or 0), float(cm.get("prev_oi") or 0), float(pm.get("oi") or 0), float(pm.get("prev_oi") or 0)
            recs.append({"Strike": float(x["strike_price"]), "CE OI": co, "CE Chg": co - cp, "PE Chg": po - pp, "PE OI": po})
        return pd.DataFrame(recs).sort_values("Strike").reset_index(drop=True), spot, exp_lbl, ""
    except Exception as e:
        return pd.DataFrame(), 0.0, "", f"Connection Error: {e}"

def analyze(df, intra=True):
    if df.empty or len(df) < 15:
        return {}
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

def today_stats():
    today_s = datetime.now(IST).strftime("%Y-%m-%d")
    tt = [t for t in st.session_state["trades"] if t["date"] == today_s]
    pnl = sum(float(t["pnl"]) for t in tt)
    open_cnt = sum(1 for t in tt if t["status"] == "OPEN")
    return tt, pnl, open_cnt

def create_trade(pick_name, sym, sig_5m, price, atr, vix_val=None):
    now_dt = datetime.now(IST)
    est_prem, capital = est_option_capital(sym, price, atr, vix_val)
    trade = {
        "id": len(st.session_state["trades"]) + 1,
        "date": now_dt.strftime("%Y-%m-%d"),
        "entry_dt": now_dt.isoformat(),
        "entry_time": now_dt.strftime("%H:%M:%S"),
        "exit_time": "-",
        "duration": "Running",
        "asset": pick_name,
        "symbol": sym,
        "tf": "5m",
        "side": "BUY PE" if sig_5m == "SELL" else "BUY CE",
        "lot": 1,
        "est_prem": est_prem,
        "capital": capital,
        "entry": round(float(price), 2),
        "exit": "-",
        "status": "OPEN",
        "pnl": 0.0,
    }
    st.session_state["trades"].append(trade)
    sync_trade_to_sheet(trade)

def maybe_auto_log_5m(pick_name, sym, sig_5m, price, bar_lbl, atr, vix_val=None):
    if not st.session_state["auto_log_5m"] or sig_5m not in ("BUY", "SELL"):
        return
    tt, pnl, open_cnt = today_stats()
    if len(tt) >= int(st.session_state["max_trades_day"]) or pnl <= -abs(float(st.session_state["max_loss_day"])) or open_cnt > 0:
        return
    key = f"{sym}|{bar_lbl}|{sig_5m}"
    if st.session_state["last_5m_sig"] == key:
        return
    create_trade(pick_name, sym, sig_5m, price, atr, vix_val)
    st.session_state["last_5m_sig"] = key

def close_trade(tid, outcome):
    now_dt = datetime.now(IST)
    for t in st.session_state["trades"]:
        if t["id"] == tid and t["status"] == "OPEN":
            t["exit_time"] = now_dt.strftime("%H:%M:%S")
            try:
                sec = max(1, int((now_dt - datetime.fromisoformat(t["entry_dt"])).total_seconds()))
                t["duration"] = f"{sec // 60}m {sec % 60}s"
            except Exception:
                t["duration"] = "Closed"
            if outcome == "WIN":
                t["status"] = "WIN"
                t["pnl"] = float(st.session_state["target_rs"])
            else:
                t["status"] = "LOSS"
                t["pnl"] = -abs(float(st.session_state["risk_rs"]))
            sync_trade_to_sheet(t)
            break

# Compact Top Control Strip + Instant Auto-Refresh Button
c1, c2, c3, c4, c5 = st.columns([1.2, 1.5, 0.8, 1.0, 0.55])
folder = c1.selectbox("Folder", list(FOLDERS.keys()), label_visibility="collapsed")
pick = c2.selectbox("Asset", list(FOLDERS[folder].keys()), label_visibility="collapsed")
symbol = FOLDERS[folder][pick]
if not symbol:
    hint = "INFY.NS" if folder == "India" else ("NZDUSD=X" if folder == "Forex" else ("LINK-USD" if folder == "Crypto" else "HO=F"))
    symbol = st.text_input("Custom Ticker", value=hint, label_visibility="collapsed").strip().upper()
exec_tf = c3.selectbox("TF", ["1m", "2m", "5m", "15m", "1h", "1d"], index=2, label_visibility="collapsed")
ref_opt = c4.selectbox("Auto", ["⚡ 15s", "⚡ 30s", "⚡ 60s", "Off"], index=0, label_visibility="collapsed")
if c5.button("⟳", help="Instant Live Refresh"):
    st.cache_data.clear()
    st.rerun()
ref_sec = {"⚡ 15s": "15s", "⚡ 30s": "30s", "⚡ 60s": "60s", "Off": None}[ref_opt]
if not symbol:
    st.stop()

def render_terminal():
    tf_plan = [("1m", "2d", True, "Scalp"), ("2m", "5d", True, "Fast"), ("5m", "5d", True, "Entry*"), ("15m", "1mo", True, "S/R*"), ("1h", "3mo", True, "Trend"), ("1d", "6mo", False, "Levels")]
    dfs, infos, rows, bc, sc = {}, {}, [], 0, 0
    for tf, per, intra, bf in tf_plan:
        df = fetch(symbol, per, tf)
        dfs[tf] = df
        inf = analyze(df, intra)
        infos[tf] = inf
        if not inf:
            continue
        bc += inf["sig"] == "BUY"
        sc += inf["sig"] == "SELL"
        rows.append({"TF": tf, "Role": bf, "Signal": inf["sig"], "LTP": fp(inf["p"], symbol), "Chg%": f"{inf['chg']:+.2f}%", "Trend": "UP ↑" if inf["e9"] > inf["e21"] else "DN ↓", "RSI": round(inf["rsi"], 1), "VWAP": fp(inf["vwap"], symbol), "ATR": fp(inf["atr"], symbol)})

    vix_df = fetch("^INDIAVIX", "5d", "1d") if folder == "India" else pd.DataFrame()
    vix_val = float(vix_df["Close"].iloc[-1]) if not vix_df.empty else None

    inf5 = infos.get("5m") or {}
    if inf5:
        maybe_auto_log_5m(pick, symbol, inf5["sig"], inf5["p"], inf5["lt"], inf5["atr"], vix_val)

    cur = infos.get(exec_tf) or {}
    now_s = datetime.now(IST).strftime("%H:%M:%S IST")
    tv_s = TV_MAP.get(symbol, ("NSE:" + symbol.replace(".NS", "") if symbol.endswith(".NS") else ""))
    tv_lnk = f'<a href="https://www.tradingview.com/chart/?symbol={tv_s}" target="_blank">Chart ↗</a>' if tv_s else '<a href="https://www.tradingview.com/chart/" target="_blank">TV ↗</a>'
    dot = '<span class="pulse"></span>' if ref_sec else ""
    tt, day_pnl, _ = today_stats()
    guard_txt = "LOCKED" if (len(tt) >= int(st.session_state["max_trades_day"]) or day_pnl <= -abs(float(st.session_state["max_loss_day"]))) else f"{len(tt)}/{int(st.session_state['max_trades_day'])}"
    st.markdown(f'<div class="bar"><span>{dot}<b>{pick}</b> · {exec_tf} · {now_s} · Guard {guard_txt}</span>{tv_lnk}</div>', unsafe_allow_html=True)
    if not cur:
        st.error(f"{symbol} ({exec_tf}) ka data abhi unavailable hai — 15m ya 1d try karein.")
        return

    ddf = dfs.get("1d", pd.DataFrame())
    pdh = pdl = pp = r1 = r2 = r3 = s1 = s2 = s3 = None
    if not ddf.empty:
        pv = ddf.iloc[-2] if (ddf.index[-1].date() == datetime.now(IST).date() and len(ddf) >= 2) else ddf.iloc[-1]
        pdh, pdl, pdc = float(pv["High"]), float(pv["Low"]), float(pv["Close"])
        pp = (pdh + pdl + pdc) / 3
        r1, s1 = 2 * pp - pdl, 2 * pp - pdh
        r2, s2 = pp + (pdh - pdl), pp - (pdh - pdl)
        r3, s3 = pdh + 2 * (pp - pdl), pdl - 2 * (pdh - pp)

    p, atr, ap, sig = cur["p"], cur["atr"], cur["ap"], cur["sig"]
    lo_t, hi_t = (0.05, 0.15) if folder == "Forex" else ((0.3, 0.9) if folder == "Crypto" else ((0.2, 0.55) if "Oil" in folder else (0.15, 0.45)))
    v_tag = "HIGH" if ((vix_val is not None and vix_val >= 18) or ap >= hi_t) else ("LOW" if ((vix_val is not None and vix_val <= 12 and ap < hi_t) or ap <= lo_t) else "NORMAL")
    bc_cls = "b-buy" if sig == "BUY" else ("b-sell" if sig == "SELL" else "b-wait")
    risk_rs, tgt_rs = float(st.session_state["risk_rs"]), float(st.session_state["target_rs"])
    sl_d = max(atr * (1.7 if v_tag == "HIGH" else 1.3), p * 0.0012)
    sl, t1, t2 = (p + sl_d, p - sl_d * 1.5, p - sl_d * 2.5) if sig == "SELL" else (p - sl_d, p + sl_d * 1.5, p + sl_d * 2.5)
    anc = cur["vwap"] if cur["vwap"] is not None else cur["e21"]
    mult = 1.15 if v_tag == "HIGH" else (0.85 if v_tag == "LOW" else 1.0)
    dr1, ds1 = anc + atr * mult, anc - atr * mult
    vol_txt = f"{cur['vr']}x" if cur["vr"] is not None else "N/A"
    est_prem, est_cap = est_option_capital(symbol, p, atr, vix_val)

    if symbol in STEPS:
        step = STEPS[symbol]
        atm = int(round(p / step) * step)
        hv = v_tag == "HIGH"
        if sig == "BUY":
            safe_sk, spike_sk = (f"{atm - step} CE" if hv else f"{atm} CE"), (f"{atm + step} CE" if (bc >= 4 and not hv) else f"{atm} CE")
            sp_n = "OTM-1 Spike" if (bc >= 4 and not hv) else "ATM Gamma"
        elif sig == "SELL":
            safe_sk, spike_sk = (f"{atm + step} PE" if hv else f"{atm} PE"), (f"{atm - step} PE" if (sc >= 4 and not hv) else f"{atm} PE")
            sp_n = "OTM-1 Spike" if (sc >= 4 and not hv) else "ATM Gamma"
        else:
            safe_sk, spike_sk, sp_n = f"{atm} CE/PE", "Wait", "Sideways"
        c4_h = f'<div class="lb">Spike Strike</div><div class="vl" style="color:#fde047">{spike_sk}</div><div class="sb">Safe: {safe_sk} · {sp_n}</div>'
    else:
        c4_h = f'<div class="lb">1-Lot RR</div><div class="vl">1 : {tgt_rs / max(risk_rs, 1):.1f}</div><div class="sb">SL ₹{int(risk_rs)} / Tgt ₹{int(tgt_rs)}</div>'

    c3_l = f"VIX {vix_val:.2f}" if vix_val is not None else f"ATR {fp(atr, symbol)}"
    st.markdown(
        f'<div class="g2">'
        f'<div class="cd"><div class="lb">LTP ({exec_tf})</div><div class="vl">{fp(p, symbol)}</div><div class="sb">{cur["chg"]:+.2f}% · H:{fp(cur["dh"], symbol)} L:{fp(cur["dl"], symbol)}</div></div>'
        f'<div class="cd"><div class="lb">Signal · MTF ({bc}B / {sc}S)</div><div class="vl"><span class="{bc_cls}">{sig}</span></div><div class="sb">Trend: {"UP ↑" if cur["e9"] > cur["e21"] else "DOWN ↓"} · RSI {cur["rsi"]:.1f}</div></div></div>'
        f'<div class="g2">'
        f'<div class="cd"><div class="lb">Volatility · {v_tag}</div><div class="vl">{c3_l}</div><div class="sb">ATR%: {ap:.2f}% · Vol: {vol_txt}</div></div>'
        f'<div class="cd">{c4_h}</div></div>'
        f'<div class="g2">'
        f'<div class="cd"><div class="lb">Entry</div><div class="vl" style="color:#38bdf8">{fp(p, symbol)}</div><div class="sb">~Prem ₹{est_prem} · ~Cap ₹{int(est_cap):,}</div></div>'
        f'<div class="cd"><div class="lb">Stop Loss (₹{int(risk_rs)})</div><div class="vl" style="color:#f87171">{fp(sl, symbol)}</div><div class="sb">VWAP: {fp(cur["vwap"], symbol)}</div></div></div>'
        f'<div class="g2">'
        f'<div class="cd"><div class="lb">Target 1 (₹{int(tgt_rs)})</div><div class="vl" style="color:#4ade80">{fp(t1, symbol)}</div><div class="sb">Dyn R1: {fp(dr1, symbol)}</div></div>'
        f'<div class="cd"><div class="lb">Target 2 (1:2.5)</div><div class="vl" style="color:#22c55e">{fp(t2, symbol)}</div><div class="sb">Dyn S1: {fp(ds1, symbol)}</div></div></div>'
        f'<div class="g3"><div class="lv lr">R1<br>{fp(r1, symbol)}</div><div class="lv lr">R2<br>{fp(r2, symbol)}</div><div class="lv lr">R3<br>{fp(r3, symbol)}</div></div>'
        f'<div class="lv lp">Pivot: {fp(pp, symbol)} &nbsp;|&nbsp; PDH: {fp(pdh, symbol)} &nbsp;|&nbsp; PDL: {fp(pdl, symbol)}</div>'
        f'<div class="g3"><div class="lv ls">S1<br>{fp(s1, symbol)}</div><div class="lv ls">S2<br>{fp(s2, symbol)}</div><div class="lv ls">S3<br>{fp(s3, symbol)}</div></div>',
        unsafe_allow_html=True,
    )
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)

def render_oi():
    if not UP_TOK:
        st.warning("Live OI Chart ke liye `UPSTOX_ANALYTICS_TOKEN` Secrets mein add karein.")
        return
    oi_names = list(UP_IDX.keys())
    def_i = oi_names.index(pick) if pick in oi_names else 0
    oc1, oc2 = st.columns([1.4, 1.2])
    idx_name = oc1.selectbox("OI Index", oi_names, index=def_i, key="oi_idx_sel")
    ikey, def_exp, step, yf_s = UP_IDX[idx_name]
    exp_opt = oc2.selectbox("Expiry", [def_exp, "current_month" if def_exp == "current_week" else "current_week", "Custom YYYY-MM-DD"], key="oi_exp_sel")
    exp_val = st.text_input("Expiry Date", value="", key="oi_exp_dt").strip() if exp_opt == "Custom YYYY-MM-DD" else exp_opt
    if not exp_val:
        st.stop()
    df_oi, spot, exp_lbl, err = fetch_oi(ikey, exp_val)
    if err:
        st.error(err)
        return
    if spot <= 0:
        yd = fetch(yf_s, "2d", "5m")
        if not yd.empty:
            spot = float(yd["Close"].iloc[-1])
    atm = int(round(spot / step) * step) if spot > 0 else float(df_oi["Strike"].median())
    up, dn = df_oi[df_oi["Strike"] >= atm], df_oi[df_oi["Strike"] <= atm]
    cw_r = (up if not up.empty else df_oi).sort_values("CE OI", ascending=False).iloc[0]
    pw_r = (dn if not dn.empty else df_oi).sort_values("PE OI", ascending=False).iloc[0]
    c_chg, p_chg = float(cw_r["CE Chg"]), float(pw_r["PE Chg"])
    tot_ce, tot_pe = float(df_oi["CE OI"].sum()), float(df_oi["PE OI"].sum())
    pcr = tot_pe / tot_ce if tot_ce > 0 else 0.0
    st.session_state["oi_cw"], st.session_state["oi_pw"], st.session_state["oi_pcr"], st.session_state["oi_src"] = float(cw_r["Strike"]), float(pw_r["Strike"]), round(pcr, 2), "Upstox Live"
    st.markdown(
        f'<div class="bar"><span><span class="pulse"></span><b>{idx_name} LIVE OI</b> · {exp_lbl} · Spot: {spot:.2f}</span><span>PCR {pcr:.2f}</span></div>'
        f'<div class="g2"><div class="cd"><div class="lb">Call Wall</div><div class="vl" style="color:#fca5a5">{cw_r["Strike"]:.0f}</div><div class="sb">{"WEAK" if c_chg < 0 else "STRONG"} · {cw_r["CE OI"] / 1e5:.2f}L</div></div>'
        f'<div class="cd"><div class="lb">Put Wall</div><div class="vl" style="color:#86efac">{pw_r["Strike"]:.0f}</div><div class="sb">{"WEAK" if p_chg < 0 else "STRONG"} · {pw_r["PE OI"] / 1e5:.2f}L</div></div></div>',
        unsafe_allow_html=True,
    )
    sub = df_oi[(df_oi["Strike"] >= atm - 10 * step) & (df_oi["Strike"] <= atm + 10 * step)]
    if sub.empty:
        sub = df_oi
    f1 = go.Figure([
        go.Bar(name="Call OI", x=sub["Strike"], y=sub["CE OI"] / 1e5, marker_color="#ef4444"),
        go.Bar(name="Put OI", x=sub["Strike"], y=sub["PE OI"] / 1e5, marker_color="#22c55e"),
    ])
    f1.add_vline(x=spot, line_dash="dash", line_color="#facc15")
    f1.update_layout(barmode="group", title="Open Interest (Lakhs)", height=240, margin=dict(l=8, r=8, t=30, b=8), paper_bgcolor="#0f1629", plot_bgcolor="#0f1629", font_color="#e2e8f0")
    st.plotly_chart(f1, use_container_width=True, config={"displayModeBar": False})

def render_setup():
    st.markdown('<div class="cd"><div class="lb">Risk Guard & Manual OI</div></div>', unsafe_allow_html=True)
    c1s, c2s, c3s, c4s = st.columns(4)
    c1s.number_input("SL (₹)", min_value=100, step=100, key="risk_rs")
    c2s.number_input("Target (₹)", min_value=200, step=200, key="target_rs")
    c3s.number_input("Max Trades/Day", min_value=1, max_value=10, step=1, key="max_trades_day")
    c4s.number_input("Max Loss/Day (₹)", min_value=500, step=500, key="max_loss_day")
    st.toggle("Auto-Log 5m Signals (1 Lot Paper)", key="auto_log_5m")
    cp1, cp2, cp3 = st.columns(3)
    cp1.number_input("Manual PCR", min_value=0.0, step=0.05, key="oi_pcr")
    cp2.number_input("Manual Call Wall", min_value=0.0, step=50.0, key="oi_cw")
    cp3.number_input("Manual Put Wall", min_value=0.0, step=50.0, key="oi_pw")
    st.caption(f"Google Sheets Auto-Sync: {'ON' if GSHEET_WEBHOOK else 'OFF (Secrets mein GSHEET_WEBHOOK_URL add karein)'}")

def render_journal():
    tt, day_pnl, open_cnt = today_stats()
    all_t = st.session_state["trades"]
    wins = sum(1 for t in all_t if t["status"] == "WIN")
    losses = sum(1 for t in all_t if t["status"] == "LOSS")
    tot_pnl = sum(float(t["pnl"]) for t in all_t)
    locked = len(tt) >= int(st.session_state["max_trades_day"]) or day_pnl <= -abs(float(st.session_state["max_loss_day"]))

    st.markdown(
        f'<div class="g4">'
        f'<div class="cd"><div class="lb">Today Trades</div><div class="vl">{len(tt)} / {int(st.session_state["max_trades_day"])}</div><div class="sb">{"OVERTRADE LOCKED" if locked else f"Open: {open_cnt}"}</div></div>'
        f'<div class="cd"><div class="lb">Today P&L</div><div class="vl" style="color:{"#4ade80" if day_pnl >= 0 else "#f87171"}">₹{day_pnl:+.0f}</div><div class="sb">Loss Cap: -₹{int(st.session_state["max_loss_day"])}</div></div>'
        f'<div class="cd"><div class="lb">Total P&L</div><div class="vl" style="color:{"#4ade80" if tot_pnl >= 0 else "#f87171"}">₹{tot_pnl:+.0f}</div><div class="sb">W:{wins} · L:{losses}</div></div>'
        f'<div class="cd"><div class="lb">RR Rule</div><div class="vl">1 : {float(st.session_state["target_rs"]) / max(float(st.session_state["risk_rs"]), 1):.1f}</div><div class="sb">SL -₹{int(st.session_state["risk_rs"])} / +₹{int(st.session_state["target_rs"])}</div></div></div>',
        unsafe_allow_html=True,
    )

    df5 = fetch(symbol, "5d", "5m")
    inf5 = analyze(df5, True)
    vix_df = fetch("^INDIAVIX", "5d", "1d") if folder == "India" else pd.DataFrame()
    vix_val = float(vix_df["Close"].iloc[-1]) if not vix_df.empty else None
    px = inf5["p"] if inf5 else 0.0
    atr5 = inf5["atr"] if inf5 else 0.0
    sd = "BUY PE" if (inf5 and inf5.get("sig") == "SELL") else "BUY CE"

    open_trades = [t for t in all_t if t["status"] == "OPEN"]
    if open_trades:
        lt = open_trades[-1]
        st.info(f"Open 1-Lot Trade #{lt['id']}: {lt['asset']} ({lt['side']}) @ {lt['entry']} | ~Prem ₹{lt.get('est_prem', '-')} | ~Cap ₹{lt.get('capital', '-')}")
        b1, b2, b3 = st.columns(3)
        if b1.button(f"✅ Target (+₹{int(st.session_state['target_rs'])})", use_container_width=True):
            close_trade(lt["id"], "WIN")
            st.rerun()
        if b2.button(f"❌ SL (-₹{int(st.session_state['risk_rs'])})", use_container_width=True):
            close_trade(lt["id"], "LOSS")
            st.rerun()
        if b3.button("➕ Manual 5m", use_container_width=True):
            if locked:
                st.warning("Aaj ka 5-trade ya loss-cap limit poora ho gaya hai.")
            else:
                create_trade(pick, symbol, "SELL" if sd == "BUY PE" else "BUY", px, atr5, vix_val)
                st.rerun()
    else:
        b1, b2 = st.columns(2)
        if b1.button("➕ Log 5m Trade (1 Lot)", use_container_width=True):
            if locked:
                st.warning("Aaj ka 5-trade ya loss-cap limit poora ho gaya hai.")
            else:
                create_trade(pick, symbol, "SELL" if sd == "BUY PE" else "BUY", px, atr5, vix_val)
                st.rerun()
        if b2.button("🗑️ Clear Log", use_container_width=True):
            st.session_state["trades"] = []
            st.session_state["last_5m_sig"] = ""
            st.session_state["sheets_synced_ids"] = []
            st.rerun()

    if all_t:
        disp = pd.DataFrame([{
            "ID": t["id"], "Date": t["date"], "Entry": t["entry_time"], "Exit": t["exit_time"],
            "Dur": t["duration"], "Asset": t["asset"], "TF": t["tf"], "Side": t["side"],
            "Lot": t["lot"], "~Prem ₹": t.get("est_prem", 0), "~Cap ₹": t.get("capital", 0),
            "Price": t["entry"], "Status": t["status"], "P&L ₹": t["pnl"],
        } for t in reversed(all_t)])
        st.dataframe(disp, hide_index=True, use_container_width=True)
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=list(disp.columns))
        w.writeheader()
        w.writerows(disp.to_dict("records"))
        st.download_button("⬇️ Download CSV", buf.getvalue(), file_name="scalp_journal_5m.csv", mime="text/csv")
        st.caption("~Prem ₹ aur ~Cap ₹ spot + ATR + VIX ke basis par estimated option-buying figures hain; exact margin broker terminal par dekhein.")
    else:
        st.caption("Abhi koi 5m trade log nahi hua. Signal aate hi auto-log ya manual button se record ho jayega.")

pg = st.session_state["page"]
if pg == "Terminal":
    st.fragment(run_every=ref_sec)(render_terminal)() if (hasattr(st, "fragment") and ref_sec) else render_terminal()
elif pg == "OI Chart":
    st.fragment(run_every=ref_sec)(render_oi)() if (hasattr(st, "fragment") and ref_sec) else render_oi()
elif pg == "Levels":
    render_setup()
else:
    render_journal()

# Fixed 4-Button Bottom Navigation Bar
st.markdown('<div class="nav-wrap">', unsafe_allow_html=True)
n1, n2, n3, n4 = st.columns(4)
if n1.button("⚡ Desk", use_container_width=True):
    st.session_state["page"] = "Terminal"
    st.rerun()
if n2.button("📊 OI", use_container_width=True):
    st.session_state["page"] = "OI Chart"
    st.rerun()
if n3.button("⚙️ Rule", use_container_width=True):
    st.session_state["page"] = "Levels"
    st.rerun()
if n4.button("📒 Log", use_container_width=True):
    st.session_state["page"] = "Journal"
    st.rerun()
st.markdown("</div>", unsafe_allow_html=True)
