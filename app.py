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

DEFAULTS = {
    "oi_cw": 0.0,
    "oi_pw": 0.0,
    "oi_pcr": 0.0,
    "oi_src": "Manual",
    "risk_rs": 1000,
    "target_rs": 2000,
    "max_trades_day": 5,
    "max_loss_day": 3000,
    "auto_log_5m": True,
    "bg_scan_indices": True,
    "page": "Terminal",
    "trades": [],
    "history_loaded": False,
    "gh_sha": None,
    "last_5m_sig": {},
    "sheets_synced_ids": [],
    "last_tick": time.time(),
}
for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v

if not isinstance(st.session_state["trades"], list):
    st.session_state["trades"] = []
if not isinstance(st.session_state["last_5m_sig"], dict):
    st.session_state["last_5m_sig"] = {}
if not isinstance(st.session_state["sheets_synced_ids"], list):
    st.session_state["sheets_synced_ids"] = []

LOT_SIZE = {
    "^NSEI": 75,
    "^NSEBANK": 30,
    "NIFTY_FIN_SERVICE.NS": 65,
    "NIFTY_MID_SELECT.NS": 120,
    "^BSESN": 20,
}
AUTO_INDEX_LOGS = [("NIFTY 50", "^NSEI"), ("BANKNIFTY", "^NSEBANK")]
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
GSHEET_WEBHOOK = get_secret("GSHEET_WEBHOOK_URL")
GH_TOKEN = get_secret("GITHUB_TOKEN")
GH_REPO = get_secret("GITHUB_REPO") or "nikhilranjan7079/Nikhil_Trade-"

def gh_headers():
    return {
        "Authorization": f"Bearer {GH_TOKEN}",
        "Accept": "application/vnd.github+json",
    }

def load_history_from_github(force=False):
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

def save_history_to_github():
    trades = st.session_state["trades"]
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(trades, f, indent=2)
    except Exception:
        pass
    if not GH_TOKEN:
        return False, "GITHUB_TOKEN secret set nahi hai"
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

load_history_from_github()

def get_bg_css():
    for fn in ("bg.jpg", "bg.jpeg", "bg.png", "bg.webp"):
        try:
            if os.path.exists(fn):
                ext = fn.split(".")[-1].replace("jpg", "jpeg")
                with open(fn, "rb") as f:
                    b64 = base64.b64encode(f.read()).decode()
                return (
                    f'.stApp{{background:linear-gradient(rgba(5,9,18,.76),rgba(5,9,18,.88)),'
                    f'url("data:image/{ext};base64,{b64}") center/cover fixed no-repeat!important}}'
                )
        except Exception:
            pass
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

def fp(v, sym):
    if v is None or (isinstance(v, float) and (np.isnan(v) or np.isinf(v))):
        return "N/A"
    if sym in ("EURUSD=X", "GBPUSD=X", "AUDUSD=X", "USDCAD=X", "XRP-USD", "DOGE-USD", "ADA-USD"):
        return f"{v:.4f}"
    if sym in ("USDJPY=X", "USDINR=X", "GBPINR=X", "EURINR=X"):
        return f"{v:.3f}"
    return f"{v:.2f}"

