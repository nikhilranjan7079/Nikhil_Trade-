import base64
import csv
import io
import json
import os
import time
from datetime import datetime, timedelta, timezone
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
import yfinance as yf

st.set_page_config(page_title="Nikhil Scalp Pro", page_icon="⚡", layout="wide")
IST = timezone(timedelta(hours=5, minutes=30))
HISTORY_FILE = "trades_history.json"
TAX_RATE = 0.20

DEFAULTS = {
    "oi_cw": 0.0,
    "oi_pw": 0.0,
    "oi_pcr": 0.0,
    "oi_src": "Manual",
    "default_lots": 1,
    "page": "Terminal",
    "trades": [],
    "history_loaded": False,
    "gh_sha": None,
    "last_tick": time.time(),
}
for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v

if not isinstance(st.session_state["trades"], list):
    st.session_state["trades"] = []

LOT_SIZE = {
    "^NSEI": 75,
    "^NSEBANK": 30,
    "NIFTY_FIN_SERVICE.NS": 65,
    "NIFTY_MID_SELECT.NS": 120,
    "^BSESN": 20,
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
FOLDERS = {
    "India": {
        "NIFTY 50": "^NSEI", "BANKNIFTY": "^NSEBANK", "FINNIFTY": "NIFTY_FIN_SERVICE.NS",
        "MIDCPNIFTY": "NIFTY_MID_SELECT.NS", "SENSEX": "^BSESN",
        "RELIANCE": "RELIANCE.NS", "HDFCBANK": "HDFCBANK.NS", "ICICIBANK": "ICICIBANK.NS",
        "SBIN": "SBIN.NS", "INFY": "INFY.NS", "TCS": "TCS.NS", "AXISBANK": "AXISBANK.NS",
        "KOTAKBANK": "KOTAKBANK.NS", "LT": "LT.NS", "BHARTIARTL": "BHARTIARTL.NS", "ITC": "ITC.NS",
        "BAJFINANCE": "BAJFINANCE.NS", "MARUTI": "MARUTI.NS", "SUNPHARMA": "SUNPHARMA.NS",
        "TATASTEEL": "TATASTEEL.NS", "HINDUNILVR": "HINDUNILVR.NS", "M&M": "M&M.NS", "NTPC": "NTPC.NS",
        "POWERGRID": "POWERGRID.NS", "WIPRO": "WIPRO.NS", "ADANIENT": "ADANIENT.NS",
        "ADANIPORTS": "ADANIPORTS.NS", "TITAN": "TITAN.NS", "BAJAJFINSV": "BAJAJFINSV.NS",
        "JSWSTEEL": "JSWSTEEL.NS", "HINDALCO": "HINDALCO.NS", "TRENT": "TRENT.NS",
        "BEL": "BEL.NS", "HAL": "HAL.NS", "TMPV": "TMPV.NS", "Custom (.NS/.BO)": "",
    },
    "Forex": {
        "EUR/USD": "EURUSD=X", "GBP/USD": "GBPUSD=X", "USD/JPY": "USDJPY=X", "USD/INR": "USDINR=X",
        "AUD/USD": "AUDUSD=X", "USD/CAD": "USDCAD=X", "GBP/INR": "GBPINR=X", "EUR/INR": "EURINR=X", "Custom": "",
    },
    "Crypto": {
        "BTC/USD": "BTC-USD", "ETH/USD": "ETH-USD", "SOL/USD": "SOL-USD", "BNB/USD": "BNB-USD",
        "XRP/USD": "XRP-USD", "DOGE/USD": "DOGE-USD", "ADA/USD": "ADA-USD", "Custom": "",
    },
    "Oil / Gas / Metals": {
        "WTI Crude Oil": "CL=F", "Brent Crude": "BZ=F", "Natural Gas": "NG=F",
        "Gold": "GC=F", "Silver": "SI=F", "Copper": "HG=F", "Custom": "",
    },
}

def get_secret(k):
    try:
        if k in st.secrets:
            return str(st.secrets[k]).strip()
    except Exception:
        pass
    return os.environ.get(k, "").strip()

UP_TOK = get_secret("UPSTOX_ANALYTICS_TOKEN")
GH_TOKEN = get_secret("GITHUB_TOKEN")
GH_REPO = get_secret("GITHUB_REPO") or "nikhilranjan7079/Nikhil_Trade-"

def gh_headers():
    return {"Authorization": f"Bearer {GH_TOKEN}", "Accept": "application/vnd.github+json"}

def load_history(force=False):
    if st.session_state["history_loaded"] and not force:
        return
    st.session_state["history_loaded"] = True
    if not GH_TOKEN:
        if os.path.exists(HISTORY_FILE):
            try:
                with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    st.session_state["trades"] = data
            except Exception:
                pass
        return
    try:
        url = f"https://api.github.com/repos/{GH_REPO}/contents/{HISTORY_FILE}"
        r = requests.get(url, headers=gh_headers(), timeout=10)
        if r.status_code == 200:
            payload = r.json()
            st.session_state["gh_sha"] = payload.get("sha")
            raw = base64.b64decode(payload.get("content", "")).decode("utf-8")
            data = json.loads(raw)
            if isinstance(data, list):
                st.session_state["trades"] = data
    except Exception:
        pass

def save_history():
    trades = st.session_state["trades"]
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(trades, f, indent=2)
    except Exception:
        pass
    if not GH_TOKEN:
        return False, "Local saved (GITHUB_TOKEN missing)"
    try:
        url = f"https://api.github.com/repos/{GH_REPO}/contents/{HISTORY_FILE}"
        if not st.session_state.get("gh_sha"):
            chk = requests.get(url, headers=gh_headers(), timeout=10)
            if chk.status_code == 200:
                st.session_state["gh_sha"] = chk.json().get("sha")
        content_b64 = base64.b64encode(json.dumps(trades, indent=2).encode("utf-8")).decode("utf-8")
        body = {"message": "Update trade history", "content": content_b64}
        if st.session_state.get("gh_sha"):
            body["sha"] = st.session_state["gh_sha"]
        r = requests.put(url, headers=gh_headers(), json=body, timeout=12)
        if r.status_code in (200, 201):
            st.session_state["gh_sha"] = (r.json().get("content") or {}).get("sha")
            return True, "Saved to GitHub"
        return False, f"GitHub {r.status_code}"
    except Exception as e:
        return False, str(e)

load_history()

def get_bg_css():
    for fn in ("bg.jpg", "bg.jpeg", "bg.png", "bg.webp"):
        try:
            if os.path.exists(fn):
                ext = fn.split(".")[-1].replace("jpg", "jpeg")
                with open(fn, "rb") as f:
                    b64 = base64.b64encode(f.read()).decode()
                return (
                    f'.stApp{{background:linear-gradient(rgba(5,9,18,.78),rgba(5,9,18,.90)),'
                    f'url("data:image/{ext};base64,{b64}") center/cover fixed no-repeat!important}}'
                )
        except Exception:
            pass
    return ".stApp{background:#060a14!important}"

st.markdown(f"""<style>
{get_bg_css()}
.block-container{{padding:.45rem .65rem 4.8rem!important;max-width:1050px!important}}
header[data-testid="stHeader"],footer{{display:none!important}}
div[data-testid="stVerticalBlock"]{{gap:.35rem!important}}
div[data-testid="stSelectbox"] label{{display:none!important}}
div[data-baseweb="select"]>div{{background:#0f1629!important;border:1px solid #1e293b!important;border-radius:10px!important;min-height:36px!important;font-size:12.5px!important}}
.bar{{display:flex;justify-content:space-between;align-items:center;font-size:11px;color:#cbd5e1;background:rgba(15,22,41,.85);border-radius:10px;padding:6px 10px;backdrop-filter:blur(8px)}}
.bar a{{color:#60a5fa;text-decoration:none;font-weight:600}}
.pulse{{display:inline-block;width:7px;height:7px;border-radius:50%;background:#22c55e;margin-right:6px;box-shadow:0 0 8px #22c55e;animation:pl 1.4s infinite}}
@keyframes pl{{0%{{opacity:1;transform:scale(1)}}50%{{opacity:.35;transform:scale(.8)}}100%{{opacity:1;transform:scale(1)}}}}
.g2{{display:grid;grid-template-columns:1fr 1fr;gap:7px;margin-top:4px}}
.g3{{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-top:4px}}
.g4{{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin-top:4px}}
.g5{{display:grid;grid-template-columns:repeat(5,1fr);gap:5px;margin-top:4px}}
.cd{{background:rgba(15,22,41,.82);border:1px solid rgba(30,41,59,.7);border-radius:12px;padding:9px 11px;backdrop-filter:blur(8px)}}
.lb{{font-size:10px;color:#94a3b8;font-weight:600;letter-spacing:.3px;text-transform:uppercase}}
.vl{{font-size:17px;font-weight:700;color:#f8fafc;line-height:1.25;margin-top:1px}}
.sb{{font-size:10.5px;color:#94a3b8;margin-top:2px;line-height:1.25}}
.b-buy{{color:#052e16;background:#22c55e;border-radius:6px;padding:2px 8px;font-size:11.5px;font-weight:800}}
.b-sell{{color:#450a0a;background:#ef4444;border-radius:6px;padding:2px 8px;font-size:11.5px;font-weight:800}}
.b-wait{{color:#422006;background:#facc15;border-radius:6px;padding:2px 8px;font-size:11.5px;font-weight:800}}
.lv{{border-radius:9px;padding:6px 4px;text-align:center;font-size:11px;font-weight:700;line-height:1.25}}
.lr{{background:rgba(127,29,29,.42);color:#fca5a5}}
.lp{{background:rgba(133,77,14,.38);color:#fde047;margin-top:4px}}
.ls{{background:rgba(20,83,45,.42);color:#86efac}}
.lf{{background:rgba(30,58,138,.42);color:#93c5fd}}
.sec-h{{font-size:12px;font-weight:700;color:#e2e8f0;margin:8px 0 3px 2px;letter-spacing:.3px}}
.nav-wrap{{position:fixed;bottom:0;left:0;right:0;z-index:999;background:rgba(6,10,20,.94);backdrop-filter:blur(12px);border-top:1px solid #1e293b;padding:6px 10px 8px}}
div.stButton>button{{border-radius:10px!important;background:#0f1629!important;border:1px solid #1e293b!important;color:#cbd5e1!important;font-size:11.5px!important;font-weight:600!important;padding:6px 6px!important;min-height:36px!important}}
div.stButton>button:hover{{border-color:#3b82f6!important;color:#fff!important}}
@media(max-width:720px){{.g4{{grid-template-columns:repeat(2,1fr)}}.g5{{grid-template-columns:repeat(3,1fr)}}}}
</style>""", unsafe_allow_html=True)

def fp(v, sym):
    if v is None or (isinstance(v, float) and (np.isnan(v) or np.isinf(v))):
        return "N/A"
    if sym in ("EURUSD=X", "GBPUSD=X", "AUDUSD=X", "USDCAD=X", "XRP-USD", "DOGE-USD", "ADA-USD"):
        return f"{v:.4f}"
    if sym in ("USDJPY=X", "USDINR=X", "GBPINR=X", "EURINR=X"):
        return f"{v:.3f}"
    return f"{v:.2f}"

def calc_tax_net(gross_pnl):
    gross = round(float(gross_pnl), 2)
    tax = round(gross * TAX_RATE, 2) if gross > 0 else 0.0
    net = round(gross - tax, 2)
    return gross, tax, net

def pick_strike(sym, spot, side):
    if sym not in STEPS or not spot:
        return "SPOT"
    step = STEPS[sym]
    atm = int(round(float(spot) / step) * step)
    return f"{atm} PE" if side == "BUY PE" else f"{atm} CE"

@st.cache_data(ttl=20)
def fetch(sym, per, itv):
    try:
        df = yf.download(sym, period=per, interval=itv, progress=False, auto_adjust=False)
        if df is None or df.empty:
            return pd.DataFrame()
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        needed = [c for c in ("Open", "High", "Low", "Close") if c in df.columns]
        if len(needed) < 4:
            return pd.DataFrame()
        df = df.dropna(subset=needed).copy()
        df = df[~df.index.duplicated(keep="last")].sort_index()
        df.index = df.index.tz_localize("UTC").tz_convert("Asia/Kolkata") if df.index.tz is None else df.index.tz_convert("Asia/Kolkata")
        return df
    except Exception:
        return pd.DataFrame()

@st.cache_data(ttl=20)
def fetch_oi(ikey, exp_date):
    if not UP_TOK:
        return pd.DataFrame(), 0.0, "", "Token missing"
    hdr = {"Accept": "application/json", "Authorization": f"Bearer {UP_TOK}"}
    try:
        r = requests.get("https://api.upstox.com/v2/option/chain", params={"instrument_key": ikey, "expiry_date": exp_date}, headers=hdr, timeout=12)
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

def analyze_price_action(df, intra=True):
    if df.empty or len(df) < 15:
        return {}
    o = df["Open"].astype(float)
    h = df["High"].astype(float)
    l = df["Low"].astype(float)
    c = df["Close"].astype(float)
    p = float(c.iloc[-1])
    pc = float(c.iloc[-2]) if len(c) >= 2 else p
    chg = ((p - pc) / pc * 100) if pc else 0.0

    # Candle pattern on latest bar
    o1, h1, l1, c1 = float(o.iloc[-1]), float(h.iloc[-1]), float(l.iloc[-1]), float(c.iloc[-1])
    body = abs(c1 - o1)
    rng = max(h1 - l1, 1e-6)
    up_wick = h1 - max(o1, c1)
    dn_wick = min(o1, c1) - l1
    if c1 > o1 and dn_wick >= body * 1.3:
        candle = "Bullish Hammer ↑"
        c_bias = "BULL"
    elif c1 < o1 and up_wick >= body * 1.3:
        candle = "Bearish Shooting Star ↓"
        c_bias = "BEAR"
    elif c1 > o1 and body / rng >= 0.55:
        candle = "Strong Green ↑"
        c_bias = "BULL"
    elif c1 < o1 and body / rng >= 0.55:
        candle = "Strong Red ↓"
        c_bias = "BEAR"
    else:
        candle = "Indecision / Doji"
        c_bias = "NEUTRAL"

    # Swing High/Low & Fibonacci (last 50 candles)
    win = df.tail(min(50, len(df)))
    sw_h = float(win["High"].max())
    sw_l = float(win["Low"].min())
    sw_r = max(sw_h - sw_l, 1e-6)
    fib = {
        "0.236": sw_h - 0.236 * sw_r,
        "0.382": sw_h - 0.382 * sw_r,
        "0.500": sw_h - 0.500 * sw_r,
        "0.618": sw_h - 0.618 * sw_r,
        "0.786": sw_h - 0.786 * sw_r,
    }

    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    atr_s = tr.rolling(14).mean().dropna()
    atr = float(atr_s.iloc[-1]) if not atr_s.empty else p * 0.004
    td = df[df.index.date == df.index[-1].date()] if intra else df.tail(1)
    if td.empty:
        td = df.tail(1)

    return {
        "p": p, "chg": chg, "atr": atr, "candle": candle, "c_bias": c_bias,
        "sw_h": sw_h, "sw_l": sw_l, "fib": fib,
        "dh": float(td["High"].max()), "dl": float(td["Low"].min()),
    }

def live_duration(entry_dt_str):
    try:
        sec = max(1, int((datetime.now(IST) - datetime.fromisoformat(entry_dt_str)).total_seconds()))
        if sec >= 3600:
            return f"{sec // 3600}h {(sec % 3600) // 60}m"
        return f"{sec // 60}m {sec % 60}s"
    except Exception:
        return "Running"

def floating_pnl(trade, cur_spot):
    entry = float(trade.get("entry") or 0)
    if entry <= 0 or not cur_spot:
        return 0.0, 0.0, 0.0, 0.0
    side = trade.get("side", "BUY CE")
    pts = (float(cur_spot) - entry) if side == "BUY CE" else (entry - float(cur_spot))
    lot_qty = LOT_SIZE.get(trade.get("symbol", ""), 1) * int(trade.get("lot", 1))
    delta_proxy = 0.50 if trade.get("symbol") in LOT_SIZE else 1.0
    gross = round(pts * lot_qty * delta_proxy, 2)
    gross, tax, net = calc_tax_net(gross)
    return round(pts, 2), gross, tax, net

def create_trade(asset_name, sym, side, spot_price, lot_cnt=1):
    now_dt = datetime.now(IST)
    strike = pick_strike(sym, spot_price, side)
    next_id = max([int(t.get("id", 0)) for t in st.session_state["trades"]] + [0]) + 1
    trade = {
        "id": next_id,
        "date": now_dt.strftime("%Y-%m-%d"),
        "entry_dt": now_dt.isoformat(),
        "entry_time": now_dt.strftime("%H:%M:%S"),
        "exit_time": "-",
        "duration": "Running",
        "asset": asset_name,
        "symbol": sym,
        "strike": strike,
        "side": side,
        "lot": int(lot_cnt),
        "entry": round(float(spot_price), 2),
        "exit": "-",
        "status": "OPEN",
        "gross_pnl": 0.0,
        "tax_rs": 0.0,
        "net_pnl": 0.0,
    }
    st.session_state["trades"].append(trade)
    save_history()

def exit_trade(tid, cur_spot):
    now_dt = datetime.now(IST)
    for t in st.session_state["trades"]:
        if t["id"] == tid and t["status"] == "OPEN":
            _, gross, tax, net = floating_pnl(t, cur_spot)
            t["exit_time"] = now_dt.strftime("%H:%M:%S")
            t["exit"] = round(float(cur_spot), 2) if cur_spot else t["entry"]
            t["duration"] = live_duration(t.get("entry_dt", ""))
            t["status"] = "EXITED"
            t["gross_pnl"] = gross
            t["tax_rs"] = tax
            t["net_pnl"] = net
            save_history()
            break

# Top Control Strip
c1, c2, c3, c4, c5 = st.columns([1.2, 1.5, 0.8, 1.0, 0.55])
folder = c1.selectbox("Folder", list(FOLDERS.keys()), label_visibility="collapsed")
pick = c2.selectbox("Asset", list(FOLDERS[folder].keys()), label_visibility="collapsed")
symbol = FOLDERS[folder][pick]
if not symbol:
    hint = "INFY.NS" if folder == "India" else ("NZDUSD=X" if folder == "Forex" else ("LINK-USD" if folder == "Crypto" else "HO=F"))
    symbol = st.text_input("Custom Ticker", value=hint, label_visibility="collapsed").strip().upper()
exec_tf = c3.selectbox("TF", ["1m", "5m", "15m", "1h", "1d"], index=1, label_visibility="collapsed")
ref_opt = c4.selectbox("Auto", ["⚡ 15s", "⚡ 30s", "⚡ 60s", "Off"], index=0, label_visibility="collapsed")
if c5.button("⟳", help="Instant Refresh"):
    st.cache_data.clear()
    st.session_state["last_tick"] = time.time()
    st.rerun()
ref_sec = {"⚡ 15s": 15, "⚡ 30s": 30, "⚡ 60s": 60, "Off": 0}[ref_opt]
if not symbol:
    st.stop()

def render_terminal():
    df = fetch(symbol, "5d" if exec_tf in ("1m", "5m") else ("1mo" if exec_tf == "15m" else "6mo"), exec_tf)
    cur = analyze_price_action(df, exec_tf != "1d")
    if not cur:
        st.error(f"{symbol} ({exec_tf}) ka data abhi unavailable hai.")
        return

    ddf = fetch(symbol, "6mo", "1d")
    pdh = pdl = pp = r1 = r2 = r3 = s1 = s2 = s3 = None
    if not ddf.empty:
        pv = ddf.iloc[-2] if (ddf.index[-1].date() == datetime.now(IST).date() and len(ddf) >= 2) else ddf.iloc[-1]
        pdh, pdl, pdc = float(pv["High"]), float(pv["Low"]), float(pv["Close"])
        pp = (pdh + pdl + pdc) / 3
        r1, s1 = 2 * pp - pdl, 2 * pp - pdh
        r2, s2 = pp + (pdh - pdl), pp - (pdh - pdl)
        r3, s3 = pdh + 2 * (pp - pdl), pdl - 2 * (pdh - pp)

    p, atr, fib = cur["p"], cur["atr"], cur["fib"]
    sup_levels = [x for x in (s1, s2, pdl, fib["0.618"], fib["0.500"], cur["sw_l"]) if x is not None]
    res_levels = [x for x in (r1, r2, pdh, fib["0.382"], fib["0.236"], cur["sw_h"]) if x is not None]
    near_sup = any(abs(p - lv) <= atr * 0.65 for lv in sup_levels)
    near_res = any(abs(p - lv) <= atr * 0.65 for lv in res_levels)

    if near_sup and cur["c_bias"] == "BULL":
        zone_txt, zone_cls = "SUPPORT BUY ZONE", "b-buy"
    elif near_res and cur["c_bias"] == "BEAR":
        zone_txt, zone_cls = "RESISTANCE SELL ZONE", "b-sell"
    elif near_sup:
        zone_txt, zone_cls = "AT SUPPORT (Wait Candle)", "b-wait"
    elif near_res:
        zone_txt, zone_cls = "AT RESISTANCE (Wait Candle)", "b-wait"
    else:
        zone_txt, zone_cls = "MID-ZONE (Wait S/R)", "b-wait"

    # 1:1.5 and 1:2.0 target reference based on ATR stop distance
    ref_sl = max(atr * 1.2, p * 0.0012)
    ce_t1, ce_t2 = p + ref_sl * 1.5, p + ref_sl * 2.0
    pe_t1, pe_t2 = p - ref_sl * 1.5, p - ref_sl * 2.0

    now_s = datetime.now(IST).strftime("%H:%M:%S IST")
    tv_s = TV_MAP.get(symbol, ("NSE:" + symbol.replace(".NS", "") if symbol.endswith(".NS") else ""))
    tv_lnk = f'<a href="https://www.tradingview.com/chart/?symbol={tv_s}" target="_blank">Chart ↗</a>' if tv_s else '<a href="https://www.tradingview.com/chart/" target="_blank">TV ↗</a>'
    dot = '<span class="pulse"></span>' if ref_sec else ""
    st.markdown(f'<div class="bar"><span>{dot}<b>{pick}</b> · {exec_tf} · {now_s}</span>{tv_lnk}</div>', unsafe_allow_html=True)

    st.markdown(
        f'<div class="g2">'
        f'<div class="cd"><div class="lb">LTP ({exec_tf})</div><div class="vl">{fp(p, symbol)}</div><div class="sb">{cur["chg"]:+.2f}% · H:{fp(cur["dh"], symbol)} L:{fp(cur["dl"], symbol)}</div></div>'
        f'<div class="cd"><div class="lb">S/R + Candle Setup</div><div class="vl"><span class="{zone_cls}">{zone_txt}</span></div><div class="sb">Candle: {cur["candle"]}</div></div></div>'
        f'<div class="g2">'
        f'<div class="cd"><div class="lb">CE Target (1:1.5 / 1:2)</div><div class="vl" style="color:#4ade80">{fp(ce_t1, symbol)} / {fp(ce_t2, symbol)}</div><div class="sb">Strike: {pick_strike(symbol, p, "BUY CE")}</div></div>'
        f'<div class="cd"><div class="lb">PE Target (1:1.5 / 1:2)</div><div class="vl" style="color:#f87171">{fp(pe_t1, symbol)} / {fp(pe_t2, symbol)}</div><div class="sb">Strike: {pick_strike(symbol, p, "BUY PE")}</div></div></div>',
        unsafe_allow_html=True,
    )

    # Quick Manual Entry Buttons (User decides when to enter)
    e1, e2, e3 = st.columns([1.2, 1.2, 0.7])
    lot_in = e3.number_input("Lot", min_value=1, max_value=50, value=int(st.session_state["default_lots"]), label_visibility="collapsed")
    if e1.button(f"🟢 Enter {pick_strike(symbol, p, 'BUY CE')}", use_container_width=True):
        create_trade(pick, symbol, "BUY CE", p, lot_in)
        st.toast(f"Entered {pick} {pick_strike(symbol, p, 'BUY CE')}")
        st.rerun()
    if e2.button(f"🔴 Enter {pick_strike(symbol, p, 'BUY PE')}", use_container_width=True):
        create_trade(pick, symbol, "BUY PE", p, lot_in)
        st.toast(f"Entered {pick} {pick_strike(symbol, p, 'BUY PE')}")
        st.rerun()

    st.markdown(
        f'<div class="sec-h">📐 Pivot Support & Resistance</div>'
        f'<div class="g3"><div class="lv lr">R1<br>{fp(r1, symbol)}</div><div class="lv lr">R2<br>{fp(r2, symbol)}</div><div class="lv lr">R3<br>{fp(r3, symbol)}</div></div>'
        f'<div class="lv lp">Pivot: {fp(pp, symbol)} &nbsp;|&nbsp; PDH: {fp(pdh, symbol)} &nbsp;|&nbsp; PDL: {fp(pdl, symbol)}</div>'
        f'<div class="g3"><div class="lv ls">S1<br>{fp(s1, symbol)}</div><div class="lv ls">S2<br>{fp(s2, symbol)}</div><div class="lv ls">S3<br>{fp(s3, symbol)}</div></div>'
        f'<div class="sec-h">🌀 Fibonacci Retracement (Swing {fp(cur["sw_l"], symbol)} – {fp(cur["sw_h"], symbol)})</div>'
        f'<div class="g5">'
        f'<div class="lv lf">0.236<br>{fp(fib["0.236"], symbol)}</div>'
        f'<div class="lv lf">0.382<br>{fp(fib["0.382"], symbol)}</div>'
        f'<div class="lv lf">0.500<br>{fp(fib["0.500"], symbol)}</div>'
        f'<div class="lv lf">0.618<br>{fp(fib["0.618"], symbol)}</div>'
        f'<div class="lv lf">0.786<br>{fp(fib["0.786"], symbol)}</div></div>',
        unsafe_allow_html=True,
    )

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
    tot_ce, tot_pe = float(df_oi["CE OI"].sum()), float(df_oi["PE OI"].sum())
    pcr = tot_pe / tot_ce if tot_ce > 0 else 0.0
    st.markdown(
        f'<div class="bar"><span><span class="pulse"></span><b>{idx_name} LIVE OI</b> · {exp_lbl} · Spot: {spot:.2f}</span><span>PCR {pcr:.2f}</span></div>'
        f'<div class="g2"><div class="cd"><div class="lb">Call Wall</div><div class="vl" style="color:#fca5a5">{cw_r["Strike"]:.0f}</div><div class="sb">{cw_r["CE OI"] / 1e5:.2f}L</div></div>'
        f'<div class="cd"><div class="lb">Put Wall</div><div class="vl" style="color:#86efac">{pw_r["Strike"]:.0f}</div><div class="sb">{pw_r["PE OI"] / 1e5:.2f}L</div></div></div>',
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
    st.markdown('<div class="cd"><div class="lb">Trade Settings & History Backup</div></div>', unsafe_allow_html=True)
    st.number_input("Default Lots", min_value=1, max_value=50, step=1, key="default_lots")
    st.caption(f"Tax Auto-Deduction: 20% on profitable trades | Target Reference: 1:1.5 – 1:2.0")
    st.caption(f"GitHub Permanent History: {'ON (' + GH_REPO + ')' if GH_TOKEN else 'OFF (Secrets mein GITHUB_TOKEN add karein)'}")

def render_journal():
    all_t = st.session_state["trades"]
    open_t = [t for t in all_t if t.get("status") == "OPEN"]
    closed_t = [t for t in all_t if t.get("status") != "OPEN"]

    # Fetch live spot only for symbols with open trades
    spots = {}
    for t in open_t:
        sym = t.get("symbol", "")
        if sym and sym not in spots:
            df_tmp = fetch(sym, "2d", "5m")
            if not df_tmp.empty:
                spots[sym] = float(df_tmp["Close"].iloc[-1])

    live_gross_sum = live_tax_sum = live_net_sum = 0.0
    for t in open_t:
        _, g, tx, nt = floating_pnl(t, spots.get(t["symbol"], t["entry"]))
        live_gross_sum += g
        live_tax_sum += tx
        live_net_sum += nt

    closed_net_sum = sum(float(t.get("net_pnl", t.get("pnl", 0))) for t in closed_t)
    closed_tax_sum = sum(float(t.get("tax_rs", 0)) for t in closed_t)
    total_net = closed_net_sum + live_net_sum
    total_tax = closed_tax_sum + live_tax_sum
    wins = sum(1 for t in closed_t if float(t.get("net_pnl", t.get("pnl", 0))) > 0)
    win_rate = (wins / len(closed_t) * 100) if closed_t else 0.0

    # Dashboard Summary Cards
    st.markdown(
        f'<div class="g4">'
        f'<div class="cd"><div class="lb">Total Net P&L (After 20% Tax)</div><div class="vl" style="color:{"#4ade80" if total_net >= 0 else "#f87171"}">₹{total_net:+.2f}</div><div class="sb">Closed: ₹{closed_net_sum:+.0f}</div></div>'
        f'<div class="cd"><div class="lb">Live Floating P&L</div><div class="vl" style="color:{"#4ade80" if live_net_sum >= 0 else "#f87171"}">₹{live_net_sum:+.2f}</div><div class="sb">Open Trades: {len(open_t)}</div></div>'
        f'<div class="cd"><div class="lb">Total Trade History</div><div class="vl">{len(all_t)}</div><div class="sb">Exited: {len(closed_t)} · Win: {win_rate:.0f}%</div></div>'
        f'<div class="cd"><div class="lb">20% Tax Deducted</div><div class="vl" style="color:#facc15">₹{total_tax:.2f}</div><div class="sb">Target Ref: 1:1.5 – 1:2</div></div></div>',
        unsafe_allow_html=True,
    )

    # Action Bar: Delete Today / Clear All
    a1, a2 = st.columns(2)
    today_s = datetime.now(IST).strftime("%Y-%m-%d")
    if a1.button("🗑️ Aaj Ki History Delete Karo", use_container_width=True):
        st.session_state["trades"] = [t for t in st.session_state["trades"] if t.get("date") != today_s]
        save_history()
        st.toast("Aaj ki saari history delete ho gayi!")
        st.rerun()
    if a2.button("⚠️ Clear All History", use_container_width=True):
        st.session_state["trades"] = []
        save_history()
        st.toast("Poori history clear ho gayi!")
        st.rerun()

    # SECTION 1: OPEN / RUNNING TRADES
    st.markdown(f'<div class="sec-h">🟢 Open / Running Trades ({len(open_t)})</div>', unsafe_allow_html=True)
    if open_t:
        for lt in reversed(open_t):
            cur_sp = spots.get(lt["symbol"], lt["entry"])
            pts, g_pnl, tx_rs, n_pnl = floating_pnl(lt, cur_sp)
            dur = live_duration(lt.get("entry_dt", ""))
            clr = "#4ade80" if n_pnl >= 0 else "#f87171"
            st.markdown(
                f'<div class="cd"><div class="lb">#{lt["id"]} · {lt["asset"]} · {lt.get("strike", lt["side"])} · Lot {lt["lot"]} · {lt["date"]} {lt["entry_time"]}</div>'
                f'<div class="vl" style="color:{clr}">Net Live: ₹{n_pnl:+.2f} <span style="font-size:11.5px;color:#cbd5e1">(Gross ₹{g_pnl:+.0f} | Tax -₹{tx_rs:.0f} | {pts:+.1f} pts)</span></div>'
                f'<div class="sb">Spot: {lt["entry"]} → Live: {cur_sp:.2f} · Dur: {dur} · Status: OPEN</div></div>',
                unsafe_allow_html=True,
            )
            if st.button(f"🚪 Exit Trade #{lt['id']} (Lock ₹{n_pnl:+.2f})", key=f"ex_{lt['id']}", use_container_width=True):
                exit_trade(lt["id"], cur_sp)
                st.toast(f"Exited #{lt['id']} @ ₹{n_pnl:+.2f}")
                st.rerun()
    else:
        st.caption("Abhi koi open trade nahi hai. ⚡ Desk par apna Support/Resistance setup dekh kar Enter CE / PE dabaein.")

    # SECTION 2: EXITED TRADES HISTORY
    st.markdown(f'<div class="sec-h">📜 Exited Trades History ({len(closed_t)})</div>', unsafe_allow_html=True)
    if closed_t:
        dates_avail = sorted({t.get("date", "") for t in closed_t if t.get("date")}, reverse=True)
        fc1, fc2 = st.columns([1.4, 1.0])
        flt = fc1.radio("Filter", ["All", "NIFTY 50", "BANKNIFTY", "Other"], horizontal=True, label_visibility="collapsed")
        day_flt = fc2.selectbox("Date", ["All Dates"] + dates_avail, label_visibility="collapsed")

        rows_t = closed_t
        if day_flt != "All Dates":
            rows_t = [t for t in rows_t if t.get("date") == day_flt]
        if flt == "NIFTY 50":
            rows_t = [t for t in rows_t if t["symbol"] == "^NSEI"]
        elif flt == "BANKNIFTY":
            rows_t = [t for t in rows_t if t["symbol"] == "^NSEBANK"]
        elif flt == "Other":
            rows_t = [t for t in rows_t if t["symbol"] not in ("^NSEI", "^NSEBANK")]

        if rows_t:
            disp = pd.DataFrame([{
                "ID": t["id"], "Date": t["date"], "Entry": t["entry_time"], "Exit": t["exit_time"],
                "Dur": t["duration"], "Asset": t["asset"], "Strike": t.get("strike", "SPOT"),
                "Lot": t["lot"], "Spot": t["entry"], "Exit Spot": t.get("exit", "-"),
                "Status": t["status"], "Gross ₹": round(float(t.get("gross_pnl", t.get("pnl", 0))), 2),
                "Tax 20%": round(float(t.get("tax_rs", 0)), 2),
                "Net P&L ₹": round(float(t.get("net_pnl", t.get("pnl", 0))), 2),
            } for t in reversed(rows_t)])
            st.dataframe(disp, hide_index=True, use_container_width=True)
            buf = io.StringIO()
            w = csv.DictWriter(buf, fieldnames=list(disp.columns))
            w.writeheader()
            w.writerows(disp.to_dict("records"))
            st.download_button("⬇️ Download History CSV", buf.getvalue(), file_name="trade_history_net.csv", mime="text/csv")
        else:
            st.caption("Is filter mein koi exited trade nahi hai.")
    else:
        st.caption("Abhi koi exited trade history mein nahi hai.")

pg = st.session_state["page"]
if pg == "Terminal":
    render_terminal()
elif pg == "OI Chart":
    render_oi()
elif pg == "Levels":
    render_setup()
else:
    render_journal()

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

if ref_sec and (time.time() - float(st.session_state["last_tick"])) >= ref_sec:
    st.session_state["last_tick"] = time.time()
    time.sleep(1)
    st.rerun()