def pick_strike(sym, spot, sig, high_vol=False, strong_mtf=False):
    if sym not in STEPS or not spot:
        return "SPOT", "SPOT", "SPOT"
    step = STEPS[sym]
    atm = int(round(float(spot) / step) * step)
    if sig == "SELL":
        safe = f"{atm + step} PE" if high_vol else f"{atm} PE"
        spike = f"{atm - step} PE" if (strong_mtf and not high_vol) else f"{atm} PE"
        mode = "OTM-1 Spike" if (strong_mtf and not high_vol) else ("ITM-1 Safe" if high_vol else "ATM Gamma")
        return spike, safe, mode
    if sig == "BUY":
        safe = f"{atm - step} CE" if high_vol else f"{atm} CE"
        spike = f"{atm + step} CE" if (strong_mtf and not high_vol) else f"{atm} CE"
        mode = "OTM-1 Spike" if (strong_mtf and not high_vol) else ("ITM-1 Safe" if high_vol else "ATM Gamma")
        return spike, safe, mode
    return f"{atm} CE/PE", f"{atm} CE/PE", "Wait"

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
        r = requests.post(GSHEET_WEBHOOK, json=trade, timeout=6)
        if r.status_code in (200, 201, 204):
            st.session_state["sheets_synced_ids"].append(tag)
    except Exception:
        pass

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
            if not td.empty and tv_v.sum() > 0:
                tp = (td["High"].astype(float) + td["Low"].astype(float) + td["Close"].astype(float)) / 3
                vwap = float((tp * tv_v).sum() / tv_v.sum())
    sc = (1 if e9 > e21 else -1) + (0 if vwap is None else (1 if p > vwap else -1)) + (1 if rsi >= 55 else (-1 if rsi <= 45 else 0))
    sig = "BUY" if sc >= 2 else ("SELL" if sc <= -2 else "WAIT")
    td = df[df.index.date == df.index[-1].date()] if intra else df.tail(1)
    if td.empty:
        td = df.tail(1)
    return {
        "p": p, "chg": chg, "e9": e9, "e21": e21, "rsi": rsi, "atr": atr,
        "ap": (atr / p * 100) if p else 0, "vwap": vwap, "vr": vr, "sig": sig,
        "dh": float(td["High"].max()), "dl": float(td["Low"].min()),
        "lt": df.index[-1].strftime("%d-%b %H:%M" if intra else "%d-%b"),
    }

def floating_pnl(trade, cur_spot):
    entry = float(trade.get("entry") or 0)
    if entry <= 0 or not cur_spot:
        return 0.0, 0.0
    side = trade.get("side", "BUY CE")
    pts = (float(cur_spot) - entry) if side == "BUY CE" else (entry - float(cur_spot))
    lot = LOT_SIZE.get(trade.get("symbol", ""), 1)
    delta_proxy = 0.55 if "Safe" in str(trade.get("strike_mode", "")) else (0.35 if "Spike" in str(trade.get("strike_mode", "")) else 0.50)
    raw_pnl = pts * lot * delta_proxy if trade.get("symbol") in LOT_SIZE else pts
    cap_tgt = float(trade.get("target_rs", st.session_state["target_rs"]))
    cap_sl = -abs(float(trade.get("sl_rs", st.session_state["risk_rs"])))
    clamped = max(cap_sl, min(cap_tgt, raw_pnl))
    return round(pts, 2), round(clamped, 0)

def symbol_stats(sym, spot_map=None):
    today_s = datetime.now(IST).strftime("%Y-%m-%d")
    tt = [t for t in st.session_state["trades"] if t["date"] == today_s and t["symbol"] == sym]
    realized = sum(float(t["pnl"]) for t in tt if t["status"] != "OPEN")
    floating = 0.0
    open_cnt = 0
    for t in tt:
        if t["status"] == "OPEN":
            open_cnt += 1
            sp = (spot_map or {}).get(sym, t["entry"])
            _, fpnl = floating_pnl(t, sp)
            floating += fpnl
    return tt, realized, floating, open_cnt

def is_locked(sym):
    tt, realized, _, _ = symbol_stats(sym)
    return len(tt) >= int(st.session_state["max_trades_day"]) or realized <= -abs(float(st.session_state["max_loss_day"]))

def create_trade(pick_name, sym, sig_5m, price, atr, vix_val=None, high_vol=False, strong_mtf=False):
    now_dt = datetime.now(IST)
    spike_sk, _, strike_mode = pick_strike(sym, price, sig_5m, high_vol=high_vol, strong_mtf=strong_mtf)
    est_prem, capital = est_option_capital(sym, price, atr, vix_val)
    next_id = max([int(t.get("id", 0)) for t in st.session_state["trades"]] + [0]) + 1
    trade = {
        "id": next_id,
        "date": now_dt.strftime("%Y-%m-%d"),
        "entry_dt": now_dt.isoformat(),
        "entry_time": now_dt.strftime("%H:%M:%S"),
        "exit_time": "-",
        "duration": "Running",
        "asset": pick_name,
        "symbol": sym,
        "tf": "5m",
        "strike": spike_sk,
        "strike_mode": strike_mode,
        "side": "BUY PE" if sig_5m == "SELL" else "BUY CE",
        "lot": 1,
        "est_prem": est_prem,
        "capital": capital,
        "entry": round(float(price), 2),
        "exit": "-",
        "target_rs": float(st.session_state["target_rs"]),
        "sl_rs": abs(float(st.session_state["risk_rs"])),
        "status": "OPEN",
        "pnl": 0.0,
    }
    st.session_state["trades"].append(trade)
    save_history_to_github()
    sync_trade_to_sheet(trade)

def maybe_auto_log_5m(pick_name, sym, sig_5m, price, bar_lbl, atr, vix_val=None, high_vol=False, strong_mtf=False):
    if not st.session_state["auto_log_5m"] or sig_5m not in ("BUY", "SELL"):
        return
    _, _, _, open_cnt = symbol_stats(sym)
    if is_locked(sym) or open_cnt > 0:
        return
    key = f"{bar_lbl}|{sig_5m}"
    if st.session_state["last_5m_sig"].get(sym) == key:
        return
    create_trade(pick_name, sym, sig_5m, price, atr, vix_val, high_vol=high_vol, strong_mtf=strong_mtf)
    st.session_state["last_5m_sig"][sym] = key

def run_bg_index_scan(vix_val):
    spots = {}
    if not st.session_state["auto_log_5m"] or not st.session_state["bg_scan_indices"]:
        return spots
    hv = vix_val is not None and vix_val >= 18
    for idx_name, idx_sym in AUTO_INDEX_LOGS:
        df5 = fetch(idx_sym, "5d", "5m")
        inf5 = analyze(df5, True)
        if inf5:
            spots[idx_sym] = inf5["p"]
        _, _, _, open_cnt = symbol_stats(idx_sym)
        if is_locked(idx_sym) or open_cnt > 0 or not inf5 or inf5.get("sig") not in ("BUY", "SELL"):
            continue
        df15 = fetch(idx_sym, "1mo", "15m")
        inf15 = analyze(df15, True)
        strong_mtf = bool(inf15 and inf15.get("sig") == inf5.get("sig"))
        maybe_auto_log_5m(idx_name, idx_sym, inf5["sig"], inf5["p"], inf5["lt"], inf5["atr"], vix_val, high_vol=hv, strong_mtf=strong_mtf)
    return spots

def replay_today_history(vix_val=None):
    max_t = int(st.session_state["max_trades_day"])
    max_loss = abs(float(st.session_state["max_loss_day"]))
    tgt_rs = float(st.session_state["target_rs"])
    sl_rs = abs(float(st.session_state["risk_rs"]))
    hv = vix_val is not None and vix_val >= 18
    added = 0

    for idx_name, idx_sym in AUTO_INDEX_LOGS:
        df = fetch(idx_sym, "5d", "5m")
        if df.empty or len(df) < 20:
            continue
        c = df["Close"].astype(float)
        h = df["High"].astype(float)
        l = df["Low"].astype(float)
        e9 = c.ewm(span=9, adjust=False).mean()
        e21 = c.ewm(span=21, adjust=False).mean()
        diff = c.diff()
        gl = diff.clip(lower=0).rolling(14).mean()
        ll = (-diff.clip(upper=0)).rolling(14).mean()
        rsi = 100 - (100 / (1 + (gl / ll.replace(0, np.nan))))
        rsi = rsi.fillna(50.0)
        tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        atr = tr.rolling(14).mean().bfill()

        last_dt = df.index[-1].date()
        date_str = last_dt.strftime("%Y-%m-%d")
        st.session_state["trades"] = [
            t for t in st.session_state["trades"]
            if not (t.get("date") == date_str and t.get("symbol") == idx_sym and t.get("source") == "REPLAY")
        ]

        day_mask = df.index.date == last_dt
        day_idx = df.index[day_mask]
        if len(day_idx) < 5:
            continue

        day_df = df.loc[day_idx]
        vol = day_df["Volume"].fillna(0).astype(float) if "Volume" in day_df else pd.Series(0.0, index=day_idx)
        tp = (day_df["High"].astype(float) + day_df["Low"].astype(float) + day_df["Close"].astype(float)) / 3
        cum_v = vol.cumsum()
        vwap_s = ((tp * vol).cumsum() / cum_v.replace(0, np.nan)) if vol.sum() > 0 else pd.Series(np.nan, index=day_idx)

        lot = LOT_SIZE.get(idx_sym, 1)
        open_tr = None
        day_cnt = 0
        day_pnl = 0.0

        for pos, ts in enumerate(day_idx):
            px_c = float(c.loc[ts])
            px_h = float(h.loc[ts])
            px_l = float(l.loc[ts])
            cur_atr = float(atr.loc[ts]) if not np.isnan(atr.loc[ts]) else px_c * 0.004

            if open_tr is not None:
                entry = open_tr["entry"]
                is_ce = open_tr["side"] == "BUY CE"
                fav_pts = (px_h - entry) if is_ce else (entry - px_l)
                adv_pts = (entry - px_l) if is_ce else (px_h - entry)
                d_proxy = 0.55 if "Safe" in open_tr["strike_mode"] else 0.50
                fav_pnl = fav_pts * lot * d_proxy
                adv_pnl = adv_pts * lot * d_proxy

                hit = None
                if adv_pnl >= sl_rs:
                    hit = ("LOSS", -sl_rs, px_l if is_ce else px_h)
                elif fav_pnl >= tgt_rs:
                    hit = ("WIN", tgt_rs, px_h if is_ce else px_l)
                elif pos == len(day_idx) - 1:
                    c_pts = (px_c - entry) if is_ce else (entry - px_c)
                    c_pnl = round(max(-sl_rs, min(tgt_rs, c_pts * lot * d_proxy)), 0)
                    hit = ("EXIT", c_pnl, px_c)

                if hit:
                    st_lbl, pnl_v, ex_px = hit
                    sec = max(60, int((ts - open_tr["_ts"]).total_seconds()))
                    open_tr["exit_time"] = ts.strftime("%H:%M:%S")
                    open_tr["exit"] = round(float(ex_px), 2)
                    open_tr["duration"] = f"{sec // 60}m {sec % 60}s"
                    open_tr["status"] = st_lbl
                    open_tr["pnl"] = float(pnl_v)
                    open_tr.pop("_ts", None)
                    st.session_state["trades"].append(open_tr)
                    day_pnl += float(pnl_v)
                    added += 1
                    open_tr = None
                continue

            if day_cnt >= max_t or day_pnl <= -max_loss or pos >= len(day_idx) - 1:
                continue

            vw = vwap_s.loc[ts]
            sc = (1 if float(e9.loc[ts]) > float(e21.loc[ts]) else -1) + (0 if pd.isna(vw) else (1 if px_c > float(vw) else -1)) + (1 if float(rsi.loc[ts]) >= 55 else (-1 if float(rsi.loc[ts]) <= 45 else 0))
            sig = "BUY" if sc >= 2 else ("SELL" if sc <= -2 else "WAIT")
            if sig in ("BUY", "SELL"):
                sk, _, mode = pick_strike(idx_sym, px_c, sig, high_vol=hv, strong_mtf=False)
                est_p, cap = est_option_capital(idx_sym, px_c, cur_atr, vix_val)
                next_id = max([int(t.get("id", 0)) for t in st.session_state["trades"]] + [0]) + 1
                open_tr = {
                    "id": next_id,
                    "date": date_str,
                    "entry_dt": ts.isoformat(),
                    "entry_time": ts.strftime("%H:%M:%S"),
                    "exit_time": "-",
                    "duration": "Running",
                    "asset": idx_name,
                    "symbol": idx_sym,
                    "tf": "5m",
                    "strike": sk,
                    "strike_mode": mode,
                    "side": "BUY PE" if sig == "SELL" else "BUY CE",
                    "lot": 1,
                    "est_prem": est_p,
                    "capital": cap,
                    "entry": round(px_c, 2),
                    "exit": "-",
                    "target_rs": tgt_rs,
                    "sl_rs": sl_rs,
                    "status": "OPEN",
                    "pnl": 0.0,
                    "source": "REPLAY",
                    "_ts": ts,
                }
                day_cnt += 1

    ok, msg = save_history_to_github()
    return added, ok, msg

def exit_trade(tid, outcome, cur_spot=None, live_pnl=0.0):
    now_dt = datetime.now(IST)
    for t in st.session_state["trades"]:
        if t["id"] == tid and t["status"] == "OPEN":
            t["exit_time"] = now_dt.strftime("%H:%M:%S")
            t["exit"] = round(float(cur_spot), 2) if cur_spot else t["entry"]
            try:
                sec = max(1, int((now_dt - datetime.fromisoformat(t["entry_dt"])).total_seconds()))
                t["duration"] = f"{sec // 60}m {sec % 60}s"
            except Exception:
                t["duration"] = "Closed"
            if outcome == "WIN":
                t["status"] = "WIN"
                t["pnl"] = float(t.get("target_rs", st.session_state["target_rs"]))
            elif outcome == "LOSS":
                t["status"] = "LOSS"
                t["pnl"] = -abs(float(t.get("sl_rs", st.session_state["risk_rs"])))
            else:
                t["status"] = "EXIT"
                t["pnl"] = float(live_pnl)
            save_history_to_github()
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
    st.session_state["last_tick"] = time.time()
    st.rerun()
ref_sec = {"⚡ 15s": 15, "⚡ 30s": 30, "⚡ 60s": 60, "Off": 0}[ref_opt]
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
    cur = infos.get(exec_tf) or {}
    if not cur:
        st.error(f"{symbol} ({exec_tf}) ka data abhi unavailable hai — 15m ya 1d try karein.")
        return

    p, atr, ap, sig = cur["p"], cur["atr"], cur["ap"], cur["sig"]
    lo_t, hi_t = (0.05, 0.15) if folder == "Forex" else ((0.3, 0.9) if folder == "Crypto" else ((0.2, 0.55) if "Oil" in folder else (0.15, 0.45)))
    v_tag = "HIGH" if ((vix_val is not None and vix_val >= 18) or ap >= hi_t) else ("LOW" if ((vix_val is not None and vix_val <= 12 and ap < hi_t) or ap <= lo_t) else "NORMAL")
    hv = v_tag == "HIGH"

    if inf5:
        strong_5m = (inf5["sig"] == "BUY" and bc >= 4) or (inf5["sig"] == "SELL" and sc >= 4)
        maybe_auto_log_5m(pick, symbol, inf5["sig"], inf5["p"], inf5["lt"], inf5["atr"], vix_val, high_vol=hv, strong_mtf=strong_5m)
    spots = run_bg_index_scan(vix_val)
    spots[symbol] = p

    now_s = datetime.now(IST).strftime("%H:%M:%S IST")
    tv_s = TV_MAP.get(symbol, ("NSE:" + symbol.replace(".NS", "") if symbol.endswith(".NS") else ""))
    tv_lnk = f'<a href="https://www.tradingview.com/chart/?symbol={tv_s}" target="_blank">Chart ↗</a>' if tv_s else '<a href="https://www.tradingview.com/chart/" target="_blank">TV ↗</a>'
    dot = '<span class="pulse"></span>' if ref_sec else ""
    nt, n_real, n_flt, _ = symbol_stats("^NSEI", spots)
    bt, b_real, b_flt, _ = symbol_stats("^NSEBANK", spots)
    cap_d = int(st.session_state["max_trades_day"])
    st.markdown(f'<div class="bar"><span>{dot}<b>{pick}</b> · {exec_tf} · {now_s} · N:{len(nt)}/{cap_d}({n_real+n_flt:+.0f}) BN:{len(bt)}/{cap_d}({b_real+b_flt:+.0f})</span>{tv_lnk}</div>', unsafe_allow_html=True)

    ddf = dfs.get("1d", pd.DataFrame())
    pdh = pdl = pp = r1 = r2 = r3 = s1 = s2 = s3 = None
    if not ddf.empty:
        pv = ddf.iloc[-2] if (ddf.index[-1].date() == datetime.now(IST).date() and len(ddf) >= 2) else ddf.iloc[-1]
        pdh, pdl, pdc = float(pv["High"]), float(pv["Low"]), float(pv["Close"])
        pp = (pdh + pdl + pdc) / 3
        r1, s1 = 2 * pp - pdl, 2 * pp - pdh
        r2, s2 = pp + (pdh - pdl), pp - (pdh - pdl)
        r3, s3 = pdh + 2 * (pp - pdl), pdl - 2 * (pdh - pp)

    bc_cls = "b-buy" if sig == "BUY" else ("b-sell" if sig == "SELL" else "b-wait")
    risk_rs, tgt_rs = float(st.session_state["risk_rs"]), float(st.session_state["target_rs"])
    sl_d = max(atr * (1.7 if hv else 1.3), p * 0.0012)
    sl, t1, t2 = (p + sl_d, p - sl_d * 1.5, p - sl_d * 2.5) if sig == "SELL" else (p - sl_d, p + sl_d * 1.5, p + sl_d * 2.5)
    anc = cur["vwap"] if cur["vwap"] is not None else cur["e21"]
    mult = 1.15 if hv else (0.85 if v_tag == "LOW" else 1.0)
    dr1, ds1 = anc + atr * mult, anc - atr * mult
    vol_txt = f"{cur['vr']}x" if cur["vr"] is not None else "N/A"
    est_prem, est_cap = est_option_capital(symbol, p, atr, vix_val)

    if symbol in STEPS:
        strong_mtf = (sig == "BUY" and bc >= 4) or (sig == "SELL" and sc >= 4)
        spike_sk, safe_sk, sp_n = pick_strike(symbol, p, sig, high_vol=hv, strong_mtf=strong_mtf)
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
    if rows:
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
    st.markdown('<div class="cd"><div class="lb">Risk Guard (Per Index) & Permanent History</div></div>', unsafe_allow_html=True)
    c1s, c2s, c3s, c4s = st.columns(4)
    c1s.number_input("SL (₹)", min_value=100, step=100, key="risk_rs")
    c2s.number_input("Target (₹)", min_value=200, step=200, key="target_rs")
    c3s.number_input("Max/Index/Day", min_value=1, max_value=10, step=1, key="max_trades_day")
    c4s.number_input("Max Loss/Index (₹)", min_value=500, step=500, key="max_loss_day")
    t1, t2 = st.columns(2)
    t1.toggle("Auto-Log 5m Signals (1 Lot)", key="auto_log_5m")
    t2.toggle("Auto-Scan NIFTY 50 & BANKNIFTY", key="bg_scan_indices")
    cp1, cp2, cp3 = st.columns(3)
    cp1.number_input("Manual PCR", min_value=0.0, step=0.05, key="oi_pcr")
    cp2.number_input("Manual Call Wall", min_value=0.0, step=50.0, key="oi_cw")
    cp3.number_input("Manual Put Wall", min_value=0.0, step=50.0, key="oi_pw")
    gh_status = "ON (GitHub trades_history.json)" if GH_TOKEN else "OFF — Secrets mein GITHUB_TOKEN add karein"
    st.caption(f"Permanent History: {gh_status}")

def render_journal():
    if not GH_TOKEN:
        st.warning("`GITHUB_TOKEN` set nahi hai — Secrets mein add karein taaki history permanent rahe.")

    vix_df = fetch("^INDIAVIX", "5d", "1d")
    vix_val = float(vix_df["Close"].iloc[-1]) if not vix_df.empty else None
    spots = run_bg_index_scan(vix_val)
    for _, sym in AUTO_INDEX_LOGS:
        if sym not in spots:
            df_tmp = fetch(sym, "2d", "5m")
            if not df_tmp.empty:
                spots[sym] = float(df_tmp["Close"].iloc[-1])

    cap_d = int(st.session_state["max_trades_day"])
    nt, n_real, n_flt, n_open = symbol_stats("^NSEI", spots)
    bt, b_real, b_flt, b_open = symbol_stats("^NSEBANK", spots)
    all_t = st.session_state["trades"]
    tot_real = sum(float(t["pnl"]) for t in all_t if t["status"] != "OPEN")
    tot_flt = sum(floating_pnl(t, spots.get(t["symbol"], t["entry"]))[1] for t in all_t if t["status"] == "OPEN")
    tot_pnl = tot_real + tot_flt
    wins = sum(1 for t in all_t if t["status"] == "WIN")
    losses = sum(1 for t in all_t if t["status"] == "LOSS")

    st.markdown(
        f'<div class="g4">'
        f'<div class="cd"><div class="lb">NIFTY 50 Today</div><div class="vl">{len(nt)} / {cap_d}</div><div class="sb">{"LOCKED" if is_locked("^NSEI") else f"Open:{n_open}"} · ₹{n_real+n_flt:+.0f}</div></div>'
        f'<div class="cd"><div class="lb">BANKNIFTY Today</div><div class="vl">{len(bt)} / {cap_d}</div><div class="sb">{"LOCKED" if is_locked("^NSEBANK") else f"Open:{b_open}"} · ₹{b_real+b_flt:+.0f}</div></div>'
        f'<div class="cd"><div class="lb">Total P&L</div><div class="vl" style="color:{"#4ade80" if tot_pnl >= 0 else "#f87171"}">₹{tot_pnl:+.0f}</div><div class="sb">W:{wins} · L:{losses} · Flt: ₹{tot_flt:+.0f}</div></div>'
        f'<div class="cd"><div class="lb">RR Rule</div><div class="vl">1 : {float(st.session_state["target_rs"]) / max(float(st.session_state["risk_rs"]), 1):.1f}</div><div class="sb">SL -₹{int(st.session_state["risk_rs"])} / +₹{int(st.session_state["target_rs"])}</div></div></div>',
        unsafe_allow_html=True,
    )

    if st.button("📜 Aaj Ki History Nikalo (NIFTY + BANKNIFTY 5m)", use_container_width=True):
        cnt, ok, msg = replay_today_history(vix_val)
        st.toast(f"{cnt} trades nikale gaye · {msg}")
        st.rerun()

    open_trades = [t for t in all_t if t["status"] == "OPEN"]
    if open_trades:
        for lt in reversed(open_trades[-3:]):
            cur_sp = spots.get(lt["symbol"], lt["entry"])
            pts, fpnl = floating_pnl(lt, cur_sp)
            tgt_v = float(lt.get("target_rs", st.session_state["target_rs"]))
            sl_v = abs(float(lt.get("sl_rs", st.session_state["risk_rs"])))
            clr = "#4ade80" if fpnl >= 0 else "#f87171"
            st.markdown(
                f'<div class="cd"><div class="lb">OPEN #{lt["id"]} · {lt["asset"]} · {lt.get("strike", lt["side"])}</div>'
                f'<div class="vl" style="color:{clr}">Live P&L: ₹{fpnl:+.0f} <span style="font-size:12px;color:#cbd5e1">({pts:+.1f} pts)</span></div>'
                f'<div class="sb">Entry {lt["entry"]} → Spot {cur_sp:.2f} · Target +₹{int(tgt_v)} · SL -₹{int(sl_v)} · ~Prem ₹{lt.get("est_prem", "-")}</div></div>',
                unsafe_allow_html=True,
            )
            b1, b2, b3 = st.columns(3)
            if b1.button(f"✅ Target (+₹{int(tgt_v)})", key=f"win_{lt['id']}", use_container_width=True):
                exit_trade(lt["id"], "WIN", cur_sp, tgt_v)
                st.rerun()
            if b2.button(f"❌ SL (-₹{int(sl_v)})", key=f"sl_{lt['id']}", use_container_width=True):
                exit_trade(lt["id"], "LOSS", cur_sp, -sl_v)
                st.rerun()
            if b3.button(f"🚪 Exit (₹{fpnl:+.0f})", key=f"ex_{lt['id']}", use_container_width=True):
                exit_trade(lt["id"], "EXIT", cur_sp, fpnl)
                st.rerun()
    else:
        b1, b2, b3 = st.columns(3)
        if b1.button("🔄 Scan Now", use_container_width=True):
            st.cache_data.clear()
            run_bg_index_scan(vix_val)
            st.rerun()
        if b2.button("☁️ Sync History", use_container_width=True):
            _, msg = save_history_to_github()
            st.toast(msg)
        if b3.button("🗑️ Clear Log", use_container_width=True):
            st.session_state["trades"] = []
            st.session_state["last_5m_sig"] = {}
            st.session_state["sheets_synced_ids"] = []
            save_history_to_github()
            st.rerun()

    dates_avail = sorted({t.get("date", "") for t in all_t if t.get("date")}, reverse=True)
    fc1, fc2 = st.columns([1.4, 1.0])
    flt = fc1.radio("Filter", ["All", "NIFTY 50", "BANKNIFTY", "Other"], horizontal=True, label_visibility="collapsed")
    day_flt = fc2.selectbox("Date", ["All Dates"] + dates_avail, label_visibility="collapsed")

    rows_t = all_t
    if day_flt != "All Dates":
        rows_t = [t for t in rows_t if t.get("date") == day_flt]
    if flt == "NIFTY 50":
        rows_t = [t for t in rows_t if t["symbol"] == "^NSEI"]
    elif flt == "BANKNIFTY":
        rows_t = [t for t in rows_t if t["symbol"] == "^NSEBANK"]
    elif flt == "Other":
        rows_t = [t for t in rows_t if t["symbol"] not in ("^NSEI", "^NSEBANK")]

    if rows_t:
        disp_rows = []
        for t in reversed(rows_t):
            cur_sp = spots.get(t["symbol"], t["entry"])
            _, fpnl = floating_pnl(t, cur_sp)
            pnl_val = fpnl if t["status"] == "OPEN" else float(t["pnl"])
            disp_rows.append({
                "ID": t["id"], "Date": t["date"], "Entry": t["entry_time"], "Exit": t["exit_time"],
                "Dur": t["duration"], "Asset": t["asset"], "Strike": t.get("strike", "SPOT"),
                "Lot": t["lot"], "Spot": t["entry"], "Exit Spot": t.get("exit", "-"),
                "Status": t["status"], "P&L ₹": pnl_val,
            })
        disp = pd.DataFrame(disp_rows)
        st.dataframe(disp, hide_index=True, use_container_width=True)
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=list(disp.columns))
        w.writeheader()
        w.writerows(disp.to_dict("records"))
        st.download_button("⬇️ Download CSV", buf.getvalue(), file_name="nifty_banknifty_5m_history.csv", mime="text/csv")
    else:
        st.caption("Is filter mein abhi koi trade history nahi hai. Upar `📜 Aaj Ki History Nikalo` dabayein.")

pg = st.session_state["page"]
if pg == "Terminal":
    render_terminal()
elif pg == "OI Chart":
    render_oi()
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

if ref_sec and (time.time() - float(st.session_state["last_tick"])) >= ref_sec:
    st.session_state["last_tick"] = time.time()
    time.sleep(1)
    st.rerun()
