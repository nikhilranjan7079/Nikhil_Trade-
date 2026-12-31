import base64
import csv
import base64
import csv
import html
import io
import json
import import base64
import csv
import html
import io
import json
import os
import re
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
import streamlit.components.v1 as components
import yfinance as yf

st.set_page_config(page_title="Nikhil Scalp Pro", page_icon="⚡", layout="wide")
IST = timezone(timedelta(hours=5, minutes=30))
HISTORY_FILE = "trades_history.json"
TAX_RATE = 0.20
WIPE_UPTO_DATE = "2026-12-28"

DEFAULTS = {
    "page": "Terminal",
    "trades": [],
    "history_loaded": False,
    "gh_sha": None,
    "sel_folder": "India",
    "sel_pick": "NIFTY 50",
    "sel_tf": "5m",
    "sel_ref": "⚡ 5s",
    "sel_lot": 1,
    "sel_setup": "Support S/R",
}
for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v

if not isinstance(st.session_state["trades"], list):
    st.session_state["trades"] = []

# Note: NSE/BSE lot size broker contract file se verify karke update karein
LOT_SIZE = {
    "^NSEI": 65,
    "^NSEBANK": 30,
    "NIFTY_FIN_SERVICE.NS": 60,
    "NIFTY_MID_SELECT.NS": 120,
    "^BSESN": 20,
}
STEPS = {"^NSEI": 50, "^NSEBANK": 100, "NIFTY_FIN_SERVICE.NS": 50, "NIFTY_MID_SELECT.NS": 25, "^BSESN": 100}
TV_MAP = {
    "^NSEI": "NSE:NIFTY",
    "^NSEBANK": "NSE:BANKNIFTY",
    "NIFTY_FIN_SERVICE.NS": "NSE:CNXFINANCE",
    "NIFTY_MID_SELECT.NS": "NSE:NIFTY_MID_SELECT",
    "^BSESN": "BSE:SENSEX",
    "USDINR=X": "FX_IDC:USDINR",
    "GBPINR=X": "FX_IDC:GBPINR",
    "EURINR=X": "FX_IDC:EURINR",
    "JPYINR=X": "FX_IDC:JPYINR",
    "EURUSD=X": "FX:EURUSD",
    "GBPUSD=X": "FX:GBPUSD",
    "USDJPY=X": "FX:USDJPY",
    "AUDUSD=X": "FX:AUDUSD",
    "USDCAD=X": "FX:USDCAD",
    "GC=F": "OANDA:XAUUSD",
    "SI=F": "OANDA:XAGUSD",
    "CL=F": "TVC:USOIL",
    "BZ=F": "TVC:UKOIL",
    "NG=F": "NYMEX:NG1!",
    "HG=F": "COMEX:HG1!",
    "BTC-USD": "BINANCE:BTCUSDT",
    "ETH-USD": "BINANCE:ETHUSDT",
    "SOL-USD": "BINANCE:SOLUSDT",
    "BNB-USD": "BINANCE:BNBUSDT",
    "XRP-USD": "BINANCE:XRPUSDT",
    "DOGE-USD": "BINANCE:DOGEUSDT",
    "ADA-USD": "BINANCE:ADAUSDT",
}
UP_IDX = {
    "NIFTY 50": ("NSE_INDEX|Nifty 50", 50, "^NSEI"),
    "BANKNIFTY": ("NSE_INDEX|Nifty Bank", 100, "^NSEBANK"),
    "FINNIFTY": ("NSE_INDEX|Nifty Fin Service", 50, "NIFTY_FIN_SERVICE.NS"),
    "MIDCPNIFTY": ("NSE_INDEX|NIFTY MID SELECT", 25, "NIFTY_MID_SELECT.NS"),
    "SENSEX": ("BSE_INDEX|SENSEX", 100, "^BSESN"),
}
GLOBAL_OI_PROXY = {
    "Gold (XAU/USD)": ("GC=F", 10.0),
    "Silver (XAG/USD)": ("SI=F", 0.5),
    "WTI Crude Oil": ("CL=F", 1.0),
    "BTC/USD": ("BTC-USD", 500.0),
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
    "Indian Forex": {
        "USD/INR": "USDINR=X", "GBP/INR": "GBPINR=X", "EUR/INR": "EURINR=X",
        "JPY/INR": "JPYINR=X", "Custom INR FX": "",
    },
    "Forex": {
        "EUR/USD": "EURUSD=X", "GBP/USD": "GBPUSD=X", "USD/JPY": "USDJPY=X",
        "AUD/USD": "AUDUSD=X", "USD/CAD": "USDCAD=X", "Custom": "",
    },
    "Crypto": {
        "BTC/USD": "BTC-USD", "ETH/USD": "ETH-USD", "SOL/USD": "SOL-USD", "BNB/USD": "BNB-USD",
        "XRP/USD": "XRP-USD", "DOGE/USD": "DOGE-USD", "ADA/USD": "ADA-USD", "Custom": "",
    },
    "Oil / Gas / Metals": {
        "Gold": "GC=F", "Silver": "SI=F", "WTI Crude Oil": "CL=F",
        "Brent Crude": "BZ=F", "Natural Gas": "NG=F", "Copper": "HG=F", "Custom": "",
    },
}

VERIFIED_SOURCES = (
    "reuters", "bloomberg", "economic times", "moneycontrol", "livemint", "mint",
    "business standard", "cnbc", "financial express", "ndtv profit", "bq prime",
    "business today", "businessline", "pti", "yahoo finance", "marketwatch",
    "wall street journal", "wsj", "financial times", "coindesk", "cointelegraph",
    "fxstreet", "investing.com", "nse", "bse", "sebi", "barron's", "forbes",
)

NEWS_QUERIES = {
    "NIFTY 50": "Nifty 50 NSE India stock market",
    "BANKNIFTY": "Bank Nifty India banking stocks",
    "FINNIFTY": "FinNifty NSE India",
    "MIDCPNIFTY": "Nifty Midcap India stocks",
    "SENSEX": "BSE Sensex India stock market",
    "USD/INR": "USD INR rupee forex RBI India",
    "GBP/INR": "GBP INR rupee forex India",
    "EUR/INR": "EUR INR rupee forex India",
    "JPY/INR": "JPY INR rupee forex India",
    "BTC/USD": "Bitcoin BTC crypto market",
    "ETH/USD": "Ethereum ETH crypto market",
    "Gold": "Gold price MCX COMEX bullion",
    "Silver": "Silver price MCX COMEX",
    "WTI Crude Oil": "WTI crude oil prices",
    "Brent Crude": "Brent crude oil prices",
    "Natural Gas": "Natural gas prices MCX",
    "Copper": "Copper prices commodities",
}

ASSET_BADGES = {
    "NIFTY 50": ("N50", "#38bdf8"),
    "BANKNIFTY": ("BNK", "#a78bfa"),
    "FINNIFTY": ("FIN", "#34d399"),
    "MIDCPNIFTY": ("MID", "#f59e0b"),
    "SENSEX": ("BSX", "#f97316"),
    "RELIANCE": ("RIL", "#60a5fa"),
    "HDFCBANK": ("HDB", "#3b82f6"),
    "ICICIBANK": ("ICI", "#fb923c"),
    "SBIN": ("SBI", "#0ea5e9"),
    "INFY": ("INF", "#22d3ee"),
    "TCS": ("TCS", "#818cf8"),
    "AXISBANK": ("AXS", "#f472b6"),
    "KOTAKBANK": ("KTK", "#fb7185"),
    "USD/INR": ("₹$", "#00d09c"),
    "GBP/INR": ("₹£", "#38bdf8"),
    "EUR/INR": ("₹€", "#f5b841"),
    "JPY/INR": ("₹¥", "#c084fc"),
    "EUR/USD": ("€$", "#60a5fa"),
    "GBP/USD": ("£$", "#34d399"),
    "USD/JPY": ("$¥", "#f472b6"),
    "AUD/USD": ("A$", "#fbbf24"),
    "USD/CAD": ("C$", "#fb7185"),
    "BTC/USD": ("₿", "#f59e0b"),
    "ETH/USD": ("Ξ", "#818cf8"),
    "SOL/USD": ("◎", "#2dd4bf"),
    "BNB/USD": ("BNB", "#eab308"),
    "XRP/USD": ("XRP", "#38bdf8"),
    "DOGE/USD": ("Ð", "#facc15"),
    "ADA/USD": ("ADA", "#60a5fa"),
    "Gold": ("Au", "#facc15"),
    "Gold (XAU/USD)": ("Au", "#facc15"),
    "Silver": ("Ag", "#cbd5e1"),
    "Silver (XAG/USD)": ("Ag", "#cbd5e1"),
    "WTI Crude Oil": ("WTI", "#fb7b5f"),
    "Brent Crude": ("BRT", "#f97316"),
    "Natural Gas": ("GAS", "#38bdf8"),
    "Copper": ("Cu", "#d97706"),
}
FOLDER_ICONS = {
    "India": "🇮🇳",
    "Indian Forex": "₹",
    "Forex": "🌐",
    "Crypto": "₿",
    "Oil / Gas / Metals": "◆",
}
SETUP_TAGS = ["Support S/R", "Resistance S/R", "Pivot Level", "Fib 0.618", "Fib 0.500", "Breakout", "Candle"]

def asset_badge_html(name, folder="India"):
    code, clr = ASSET_BADGES.get(name, (FOLDER_ICONS.get(folder, "⚡"), "#94a3b8"))
    return (
        f'<span class="a-logo" style="border-color:{clr}55;color:{clr};background:{clr}18">{code}</span>'
        f'<b>{name}</b>'
    )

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

def safe_rerun_app():
    try:
        st.rerun(scope="app")
    except TypeError:
        st.rerun()

def gh_headers():
    return {"Authorization": f"Bearer {GH_TOKEN}", "Accept": "application/vnd.github+json"}

def save_history():
    trades = st.session_state["trades"]
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(trades, f, indent=2)
    except Exception:
        pass
    if not GH_TOKEN:
        return False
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
            return True
    except Exception:
        pass
    return False

def load_history():
    if st.session_state["history_loaded"]:
        return
    st.session_state["history_loaded"] = True
    data = []
    if GH_TOKEN:
        try:
            url = f"https://api.github.com/repos/{GH_REPO}/contents/{HISTORY_FILE}"
            r = requests.get(url, headers=gh_headers(), timeout=10)
            if r.status_code == 200:
                payload = r.json()
                st.session_state["gh_sha"] = payload.get("sha")
                raw = base64.b64decode(payload.get("content", "")).decode("utf-8")
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    data = parsed
        except Exception:
            pass
    elif os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                parsed = json.load(f)
            if isinstance(parsed, list):
                data = parsed
        except Exception:
            pass

    cleaned = [t for t in data if str(t.get("date", "")) > WIPE_UPTO_DATE]
    st.session_state["trades"] = cleaned
    if len(cleaned) != len(data):
        save_history()

load_history()

def get_bg_css():
    for fn in ("bg.jpg", "bg.jpeg", "bg.png", "bg.webp"):
        try:
            if os.path.exists(fn):
                ext = fn.split(".")[-1].replace("jpg", "jpeg")
                with open(fn, "rb") as f:
                    b64 = base64.b64encode(f.read()).decode()
                return (
                    f'.stApp{{background:linear-gradient(rgba(11,15,23,.84),rgba(11,15,23,.93)),'
                    f'url("data:image/{ext};base64,{b64}") center/cover fixed no-repeat!important}}'
                )
        except Exception:
            pass
    return ".stApp{background:#0b0f17!important}"

st.markdown(f"""<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@500;600;700;800&display=swap');
{get_bg_css()}
html, body, .stApp {{
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif !important;
  color: #f1f5f9 !important;
  font-variant-numeric: tabular-nums !important;
}}
.block-container {{
  padding: 0.25rem 0.45rem 4.6rem !important;
  max-width: 780px !important;
}}
header[data-testid="stHeader"],
footer,
#MainMenu,
[data-testid="stToolbar"],
[data-testid="stDecoration"],
[data-testid="stStatusWidget"] {{
  display: none !important;
}}
div[data-testid="stVerticalBlock"] {{
  gap: 0.28rem !important;
}}
div[data-testid="stPlotlyChart"] {{
  margin: 0 !important;
  overflow: hidden !important;
}}
div[data-testid="stSelectbox"] label {{
  display: none !important;
}}

/* Ultra-slim top select boxes */
div[data-testid="stSelectbox"] div[data-baseweb="select"] {{
  min-height: 24px !important;
}}
div[data-baseweb="select"] > div {{
  background: #131b2b !important;
  border: 1px solid #222e45 !important;
  border-radius: 7px !important;
  min-height: 24px !important;
  max-height: 24px !important;
  height: 24px !important;
  padding: 0 4px !important;
  font-size: 10.5px !important;
  font-weight: 600 !important;
  color: #e2e8f0 !important;
  line-height: 22px !important;
}}
div[data-baseweb="select"] > div > div {{
  padding: 0 2px !important;
  min-height: 22px !important;
  line-height: 22px !important;
}}
div[data-baseweb="select"] svg {{
  fill: #94a3b8 !important;
  width: 12px !important;
  height: 12px !important;
}}
div[data-testid="stTextInput"] input {{
  background: #131b2b !important;
  border: 1px solid #222e45 !important;
  border-radius: 7px !important;
  color: #f1f5f9 !important;
  font-size: 11px !important;
  min-height: 24px !important;
  height: 24px !important;
  padding: 0 6px !important;
}}

/* Hide CSS marker elements completely */
div[data-testid="stElementContainer"]:has(.row-2),
div[data-testid="stElementContainer"]:has(.row-3oi),
div[data-testid="stElementContainer"]:has(.row-4t),
div[data-testid="stElementContainer"]:has(.row-3e),
div[data-testid="stElementContainer"]:has(.row-hdr),
div[data-testid="stElementContainer"]:has(.nav-pin),
div[data-testid="stElementContainer"]:has(.btn-ce),
div[data-testid="stElementContainer"]:has(.btn-pe),
div[data-testid="stElementContainer"]:has(.btn-exit),
div[data-testid="element-container"]:has(.row-2),
div[data-testid="element-container"]:has(.row-3oi),
div[data-testid="element-container"]:has(.row-4t),
div[data-testid="element-container"]:has(.row-3e),
div[data-testid="element-container"]:has(.row-hdr),
div[data-testid="element-container"]:has(.nav-pin),
div[data-testid="element-container"]:has(.btn-ce),
div[data-testid="element-container"]:has(.btn-pe),
div[data-testid="element-container"]:has(.btn-exit) {{
  display: none !important;
  margin: 0 !important;
  padding: 0 !important;
}}
.row-nhdr {{
  display: none !important;
}}

/* Force true horizontal rows on mobile */
div[data-testid="stHorizontalBlock"]:has(.row-2),
div[data-testid="stHorizontalBlock"]:has(.row-3oi),
div[data-testid="stHorizontalBlock"]:has(.row-4t),
div[data-testid="stHorizontalBlock"]:has(.row-hdr),
div[data-testid="stHorizontalBlock"]:has(.row-nhdr) {{
  display: flex !important;
  flex-direction: row !important;
  flex-wrap: nowrap !important;
  align-items: center !important;
  gap: 5px !important;
  margin: 0 !important;
}}
div[data-testid="stHorizontalBlock"]:has(.row-3e) {{
  display: flex !important;
  flex-direction: row !important;
  flex-wrap: nowrap !important;
  align-items: center !important;
  gap: 5px !important;
  margin-top: 4px !important;
  margin-bottom: 4px !important;
}}
div[data-testid="stHorizontalBlock"]:has(.row-2) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(.row-2) > div[data-testid="column"] {{
  flex: 1 1 0 !important;
  min-width: 0 !important;
  width: auto !important;
  padding: 0 !important;
}}
div[data-testid="stHorizontalBlock"]:has(.row-3oi) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(.row-3oi) > div[data-testid="column"],
div[data-testid="stHorizontalBlock"]:has(.row-4t) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(.row-4t) > div[data-testid="column"],
div[data-testid="stHorizontalBlock"]:has(.row-3e) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(.row-3e) > div[data-testid="column"],
div[data-testid="stHorizontalBlock"]:has(.row-hdr) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(.row-hdr) > div[data-testid="column"],
div[data-testid="stHorizontalBlock"]:has(.row-nhdr) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(.row-nhdr) > div[data-testid="column"] {{
  min-width: 0 !important;
  width: auto !important;
  padding: 0 !important;
}}
div[data-testid="stHorizontalBlock"]:has(.row-3oi) > div:nth-child(1) {{ flex: 0 0 43% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-3oi) > div:nth-child(2) {{ flex: 0 0 43% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-3oi) > div:nth-child(3) {{ flex: 1 1 0 !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-3oi) div.stButton > button {{
  min-height: 24px !important;
  height: 24px !important;
  padding: 0 4px !important;
  font-size: 11px !important;
  border-radius: 7px !important;
}}

div[data-testid="stHorizontalBlock"]:has(.row-4t) > div:nth-child(1) {{ flex: 0 0 18% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-4t) > div:nth-child(2) {{ flex: 0 0 24% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-4t) > div:nth-child(3) {{ flex: 0 0 44% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-4t) > div:nth-child(4) {{ flex: 1 1 0 !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-4t) div.stButton > button,
div[data-testid="stHorizontalBlock"]:has(.row-nhdr) div.stButton > button {{
  min-height: 24px !important;
  height: 24px !important;
  padding: 0 4px !important;
  font-size: 11px !important;
  border-radius: 7px !important;
}}
div[data-testid="stHorizontalBlock"]:has(.row-nhdr) > div:nth-child(1) {{ flex: 0 0 86% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-nhdr) > div:nth-child(2) {{ flex: 1 1 0 !important; }}

div[data-testid="stHorizontalBlock"]:has(.row-3e) > div:nth-child(1) {{ flex: 0 0 41% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-3e) > div:nth-child(2) {{ flex: 0 0 41% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-3e) > div:nth-child(3) {{ flex: 1 1 0 !important; }}

div[data-testid="stHorizontalBlock"]:has(.row-hdr) > div:nth-child(1) {{ flex: 0 0 86% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-hdr) > div:nth-child(2) {{ flex: 1 1 0 !important; }}

/* Verified News Cards */
.vnews-hdr {{
  font-size: 10px;
  font-weight: 800;
  color: #00d09c;
  letter-spacing: 0.3px;
  text-transform: uppercase;
  padding: 2px 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}}
.vnews-wrap {{
  display: flex;
  flex-direction: row;
  gap: 6px;
  overflow-x: auto;
  scroll-snap-type: x mandatory;
  -webkit-overflow-scrolling: touch;
  padding-bottom: 3px;
  margin-bottom: 2px;
}}
.vnews-wrap::-webkit-scrollbar {{
  height: 3px;
}}
.vnews-wrap::-webkit-scrollbar-thumb {{
  background: #26334d;
  border-radius: 4px;
}}
.vnews-card {{
  flex: 0 0 84%;
  max-width: 320px;
  scroll-snap-align: start;
  background: #111827;
  border: 1px solid #1f2937;
  border-left: 3px solid #00d09c;
  border-radius: 9px;
  padding: 6px 8px;
}}
.vnews-top {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 6px;
  margin-bottom: 2px;
}}
.vnews-src {{
  font-size: 9px;
  font-weight: 800;
  color: #00d09c;
  background: rgba(0, 208, 156, 0.12);
  border: 1px solid rgba(0, 208, 156, 0.35);
  border-radius: 5px;
  padding: 0 5px;
}}
.vnews-time {{
  font-size: 9px;
  color: #64748b;
  font-weight: 600;
}}
.vnews-title {{
  font-size: 11.5px;
  font-weight: 700;
  color: #f8fafc;
  line-height: 1.25;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}}
.vnews-title a {{
  color: #f8fafc !important;
  text-decoration: none !important;
}}
.vnews-desc {{
  font-size: 10px;
  color: #94a3b8;
  line-height: 1.25;
  margin-top: 2px;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}}

/* OI S&R Status Banner & Compact Table */
.oi-alert {{
  background: #111827;
  border: 1px solid #26334d;
  border-left: 3px solid #f5b841;
  border-radius: 9px;
  padding: 6px 9px;
  font-size: 11px;
  font-weight: 700;
  color: #f8fafc;
  line-height: 1.3;
  margin: 3px 0;
}}
.oi-tbl {{
  width: 100%;
  border-collapse: collapse;
  font-size: 10px;
  background: #111827;
  border: 1px solid #1f2937;
  border-radius: 10px;
  overflow: hidden;
  margin-top: 3px;
}}
.oi-tbl th {{
  background: #182235;
  color: #94a3b8;
  font-weight: 800;
  padding: 5px 4px;
  text-align: center;
  border-bottom: 1px solid #26334d;
}}
.oi-tbl td {{
  padding: 5px 4px;
  text-align: center;
  border-bottom: 1px solid #1a2234;
  color: #e2e8f0;
  font-weight: 600;
}}
.oi-atm {{
  background: rgba(245, 184, 65, 0.14) !important;
}}
.pill-str-r {{ background: rgba(235, 91, 60, 0.2); color: #ff7b5f; padding: 1px 5px; border-radius: 5px; font-weight: 800; font-size: 9px; }}
.pill-wk-r {{ background: rgba(245, 184, 65, 0.18); color: #facc15; padding: 1px 5px; border-radius: 5px; font-weight: 800; font-size: 9px; }}
.pill-str-s {{ background: rgba(0, 208, 156, 0.2); color: #00d09c; padding: 1px 5px; border-radius: 5px; font-weight: 800; font-size: 9px; }}
.pill-wk-s {{ background: rgba(245, 184, 65, 0.18); color: #facc15; padding: 1px 5px; border-radius: 5px; font-weight: 800; font-size: 9px; }}
.pill-neu {{ background: #1e293b; color: #94a3b8; padding: 1px 5px; border-radius: 5px; font-weight: 700; font-size: 9px; }}

/* Fixed native-style bottom navigation bar */
div[data-testid="stHorizontalBlock"]:has(.nav-pin) {{
  position: fixed !important;
  bottom: 0 !important;
  left: 0 !important;
  right: 0 !important;
  z-index: 9999 !important;
  background: rgba(11, 15, 23, 0.96) !important;
  backdrop-filter: blur(18px) !important;
  -webkit-backdrop-filter: blur(18px) !important;
  border-top: 1px solid #1f2937 !important;
  padding: 6px 10px calc(7px + env(safe-area-inset-bottom)) !important;
  margin: 0 !important;
  display: flex !important;
  flex-direction: row !important;
  flex-wrap: nowrap !important;
  align-items: center !important;
  gap: 7px !important;
}}
div[data-testid="stHorizontalBlock"]:has(.nav-pin) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(.nav-pin) > div[data-testid="column"] {{
  flex: 1 1 0 !important;
  min-width: 0 !important;
  width: auto !important;
  padding: 0 !important;
}}
div[data-testid="stHorizontalBlock"]:has(.nav-pin) div.stButton > button {{
  width: 100% !important;
  min-height: 38px !important;
  border-radius: 10px !important;
  font-size: 12px !important;
  font-weight: 700 !important;
  letter-spacing: 0.2px !important;
  padding: 4px 4px !important;
  white-space: nowrap !important;
}}
div[data-testid="stHorizontalBlock"]:has(.nav-pin) div.stButton > button[kind="primary"] {{
  background: rgba(0, 208, 156, 0.16) !important;
  border: 1px solid rgba(0, 208, 156, 0.55) !important;
  color: #00d09c !important;
}}
div[data-testid="stHorizontalBlock"]:has(.nav-pin) div.stButton > button[kind="secondary"] {{
  background: transparent !important;
  border: 1px solid transparent !important;
  color: #94a3b8 !important;
}}

/* General & Action Buttons */
div.stButton > button,
div.stDownloadButton > button {{
  width: 100% !important;
  border-radius: 9px !important;
  background: #131b2b !important;
  border: 1px solid #26334d !important;
  color: #e2e8f0 !important;
  font-size: 11.5px !important;
  font-weight: 700 !important;
  min-height: 33px !important;
  padding: 3px 5px !important;
  white-space: nowrap !important;
  transition: transform 0.08s ease, border-color 0.15s ease !important;
}}
div.stButton > button:active {{
  transform: scale(0.98) !important;
}}
div[data-testid="stColumn"]:has(.btn-ce) div.stButton > button {{
  background: rgba(0, 208, 156, 0.14) !important;
  border: 1px solid rgba(0, 208, 156, 0.55) !important;
  color: #00d09c !important;
}}
div[data-testid="stColumn"]:has(.btn-pe) div.stButton > button {{
  background: rgba(235, 91, 60, 0.14) !important;
  border: 1px solid rgba(235, 91, 60, 0.55) !important;
  color: #ff7b5f !important;
}}
div[data-testid="stColumn"]:has(.btn-exit) div.stButton > button {{
  background: rgba(235, 91, 60, 0.18) !important;
  border: 1px solid rgba(235, 91, 60, 0.65) !important;
  color: #ff947d !important;
}}

/* Top Bar & Cards */
.bar {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 10.5px;
  color: #cbd5e1;
  background: #111827;
  border: 1px solid #1f2937;
  border-radius: 9px;
  padding: 5px 9px;
  margin-top: 2px;
}}
.a-logo {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 22px;
  height: 16px;
  padding: 0 4px;
  margin-right: 4px;
  border-radius: 5px;
  border: 1px solid #334155;
  font-size: 9px;
  font-weight: 800;
  letter-spacing: 0.3px;
  vertical-align: middle;
}}
.bar a {{
  color: #60a5fa;
  text-decoration: none;
  font-weight: 700;
  white-space: nowrap;
}}
.mkt-live {{
  color: #00d09c;
  font-weight: 700;
  font-size: 9px;
  background: rgba(0, 208, 156, 0.12);
  padding: 1px 5px;
  border-radius: 5px;
  margin-left: 4px;
}}
.mkt-off {{
  color: #94a3b8;
  font-weight: 700;
  font-size: 9px;
  background: rgba(148, 163, 184, 0.12);
  padding: 1px 5px;
  border-radius: 5px;
  margin-left: 4px;
}}
.pulse {{
  display: inline-block;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #00d09c;
  margin-right: 4px;
  box-shadow: 0 0 8px #00d09c;
  animation: pl 1.6s infinite;
}}
@keyframes pl {{
  0% {{ opacity: 1; transform: scale(1); }}
  50% {{ opacity: 0.35; transform: scale(0.8); }}
  100% {{ opacity: 1; transform: scale(1); }}
}}
.pct-hdr {{
  font-size: 9.5px;
  font-weight: 700;
  color: #cbd5e1;
  background: #0d1321;
  border: 1px solid #1f2937;
  border-bottom: none;
  border-radius: 8px 8px 0 0;
  padding: 4px 8px;
  margin-top: 4px;
  display: flex;
  justify-content: space-between;
  align-items: center;
}}
.g2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 5px; margin-top: 3px; margin-bottom: 4px; }}
.g2-4 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 5px; margin-top: 3px; margin-bottom: 4px; }}
.g3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 5px; margin-top: 3px; }}
.g5 {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 4px; margin-top: 3px; }}
.cd {{
  background: #111827;
  border: 1px solid #1f2937;
  border-radius: 10px;
  padding: 6px 9px;
}}
.lb {{
  font-size: 9.5px;
  color: #94a3b8;
  font-weight: 700;
  letter-spacing: 0.35px;
  text-transform: uppercase;
}}
.vl {{
  font-size: 16.5px;
  font-weight: 800;
  color: #f8fafc;
  line-height: 1.18;
  margin-top: 1px;
  letter-spacing: -0.2px;
}}
.vl-sm {{
  font-size: 13.5px;
  font-weight: 800;
  line-height: 1.2;
  margin-top: 1px;
}}
.sb {{
  font-size: 10px;
  color: #94a3b8;
  margin-top: 2px;
  line-height: 1.2;
}}
.b-buy {{
  display: inline-block;
  color: #042f2e;
  background: #00d09c;
  border-radius: 6px;
  padding: 1px 7px;
  font-size: 10.5px;
  font-weight: 800;
}}
.b-sell {{
  display: inline-block;
  color: #450a0a;
  background: #ff7b5f;
  border-radius: 6px;
  padding: 1px 7px;
  font-size: 10.5px;
  font-weight: 800;
}}
.b-wait {{
  display: inline-block;
  color: #422006;
  background: #f5b841;
  border-radius: 6px;
  padding: 1px 7px;
  font-size: 10.5px;
  font-weight: 800;
}}
.lv {{
  border-radius: 8px;
  padding: 4px 2px;
  text-align: center;
  font-size: 10.5px;
  font-weight: 700;
  line-height: 1.2;
  border: 1px solid transparent;
}}
.lr {{ background: rgba(235, 91, 60, 0.14); color: #ff947d; border-color: rgba(235, 91, 60, 0.25); }}
.lp {{ background: rgba(245, 184, 65, 0.14); color: #facc15; border-color: rgba(245, 184, 65, 0.28); margin-top: 3px; }}
.ls {{ background: rgba(0, 208, 156, 0.13); color: #5eead4; border-color: rgba(0, 208, 156, 0.24); }}
.lf {{ background: rgba(96, 165, 250, 0.13); color: #93c5fd; border-color: rgba(96, 165, 250, 0.24); }}
.lf-hit {{ background: rgba(245, 184, 65, 0.22); color: #fde047; border-color: rgba(245, 184, 65, 0.55); }}
.sec-h {{
  font-size: 10px;
  font-weight: 800;
  color: #cbd5e1;
  margin: 4px 0 2px 2px;
  letter-spacing: 0.35px;
  text-transform: uppercase;
}}
.t-card {{
  background: #111827;
  border: 1px solid #1f2937;
  border-radius: 11px;
  padding: 7px 9px;
  margin-bottom: 4px;
}}
.t-top {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}}
.t-title {{
  font-size: 12.5px;
  font-weight: 800;
  color: #f1f5f9;
}}
.t-pnl {{
  font-size: 13.5px;
  font-weight: 800;
  white-space: nowrap;
}}
.t-meta {{
  font-size: 10.5px;
  color: #94a3b8;
  margin-top: 2px;
  line-height: 1.25;
}}
.tag {{
  display: inline-block;
  font-size: 9px;
  font-weight: 700;
  padding: 1px 5px;
  border-radius: 5px;
  background: #1e293b;
  color: #cbd5e1;
  margin-left: 4px;
}}
div[data-testid="stExpander"] {{
  background: #111827 !important;
  border: 1px solid #1f2937 !important;
  border-radius: 11px !important;
}}
div[data-testid="stExpander"] summary {{
  font-size: 12px !important;
  font-weight: 700 !important;
  color: #e2e8f0 !important;
}}

/* Laptop & Desktop wide responsive scaling (never breaks mobile) */
@media (min-width: 768px) {{
  .block-container {{
    max-width: 1180px !important;
    padding: 0.6rem 1.2rem 5.0rem !important;
  }}
  .g2-4 {{
    grid-template-columns: repeat(4, 1fr) !important;
    gap: 8px !important;
  }}
  .vnews-card {{
    flex: 1 1 0 !important;
    min-width: 210px !important;
    max-width: none !important;
  }}
  div[data-testid="stHorizontalBlock"]:has(.nav-pin) {{
    max-width: 480px !important;
    left: 50% !important;
    right: auto !important;
    transform: translateX(-50%) !important;
    bottom: 10px !important;
    border-radius: 14px !important;
    border: 1px solid #26334d !important;
    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.55) !important;
    padding: 6px 8px !important;
  }}
}}
</style>""", unsafe_allow_html=True)

def fp(v, sym):
    if v is None or (isinstance(v, float) and (np.isnan(v) or np.isinf(v))):
        return "N/A"
    if sym in ("EURUSD=X", "GBPUSD=X", "AUDUSD=X", "USDCAD=X", "XRP-USD", "DOGE-USD", "ADA-USD"):
        return f"{v:.4f}"
    if sym in ("USDJPY=X", "USDINR=X", "GBPINR=X", "EURINR=X", "JPYINR=X"):
        return f"{v:.3f}"
    return f"{v:.2f}"

def calc_tax_net(gross_pnl):
    gross = round(float(gross_pnl), 2)
    if abs(gross) < 0.01:
        gross = 0.0
    tax = round(gross * TAX_RATE, 2) if gross > 0 else 0.0
    if abs(tax) < 0.01:
        tax = 0.0
    net = round(gross - tax, 2)
    if abs(net) < 0.01:
        net = 0.0
    return gross, tax, net

def fmt_rs(v, signed=True):
    val = round(float(v), 2)
    if abs(val) < 0.01:
        val = 0.0
    if signed:
        return f"₹{val:+,.2f}" if val != 0 else "₹0.00"
    return f"₹{abs(val):,.2f}"

def fmt_lakh(v, signed=False):
    val = float(v) / 1e5
    if signed:
        return f"{val:+.2f}L"
    return f"{val:.2f}L"

def is_india_market_open():
    now = datetime.now(IST)
    if now.weekday() >= 5:
        return False
    mins = now.hour * 60 + now.minute
    return (9 * 60 + 15) <= mins <= (15 * 60 + 30)

def pick_strike(sym, spot, side):
    if sym not in STEPS or not spot:
        return "SPOT"
    step = STEPS[sym]
    atm = int(round(float(spot) / step) * step)
    return f"{atm} PE" if side == "BUY PE" else f"{atm} CE"

def _clean_yf_df(df):
    if df is None or df.empty:
        return pd.DataFrame()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    needed = [c for c in ("Open", "High", "Low", "Close") if c in df.columns]
    if len(needed) < 4:
        return pd.DataFrame()
    df = df.dropna(subset=needed).copy()
    df = df[~df.index.duplicated(keep="last")].sort_index()
    if df.empty:
        return pd.DataFrame()
    df.index = df.index.tz_localize("UTC").tz_convert("Asia/Kolkata") if df.index.tz is None else df.index.tz_convert("Asia/Kolkata")
    return df

@st.cache_data(ttl=15)
def fetch(sym, per, itv):
    attempts = [(per, itv)]
    if itv in ("1m", "5m"):
        attempts.extend([("1mo", "15m"), ("3mo", "1h"), ("6mo", "1d")])
    elif itv == "15m":
        attempts.extend([("3mo", "1h"), ("6mo", "1d")])
    elif itv == "1h":
        attempts.append(("6mo", "1d"))

    tk = yf.Ticker(sym)
    for p_try, i_try in attempts:
        try:
            df = _clean_yf_df(tk.history(period=p_try, interval=i_try, auto_adjust=False))
            if len(df) >= 15:
                return df
        except Exception:
            pass
        try:
            df = _clean_yf_df(yf.download(sym, period=p_try, interval=i_try, progress=False, auto_adjust=False))
            if len(df) >= 15:
                return df
        except Exception:
            pass
    return pd.DataFrame()

def _is_verified_source(src_name):
    sl = (src_name or "").strip().lower()
    if not sl:
        return False
    return any(v in sl for v in VERIFIED_SOURCES)

def _clean_html(txt):
    if not txt:
        return ""
    s = html.unescape(re.sub(r"<[^>]+>", " ", str(txt)))
    s = re.sub(r"\s+", " ", s).strip()
    return s[:130] + ("..." if len(s) > 130 else "")

@st.cache_data(ttl=55)
def fetch_verified_news(folder, pick, symbol):
    items = []
    seen = set()

    try:
        raw_news = yf.Ticker(symbol).news or []
        for n in raw_news:
            content = n.get("content") or n
            title = (content.get("title") or n.get("title") or "").strip()
            src = ((content.get("provider") or {}).get("displayName") or n.get("publisher") or "").strip()
            desc = _clean_html(content.get("summary") or content.get("description") or "")
            link = ((content.get("canonicalUrl") or {}).get("url") or content.get("url") or n.get("link") or "").strip()
            pub = str(content.get("pubDate") or "")[:16].replace("T", " ")
            if not title or title in seen or not _is_verified_source(src):
                continue
            seen.add(title)
            items.append({"src": src, "title": title, "desc": desc, "link": link, "time": pub or "Live"})
            if len(items) >= 5:
                return items[:5]
    except Exception:
        pass

    queries = [NEWS_QUERIES.get(pick) or (f"{pick} stock market India" if folder == "India" else f"{pick} market news")]
    if folder == "India":
        queries.append("NSE BSE Nifty India stock market")
    elif folder == "Indian Forex":
        queries.append("USD INR RBI forex India")
    elif folder == "Crypto":
        queries.append("Bitcoin Ethereum crypto market")
    else:
        queries.append("Gold Crude Oil Forex market")

    hl = "en-IN&gl=IN&ceid=IN:en" if folder in ("India", "Indian Forex") else "en-US&gl=US&ceid=US:en"
    for q in queries:
        if len(items) >= 5:
            break
        try:
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote_plus(q)}&hl={hl}"
            r = requests.get(url, timeout=8)
            if r.status_code != 200:
                continue
            root = ET.fromstring(r.text)
            for node in root.findall(".//item")[:25]:
                raw_title = (node.findtext("title") or "").strip()
                src_el = node.find("source")
                src = (src_el.text or "").strip() if src_el is not None else ""
                if not src and " - " in raw_title:
                    src = raw_title.rsplit(" - ", 1)[-1].strip()
                if not _is_verified_source(src):
                    continue
                title = re.sub(r"\s+-\s+[^-]+$", "", raw_title).strip()
                if not title or title in seen:
                    continue
                link = (node.findtext("link") or "").strip()
                desc = _clean_html(node.findtext("description") or "")
                if desc.lower().startswith(title.lower()[:30]):
                    desc = f"Verified report from {src} covering {pick} market movement."
                pub_raw = (node.findtext("pubDate") or "").strip()
                pub_lbl = " ".join(pub_raw.split()[:4]) if pub_raw else "Live"
                seen.add(title)
                items.append({"src": src, "title": title, "desc": desc, "link": link, "time": pub_lbl})
                if len(items) >= 5:
                    break
        except Exception:
            continue

    return items[:5]

@st.cache_data(ttl=300)
def fetch_expiries(ikey):
    if not UP_TOK:
        return [], "Token missing"
    hdr = {"Accept": "application/json", "Authorization": f"Bearer {UP_TOK}"}
    try:
        r = requests.get(
            "https://api.upstox.com/v2/option/contract",
            params={"instrument_key": ikey},
            headers=hdr,
            timeout=10,
        )
        if r.status_code != 200:
            return [], f"Upstox Error {r.status_code}"
        raw = r.json().get("data") or []
        today_s = datetime.now(IST).strftime("%Y-%m-%d")
        exps = sorted({str(x.get("expiry") or "")[:10] for x in raw if x.get("expiry")})
        upcoming = [e for e in exps if e >= today_s]
        return (upcoming if upcoming else exps)[:8], ""
    except Exception as e:
        return [], f"Expiry fetch error: {e}"

@st.cache_data(ttl=2)
def fetch_oi(ikey, exp_date):
    if not UP_TOK:
        return pd.DataFrame(), 0.0, "", "Token missing"
    hdr = {"Accept": "application/json", "Authorization": f"Bearer {UP_TOK}"}
    try:
        r = requests.get(
            "https://api.upstox.com/v2/option/chain",
            params={"instrument_key": ikey, "expiry_date": exp_date},
            headers=hdr,
            timeout=8,
        )
        if r.status_code != 200:
            return pd.DataFrame(), 0.0, "", f"Upstox Error {r.status_code}"
        raw = r.json().get("data") or []
        if not raw:
            return pd.DataFrame(), 0.0, "", f"Expiry {exp_date} ka option chain khaali hai."
        spot = float(raw[0].get("underlying_spot_price") or 0)
        exp_lbl = str(raw[0].get("expiry") or exp_date)
        recs = []
        for x in raw:
            cm = (x.get("call_options") or {}).get("market_data") or {}
            pm = (x.get("put_options") or {}).get("market_data") or {}
            co = float(cm.get("oi") or 0)
            cp = float(cm.get("prev_oi") or 0)
            po = float(pm.get("oi") or 0)
            pp = float(pm.get("prev_oi") or 0)
            recs.append({
                "Strike": float(x["strike_price"]),
                "CE OI": co,
                "CE Chg": co - cp,
                "CE LTP": float(cm.get("ltp") or 0),
                "PE LTP": float(pm.get("ltp") or 0),
                "PE Chg": po - pp,
                "PE OI": po,
            })
        return pd.DataFrame(recs).sort_values("Strike").reset_index(drop=True), spot, exp_lbl, ""
    except Exception as e:
        return pd.DataFrame(), 0.0, "", f"Connection Error: {e}"

def get_upstox_live_bundle(pick):
    if not UP_TOK or pick not in UP_IDX:
        return 0.0, pd.DataFrame(), ""
    ikey, _, _ = UP_IDX[pick]
    exps, _ = fetch_expiries(ikey)
    if not exps:
        return 0.0, pd.DataFrame(), ""
    df_oi, spot, exp_lbl, err = fetch_oi(ikey, exps[0])
    if err or df_oi.empty:
        return 0.0, pd.DataFrame(), ""
    return spot, df_oi, exp_lbl

def get_strike_ltp(df_oi, strike_val, side):
    if df_oi.empty or not strike_val:
        return 0.0
    col = "CE LTP" if side == "BUY CE" else "PE LTP"
    if col not in df_oi.columns:
        return 0.0
    row = df_oi[df_oi["Strike"] == float(strike_val)]
    if row.empty:
        return 0.0
    return round(float(row[col].iloc[0]), 2)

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

    o1, h1, l1, c1 = float(o.iloc[-1]), float(h.iloc[-1]), float(l.iloc[-1]), float(c.iloc[-1])
    o0, c0 = float(o.iloc[-2]), float(c.iloc[-2])
    body = abs(c1 - o1)
    rng = max(h1 - l1, 1e-6)
    up_wick = h1 - max(o1, c1)
    dn_wick = min(o1, c1) - l1

    if c0 < o0 and c1 > o1 and c1 >= o0 and o1 <= c0:
        candle, c_bias = "Bullish Engulfing ↑", "BULL"
    elif c0 > o0 and c1 < o1 and c1 <= o0 and o1 >= c0:
        candle, c_bias = "Bearish Engulfing ↓", "BEAR"
    elif c1 > o1 and dn_wick >= body * 1.3 and dn_wick / rng >= 0.45:
        candle, c_bias = "Bullish Hammer ↑", "BULL"
    elif c1 < o1 and up_wick >= body * 1.3 and up_wick / rng >= 0.45:
        candle, c_bias = "Bearish Shooting Star ↓", "BEAR"
    elif c1 > o1 and body / rng >= 0.55:
        candle, c_bias = "Strong Green ↑", "BULL"
    elif c1 < o1 and body / rng >= 0.55:
        candle, c_bias = "Strong Red ↓", "BEAR"
    else:
        candle, c_bias = "Indecision / Doji", "NEUTRAL"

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

def floating_pnl(trade, cur_spot, cur_opt_ltp=0.0):
    lot_qty = LOT_SIZE.get(trade.get("symbol", ""), 1) * int(trade.get("lot", 1))
    entry_ltp = float(trade.get("entry_ltp") or 0)

    if entry_ltp > 0 and cur_opt_ltp > 0:
        pts = round(float(cur_opt_ltp) - entry_ltp, 2)
        if abs(pts) < 0.01:
            pts = 0.0
        gross, tax, net = calc_tax_net(pts * lot_qty)
        return pts, gross, tax, net

    entry = round(float(trade.get("entry") or 0), 2)
    live = round(float(cur_spot or entry), 2)
    if entry <= 0:
        return 0.0, 0.0, 0.0, 0.0
    side = trade.get("side", "BUY CE")
    pts = round((live - entry) if side == "BUY CE" else (entry - live), 2)
    if abs(pts) < 0.01:
        pts = 0.0
    delta_proxy = 0.50 if trade.get("symbol") in LOT_SIZE else 1.0
    gross, tax, net = calc_tax_net(pts * lot_qty * delta_proxy)
    return pts, gross, tax, net

def create_trade(asset_name, sym, side, spot_price, lot_cnt=1, setup_tag="Support S/R", opt_ltp=0.0, strike_val=0, expiry_str=""):
    now_dt = datetime.now(IST)
    entry_px = round(float(spot_price), 2)
    strike = pick_strike(sym, entry_px, side)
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
        "strike_val": int(strike_val) if strike_val else 0,
        "expiry": expiry_str,
        "side": side,
        "lot": int(lot_cnt),
        "setup": setup_tag,
        "entry": entry_px,
        "entry_ltp": round(float(opt_ltp), 2) if opt_ltp else 0.0,
        "exit": "-",
        "exit_ltp": "-",
        "status": "OPEN",
        "gross_pnl": 0.0,
        "tax_rs": 0.0,
        "net_pnl": 0.0,
    }
    st.session_state["trades"].append(trade)
    save_history()

def exit_trade(tid, cur_spot, cur_opt_ltp=0.0):
    now_dt = datetime.now(IST)
    for t in st.session_state["trades"]:
        if t["id"] == tid and t["status"] == "OPEN":
            live_px = round(float(cur_spot), 2) if cur_spot else t["entry"]
            _, gross, tax, net = floating_pnl(t, live_px, cur_opt_ltp)
            t["exit_time"] = now_dt.strftime("%H:%M:%S")
            t["exit"] = live_px
            if cur_opt_ltp > 0:
                t["exit_ltp"] = round(float(cur_opt_ltp), 2)
            t["duration"] = live_duration(t.get("entry_dt", ""))
            t["status"] = "EXITED"
            t["gross_pnl"] = gross
            t["tax_rs"] = tax
            t["net_pnl"] = net
            save_history()
            break

def run_live_section(fn, ref_sec):
    if hasattr(st, "fragment") and ref_sec > 0:
        st.fragment(run_every=f"{ref_sec}s")(fn)()
    else:
        fn()

def _verified_news_body(folder, pick, symbol):
    nh1, nh2 = st.columns([5.2, 0.9])
    with nh1:
        now_t = datetime.now(IST).strftime("%H:%M:%S")
        st.markdown(
            f'<span class="row-nhdr"></span>'
            f'<div class="vnews-hdr">✓ Verified News ({html.escape(pick)}) · Swipe 5 · Auto 1m · {now_t}</div>',
            unsafe_allow_html=True,
        )
    with nh2:
        if st.button("⟳", key="news_ref_btn", help="News refresh karein"):
            fetch_verified_news.clear()
            safe_rerun_app()

    items = fetch_verified_news(folder, pick, symbol)
    if not items:
        st.caption("Verified sources se abhi koi naya update nahi aaya.")
        return

    cards = []
    for n in items[:5]:
        src_e = html.escape(n["src"])
        tm_e = html.escape(n["time"])
        tt_e = html.escape(n["title"])
        ds_e = html.escape(n["desc"]) if n.get("desc") else ""
        if n.get("link"):
            lk_e = html.escape(n["link"], quote=True)
            t_html = f'<a href="{lk_e}" target="_blank">{tt_e} ↗</a>'
        else:
            t_html = tt_e
        d_html = f'<div class="vnews-desc">{ds_e}</div>' if ds_e else ""
        cards.append(
            f'<div class="vnews-card">'
            f'<div class="vnews-top"><span class="vnews-src">✓ {src_e}</span><span class="vnews-time">{tm_e}</span></div>'
            f'<div class="vnews-title">{t_html}</div>{d_html}</div>'
        )
    st.markdown('<div class="vnews-wrap">' + "".join(cards) + "</div>", unsafe_allow_html=True)

def render_verified_news(folder, pick, symbol):
    if hasattr(st, "fragment"):
        st.fragment(run_every="60s")(_verified_news_body)(folder, pick, symbol)
    else:
        _verified_news_body(folder, pick, symbol)

def render_live_chart(df, p, symbol, pp=None):
    cdf = df.tail(40).copy()
    if cdf.empty:
        return
    is_intra = len(cdf) > 1 and (cdf.index[-1] - cdf.index[0]).days < 5
    x_lbl = cdf.index.strftime("%H:%M") if is_intra else cdf.index.strftime("%d %b")
    pct_s = (cdf["Close"].astype(float).pct_change().fillna(0.0) * 100.0).replace([np.inf, -np.inf], 0.0)
    hover_txt = [
        f"{t}<br>O: {fp(o, symbol)} | C: {fp(c, symbol)}<br>Prev Candle Move: {pc:+.2f}%"
        for t, o, c, pc in zip(x_lbl, cdf["Open"], cdf["Close"], pct_s)
    ]

    fig = go.Figure(
        data=[
            go.Candlestick(
                x=x_lbl,
                open=cdf["Open"],
                high=cdf["High"],
                low=cdf["Low"],
                close=cdf["Close"],
                increasing_line_color="#00d09c",
                increasing_fillcolor="#00d09c",
                decreasing_line_color="#ff7b5f",
                decreasing_fillcolor="#ff7b5f",
                text=hover_txt,
                hoverinfo="text",
                name=symbol,
            )
        ]
    )
    fig.add_hline(y=p, line_dash="dot", line_color="#f5b841", line_width=1)
    if pp is not None:
        fig.add_hline(y=pp, line_dash="dash", line_color="#60a5fa", line_width=1, opacity=0.55)

    last_pct = float(pct_s.iloc[-1])
    last_clr = "#00d09c" if last_pct >= 0 else "#ff7b5f"
    fig.add_annotation(
        x=x_lbl[-1],
        y=p,
        text=f"LIVE {last_pct:+.2f}%",
        showarrow=False,
        xanchor="right",
        yanchor="bottom",
        font=dict(color=last_clr, size=9.5, family="Inter"),
        bgcolor="rgba(17,24,39,0.88)",
        bordercolor=last_clr,
        borderwidth=1,
        borderpad=2,
    )
    fig.update_layout(
        height=175,
        margin=dict(l=2, r=2, t=4, b=4),
        paper_bgcolor="#111827",
        plot_bgcolor="#111827",
        font=dict(color="#94a3b8", size=9),
        xaxis=dict(rangeslider=dict(visible=False), showgrid=False, nticks=5),
        yaxis=dict(side="right", showgrid=True, gridcolor="#1f2937"),
        showlegend=False,
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

def render_tv_chart(symbol, exec_tf):
    tv_sym = TV_MAP.get(symbol)
    if not tv_sym:
        if symbol.endswith("=X"):
            tv_sym = "FX_IDC:" + symbol.replace("=X", "")
        elif symbol.endswith("-USD"):
            tv_sym = "BINANCE:" + symbol.replace("-USD", "USDT")
        else:
            tv_sym = symbol

    tf_map = {"1m": "1", "5m": "5", "15m": "15", "1h": "60", "1d": "D"}
    itv = tf_map.get(exec_tf, "5")
    cid = "tv_" + re.sub(r"[^a-zA-Z0-9]", "_", f"{tv_sym}_{itv}")

    html_code = f"""
    <div class="tradingview-widget-container" style="height:190px;width:100%;border-radius:9px;overflow:hidden;border:1px solid #1f2937;">
      <div id="{cid}" style="height:190px;width:100%;"></div>
      <script src="https://s3.tradingview.com/tv.js"></script>
      <script>
        new TradingView.widget({{
          "autosize": true,
          "symbol": "{tv_sym}",
          "interval": "{itv}",
          "timezone": "Asia/Kolkata",
          "theme": "dark",
          "style": "1",
          "locale": "en",
          "backgroundColor": "#111827",
          "gridColor": "#1f2937",
          "hide_top_toolbar": true,
          "hide_legend": false,
          "save_image": false,
          "container_id": "{cid}"
        }});
      </script>
    </div>
    """
    components.html(html_code, height=194)

def render_pct_move_panel(df):
    cdf = df.tail(34).copy()
    if len(cdf) < 3:
        return
    is_intra = (cdf.index[-1] - cdf.index[0]).days < 5
    x_lbl = cdf.index.strftime("%H:%M") if is_intra else cdf.index.strftime("%d %b")

    signed_pct = (cdf["Close"].astype(float).pct_change().fillna(0.0) * 100.0).replace([np.inf, -np.inf], 0.0)
    abs_pct = signed_pct.abs()
    avg_pct = abs_pct.rolling(10, min_periods=1).mean()

    cur_signed = float(signed_pct.iloc[-1])
    cur_avg = float(avg_pct.iloc[-1])
    mv_clr = "#38bdf8" if cur_signed >= 0 else "#ff7b5f"

    st.markdown(
        f'<div class="pct-hdr">'
        f'<span>Per-Candle % Move (Above Zero)</span>'
        f'<span>Move: <b style="color:{mv_clr}">{cur_signed:+.2f}%</b> &nbsp;|&nbsp; Avg: <b style="color:#facc15">{cur_avg:.2f}%</b></span>'
        f'</div>',
        unsafe_allow_html=True,
    )

    hover_txt = [f"{t}<br>Prev Candle Move: {s:+.2f}%<br>Avg: {a:.2f}%" for t, s, a in zip(x_lbl, signed_pct, avg_pct)]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=x_lbl,
            y=abs_pct,
            marker_color="#29b6f6",
            marker_line_width=0,
            opacity=0.92,
            text=hover_txt,
            hoverinfo="text",
            name="% Move",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x_lbl,
            y=avg_pct,
            mode="lines",
            line=dict(color="#facc15", width=1.5, shape="spline", smoothing=1.1),
            hoverinfo="skip",
            name="Avg Line",
        )
    )

    vals = abs_pct.values
    candidates = sorted(range(1, len(vals) - 1), key=lambda idx: vals[idx], reverse=True)
    chosen = []
    for idx in candidates:
        if vals[idx] <= 0:
            break
        if all(abs(idx - c) >= 4 for c in chosen) and abs(idx - (len(vals) - 1)) >= 4:
            chosen.append(idx)
        if len(chosen) >= 2:
            break
    mark_idxs = sorted(chosen + [len(vals) - 1])

    for idx in mark_idxs:
        s_val = float(signed_pct.iloc[idx])
        a_val = float(abs_pct.iloc[idx])
        fig.add_annotation(
            x=x_lbl[idx],
            y=a_val,
            text=f"{s_val:+.2f}%",
            showarrow=False,
            yshift=9,
            font=dict(color="#e2e8f0", size=8, family="Inter"),
            bgcolor="rgba(15, 23, 42, 0.90)",
            bordercolor="#334155",
            borderwidth=1,
            borderpad=2,
        )

    y_max = max(float(abs_pct.max()) * 1.48, 0.15)
    fig.update_layout(
        height=98,
        margin=dict(l=2, r=2, t=6, b=4),
        paper_bgcolor="#0d1321",
        plot_bgcolor="#0d1321",
        showlegend=False,
        bargap=0.18,
        xaxis=dict(showgrid=False, nticks=6, tickfont=dict(color="#64748b", size=8)),
        yaxis=dict(
            side="right",
            showgrid=True,
            gridcolor="#1a2234",
            ticksuffix="%",
            tickformat=".2f",
            tickfont=dict(color="#64748b", size=8),
            range=[0, y_max],
        ),
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

def render_candle_tape(df):
    cdf = df.tail(7).copy()
    if len(cdf) < 2:
        return
    pct_all = (cdf["Close"].astype(float).pct_change().fillna(0.0) * 100.0).replace([np.inf, -np.inf], 0.0)
    cdf = cdf.iloc[1:]
    pct_s = pct_all.iloc[1:]
    is_intra = len(cdf) > 1 and (cdf.index[-1] - cdf.index[0]).days < 5
    x_lbl = cdf.index.strftime("%H:%M") if is_intra else cdf.index.strftime("%d %b")
    tail_n = len(cdf)
    cells = []
    for i in range(tail_n):
        is_last = i == (tail_n - 1)
        t_lbl = "LIVE" if is_last else x_lbl[i]
        pc = float(pct_s.iloc[i])
        clr = "#00d09c" if pc >= 0 else "#ff7b5f"
        bg = "rgba(0,208,156,0.12)" if pc >= 0 else "rgba(235,91,60,0.12)"
        bdr = "rgba(0,208,156,0.5)" if is_last and pc >= 0 else ("rgba(235,91,60,0.5)" if is_last else "#1f2937")
        cells.append(
            f'<div style="background:{bg};border:1px solid {bdr};border-radius:7px;padding:4px 2px;text-align:center;line-height:1.25;">'
            f'<div style="font-size:8.5px;color:#94a3b8;font-weight:700;">{t_lbl}</div>'
            f'<div style="font-size:10px;color:{clr};font-weight:800;margin-top:1px;">{pc:+.2f}%</div></div>'
        )
    st.markdown(
        f'<div style="display:grid;grid-template-columns:repeat({tail_n},1fr);gap:4px;margin:4px 0 6px 0;">'
        + "".join(cells)
        + "</div>",
        unsafe_allow_html=True,
    )

def render_terminal_live(folder, pick, symbol, exec_tf, ref_sec):
    per = "5d" if exec_tf in ("1m", "5m") else ("1mo" if exec_tf == "15m" else "6mo")
    df = fetch(symbol, per, exec_tf)
    if df.empty or len(df) < 15:
        st.error(f"{symbol} ({exec_tf}) ka data abhi unavailable hai.")
        return

    up_spot, df_oi, up_exp = get_upstox_live_bundle(pick) if folder == "India" else (0.0, pd.DataFrame(), "")
    feed_tag = ""
    if up_spot > 0:
        df = df.copy()
        last_idx = df.index[-1]
        df.at[last_idx, "Close"] = up_spot
        df.at[last_idx, "High"] = max(float(df.at[last_idx, "High"]), up_spot)
        df.at[last_idx, "Low"] = min(float(df.at[last_idx, "Low"]), up_spot)
        feed_tag = '<span class="mkt-live">UPSTOX REAL</span>'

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

    if folder == "India":
        render_live_chart(df, p, symbol, pp)

    render_pct_move_panel(df)
    render_candle_tape(df)

    sup_pairs = [(lbl, v) for lbl, v in (
        ("S1", s1), ("S2", s2), ("S3", s3), ("PDL", pdl),
        ("Fib 0.618", fib["0.618"]), ("Fib 0.500", fib["0.500"]),
        ("Fib 0.786", fib["0.786"]), ("Swing Low", cur["sw_l"]),
    ) if v is not None]
    res_pairs = [(lbl, v) for lbl, v in (
        ("R1", r1), ("R2", r2), ("R3", r3), ("PDH", pdh),
        ("Fib 0.382", fib["0.382"]), ("Fib 0.236", fib["0.236"]),
        ("Swing High", cur["sw_h"]),
    ) if v is not None]

    tol = atr * 0.65
    near_sup = min(sup_pairs, key=lambda x: abs(p - x[1])) if sup_pairs else None
    near_res = min(res_pairs, key=lambda x: abs(p - x[1])) if res_pairs else None
    at_sup = bool(near_sup and abs(p - near_sup[1]) <= tol)
    at_res = bool(near_res and abs(p - near_res[1]) <= tol)

    if at_sup and cur["c_bias"] == "BULL":
        zone_txt, zone_cls = "SUPPORT BUY ZONE", "b-buy"
        near_note = f"Near {near_sup[0]} ({fp(near_sup[1], symbol)})"
    elif at_res and cur["c_bias"] == "BEAR":
        zone_txt, zone_cls = "RESISTANCE SELL ZONE", "b-sell"
        near_note = f"Near {near_res[0]} ({fp(near_res[1], symbol)})"
    elif at_sup:
        zone_txt, zone_cls = "AT SUPPORT (Wait)", "b-wait"
        near_note = f"Near {near_sup[0]} ({fp(near_sup[1], symbol)})"
    elif at_res:
        zone_txt, zone_cls = "AT RESISTANCE (Wait)", "b-wait"
        near_note = f"Near {near_res[0]} ({fp(near_res[1], symbol)})"
    else:
        zone_txt, zone_cls = "MID-ZONE (Wait S/R)", "b-wait"
        nearest_fib = min(fib.items(), key=lambda x: abs(p - x[1]))
        near_note = f"Closest Fib {nearest_fib[0]} ({fp(nearest_fib[1], symbol)})"

    ref_sl = max(atr * 1.2, p * 0.0012)
    ce_t1, ce_t2 = p + ref_sl * 1.5, p + ref_sl * 2.0
    pe_t1, pe_t2 = p - ref_sl * 1.5, p - ref_sl * 2.0
    ce_strike = pick_strike(symbol, p, "BUY CE")
    pe_strike = pick_strike(symbol, p, "BUY PE")

    atm_val = int(round(float(p) / STEPS[symbol]) * STEPS[symbol]) if symbol in STEPS else 0
    ce_ltp = get_strike_ltp(df_oi, atm_val, "BUY CE")
    pe_ltp = get_strike_ltp(df_oi, atm_val, "BUY PE")

    ce_sub = f"Strike: {ce_strike} · LTP <b>₹{ce_ltp:.2f}</b>" if ce_ltp > 0 else f"Strike: {ce_strike}"
    pe_sub = f"Strike: {pe_strike} · LTP <b>₹{pe_ltp:.2f}</b>" if pe_ltp > 0 else f"Strike: {pe_strike}"
    ce_btn_lbl = f"🟢 {ce_strike} · ₹{ce_ltp:.0f}" if ce_ltp > 0 else f"🟢 {ce_strike}"
    pe_btn_lbl = f"🔴 {pe_strike} · ₹{pe_ltp:.0f}" if pe_ltp > 0 else f"🔴 {pe_strike}"

    now_s = datetime.now(IST).strftime("%H:%M:%S IST")
    tv_s = TV_MAP.get(symbol, ("NSE:" + symbol.replace(".NS", "") if symbol.endswith(".NS") else ""))
    tv_lnk = f'<a href="https://www.tradingview.com/chart/?symbol={tv_s}" target="_blank">Chart ↗</a>' if tv_s else '<a href="https://www.tradingview.com/chart/" target="_blank">TV ↗</a>'
    dot = '<span class="pulse"></span>' if ref_sec else ""
    if folder in ("India", "Indian Forex"):
        mkt_badge = '<span class="mkt-live">LIVE</span>' if is_india_market_open() else '<span class="mkt-off">CLOSED</span>'
    else:
        mkt_badge = '<span class="mkt-live">24H</span>'

    badge_h = asset_badge_html(pick, folder)
    st.markdown(f'<div class="bar"><span>{dot}{badge_h} · {exec_tf} · {now_s}{mkt_badge}{feed_tag}</span>{tv_lnk}</div>', unsafe_allow_html=True)

    chg_clr = "#00d09c" if cur["chg"] >= 0 else "#ff7b5f"
    st.markdown(
        f'<div class="g2-4">'
        f'<div class="cd"><div class="lb">Spot ({exec_tf})</div><div class="vl">{fp(p, symbol)}</div><div class="sb"><span style="color:{chg_clr};font-weight:700">{cur["chg"]:+.2f}%</span> · H:{fp(cur["dh"], symbol)} L:{fp(cur["dl"], symbol)}</div></div>'
        f'<div class="cd"><div class="lb">Setup · {near_note}</div><div class="vl-sm"><span class="{zone_cls}">{zone_txt}</span></div><div class="sb">{cur["candle"]}</div></div>'
        f'<div class="cd"><div class="lb">CE Target (1:1.5 / 1:2)</div><div class="vl-sm" style="color:#00d09c">{fp(ce_t1, symbol)} / {fp(ce_t2, symbol)}</div><div class="sb">{ce_sub}</div></div>'
        f'<div class="cd"><div class="lb">PE Target (1:1.5 / 1:2)</div><div class="vl-sm" style="color:#ff7b5f">{fp(pe_t1, symbol)} / {fp(pe_t2, symbol)}</div><div class="sb">{pe_sub}</div></div></div>',
        unsafe_allow_html=True,
    )

    setup_tag = st.session_state.get("sel_setup", "Support S/R")
    e1, e2, e3 = st.columns([1.15, 1.15, 0.65])
    with e1:
        st.markdown('<span class="row-3e"></span><span class="btn-ce"></span>', unsafe_allow_html=True)
        if st.button(ce_btn_lbl, key="btn_enter_ce", use_container_width=True):
            create_trade(pick, symbol, "BUY CE", p, st.session_state["sel_lot"], setup_tag, ce_ltp, atm_val, up_exp)
            st.toast(f"Entered {pick} {ce_strike}" + (f" @ ₹{ce_ltp:.2f}" if ce_ltp > 0 else ""))
            safe_rerun_app()
    with e2:
        st.markdown('<span class="btn-pe"></span>', unsafe_allow_html=True)
        if st.button(pe_btn_lbl, key="btn_enter_pe", use_container_width=True):
            create_trade(pick, symbol, "BUY PE", p, st.session_state["sel_lot"], setup_tag, pe_ltp, atm_val, up_exp)
            st.toast(f"Entered {pick} {pe_strike}" + (f" @ ₹{pe_ltp:.2f}" if pe_ltp > 0 else ""))
            safe_rerun_app()
    with e3:
        st.selectbox("Lot", [1, 2, 3, 4, 5, 10, 15, 20], key="sel_lot", label_visibility="collapsed")

    fib_html = ""
    for fk in ("0.236", "0.382", "0.500", "0.618", "0.786"):
        cls = "lf-hit" if abs(p - fib[fk]) <= tol else "lf"
        fib_html += f'<div class="lv {cls}">{fk}<br>{fp(fib[fk], symbol)}</div>'

    st.markdown(
        f'<div class="sec-h">Pivot Support & Resistance</div>'
        f'<div class="g3"><div class="lv lr">R1<br>{fp(r1, symbol)}</div><div class="lv lr">R2<br>{fp(r2, symbol)}</div><div class="lv lr">R3<br>{fp(r3, symbol)}</div></div>'
        f'<div class="lv lp">Pivot: {fp(pp, symbol)} &nbsp;|&nbsp; PDH: {fp(pdh, symbol)} &nbsp;|&nbsp; PDL: {fp(pdl, symbol)}</div>'
        f'<div class="g3"><div class="lv ls">S1<br>{fp(s1, symbol)}</div><div class="lv ls">S2<br>{fp(s2, symbol)}</div><div class="lv ls">S3<br>{fp(s3, symbol)}</div></div>'
        f'<div class="sec-h">Fibonacci (Swing {fp(cur["sw_l"], symbol)} – {fp(cur["sw_h"], symbol)})</div>'
        f'<div class="g5">{fib_html}</div>',
        unsafe_allow_html=True,
    )

def render_terminal():
    cat_keys = list(FOLDERS.keys())
    r1a, r1b = st.columns(2)
    with r1a:
        st.markdown('<span class="row-2"></span>', unsafe_allow_html=True)
        folder = st.selectbox("Folder", cat_keys, key="sel_folder", format_func=lambda k: f"{FOLDER_ICONS.get(k, '⚡')} {k}", label_visibility="collapsed")
    assets = list(FOLDERS[folder].keys())
    if st.session_state["sel_pick"] not in assets:
        st.session_state["sel_pick"] = assets[0]
    with r1b:
        pick = st.selectbox("Asset", assets, key="sel_pick", format_func=lambda a: f"{ASSET_BADGES[a][0]} · {a}" if a in ASSET_BADGES else a, label_visibility="collapsed")

    symbol = FOLDERS[folder][pick]
    if not symbol:
        hint = "INFY.NS" if folder == "India" else ("USDINR=X" if folder == "Indian Forex" else ("NZDUSD=X" if folder == "Forex" else ("LINK-USD" if folder == "Crypto" else "GC=F")))
        symbol = st.text_input("Custom Ticker", value=hint, label_visibility="collapsed").strip().upper()
    if not symbol:
        st.stop()

    r2a, r2b, r2c, r2d = st.columns([0.9, 1.1, 1.9, 0.55])
    with r2a:
        st.markdown('<span class="row-4t"></span>', unsafe_allow_html=True)
        exec_tf = st.selectbox("TF", ["1m", "5m", "15m", "1h", "1d"], key="sel_tf", label_visibility="collapsed")
    with r2b:
        ref_opt = st.selectbox("Auto", ["⚡ 2s", "⚡ 5s", "⚡ 15s", "⚡ 30s", "Off"], key="sel_ref", label_visibility="collapsed")
    with r2c:
        st.selectbox("Setup Tag", SETUP_TAGS, key="sel_setup", label_visibility="collapsed")
    with r2d:
        if st.button("⟳", key="desk_ref"):
            st.cache_data.clear()
            safe_rerun_app()

    render_verified_news(folder, pick, symbol)

    if folder != "India":
        render_tv_chart(symbol, exec_tf)

    ref_sec = {"⚡ 2s": 2, "⚡ 5s": 5, "⚡ 15s": 15, "⚡ 30s": 30, "Off": 0}[ref_opt]
    run_live_section(lambda: render_terminal_live(folder, pick, symbol, exec_tf, ref_sec), ref_sec)

def render_global_oi_proxy_live(asset_name, yf_sym, step_sz):
    df = fetch(yf_sym, "5d", "15m")
    ddf = fetch(yf_sym, "6mo", "1d")
    if df.empty or ddf.empty:
        st.error(f"{asset_name} ka live data abhi unavailable hai.")
        return

    cur = analyze_price_action(df, True)
    spot = cur["p"]
    pv = ddf.iloc[-2] if (ddf.index[-1].date() == datetime.now(IST).date() and len(ddf) >= 2) else ddf.iloc[-1]
    pdh, pdl, pdc = float(pv["High"]), float(pv["Low"]), float(pv["Close"])
    pp = (pdh + pdl + pdc) / 3
    r1, s1 = 2 * pp - pdl, 2 * pp - pdh
    r2, s2 = pp + (pdh - pdl), pp - (pdh - pdl)
    r3, s3 = pdh + 2 * (pp - pdl), pdl - 2 * (pdh - pp)

    w = df.tail(20).copy()
    is_bull = w["Close"].astype(float) >= w["Open"].astype(float)
    vol_s = w["Volume"].astype(float).fillna(0.0) if "Volume" in w.columns and float(w["Volume"].fillna(0).sum()) > 0 else (w["High"].astype(float) - w["Low"].astype(float)).abs()
    buy_v = float(vol_s[is_bull].sum())
    sell_v = float(vol_s[~is_bull].sum())
    tot_v = max(buy_v + sell_v, 1e-6)
    buy_pct = buy_v / tot_v * 100.0
    sell_pct = 100.0 - buy_pct

    bias_lbl = "BULLISH" if buy_pct >= 55 else ("BEARISH" if sell_pct >= 55 else "NEUTRAL")
    bias_clr = "#00d09c" if buy_pct >= 55 else ("#ff7b5f" if sell_pct >= 55 else "#facc15")

    if spot > pp and buy_pct >= 55:
        verdict = f"🚀 Buyers Dominant ({buy_pct:.0f}%): Support {fp(s1, yf_sym)} MAJBOOT hai · Upside target {fp(r1, yf_sym)} / {fp(r2, yf_sym)}"
        v_bdr = "#00d09c"
    elif spot < pp and sell_pct >= 55:
        verdict = f"🔻 Sellers Dominant ({sell_pct:.0f}%): Resistance {fp(r1, yf_sym)} MAJBOOT hai · Downside support {fp(s1, yf_sym)} / {fp(s2, yf_sym)}"
        v_bdr = "#ff7b5f"
    else:
        verdict = f"⚖️ Range Zone: Pivot {fp(pp, yf_sym)} ke paas battle chal rahi hai · Watch {fp(s1, yf_sym)} & {fp(r1, yf_sym)}"
        v_bdr = "#f5b841"

    now_s = datetime.now(IST).strftime("%H:%M:%S IST")
    st.markdown(
        f'<div class="bar"><span><span class="pulse"></span>{asset_badge_html(asset_name, "Oil / Gas / Metals")} · Spot <b>{fp(spot, yf_sym)}</b> · {now_s} <span class="mkt-live">24H S&R</span></span>'
        f'<span style="color:{bias_clr};font-weight:800">Buy {buy_pct:.0f}% / Sell {sell_pct:.0f}% ({bias_lbl})</span></div>'
        f'<div class="oi-alert" style="border-left-color:{v_bdr}">{verdict}</div>'
        f'<div class="g2-4">'
        f'<div class="cd"><div class="lb">Immediate Resistance (R1)</div><div class="vl" style="color:#ff7b5f">{fp(r1, yf_sym)}</div><div class="sb">R2: {fp(r2, yf_sym)} · PDH: {fp(pdh, yf_sym)}</div></div>'
        f'<div class="cd"><div class="lb">Immediate Support (S1)</div><div class="vl" style="color:#00d09c">{fp(s1, yf_sym)}</div><div class="sb">S2: {fp(s2, yf_sym)} · PDL: {fp(pdl, yf_sym)}</div></div>'
        f'<div class="cd"><div class="lb">Key Pivot Level</div><div class="vl-sm" style="color:#facc15">{fp(pp, yf_sym)}</div><div class="sb">{"Above Pivot (Bull)" if spot >= pp else "Below Pivot (Bear)"}</div></div>'
        f'<div class="cd"><div class="lb">Fib 0.618 / 0.500</div><div class="vl-sm" style="color:#60a5fa">{fp(cur["fib"]["0.618"], yf_sym)}</div><div class="sb">0.500: {fp(cur["fib"]["0.500"], yf_sym)}</div></div></div>',
        unsafe_allow_html=True,
    )

    lvls = [
        ("R3 (Major Res)", r3, "RES"),
        ("R2 (Strong Res)", r2, "RES"),
        ("R1 (Immediate Res)", r1, "RES"),
        ("Pivot Point", pp, "PIV"),
        ("S1 (Immediate Sup)", s1, "SUP"),
        ("S2 (Strong Sup)", s2, "SUP"),
        ("S3 (Major Sup)", s3, "SUP"),
    ]
    rows_h = []
    for name_l, val_l, kind in lvls:
        dist = val_l - spot
        dist_pct = (dist / spot * 100.0) if spot else 0.0
        if kind == "RES":
            st_b = '<span class="pill-wk-r">Testing / Weak</span>' if abs(dist_pct) < 0.25 else '<span class="pill-str-r">Strong Res</span>'
        elif kind == "SUP":
            st_b = '<span class="pill-wk-s">Testing / Weak</span>' if abs(dist_pct) < 0.25 else '<span class="pill-str-s">Strong Sup</span>'
        else:
            st_b = '<span class="pill-neu">Balance</span>'
        rows_h.append(
            f'<tr><td><b>{name_l}</b></td><td><b>{fp(val_l, yf_sym)}</b></td>'
            f'<td>{dist:+.2f} ({dist_pct:+.2f}%)</td><td>{st_b}</td></tr>'
        )
    st.markdown(
        f'<div class="sec-h">{asset_name} Live Support & Resistance Levels</div>'
        f'<table class="oi-tbl"><thead><tr><th>Zone</th><th>Price</th><th>Distance</th><th>Status</th></tr></thead>'
        f'<tbody>{"".join(rows_h)}</tbody></table>',
        unsafe_allow_html=True,
    )

    bins = np.round(w["Close"].astype(float) / step_sz) * step_sz
    prof = pd.DataFrame({"Price": bins, "Buy": np.where(is_bull, vol_s, 0.0), "Sell": np.where(~is_bull, vol_s, 0.0)}).groupby("Price", as_index=False).sum()
    fig = go.Figure([
        go.Bar(name="Sellers", x=prof["Price"], y=prof["Sell"], marker_color="#eb5b3c"),
        go.Bar(name="Buyers", x=prof["Price"], y=prof["Buy"], marker_color="#00d09c"),
    ])
    fig.add_vline(x=spot, line_dash="dash", line_color="#f5b841")
    fig.update_layout(
        barmode="group",
        title=dict(text=f"{asset_name} Buyer vs Seller Pressure by Price Zone", font=dict(size=11)),
        height=205,
        margin=dict(l=4, r=4, t=28, b=4),
        paper_bgcolor="#111827",
        plot_bgcolor="#111827",
        font=dict(color="#e2e8f0", size=9.5),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

def render_oi_live(idx_name, ikey, step, yf_s, exp_val):
    df_oi, spot, exp_lbl, err = fetch_oi(ikey, exp_val)
    if err:
        st.error(err)
        return
    if spot <= 0:
        yd = fetch(yf_s, "2d", "5m")
        if not yd.empty:
            spot = float(yd["Close"].iloc[-1])

    atm = int(round(spot / step) * step) if spot > 0 else float(df_oi["Strike"].median())
    up = df_oi[df_oi["Strike"] >= atm]
    dn = df_oi[df_oi["Strike"] <= atm]
    cw_r = (up if not up.empty else df_oi).sort_values("CE OI", ascending=False).iloc[0]
    pw_r = (dn if not dn.empty else df_oi).sort_values("PE OI", ascending=False).iloc[0]
    max_ce_add = df_oi.sort_values("CE Chg", ascending=False).iloc[0]
    max_pe_add = df_oi.sort_values("PE Chg", ascending=False).iloc[0]

    tot_ce = float(df_oi["CE OI"].sum())
    tot_pe = float(df_oi["PE OI"].sum())
    pcr = tot_pe / tot_ce if tot_ce > 0 else 0.0
    pcr_lbl = "BULLISH" if pcr >= 1.1 else ("BEARISH" if pcr <= 0.8 else "NEUTRAL")
    pcr_clr = "#00d09c" if pcr >= 1.1 else ("#ff7b5f" if pcr <= 0.8 else "#facc15")

    res_chg = float(cw_r["CE Chg"])
    sup_chg = float(pw_r["PE Chg"])
    res_state = "🔥 MAJBOOT (Writing)" if res_chg >= 0 else "⚠️ KAMZOR (Unwinding)"
    sup_state = "🛡️ MAJBOOT (Writing)" if sup_chg >= 0 else "⚠️ KAMZOR (Unwinding)"
    res_clr = "#ff7b5f" if res_chg >= 0 else "#facc15"
    sup_clr = "#00d09c" if sup_chg >= 0 else "#facc15"

    if res_chg < 0 and sup_chg > 0:
        verdict = f"🚀 Resistance {cw_r['Strike']:.0f} KAMZOR ho raha hai & Support {pw_r['Strike']:.0f} MAJBOOT hai → Upside Breakout bias"
        v_bdr = "#00d09c"
    elif sup_chg < 0 and res_chg > 0:
        verdict = f"🔻 Support {pw_r['Strike']:.0f} KAMZOR ho raha hai & Resistance {cw_r['Strike']:.0f} MAJBOOT hai → Downside Breakdown bias"
        v_bdr = "#ff7b5f"
    elif res_chg > 0 and sup_chg > 0:
        verdict = f"⚖️ Range-Bound: Support {pw_r['Strike']:.0f} aur Resistance {cw_r['Strike']:.0f} dono MAJBOOT ho rahe hain"
        v_bdr = "#f5b841"
    else:
        verdict = f"⚡ Dono side unwinding chal rahi hai — Sharp move ke liye {pw_r['Strike']:.0f} / {cw_r['Strike']:.0f} watch karein"
        v_bdr = "#38bdf8"

    now_s = datetime.now(IST).strftime("%H:%M:%S IST")
    st.markdown(
        f'<div class="bar"><span><span class="pulse"></span>{asset_badge_html(idx_name, "India")} · {exp_lbl} · Spot <b>{spot:.2f}</b> · {now_s}</span>'
        f'<span style="color:{pcr_clr};font-weight:800">PCR {pcr:.2f} ({pcr_lbl})</span></div>'
        f'<div class="oi-alert" style="border-left-color:{v_bdr}">{verdict}</div>'
        f'<div class="g2-4">'
        f'<div class="cd"><div class="lb">Resistance (Call Wall)</div><div class="vl" style="color:#ff7b5f">{cw_r["Strike"]:.0f}</div>'
        f'<div class="sb">OI {fmt_lakh(cw_r["CE OI"])} · Chg <b style="color:{res_clr}">{fmt_lakh(res_chg, True)}</b><br><span style="color:{res_clr};font-weight:700">{res_state}</span></div></div>'
        f'<div class="cd"><div class="lb">Support (Put Wall)</div><div class="vl" style="color:#00d09c">{pw_r["Strike"]:.0f}</div>'
        f'<div class="sb">OI {fmt_lakh(pw_r["PE OI"])} · Chg <b style="color:{sup_clr}">{fmt_lakh(sup_chg, True)}</b><br><span style="color:{sup_clr};font-weight:700">{sup_state}</span></div></div>'
        f'<div class="cd"><div class="lb">Sabse Tez Resistance (+CE)</div><div class="vl-sm" style="color:#ff7b5f">{max_ce_add["Strike"]:.0f}</div>'
        f'<div class="sb">Fresh Call Writing: <b>{fmt_lakh(max_ce_add["CE Chg"], True)}</b></div></div>'
        f'<div class="cd"><div class="lb">Sabse Tez Support (+PE)</div><div class="vl-sm" style="color:#00d09c">{max_pe_add["Strike"]:.0f}</div>'
        f'<div class="sb">Fresh Put Writing: <b>{fmt_lakh(max_pe_add["PE Chg"], True)}</b></div></div></div>',
        unsafe_allow_html=True,
    )

    near_df = df_oi[(df_oi["Strike"] >= atm - 5 * step) & (df_oi["Strike"] <= atm + 5 * step)].copy()
    if not near_df.empty:
        rows_h = []
        for _, r in near_df.iterrows():
            stk = float(r["Strike"])
            co, cc = float(r["CE OI"]), float(r["CE Chg"])
            po, pc = float(r["PE OI"]), float(r["PE Chg"])
            is_atm = abs(stk - atm) < 1e-6
            if co > po * 1.25:
                st_b = '<span class="pill-str-r">Strong Res</span>' if cc >= 0 else '<span class="pill-wk-r">Weak Res</span>'
            elif po > co * 1.25:
                st_b = '<span class="pill-str-s">Strong Sup</span>' if pc >= 0 else '<span class="pill-wk-s">Weak Sup</span>'
            else:
                st_b = '<span class="pill-neu">Battle Zone</span>'
            cc_clr = "#ff7b5f" if cc >= 0 else "#facc15"
            pc_clr = "#00d09c" if pc >= 0 else "#facc15"
            tr_cls = ' class="oi-atm"' if is_atm else ""
            atm_tag = " ★" if is_atm else ""
            rows_h.append(
                f'<tr{tr_cls}>'
                f'<td><b>{stk:.0f}{atm_tag}</b></td>'
                f'<td>{fmt_lakh(co)} <span style="color:{cc_clr}">({fmt_lakh(cc, True)})</span></td>'
                f'<td>{fmt_lakh(po)} <span style="color:{pc_clr}">({fmt_lakh(pc, True)})</span></td>'
                f'<td>{st_b}</td></tr>'
            )
        st.markdown(
            '<div class="sec-h">Live S&R Strength (ATM ±5 Strikes)</div>'
            '<table class="oi-tbl"><thead><tr><th>Strike</th><th>Call OI (Chg)</th><th>Put OI (Chg)</th><th>S&R Status</th></tr></thead>'
            f'<tbody>{"".join(rows_h)}</tbody></table>',
            unsafe_allow_html=True,
        )

    sub = df_oi[(df_oi["Strike"] >= atm - 8 * step) & (df_oi["Strike"] <= atm + 8 * step)]
    if sub.empty:
        sub = df_oi

    f1 = go.Figure([
        go.Bar(name="Call OI", x=sub["Strike"], y=sub["CE OI"] / 1e5, marker_color="#eb5b3c"),
        go.Bar(name="Put OI", x=sub["Strike"], y=sub["PE OI"] / 1e5, marker_color="#00d09c"),
    ])
    f1.add_vline(x=spot, line_dash="dash", line_color="#f5b841")
    f1.update_layout(
        barmode="group",
        title=dict(text="Total Open Interest (Lakhs)", font=dict(size=11)),
        height=205,
        margin=dict(l=4, r=4, t=28, b=4),
        paper_bgcolor="#111827",
        plot_bgcolor="#111827",
        font=dict(color="#e2e8f0", size=9.5),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(f1, use_container_width=True, config={"displayModeBar": False})

    f2 = go.Figure([
        go.Bar(name="Call Chg", x=sub["Strike"], y=sub["CE Chg"] / 1e5, marker_color="#ff7b5f"),
        go.Bar(name="Put Chg", x=sub["Strike"], y=sub["PE Chg"] / 1e5, marker_color="#34d399"),
    ])
    f2.add_vline(x=spot, line_dash="dash", line_color="#f5b841")
    f2.add_hline(y=0, line_color="#475569", line_width=1)
    f2.update_layout(
        barmode="group",
        title=dict(text="Live OI Change / Δ OI (Lakhs)", font=dict(size=11)),
        height=200,
        margin=dict(l=4, r=4, t=28, b=4),
        paper_bgcolor="#111827",
        plot_bgcolor="#111827",
        font=dict(color="#e2e8f0", size=9.5),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(f2, use_container_width=True, config={"displayModeBar": False})

def render_oi():
    oi_names = list(UP_IDX.keys()) + list(GLOBAL_OI_PROXY.keys())
    oc1, oc2, oc3 = st.columns([1.4, 1.4, 0.45])
    with oc1:
        st.markdown('<span class="row-3oi"></span>', unsafe_allow_html=True)
        idx_name = st.selectbox(
            "OI Asset",
            oi_names,
            index=0,
            key="oi_idx_sel",
            format_func=lambda a: f"{ASSET_BADGES[a][0]} · {a}" if a in ASSET_BADGES else a,
            label_visibility="collapsed",
        )

    if idx_name in GLOBAL_OI_PROXY:
        yf_sym, step_sz = GLOBAL_OI_PROXY[idx_name]
        with oc2:
            st.selectbox("Mode", ["Live S&R + Pressure"], key=f"oi_mode_{idx_name}", label_visibility="collapsed")
        with oc3:
            if st.button("⟳", key="oi_ref_btn"):
                fetch.clear()
                safe_rerun_app()
        run_live_section(lambda: render_global_oi_proxy_live(idx_name, yf_sym, step_sz), 15)
        return

    if not UP_TOK:
        st.warning("Indian Index OI ke liye `UPSTOX_ANALYTICS_TOKEN` Secrets mein add karein (Gold/Silver/Crude/BTC bina token chalenge).")
        return

    ikey, step, yf_s = UP_IDX[idx_name]
    exps, exp_err = fetch_expiries(ikey)
    exp_opts = (exps if exps else []) + ["Custom YYYY-MM-DD"]
    with oc2:
        exp_opt = st.selectbox("Expiry", exp_opts, key=f"oi_exp_{idx_name}", label_visibility="collapsed")
    with oc3:
        if st.button("⟳", key="oi_ref_btn"):
            fetch_expiries.clear()
            fetch_oi.clear()
            safe_rerun_app()

    if exp_err and not exps:
        st.warning(f"Auto expiry load nahi hui ({exp_err}). Custom date daalein.")
    exp_val = st.text_input("Expiry Date (YYYY-MM-DD)", value="", key="oi_exp_dt").strip() if exp_opt == "Custom YYYY-MM-DD" else exp_opt
    if not exp_val:
        st.info("Expiry date (YYYY-MM-DD) enter karein.")
        st.stop()

    run_live_section(lambda: render_oi_live(idx_name, ikey, step, yf_s, exp_val), 5)

def render_journal_live():
    all_t = st.session_state["trades"]
    open_t = [t for t in all_t if t.get("status") == "OPEN"]
    closed_t = [t for t in all_t if t.get("status") != "OPEN"]

    spots = {}
    opt_chains = {}
    for t in open_t:
        asset = t.get("asset", "")
        sym = t.get("symbol", "")
        exp = t.get("expiry", "")
        if asset in UP_IDX and UP_TOK:
            cache_k = (asset, exp)
            if cache_k not in opt_chains:
                ikey = UP_IDX[asset][0]
                if not exp:
                    exps, _ = fetch_expiries(ikey)
                    exp = exps[0] if exps else ""
                if exp:
                    df_c, sp_c, _, err_c = fetch_oi(ikey, exp)
                    if not err_c and not df_c.empty:
                        opt_chains[cache_k] = df_c
                        if sp_c > 0:
                            spots[sym] = round(sp_c, 2)
        if sym and sym not in spots:
            df_tmp = fetch(sym, "2d", "5m")
            if not df_tmp.empty:
                spots[sym] = round(float(df_tmp["Close"].iloc[-1]), 2)

    live_net_sum = live_tax_sum = 0.0
    live_ltps = {}
    for t in open_t:
        asset = t.get("asset", "")
        exp = t.get("expiry", "")
        stk_v = t.get("strike_val", 0)
        df_c = opt_chains.get((asset, exp), pd.DataFrame())
        cur_ltp = get_strike_ltp(df_c, stk_v, t.get("side", "BUY CE")) if (stk_v and not df_c.empty) else 0.0
        live_ltps[t["id"]] = cur_ltp
        _, _, tx, nt = floating_pnl(t, spots.get(t["symbol"], t["entry"]), cur_ltp)
        live_tax_sum += tx
        live_net_sum += nt

    closed_net_sum = sum(float(t.get("net_pnl", t.get("pnl", 0))) for t in closed_t)
    closed_tax_sum = sum(float(t.get("tax_rs", 0)) for t in closed_t)
    total_net = round(closed_net_sum + live_net_sum, 2)
    total_tax = round(closed_tax_sum + live_tax_sum, 2)
    wins = sum(1 for t in closed_t if float(t.get("net_pnl", t.get("pnl", 0))) > 0)
    win_rate = (wins / len(closed_t) * 100) if closed_t else 0.0

    st.markdown(
        f'<div class="g2-4">'
        f'<div class="cd"><div class="lb">Total Net P&L (After 20% Tax)</div><div class="vl" style="color:{"#00d09c" if total_net >= 0 else "#ff7b5f"}">{fmt_rs(total_net)}</div><div class="sb">Closed: {fmt_rs(closed_net_sum)}</div></div>'
        f'<div class="cd"><div class="lb">Live Floating P&L</div><div class="vl" style="color:{"#00d09c" if live_net_sum >= 0 else "#ff7b5f"}">{fmt_rs(live_net_sum)}</div><div class="sb">Open Trades: {len(open_t)}</div></div>'
        f'<div class="cd"><div class="lb">Total Trades</div><div class="vl">{len(all_t)}</div><div class="sb">Exited: {len(closed_t)} · Win: {win_rate:.0f}%</div></div>'
        f'<div class="cd"><div class="lb">20% Tax Deducted</div><div class="vl" style="color:#f5b841">{fmt_rs(total_tax, signed=False)}</div><div class="sb">Target Ref: 1:1.5 – 1:2</div></div></div>',
        unsafe_allow_html=True,
    )

    st.markdown(f'<div class="sec-h">Open / Running Trades ({len(open_t)})</div>', unsafe_allow_html=True)
    if open_t:
        for lt in reversed(open_t):
            cur_sp = spots.get(lt["symbol"], lt["entry"])
            cur_ltp = live_ltps.get(lt["id"], 0.0)
            pts, g_pnl, tx_rs, n_pnl = floating_pnl(lt, cur_sp, cur_ltp)
            dur = live_duration(lt.get("entry_dt", ""))
            clr = "#00d09c" if n_pnl >= 0 else "#ff7b5f"
            tag_h = f'<span class="tag">{lt.get("setup", "")}</span>' if lt.get("setup") else ""
            if float(lt.get("entry_ltp") or 0) > 0 and cur_ltp > 0:
                px_line = f'LTP ₹{lt["entry_ltp"]:.2f} → Live ₹{cur_ltp:.2f} ({pts:+.2f} pts) · Lot {lt["lot"]}'
            else:
                px_line = f'Spot {lt["entry"]:.2f} → Live {cur_sp:.2f} ({pts:+.2f} pts) · Lot {lt["lot"]}'
            st.markdown(
                f'<div class="t-card">'
                f'<div class="t-top"><span class="t-title">#{lt["id"]} {asset_badge_html(lt["asset"])} · {lt.get("strike", lt["side"])}{tag_h}</span>'
                f'<span class="t-pnl" style="color:{clr}">{fmt_rs(n_pnl)}</span></div>'
                f'<div class="t-meta">{px_line}<br>'
                f'Gross {fmt_rs(g_pnl)} · Tax -{fmt_rs(tx_rs, signed=False)} · {lt["date"]} {lt["entry_time"]} · Dur {dur}</div></div>',
                unsafe_allow_html=True,
            )
            ec = st.columns(1)[0]
            with ec:
                st.markdown('<span class="btn-exit"></span>', unsafe_allow_html=True)
                if st.button(f"Exit #{lt['id']} ({fmt_rs(n_pnl)})", key=f"ex_{lt['id']}"):
                    exit_trade(lt["id"], cur_sp, cur_ltp)
                    st.toast(f"Exited #{lt['id']} @ {fmt_rs(n_pnl)}")
                    safe_rerun_app()
    else:
        st.caption("Abhi koi open trade nahi hai. Desk par Support/Resistance setup dekh kar entry lein.")

def render_journal():
    h1, h2 = st.columns([4.2, 0.7])
    with h1:
        st.markdown(f'<span class="row-hdr"></span><div class="bar"><span><span class="pulse"></span><b>Trade Dashboard</b> · {datetime.now(IST).strftime("%H:%M:%S IST")}</span><span>20% Tax</span></div>', unsafe_allow_html=True)
    with h2:
        if st.button("⟳", key="log_ref"):
            st.cache_data.clear()
            safe_rerun_app()

    has_open = any(t.get("status") == "OPEN" for t in st.session_state["trades"])
    ref_sec = 5 if has_open else 0
    run_live_section(render_journal_live, ref_sec)

    closed_t = [t for t in st.session_state["trades"] if t.get("status") != "OPEN"]
    with st.expander(f"📜 Trade History ({len(closed_t)} Exited)", expanded=False):
        if closed_t:
            dates_avail = sorted({t.get("date", "") for t in closed_t if t.get("date")}, reverse=True)
            fc1, fc2 = st.columns(2)
            with fc1:
                st.markdown('<span class="row-2"></span>', unsafe_allow_html=True)
                flt = st.selectbox("Index Filter", ["All", "NIFTY 50", "BANKNIFTY", "Other"], label_visibility="collapsed")
            with fc2:
                day_flt = st.selectbox("Date Filter", ["All Dates"] + dates_avail, label_visibility="collapsed")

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
                csv_rows = []
                for t in reversed(rows_t):
                    net_v = round(float(t.get("net_pnl", t.get("pnl", 0))), 2)
                    grs_v = round(float(t.get("gross_pnl", t.get("pnl", 0))), 2)
                    tax_v = round(float(t.get("tax_rs", 0)), 2)
                    clr = "#00d09c" if net_v >= 0 else "#ff7b5f"
                    tag_h = f'<span class="tag">{t.get("setup", "")}</span>' if t.get("setup") else ""
                    if float(t.get("entry_ltp") or 0) > 0:
                        px_h = f'LTP ₹{t["entry_ltp"]} → ₹{t.get("exit_ltp", "-")}'
                    else:
                        px_h = f'Spot {t["entry"]} → {t.get("exit", "-")}'
                    st.markdown(
                        f'<div class="t-card">'
                        f'<div class="t-top"><span class="t-title">#{t["id"]} {asset_badge_html(t["asset"])} · {t.get("strike", "SPOT")}{tag_h}</span>'
                        f'<span class="t-pnl" style="color:{clr}">{fmt_rs(net_v)}</span></div>'
                        f'<div class="t-meta">{t["date"]} · {t["entry_time"]} → {t["exit_time"]} ({t["duration"]}) · Lot {t["lot"]}<br>'
                        f'{px_h} · Gross {fmt_rs(grs_v)} · Tax {fmt_rs(tax_v, signed=False)} · {t["status"]}</div></div>',
                        unsafe_allow_html=True,
                    )
                    csv_rows.append({
                        "ID": t["id"], "Date": t["date"], "Entry": t["entry_time"], "Exit": t["exit_time"],
                        "Dur": t["duration"], "Asset": t["asset"], "Strike": t.get("strike", "SPOT"),
                        "Setup": t.get("setup", ""), "Lot": t["lot"],
                        "Entry LTP": t.get("entry_ltp", 0), "Exit LTP": t.get("exit_ltp", "-"),
                        "Spot": t["entry"], "Exit Spot": t.get("exit", "-"), "Status": t["status"],
                        "Gross": grs_v, "Tax 20%": tax_v, "Net PnL": net_v,
                    })
                buf = io.StringIO()
                w = csv.DictWriter(buf, fieldnames=list(csv_rows[0].keys()))
                w.writeheader()
                w.writerows(csv_rows)
                st.download_button("⬇️ Download CSV", buf.getvalue(), file_name="trade_history_net.csv", mime="text/csv")
            else:
                st.caption("Is filter mein koi trade nahi hai.")
        else:
            st.caption("Abhi history clean hai. Kal se jo bhi trade exit karoge wo yahan save hoga.")

pg = st.session_state["page"]
if pg == "Terminal":
    render_terminal()
elif pg == "OI Chart":
    render_oi()
else:
    render_journal()

# Fixed horizontal 3-tab bottom navigation bar
n1, n2, n3 = st.columns(3)
with n1:
    st.markdown('<span class="nav-pin"></span>', unsafe_allow_html=True)
    if st.button("⚡ Desk", type="primary" if pg == "Terminal" else "secondary", key="nav_desk"):
        st.session_state["page"] = "Terminal"
        st.rerun()
with n2:
    if st.button("📊 OI", type="primary" if pg == "OI Chart" else "secondary", key="nav_oi"):
        st.session_state["page"] = "OI Chart"
        st.rerun()
with n3:
    if st.button("📒 Log", type="primary" if pg == "Journal" else "secondary", key="nav_log"):
        st.session_state["page"] = "Journal"
        st.rerun()

import re
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
import streamlit.components.v1 as components
import yfinance as yf

st.set_page_config(page_title="Nikhil Scalp Pro", page_icon="⚡", layout="wide")
IST = timezone(timedelta(hours=5, minutes=30))
HISTORY_FILE = "trades_history.json"
TAX_RATE = 0.20
WIPE_UPTO_DATE = "2026-12-28"

DEFAULTS = {
    "page": "Terminal",
    "trades": [],
    "history_loaded": False,
    "gh_sha": None,
    "sel_folder": "India",
    "sel_pick": "NIFTY 50",
    "sel_tf": "5m",
    "sel_ref": "⚡ 5s",
    "sel_lot": 1,
    "sel_setup": "Support S/R",
}
for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v

if not isinstance(st.session_state["trades"], list):
    st.session_state["trades"] = []

# Note: NSE/BSE lot size broker contract file se verify karke update karein
LOT_SIZE = {
    "^NSEI": 65,
    "^NSEBANK": 30,
    "NIFTY_FIN_SERVICE.NS": 60,
    "NIFTY_MID_SELECT.NS": 120,
    "^BSESN": 20,
}
STEPS = {"^NSEI": 50, "^NSEBANK": 100, "NIFTY_FIN_SERVICE.NS": 50, "NIFTY_MID_SELECT.NS": 25, "^BSESN": 100}
TV_MAP = {
    "^NSEI": "NSE:NIFTY",
    "^NSEBANK": "NSE:BANKNIFTY",
    "NIFTY_FIN_SERVICE.NS": "NSE:CNXFINANCE",
    "NIFTY_MID_SELECT.NS": "NSE:NIFTY_MID_SELECT",
    "^BSESN": "BSE:SENSEX",
    "USDINR=X": "FX_IDC:USDINR",
    "GBPINR=X": "FX_IDC:GBPINR",
    "EURINR=X": "FX_IDC:EURINR",
    "JPYINR=X": "FX_IDC:JPYINR",
    "EURUSD=X": "FX:EURUSD",
    "GBPUSD=X": "FX:GBPUSD",
    "USDJPY=X": "FX:USDJPY",
    "AUDUSD=X": "FX:AUDUSD",
    "USDCAD=X": "FX:USDCAD",
    "GC=F": "OANDA:XAUUSD",
    "SI=F": "OANDA:XAGUSD",
    "CL=F": "TVC:USOIL",
    "BZ=F": "TVC:UKOIL",
    "NG=F": "NYMEX:NG1!",
    "HG=F": "COMEX:HG1!",
    "BTC-USD": "BINANCE:BTCUSDT",
    "ETH-USD": "BINANCE:ETHUSDT",
    "SOL-USD": "BINANCE:SOLUSDT",
    "BNB-USD": "BINANCE:BNBUSDT",
    "XRP-USD": "BINANCE:XRPUSDT",
    "DOGE-USD": "BINANCE:DOGEUSDT",
    "ADA-USD": "BINANCE:ADAUSDT",
}
UP_IDX = {
    "NIFTY 50": ("NSE_INDEX|Nifty 50", 50, "^NSEI"),
    "BANKNIFTY": ("NSE_INDEX|Nifty Bank", 100, "^NSEBANK"),
    "FINNIFTY": ("NSE_INDEX|Nifty Fin Service", 50, "NIFTY_FIN_SERVICE.NS"),
    "MIDCPNIFTY": ("NSE_INDEX|NIFTY MID SELECT", 25, "NIFTY_MID_SELECT.NS"),
    "SENSEX": ("BSE_INDEX|SENSEX", 100, "^BSESN"),
}
GLOBAL_OI_PROXY = {
    "Gold (XAU/USD)": ("GC=F", 10.0),
    "Silver (XAG/USD)": ("SI=F", 0.5),
    "WTI Crude Oil": ("CL=F", 1.0),
    "BTC/USD": ("BTC-USD", 500.0),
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
    "Indian Forex": {
        "USD/INR": "USDINR=X", "GBP/INR": "GBPINR=X", "EUR/INR": "EURINR=X",
        "JPY/INR": "JPYINR=X", "Custom INR FX": "",
    },
    "Forex": {
        "EUR/USD": "EURUSD=X", "GBP/USD": "GBPUSD=X", "USD/JPY": "USDJPY=X",
        "AUD/USD": "AUDUSD=X", "USD/CAD": "USDCAD=X", "Custom": "",
    },
    "Crypto": {
        "BTC/USD": "BTC-USD", "ETH/USD": "ETH-USD", "SOL/USD": "SOL-USD", "BNB/USD": "BNB-USD",
        "XRP/USD": "XRP-USD", "DOGE/USD": "DOGE-USD", "ADA/USD": "ADA-USD", "Custom": "",
    },
    "Oil / Gas / Metals": {
        "Gold": "GC=F", "Silver": "SI=F", "WTI Crude Oil": "CL=F",
        "Brent Crude": "BZ=F", "Natural Gas": "NG=F", "Copper": "HG=F", "Custom": "",
    },
}

VERIFIED_SOURCES = (
    "reuters", "bloomberg", "economic times", "moneycontrol", "livemint", "mint",
    "business standard", "cnbc", "financial express", "ndtv profit", "bq prime",
    "business today", "businessline", "pti", "yahoo finance", "marketwatch",
    "wall street journal", "wsj", "financial times", "coindesk", "cointelegraph",
    "fxstreet", "investing.com", "nse", "bse", "sebi", "barron's", "forbes",
)

NEWS_QUERIES = {
    "NIFTY 50": "Nifty 50 NSE India stock market",
    "BANKNIFTY": "Bank Nifty India banking stocks",
    "FINNIFTY": "FinNifty NSE India",
    "MIDCPNIFTY": "Nifty Midcap India stocks",
    "SENSEX": "BSE Sensex India stock market",
    "USD/INR": "USD INR rupee forex RBI India",
    "GBP/INR": "GBP INR rupee forex India",
    "EUR/INR": "EUR INR rupee forex India",
    "JPY/INR": "JPY INR rupee forex India",
    "BTC/USD": "Bitcoin BTC crypto market",
    "ETH/USD": "Ethereum ETH crypto market",
    "Gold": "Gold price MCX COMEX bullion",
    "Silver": "Silver price MCX COMEX",
    "WTI Crude Oil": "WTI crude oil prices",
    "Brent Crude": "Brent crude oil prices",
    "Natural Gas": "Natural gas prices MCX",
    "Copper": "Copper prices commodities",
}

ASSET_BADGES = {
    "NIFTY 50": ("N50", "#38bdf8"),
    "BANKNIFTY": ("BNK", "#a78bfa"),
    "FINNIFTY": ("FIN", "#34d399"),
    "MIDCPNIFTY": ("MID", "#f59e0b"),
    "SENSEX": ("BSX", "#f97316"),
    "RELIANCE": ("RIL", "#60a5fa"),
    "HDFCBANK": ("HDB", "#3b82f6"),
    "ICICIBANK": ("ICI", "#fb923c"),
    "SBIN": ("SBI", "#0ea5e9"),
    "INFY": ("INF", "#22d3ee"),
    "TCS": ("TCS", "#818cf8"),
    "AXISBANK": ("AXS", "#f472b6"),
    "KOTAKBANK": ("KTK", "#fb7185"),
    "USD/INR": ("₹$", "#00d09c"),
    "GBP/INR": ("₹£", "#38bdf8"),
    "EUR/INR": ("₹€", "#f5b841"),
    "JPY/INR": ("₹¥", "#c084fc"),
    "EUR/USD": ("€$", "#60a5fa"),
    "GBP/USD": ("£$", "#34d399"),
    "USD/JPY": ("$¥", "#f472b6"),
    "AUD/USD": ("A$", "#fbbf24"),
    "USD/CAD": ("C$", "#fb7185"),
    "BTC/USD": ("₿", "#f59e0b"),
    "ETH/USD": ("Ξ", "#818cf8"),
    "SOL/USD": ("◎", "#2dd4bf"),
    "BNB/USD": ("BNB", "#eab308"),
    "XRP/USD": ("XRP", "#38bdf8"),
    "DOGE/USD": ("Ð", "#facc15"),
    "ADA/USD": ("ADA", "#60a5fa"),
    "Gold": ("Au", "#facc15"),
    "Gold (XAU/USD)": ("Au", "#facc15"),
    "Silver": ("Ag", "#cbd5e1"),
    "Silver (XAG/USD)": ("Ag", "#cbd5e1"),
    "WTI Crude Oil": ("WTI", "#fb7b5f"),
    "Brent Crude": ("BRT", "#f97316"),
    "Natural Gas": ("GAS", "#38bdf8"),
    "Copper": ("Cu", "#d97706"),
}
FOLDER_ICONS = {
    "India": "🇮🇳",
    "Indian Forex": "₹",
    "Forex": "🌐",
    "Crypto": "₿",
    "Oil / Gas / Metals": "◆",
}
SETUP_TAGS = ["Support S/R", "Resistance S/R", "Pivot Level", "Fib 0.618", "Fib 0.500", "Breakout", "Candle"]

def asset_badge_html(name, folder="India"):
    code, clr = ASSET_BADGES.get(name, (FOLDER_ICONS.get(folder, "⚡"), "#94a3b8"))
    return (
        f'<span class="a-logo" style="border-color:{clr}55;color:{clr};background:{clr}18">{code}</span>'
        f'<b>{name}</b>'
    )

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

def safe_rerun_app():
    try:
        st.rerun(scope="app")
    except TypeError:
        st.rerun()

def gh_headers():
    return {"Authorization": f"Bearer {GH_TOKEN}", "Accept": "application/vnd.github+json"}

def save_history():
    trades = st.session_state["trades"]
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(trades, f, indent=2)
    except Exception:
        pass
    if not GH_TOKEN:
        return False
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
            return True
    except Exception:
        pass
    return False

def load_history():
    if st.session_state["history_loaded"]:
        return
    st.session_state["history_loaded"] = True
    data = []
    if GH_TOKEN:
        try:
            url = f"https://api.github.com/repos/{GH_REPO}/contents/{HISTORY_FILE}"
            r = requests.get(url, headers=gh_headers(), timeout=10)
            if r.status_code == 200:
                payload = r.json()
                st.session_state["gh_sha"] = payload.get("sha")
                raw = base64.b64decode(payload.get("content", "")).decode("utf-8")
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    data = parsed
        except Exception:
            pass
    elif os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                parsed = json.load(f)
            if isinstance(parsed, list):
                data = parsed
        except Exception:
            pass

    cleaned = [t for t in data if str(t.get("date", "")) > WIPE_UPTO_DATE]
    st.session_state["trades"] = cleaned
    if len(cleaned) != len(data):
        save_history()

load_history()

def get_bg_css():
    for fn in ("bg.jpg", "bg.jpeg", "bg.png", "bg.webp"):
        try:
            if os.path.exists(fn):
                ext = fn.split(".")[-1].replace("jpg", "jpeg")
                with open(fn, "rb") as f:
                    b64 = base64.b64encode(f.read()).decode()
                return (
                    f'.stApp{{background:linear-gradient(rgba(11,15,23,.84),rgba(11,15,23,.93)),'
                    f'url("data:image/{ext};base64,{b64}") center/cover fixed no-repeat!important}}'
                )
        except Exception:
            pass
    return ".stApp{background:#0b0f17!important}"

st.markdown(f"""<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@500;600;700;800&display=swap');
{get_bg_css()}
html, body, .stApp {{
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif !important;
  color: #f1f5f9 !important;
  font-variant-numeric: tabular-nums !important;
}}
.block-container {{
  padding: 0.25rem 0.45rem 4.6rem !important;
  max-width: 780px !important;
}}
header[data-testid="stHeader"],
footer,
#MainMenu,
[data-testid="stToolbar"],
[data-testid="stDecoration"],
[data-testid="stStatusWidget"] {{
  display: none !important;
}}
div[data-testid="stVerticalBlock"] {{
  gap: 0.28rem !important;
}}
div[data-testid="stPlotlyChart"] {{
  margin: 0 !important;
  overflow: hidden !important;
}}
div[data-testid="stSelectbox"] label {{
  display: none !important;
}}

/* Ultra-slim top select boxes */
div[data-testid="stSelectbox"] div[data-baseweb="select"] {{
  min-height: 24px !important;
}}
div[data-baseweb="select"] > div {{
  background: #131b2b !important;
  border: 1px solid #222e45 !important;
  border-radius: 7px !important;
  min-height: 24px !important;
  max-height: 24px !important;
  height: 24px !important;
  padding: 0 4px !important;
  font-size: 10.5px !important;
  font-weight: 600 !important;
  color: #e2e8f0 !important;
  line-height: 22px !important;
}}
div[data-baseweb="select"] > div > div {{
  padding: 0 2px !important;
  min-height: 22px !important;
  line-height: 22px !important;
}}
div[data-baseweb="select"] svg {{
  fill: #94a3b8 !important;
  width: 12px !important;
  height: 12px !important;
}}
div[data-testid="stTextInput"] input {{
  background: #131b2b !important;
  border: 1px solid #222e45 !important;
  border-radius: 7px !important;
  color: #f1f5f9 !important;
  font-size: 11px !important;
  min-height: 24px !important;
  height: 24px !important;
  padding: 0 6px !important;
}}

/* Hide CSS marker elements completely */
div[data-testid="stElementContainer"]:has(.row-2),
div[data-testid="stElementContainer"]:has(.row-3oi),
div[data-testid="stElementContainer"]:has(.row-4t),
div[data-testid="stElementContainer"]:has(.row-3e),
div[data-testid="stElementContainer"]:has(.row-hdr),
div[data-testid="stElementContainer"]:has(.nav-pin),
div[data-testid="stElementContainer"]:has(.btn-ce),
div[data-testid="stElementContainer"]:has(.btn-pe),
div[data-testid="stElementContainer"]:has(.btn-exit),
div[data-testid="element-container"]:has(.row-2),
div[data-testid="element-container"]:has(.row-3oi),
div[data-testid="element-container"]:has(.row-4t),
div[data-testid="element-container"]:has(.row-3e),
div[data-testid="element-container"]:has(.row-hdr),
div[data-testid="element-container"]:has(.nav-pin),
div[data-testid="element-container"]:has(.btn-ce),
div[data-testid="element-container"]:has(.btn-pe),
div[data-testid="element-container"]:has(.btn-exit) {{
  display: none !important;
  margin: 0 !important;
  padding: 0 !important;
}}
.row-nhdr {{
  display: none !important;
}}

/* Force true horizontal rows on mobile */
div[data-testid="stHorizontalBlock"]:has(.row-2),
div[data-testid="stHorizontalBlock"]:has(.row-3oi),
div[data-testid="stHorizontalBlock"]:has(.row-4t),
div[data-testid="stHorizontalBlock"]:has(.row-hdr),
div[data-testid="stHorizontalBlock"]:has(.row-nhdr) {{
  display: flex !important;
  flex-direction: row !important;
  flex-wrap: nowrap !important;
  align-items: center !important;
  gap: 5px !important;
  margin: 0 !important;
}}
div[data-testid="stHorizontalBlock"]:has(.row-3e) {{
  display: flex !important;
  flex-direction: row !important;
  flex-wrap: nowrap !important;
  align-items: center !important;
  gap: 5px !important;
  margin-top: 4px !important;
  margin-bottom: 4px !important;
}}
div[data-testid="stHorizontalBlock"]:has(.row-2) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(.row-2) > div[data-testid="column"] {{
  flex: 1 1 0 !important;
  min-width: 0 !important;
  width: auto !important;
  padding: 0 !important;
}}
div[data-testid="stHorizontalBlock"]:has(.row-3oi) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(.row-3oi) > div[data-testid="column"],
div[data-testid="stHorizontalBlock"]:has(.row-4t) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(.row-4t) > div[data-testid="column"],
div[data-testid="stHorizontalBlock"]:has(.row-3e) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(.row-3e) > div[data-testid="column"],
div[data-testid="stHorizontalBlock"]:has(.row-hdr) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(.row-hdr) > div[data-testid="column"],
div[data-testid="stHorizontalBlock"]:has(.row-nhdr) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(.row-nhdr) > div[data-testid="column"] {{
  min-width: 0 !important;
  width: auto !important;
  padding: 0 !important;
}}
div[data-testid="stHorizontalBlock"]:has(.row-3oi) > div:nth-child(1) {{ flex: 0 0 43% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-3oi) > div:nth-child(2) {{ flex: 0 0 43% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-3oi) > div:nth-child(3) {{ flex: 1 1 0 !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-3oi) div.stButton > button {{
  min-height: 24px !important;
  height: 24px !important;
  padding: 0 4px !important;
  font-size: 11px !important;
  border-radius: 7px !important;
}}

div[data-testid="stHorizontalBlock"]:has(.row-4t) > div:nth-child(1) {{ flex: 0 0 18% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-4t) > div:nth-child(2) {{ flex: 0 0 24% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-4t) > div:nth-child(3) {{ flex: 0 0 44% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-4t) > div:nth-child(4) {{ flex: 1 1 0 !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-4t) div.stButton > button,
div[data-testid="stHorizontalBlock"]:has(.row-nhdr) div.stButton > button {{
  min-height: 24px !important;
  height: 24px !important;
  padding: 0 4px !important;
  font-size: 11px !important;
  border-radius: 7px !important;
}}
div[data-testid="stHorizontalBlock"]:has(.row-nhdr) > div:nth-child(1) {{ flex: 0 0 86% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-nhdr) > div:nth-child(2) {{ flex: 1 1 0 !important; }}

div[data-testid="stHorizontalBlock"]:has(.row-3e) > div:nth-child(1) {{ flex: 0 0 41% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-3e) > div:nth-child(2) {{ flex: 0 0 41% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-3e) > div:nth-child(3) {{ flex: 1 1 0 !important; }}

div[data-testid="stHorizontalBlock"]:has(.row-hdr) > div:nth-child(1) {{ flex: 0 0 86% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-hdr) > div:nth-child(2) {{ flex: 1 1 0 !important; }}

/* Verified News Cards */
.vnews-hdr {{
  font-size: 10px;
  font-weight: 800;
  color: #00d09c;
  letter-spacing: 0.3px;
  text-transform: uppercase;
  padding: 2px 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}}
.vnews-wrap {{
  display: flex;
  flex-direction: row;
  gap: 6px;
  overflow-x: auto;
  scroll-snap-type: x mandatory;
  -webkit-overflow-scrolling: touch;
  padding-bottom: 3px;
  margin-bottom: 2px;
}}
.vnews-wrap::-webkit-scrollbar {{
  height: 3px;
}}
.vnews-wrap::-webkit-scrollbar-thumb {{
  background: #26334d;
  border-radius: 4px;
}}
.vnews-card {{
  flex: 0 0 84%;
  max-width: 320px;
  scroll-snap-align: start;
  background: #111827;
  border: 1px solid #1f2937;
  border-left: 3px solid #00d09c;
  border-radius: 9px;
  padding: 6px 8px;
}}
.vnews-top {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 6px;
  margin-bottom: 2px;
}}
.vnews-src {{
  font-size: 9px;
  font-weight: 800;
  color: #00d09c;
  background: rgba(0, 208, 156, 0.12);
  border: 1px solid rgba(0, 208, 156, 0.35);
  border-radius: 5px;
  padding: 0 5px;
}}
.vnews-time {{
  font-size: 9px;
  color: #64748b;
  font-weight: 600;
}}
.vnews-title {{
  font-size: 11.5px;
  font-weight: 700;
  color: #f8fafc;
  line-height: 1.25;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}}
.vnews-title a {{
  color: #f8fafc !important;
  text-decoration: none !important;
}}
.vnews-desc {{
  font-size: 10px;
  color: #94a3b8;
  line-height: 1.25;
  margin-top: 2px;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}}

/* OI S&R Status Banner & Compact Table */
.oi-alert {{
  background: #111827;
  border: 1px solid #26334d;
  border-left: 3px solid #f5b841;
  border-radius: 9px;
  padding: 6px 9px;
  font-size: 11px;
  font-weight: 700;
  color: #f8fafc;
  line-height: 1.3;
  margin: 3px 0;
}}
.oi-tbl {{
  width: 100%;
  border-collapse: collapse;
  font-size: 10px;
  background: #111827;
  border: 1px solid #1f2937;
  border-radius: 10px;
  overflow: hidden;
  margin-top: 3px;
}}
.oi-tbl th {{
  background: #182235;
  color: #94a3b8;
  font-weight: 800;
  padding: 5px 4px;
  text-align: center;
  border-bottom: 1px solid #26334d;
}}
.oi-tbl td {{
  padding: 5px 4px;
  text-align: center;
  border-bottom: 1px solid #1a2234;
  color: #e2e8f0;
  font-weight: 600;
}}
.oi-atm {{
  background: rgba(245, 184, 65, 0.14) !important;
}}
.pill-str-r {{ background: rgba(235, 91, 60, 0.2); color: #ff7b5f; padding: 1px 5px; border-radius: 5px; font-weight: 800; font-size: 9px; }}
.pill-wk-r {{ background: rgba(245, 184, 65, 0.18); color: #facc15; padding: 1px 5px; border-radius: 5px; font-weight: 800; font-size: 9px; }}
.pill-str-s {{ background: rgba(0, 208, 156, 0.2); color: #00d09c; padding: 1px 5px; border-radius: 5px; font-weight: 800; font-size: 9px; }}
.pill-wk-s {{ background: rgba(245, 184, 65, 0.18); color: #facc15; padding: 1px 5px; border-radius: 5px; font-weight: 800; font-size: 9px; }}
.pill-neu {{ background: #1e293b; color: #94a3b8; padding: 1px 5px; border-radius: 5px; font-weight: 700; font-size: 9px; }}

/* Fixed native-style bottom navigation bar */
div[data-testid="stHorizontalBlock"]:has(.nav-pin) {{
  position: fixed !important;
  bottom: 0 !important;
  left: 0 !important;
  right: 0 !important;
  z-index: 9999 !important;
  background: rgba(11, 15, 23, 0.96) !important;
  backdrop-filter: blur(18px) !important;
  -webkit-backdrop-filter: blur(18px) !important;
  border-top: 1px solid #1f2937 !important;
  padding: 6px 10px calc(7px + env(safe-area-inset-bottom)) !important;
  margin: 0 !important;
  display: flex !important;
  flex-direction: row !important;
  flex-wrap: nowrap !important;
  align-items: center !important;
  gap: 7px !important;
}}
div[data-testid="stHorizontalBlock"]:has(.nav-pin) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(.nav-pin) > div[data-testid="column"] {{
  flex: 1 1 0 !important;
  min-width: 0 !important;
  width: auto !important;
  padding: 0 !important;
}}
div[data-testid="stHorizontalBlock"]:has(.nav-pin) div.stButton > button {{
  width: 100% !important;
  min-height: 38px !important;
  border-radius: 10px !important;
  font-size: 12px !important;
  font-weight: 700 !important;
  letter-spacing: 0.2px !important;
  padding: 4px 4px !important;
  white-space: nowrap !important;
}}
div[data-testid="stHorizontalBlock"]:has(.nav-pin) div.stButton > button[kind="primary"] {{
  background: rgba(0, 208, 156, 0.16) !important;
  border: 1px solid rgba(0, 208, 156, 0.55) !important;
  color: #00d09c !important;
}}
div[data-testid="stHorizontalBlock"]:has(.nav-pin) div.stButton > button[kind="secondary"] {{
  background: transparent !important;
  border: 1px solid transparent !important;
  color: #94a3b8 !important;
}}

/* General & Action Buttons */
div.stButton > button,
div.stDownloadButton > button {{
  width: 100% !important;
  border-radius: 9px !important;
  background: #131b2b !important;
  border: 1px solid #26334d !important;
  color: #e2e8f0 !important;
  font-size: 11.5px !important;
  font-weight: 700 !important;
  min-height: 33px !important;
  padding: 3px 5px !important;
  white-space: nowrap !important;
  transition: transform 0.08s ease, border-color 0.15s ease !important;
}}
div.stButton > button:active {{
  transform: scale(0.98) !important;
}}
div[data-testid="stColumn"]:has(.btn-ce) div.stButton > button {{
  background: rgba(0, 208, 156, 0.14) !important;
  border: 1px solid rgba(0, 208, 156, 0.55) !important;
  color: #00d09c !important;
}}
div[data-testid="stColumn"]:has(.btn-pe) div.stButton > button {{
  background: rgba(235, 91, 60, 0.14) !important;
  border: 1px solid rgba(235, 91, 60, 0.55) !important;
  color: #ff7b5f !important;
}}
div[data-testid="stColumn"]:has(.btn-exit) div.stButton > button {{
  background: rgba(235, 91, 60, 0.18) !important;
  border: 1px solid rgba(235, 91, 60, 0.65) !important;
  color: #ff947d !important;
}}

/* Top Bar & Cards */
.bar {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 10.5px;
  color: #cbd5e1;
  background: #111827;
  border: 1px solid #1f2937;
  border-radius: 9px;
  padding: 5px 9px;
  margin-top: 2px;
}}
.a-logo {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 22px;
  height: 16px;
  padding: 0 4px;
  margin-right: 4px;
  border-radius: 5px;
  border: 1px solid #334155;
  font-size: 9px;
  font-weight: 800;
  letter-spacing: 0.3px;
  vertical-align: middle;
}}
.bar a {{
  color: #60a5fa;
  text-decoration: none;
  font-weight: 700;
  white-space: nowrap;
}}
.mkt-live {{
  color: #00d09c;
  font-weight: 700;
  font-size: 9px;
  background: rgba(0, 208, 156, 0.12);
  padding: 1px 5px;
  border-radius: 5px;
  margin-left: 4px;
}}
.mkt-off {{
  color: #94a3b8;
  font-weight: 700;
  font-size: 9px;
  background: rgba(148, 163, 184, 0.12);
  padding: 1px 5px;
  border-radius: 5px;
  margin-left: 4px;
}}
.pulse {{
  display: inline-block;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #00d09c;
  margin-right: 4px;
  box-shadow: 0 0 8px #00d09c;
  animation: pl 1.6s infinite;
}}
@keyframes pl {{
  0% {{ opacity: 1; transform: scale(1); }}
  50% {{ opacity: 0.35; transform: scale(0.8); }}
  100% {{ opacity: 1; transform: scale(1); }}
}}
.pct-hdr {{
  font-size: 9.5px;
  font-weight: 700;
  color: #cbd5e1;
  background: #0d1321;
  border: 1px solid #1f2937;
  border-bottom: none;
  border-radius: 8px 8px 0 0;
  padding: 4px 8px;
  margin-top: 4px;
  display: flex;
  justify-content: space-between;
  align-items: center;
}}
.g2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 5px; margin-top: 3px; margin-bottom: 4px; }}
.g2-4 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 5px; margin-top: 3px; margin-bottom: 4px; }}
.g3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 5px; margin-top: 3px; }}
.g5 {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 4px; margin-top: 3px; }}
.cd {{
  background: #111827;
  border: 1px solid #1f2937;
  border-radius: 10px;
  padding: 6px 9px;
}}
.lb {{
  font-size: 9.5px;
  color: #94a3b8;
  font-weight: 700;
  letter-spacing: 0.35px;
  text-transform: uppercase;
}}
.vl {{
  font-size: 16.5px;
  font-weight: 800;
  color: #f8fafc;
  line-height: 1.18;
  margin-top: 1px;
  letter-spacing: -0.2px;
}}
.vl-sm {{
  font-size: 13.5px;
  font-weight: 800;
  line-height: 1.2;
  margin-top: 1px;
}}
.sb {{
  font-size: 10px;
  color: #94a3b8;
  margin-top: 2px;
  line-height: 1.2;
}}
.b-buy {{
  display: inline-block;
  color: #042f2e;
  background: #00d09c;
  border-radius: 6px;
  padding: 1px 7px;
  font-size: 10.5px;
  font-weight: 800;
}}
.b-sell {{
  display: inline-block;
  color: #450a0a;
  background: #ff7b5f;
  border-radius: 6px;
  padding: 1px 7px;
  font-size: 10.5px;
  font-weight: 800;
}}
.b-wait {{
  display: inline-block;
  color: #422006;
  background: #f5b841;
  border-radius: 6px;
  padding: 1px 7px;
  font-size: 10.5px;
  font-weight: 800;
}}
.lv {{
  border-radius: 8px;
  padding: 4px 2px;
  text-align: center;
  font-size: 10.5px;
  font-weight: 700;
  line-height: 1.2;
  border: 1px solid transparent;
}}
.lr {{ background: rgba(235, 91, 60, 0.14); color: #ff947d; border-color: rgba(235, 91, 60, 0.25); }}
.lp {{ background: rgba(245, 184, 65, 0.14); color: #facc15; border-color: rgba(245, 184, 65, 0.28); margin-top: 3px; }}
.ls {{ background: rgba(0, 208, 156, 0.13); color: #5eead4; border-color: rgba(0, 208, 156, 0.24); }}
.lf {{ background: rgba(96, 165, 250, 0.13); color: #93c5fd; border-color: rgba(96, 165, 250, 0.24); }}
.lf-hit {{ background: rgba(245, 184, 65, 0.22); color: #fde047; border-color: rgba(245, 184, 65, 0.55); }}
.sec-h {{
  font-size: 10px;
  font-weight: 800;
  color: #cbd5e1;
  margin: 4px 0 2px 2px;
  letter-spacing: 0.35px;
  text-transform: uppercase;
}}
.t-card {{
  background: #111827;
  border: 1px solid #1f2937;
  border-radius: 11px;
  padding: 7px 9px;
  margin-bottom: 4px;
}}
.t-top {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}}
.t-title {{
  font-size: 12.5px;
  font-weight: 800;
  color: #f1f5f9;
}}
.t-pnl {{
  font-size: 13.5px;
  font-weight: 800;
  white-space: nowrap;
}}
.t-meta {{
  font-size: 10.5px;
  color: #94a3b8;
  margin-top: 2px;
  line-height: 1.25;
}}
.tag {{
  display: inline-block;
  font-size: 9px;
  font-weight: 700;
  padding: 1px 5px;
  border-radius: 5px;
  background: #1e293b;
  color: #cbd5e1;
  margin-left: 4px;
}}
div[data-testid="stExpander"] {{
  background: #111827 !important;
  border: 1px solid #1f2937 !important;
  border-radius: 11px !important;
}}
div[data-testid="stExpander"] summary {{
  font-size: 12px !important;
  font-weight: 700 !important;
  color: #e2e8f0 !important;
}}

/* Laptop & Desktop wide responsive scaling (never breaks mobile) */
@media (min-width: 768px) {{
  .block-container {{
    max-width: 1180px !important;
    padding: 0.6rem 1.2rem 5.0rem !important;
  }}
  .g2-4 {{
    grid-template-columns: repeat(4, 1fr) !important;
    gap: 8px !important;
  }}
  .vnews-card {{
    flex: 1 1 0 !important;
    min-width: 210px !important;
    max-width: none !important;
  }}
  div[data-testid="stHorizontalBlock"]:has(.nav-pin) {{
    max-width: 480px !important;
    left: 50% !important;
    right: auto !important;
    transform: translateX(-50%) !important;
    bottom: 10px !important;
    border-radius: 14px !important;
    border: 1px solid #26334d !important;
    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.55) !important;
    padding: 6px 8px !important;
  }}
}}
</style>""", unsafe_allow_html=True)

def fp(v, sym):
    if v is None or (isinstance(v, float) and (np.isnan(v) or np.isinf(v))):
        return "N/A"
    if sym in ("EURUSD=X", "GBPUSD=X", "AUDUSD=X", "USDCAD=X", "XRP-USD", "DOGE-USD", "ADA-USD"):
        return f"{v:.4f}"
    if sym in ("USDJPY=X", "USDINR=X", "GBPINR=X", "EURINR=X", "JPYINR=X"):
        return f"{v:.3f}"
    return f"{v:.2f}"

def calc_tax_net(gross_pnl):
    gross = round(float(gross_pnl), 2)
    if abs(gross) < 0.01:
        gross = 0.0
    tax = round(gross * TAX_RATE, 2) if gross > 0 else 0.0
    if abs(tax) < 0.01:
        tax = 0.0
    net = round(gross - tax, 2)
    if abs(net) < 0.01:
        net = 0.0
    return gross, tax, net

def fmt_rs(v, signed=True):
    val = round(float(v), 2)
    if abs(val) < 0.01:
        val = 0.0
    if signed:
        return f"₹{val:+,.2f}" if val != 0 else "₹0.00"
    return f"₹{abs(val):,.2f}"

def fmt_lakh(v, signed=False):
    val = float(v) / 1e5
    if signed:
        return f"{val:+.2f}L"
    return f"{val:.2f}L"

def is_india_market_open():
    now = datetime.now(IST)
    if now.weekday() >= 5:
        return False
    mins = now.hour * 60 + now.minute
    return (9 * 60 + 15) <= mins <= (15 * 60 + 30)

def pick_strike(sym, spot, side):
    if sym not in STEPS or not spot:
        return "SPOT"
    step = STEPS[sym]
    atm = int(round(float(spot) / step) * step)
    return f"{atm} PE" if side == "BUY PE" else f"{atm} CE"

def _clean_yf_df(df):
    if df is None or df.empty:
        return pd.DataFrame()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    needed = [c for c in ("Open", "High", "Low", "Close") if c in df.columns]
    if len(needed) < 4:
        return pd.DataFrame()
    df = df.dropna(subset=needed).copy()
    df = df[~df.index.duplicated(keep="last")].sort_index()
    if df.empty:
        return pd.DataFrame()
    df.index = df.index.tz_localize("UTC").tz_convert("Asia/Kolkata") if df.index.tz is None else df.index.tz_convert("Asia/Kolkata")
    return df

@st.cache_data(ttl=15)
def fetch(sym, per, itv):
    attempts = [(per, itv)]
    if itv in ("1m", "5m"):
        attempts.extend([("1mo", "15m"), ("3mo", "1h"), ("6mo", "1d")])
    elif itv == "15m":
        attempts.extend([("3mo", "1h"), ("6mo", "1d")])
    elif itv == "1h":
        attempts.append(("6mo", "1d"))

    tk = yf.Ticker(sym)
    for p_try, i_try in attempts:
        try:
            df = _clean_yf_df(tk.history(period=p_try, interval=i_try, auto_adjust=False))
            if len(df) >= 15:
                return df
        except Exception:
            pass
        try:
            df = _clean_yf_df(yf.download(sym, period=p_try, interval=i_try, progress=False, auto_adjust=False))
            if len(df) >= 15:
                return df
        except Exception:
            pass
    return pd.DataFrame()

def _is_verified_source(src_name):
    sl = (src_name or "").strip().lower()
    if not sl:
        return False
    return any(v in sl for v in VERIFIED_SOURCES)

def _clean_html(txt):
    if not txt:
        return ""
    s = html.unescape(re.sub(r"<[^>]+>", " ", str(txt)))
    s = re.sub(r"\s+", " ", s).strip()
    return s[:130] + ("..." if len(s) > 130 else "")

@st.cache_data(ttl=55)
def fetch_verified_news(folder, pick, symbol):
    items = []
    seen = set()

    try:
        raw_news = yf.Ticker(symbol).news or []
        for n in raw_news:
            content = n.get("content") or n
            title = (content.get("title") or n.get("title") or "").strip()
            src = ((content.get("provider") or {}).get("displayName") or n.get("publisher") or "").strip()
            desc = _clean_html(content.get("summary") or content.get("description") or "")
            link = ((content.get("canonicalUrl") or {}).get("url") or content.get("url") or n.get("link") or "").strip()
            pub = str(content.get("pubDate") or "")[:16].replace("T", " ")
            if not title or title in seen or not _is_verified_source(src):
                continue
            seen.add(title)
            items.append({"src": src, "title": title, "desc": desc, "link": link, "time": pub or "Live"})
            if len(items) >= 5:
                return items[:5]
    except Exception:
        pass

    queries = [NEWS_QUERIES.get(pick) or (f"{pick} stock market India" if folder == "India" else f"{pick} market news")]
    if folder == "India":
        queries.append("NSE BSE Nifty India stock market")
    elif folder == "Indian Forex":
        queries.append("USD INR RBI forex India")
    elif folder == "Crypto":
        queries.append("Bitcoin Ethereum crypto market")
    else:
        queries.append("Gold Crude Oil Forex market")

    hl = "en-IN&gl=IN&ceid=IN:en" if folder in ("India", "Indian Forex") else "en-US&gl=US&ceid=US:en"
    for q in queries:
        if len(items) >= 5:
            break
        try:
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote_plus(q)}&hl={hl}"
            r = requests.get(url, timeout=8)
            if r.status_code != 200:
                continue
            root = ET.fromstring(r.text)
            for node in root.findall(".//item")[:25]:
                raw_title = (node.findtext("title") or "").strip()
                src_el = node.find("source")
                src = (src_el.text or "").strip() if src_el is not None else ""
                if not src and " - " in raw_title:
                    src = raw_title.rsplit(" - ", 1)[-1].strip()
                if not _is_verified_source(src):
                    continue
                title = re.sub(r"\s+-\s+[^-]+$", "", raw_title).strip()
                if not title or title in seen:
                    continue
                link = (node.findtext("link") or "").strip()
                desc = _clean_html(node.findtext("description") or "")
                if desc.lower().startswith(title.lower()[:30]):
                    desc = f"Verified report from {src} covering {pick} market movement."
                pub_raw = (node.findtext("pubDate") or "").strip()
                pub_lbl = " ".join(pub_raw.split()[:4]) if pub_raw else "Live"
                seen.add(title)
                items.append({"src": src, "title": title, "desc": desc, "link": link, "time": pub_lbl})
                if len(items) >= 5:
                    break
        except Exception:
            continue

    return items[:5]

@st.cache_data(ttl=300)
def fetch_expiries(ikey):
    if not UP_TOK:
        return [], "Token missing"
    hdr = {"Accept": "application/json", "Authorization": f"Bearer {UP_TOK}"}
    try:
        r = requests.get(
            "https://api.upstox.com/v2/option/contract",
            params={"instrument_key": ikey},
            headers=hdr,
            timeout=10,
        )
        if r.status_code != 200:
            return [], f"Upstox Error {r.status_code}"
        raw = r.json().get("data") or []
        today_s = datetime.now(IST).strftime("%Y-%m-%d")
        exps = sorted({str(x.get("expiry") or "")[:10] for x in raw if x.get("expiry")})
        upcoming = [e for e in exps if e >= today_s]
        return (upcoming if upcoming else exps)[:8], ""
    except Exception as e:
        return [], f"Expiry fetch error: {e}"

@st.cache_data(ttl=2)
def fetch_oi(ikey, exp_date):
    if not UP_TOK:
        return pd.DataFrame(), 0.0, "", "Token missing"
    hdr = {"Accept": "application/json", "Authorization": f"Bearer {UP_TOK}"}
    try:
        r = requests.get(
            "https://api.upstox.com/v2/option/chain",
            params={"instrument_key": ikey, "expiry_date": exp_date},
            headers=hdr,
            timeout=8,
        )
        if r.status_code != 200:
            return pd.DataFrame(), 0.0, "", f"Upstox Error {r.status_code}"
        raw = r.json().get("data") or []
        if not raw:
            return pd.DataFrame(), 0.0, "", f"Expiry {exp_date} ka option chain khaali hai."
        spot = float(raw[0].get("underlying_spot_price") or 0)
        exp_lbl = str(raw[0].get("expiry") or exp_date)
        recs = []
        for x in raw:
            cm = (x.get("call_options") or {}).get("market_data") or {}
            pm = (x.get("put_options") or {}).get("market_data") or {}
            co = float(cm.get("oi") or 0)
            cp = float(cm.get("prev_oi") or 0)
            po = float(pm.get("oi") or 0)
            pp = float(pm.get("prev_oi") or 0)
            recs.append({
                "Strike": float(x["strike_price"]),
                "CE OI": co,
                "CE Chg": co - cp,
                "CE LTP": float(cm.get("ltp") or 0),
                "PE LTP": float(pm.get("ltp") or 0),
                "PE Chg": po - pp,
                "PE OI": po,
            })
        return pd.DataFrame(recs).sort_values("Strike").reset_index(drop=True), spot, exp_lbl, ""
    except Exception as e:
        return pd.DataFrame(), 0.0, "", f"Connection Error: {e}"

def get_upstox_live_bundle(pick):
    if not UP_TOK or pick not in UP_IDX:
        return 0.0, pd.DataFrame(), ""
    ikey, _, _ = UP_IDX[pick]
    exps, _ = fetch_expiries(ikey)
    if not exps:
        return 0.0, pd.DataFrame(), ""
    df_oi, spot, exp_lbl, err = fetch_oi(ikey, exps[0])
    if err or df_oi.empty:
        return 0.0, pd.DataFrame(), ""
    return spot, df_oi, exp_lbl

def get_strike_ltp(df_oi, strike_val, side):
    if df_oi.empty or not strike_val:
        return 0.0
    col = "CE LTP" if side == "BUY CE" else "PE LTP"
    if col not in df_oi.columns:
        return 0.0
    row = df_oi[df_oi["Strike"] == float(strike_val)]
    if row.empty:
        return 0.0
    return round(float(row[col].iloc[0]), 2)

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

    o1, h1, l1, c1 = float(o.iloc[-1]), float(h.iloc[-1]), float(l.iloc[-1]), float(c.iloc[-1])
    o0, c0 = float(o.iloc[-2]), float(c.iloc[-2])
    body = abs(c1 - o1)
    rng = max(h1 - l1, 1e-6)
    up_wick = h1 - max(o1, c1)
    dn_wick = min(o1, c1) - l1

    if c0 < o0 and c1 > o1 and c1 >= o0 and o1 <= c0:
        candle, c_bias = "Bullish Engulfing ↑", "BULL"
    elif c0 > o0 and c1 < o1 and c1 <= o0 and o1 >= c0:
        candle, c_bias = "Bearish Engulfing ↓", "BEAR"
    elif c1 > o1 and dn_wick >= body * 1.3 and dn_wick / rng >= 0.45:
        candle, c_bias = "Bullish Hammer ↑", "BULL"
    elif c1 < o1 and up_wick >= body * 1.3 and up_wick / rng >= 0.45:
        candle, c_bias = "Bearish Shooting Star ↓", "BEAR"
    elif c1 > o1 and body / rng >= 0.55:
        candle, c_bias = "Strong Green ↑", "BULL"
    elif c1 < o1 and body / rng >= 0.55:
        candle, c_bias = "Strong Red ↓", "BEAR"
    else:
        candle, c_bias = "Indecision / Doji", "NEUTRAL"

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

def floating_pnl(trade, cur_spot, cur_opt_ltp=0.0):
    lot_qty = LOT_SIZE.get(trade.get("symbol", ""), 1) * int(trade.get("lot", 1))
    entry_ltp = float(trade.get("entry_ltp") or 0)

    if entry_ltp > 0 and cur_opt_ltp > 0:
        pts = round(float(cur_opt_ltp) - entry_ltp, 2)
        if abs(pts) < 0.01:
            pts = 0.0
        gross, tax, net = calc_tax_net(pts * lot_qty)
        return pts, gross, tax, net

    entry = round(float(trade.get("entry") or 0), 2)
    live = round(float(cur_spot or entry), 2)
    if entry <= 0:
        return 0.0, 0.0, 0.0, 0.0
    side = trade.get("side", "BUY CE")
    pts = round((live - entry) if side == "BUY CE" else (entry - live), 2)
    if abs(pts) < 0.01:
        pts = 0.0
    delta_proxy = 0.50 if trade.get("symbol") in LOT_SIZE else 1.0
    gross, tax, net = calc_tax_net(pts * lot_qty * delta_proxy)
    return pts, gross, tax, net

def create_trade(asset_name, sym, side, spot_price, lot_cnt=1, setup_tag="Support S/R", opt_ltp=0.0, strike_val=0, expiry_str=""):
    now_dt = datetime.now(IST)
    entry_px = round(float(spot_price), 2)
    strike = pick_strike(sym, entry_px, side)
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
        "strike_val": int(strike_val) if strike_val else 0,
        "expiry": expiry_str,
        "side": side,
        "lot": int(lot_cnt),
        "setup": setup_tag,
        "entry": entry_px,
        "entry_ltp": round(float(opt_ltp), 2) if opt_ltp else 0.0,
        "exit": "-",
        "exit_ltp": "-",
        "status": "OPEN",
        "gross_pnl": 0.0,
        "tax_rs": 0.0,
        "net_pnl": 0.0,
    }
    st.session_state["trades"].append(trade)
    save_history()

def exit_trade(tid, cur_spot, cur_opt_ltp=0.0):
    now_dt = datetime.now(IST)
    for t in st.session_state["trades"]:
        if t["id"] == tid and t["status"] == "OPEN":
            live_px = round(float(cur_spot), 2) if cur_spot else t["entry"]
            _, gross, tax, net = floating_pnl(t, live_px, cur_opt_ltp)
            t["exit_time"] = now_dt.strftime("%H:%M:%S")
            t["exit"] = live_px
            if cur_opt_ltp > 0:
                t["exit_ltp"] = round(float(cur_opt_ltp), 2)
            t["duration"] = live_duration(t.get("entry_dt", ""))
            t["status"] = "EXITED"
            t["gross_pnl"] = gross
            t["tax_rs"] = tax
            t["net_pnl"] = net
            save_history()
            break

def run_live_section(fn, ref_sec):
    if hasattr(st, "fragment") and ref_sec > 0:
        st.fragment(run_every=f"{ref_sec}s")(fn)()
    else:
        fn()

def _verified_news_body(folder, pick, symbol):
    nh1, nh2 = st.columns([5.2, 0.9])
    with nh1:
        now_t = datetime.now(IST).strftime("%H:%M:%S")
        st.markdown(
            f'<span class="row-nhdr"></span>'
            f'<div class="vnews-hdr">✓ Verified News ({html.escape(pick)}) · Swipe 5 · Auto 1m · {now_t}</div>',
            unsafe_allow_html=True,
        )
    with nh2:
        if st.button("⟳", key="news_ref_btn", help="News refresh karein"):
            fetch_verified_news.clear()
            safe_rerun_app()

    items = fetch_verified_news(folder, pick, symbol)
    if not items:
        st.caption("Verified sources se abhi koi naya update nahi aaya.")
        return

    cards = []
    for n in items[:5]:
        src_e = html.escape(n["src"])
        tm_e = html.escape(n["time"])
        tt_e = html.escape(n["title"])
        ds_e = html.escape(n["desc"]) if n.get("desc") else ""
        if n.get("link"):
            lk_e = html.escape(n["link"], quote=True)
            t_html = f'<a href="{lk_e}" target="_blank">{tt_e} ↗</a>'
        else:
            t_html = tt_e
        d_html = f'<div class="vnews-desc">{ds_e}</div>' if ds_e else ""
        cards.append(
            f'<div class="vnews-card">'
            f'<div class="vnews-top"><span class="vnews-src">✓ {src_e}</span><span class="vnews-time">{tm_e}</span></div>'
            f'<div class="vnews-title">{t_html}</div>{d_html}</div>'
        )
    st.markdown('<div class="vnews-wrap">' + "".join(cards) + "</div>", unsafe_allow_html=True)

def render_verified_news(folder, pick, symbol):
    if hasattr(st, "fragment"):
        st.fragment(run_every="60s")(_verified_news_body)(folder, pick, symbol)
    else:
        _verified_news_body(folder, pick, symbol)

def render_live_chart(df, p, symbol, pp=None):
    cdf = df.tail(40).copy()
    if cdf.empty:
        return
    is_intra = len(cdf) > 1 and (cdf.index[-1] - cdf.index[0]).days < 5
    x_lbl = cdf.index.strftime("%H:%M") if is_intra else cdf.index.strftime("%d %b")
    pct_s = (cdf["Close"].astype(float).pct_change().fillna(0.0) * 100.0).replace([np.inf, -np.inf], 0.0)
    hover_txt = [
        f"{t}<br>O: {fp(o, symbol)} | C: {fp(c, symbol)}<br>Prev Candle Move: {pc:+.2f}%"
        for t, o, c, pc in zip(x_lbl, cdf["Open"], cdf["Close"], pct_s)
    ]

    fig = go.Figure(
        data=[
            go.Candlestick(
                x=x_lbl,
                open=cdf["Open"],
                high=cdf["High"],
                low=cdf["Low"],
                close=cdf["Close"],
                increasing_line_color="#00d09c",
                increasing_fillcolor="#00d09c",
                decreasing_line_color="#ff7b5f",
                decreasing_fillcolor="#ff7b5f",
                text=hover_txt,
                hoverinfo="text",
                name=symbol,
            )
        ]
    )
    fig.add_hline(y=p, line_dash="dot", line_color="#f5b841", line_width=1)
    if pp is not None:
        fig.add_hline(y=pp, line_dash="dash", line_color="#60a5fa", line_width=1, opacity=0.55)

    last_pct = float(pct_s.iloc[-1])
    last_clr = "#00d09c" if last_pct >= 0 else "#ff7b5f"
    fig.add_annotation(
        x=x_lbl[-1],
        y=p,
        text=f"LIVE {last_pct:+.2f}%",
        showarrow=False,
        xanchor="right",
        yanchor="bottom",
        font=dict(color=last_clr, size=9.5, family="Inter"),
        bgcolor="rgba(17,24,39,0.88)",
        bordercolor=last_clr,
        borderwidth=1,
        borderpad=2,
    )
    fig.update_layout(
        height=175,
        margin=dict(l=2, r=2, t=4, b=4),
        paper_bgcolor="#111827",
        plot_bgcolor="#111827",
        font=dict(color="#94a3b8", size=9),
        xaxis=dict(rangeslider=dict(visible=False), showgrid=False, nticks=5),
        yaxis=dict(side="right", showgrid=True, gridcolor="#1f2937"),
        showlegend=False,
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

def render_tv_chart(symbol, exec_tf):
    tv_sym = TV_MAP.get(symbol)
    if not tv_sym:
        if symbol.endswith("=X"):
            tv_sym = "FX_IDC:" + symbol.replace("=X", "")
        elif symbol.endswith("-USD"):
            tv_sym = "BINANCE:" + symbol.replace("-USD", "USDT")
        else:
            tv_sym = symbol

    tf_map = {"1m": "1", "5m": "5", "15m": "15", "1h": "60", "1d": "D"}
    itv = tf_map.get(exec_tf, "5")
    cid = "tv_" + re.sub(r"[^a-zA-Z0-9]", "_", f"{tv_sym}_{itv}")

    html_code = f"""
    <div class="tradingview-widget-container" style="height:190px;width:100%;border-radius:9px;overflow:hidden;border:1px solid #1f2937;">
      <div id="{cid}" style="height:190px;width:100%;"></div>
      <script src="https://s3.tradingview.com/tv.js"></script>
      <script>
        new TradingView.widget({{
          "autosize": true,
          "symbol": "{tv_sym}",
          "interval": "{itv}",
          "timezone": "Asia/Kolkata",
          "theme": "dark",
          "style": "1",
          "locale": "en",
          "backgroundColor": "#111827",
          "gridColor": "#1f2937",
          "hide_top_toolbar": true,
          "hide_legend": false,
          "save_image": false,
          "container_id": "{cid}"
        }});
      </script>
    </div>
    """
    components.html(html_code, height=194)

def render_pct_move_panel(df):
    cdf = df.tail(34).copy()
    if len(cdf) < 3:
        return
    is_intra = (cdf.index[-1] - cdf.index[0]).days < 5
    x_lbl = cdf.index.strftime("%H:%M") if is_intra else cdf.index.strftime("%d %b")

    signed_pct = (cdf["Close"].astype(float).pct_change().fillna(0.0) * 100.0).replace([np.inf, -np.inf], 0.0)
    abs_pct = signed_pct.abs()
    avg_pct = abs_pct.rolling(10, min_periods=1).mean()

    cur_signed = float(signed_pct.iloc[-1])
    cur_avg = float(avg_pct.iloc[-1])
    mv_clr = "#38bdf8" if cur_signed >= 0 else "#ff7b5f"

    st.markdown(
        f'<div class="pct-hdr">'
        f'<span>Per-Candle % Move (Above Zero)</span>'
        f'<span>Move: <b style="color:{mv_clr}">{cur_signed:+.2f}%</b> &nbsp;|&nbsp; Avg: <b style="color:#facc15">{cur_avg:.2f}%</b></span>'
        f'</div>',
        unsafe_allow_html=True,
    )

    hover_txt = [f"{t}<br>Prev Candle Move: {s:+.2f}%<br>Avg: {a:.2f}%" for t, s, a in zip(x_lbl, signed_pct, avg_pct)]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=x_lbl,
            y=abs_pct,
            marker_color="#29b6f6",
            marker_line_width=0,
            opacity=0.92,
            text=hover_txt,
            hoverinfo="text",
            name="% Move",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x_lbl,
            y=avg_pct,
            mode="lines",
            line=dict(color="#facc15", width=1.5, shape="spline", smoothing=1.1),
            hoverinfo="skip",
            name="Avg Line",
        )
    )

    vals = abs_pct.values
    candidates = sorted(range(1, len(vals) - 1), key=lambda idx: vals[idx], reverse=True)
    chosen = []
    for idx in candidates:
        if vals[idx] <= 0:
            break
        if all(abs(idx - c) >= 4 for c in chosen) and abs(idx - (len(vals) - 1)) >= 4:
            chosen.append(idx)
        if len(chosen) >= 2:
            break
    mark_idxs = sorted(chosen + [len(vals) - 1])

    for idx in mark_idxs:
        s_val = float(signed_pct.iloc[idx])
        a_val = float(abs_pct.iloc[idx])
        fig.add_annotation(
            x=x_lbl[idx],
            y=a_val,
            text=f"{s_val:+.2f}%",
            showarrow=False,
            yshift=9,
            font=dict(color="#e2e8f0", size=8, family="Inter"),
            bgcolor="rgba(15, 23, 42, 0.90)",
            bordercolor="#334155",
            borderwidth=1,
            borderpad=2,
        )

    y_max = max(float(abs_pct.max()) * 1.48, 0.15)
    fig.update_layout(
        height=98,
        margin=dict(l=2, r=2, t=6, b=4),
        paper_bgcolor="#0d1321",
        plot_bgcolor="#0d1321",
        showlegend=False,
        bargap=0.18,
        xaxis=dict(showgrid=False, nticks=6, tickfont=dict(color="#64748b", size=8)),
        yaxis=dict(
            side="right",
            showgrid=True,
            gridcolor="#1a2234",
            ticksuffix="%",
            tickformat=".2f",
            tickfont=dict(color="#64748b", size=8),
            range=[0, y_max],
        ),
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

def render_candle_tape(df):
    cdf = df.tail(7).copy()
    if len(cdf) < 2:
        return
    pct_all = (cdf["Close"].astype(float).pct_change().fillna(0.0) * 100.0).replace([np.inf, -np.inf], 0.0)
    cdf = cdf.iloc[1:]
    pct_s = pct_all.iloc[1:]
    is_intra = len(cdf) > 1 and (cdf.index[-1] - cdf.index[0]).days < 5
    x_lbl = cdf.index.strftime("%H:%M") if is_intra else cdf.index.strftime("%d %b")
    tail_n = len(cdf)
    cells = []
    for i in range(tail_n):
        is_last = i == (tail_n - 1)
        t_lbl = "LIVE" if is_last else x_lbl[i]
        pc = float(pct_s.iloc[i])
        clr = "#00d09c" if pc >= 0 else "#ff7b5f"
        bg = "rgba(0,208,156,0.12)" if pc >= 0 else "rgba(235,91,60,0.12)"
        bdr = "rgba(0,208,156,0.5)" if is_last and pc >= 0 else ("rgba(235,91,60,0.5)" if is_last else "#1f2937")
        cells.append(
            f'<div style="background:{bg};border:1px solid {bdr};border-radius:7px;padding:4px 2px;text-align:center;line-height:1.25;">'
            f'<div style="font-size:8.5px;color:#94a3b8;font-weight:700;">{t_lbl}</div>'
            f'<div style="font-size:10px;color:{clr};font-weight:800;margin-top:1px;">{pc:+.2f}%</div></div>'
        )
    st.markdown(
        f'<div style="display:grid;grid-template-columns:repeat({tail_n},1fr);gap:4px;margin:4px 0 6px 0;">'
        + "".join(cells)
        + "</div>",
        unsafe_allow_html=True,
    )

def render_terminal_live(folder, pick, symbol, exec_tf, ref_sec):
    per = "5d" if exec_tf in ("1m", "5m") else ("1mo" if exec_tf == "15m" else "6mo")
    df = fetch(symbol, per, exec_tf)
    if df.empty or len(df) < 15:
        st.error(f"{symbol} ({exec_tf}) ka data abhi unavailable hai.")
        return

    up_spot, df_oi, up_exp = get_upstox_live_bundle(pick) if folder == "India" else (0.0, pd.DataFrame(), "")
    feed_tag = ""
    if up_spot > 0:
        df = df.copy()
        last_idx = df.index[-1]
        df.at[last_idx, "Close"] = up_spot
        df.at[last_idx, "High"] = max(float(df.at[last_idx, "High"]), up_spot)
        df.at[last_idx, "Low"] = min(float(df.at[last_idx, "Low"]), up_spot)
        feed_tag = '<span class="mkt-live">UPSTOX REAL</span>'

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

    if folder == "India":
        render_live_chart(df, p, symbol, pp)

    render_pct_move_panel(df)
    render_candle_tape(df)

    sup_pairs = [(lbl, v) for lbl, v in (
        ("S1", s1), ("S2", s2), ("S3", s3), ("PDL", pdl),
        ("Fib 0.618", fib["0.618"]), ("Fib 0.500", fib["0.500"]),
        ("Fib 0.786", fib["0.786"]), ("Swing Low", cur["sw_l"]),
    ) if v is not None]
    res_pairs = [(lbl, v) for lbl, v in (
        ("R1", r1), ("R2", r2), ("R3", r3), ("PDH", pdh),
        ("Fib 0.382", fib["0.382"]), ("Fib 0.236", fib["0.236"]),
        ("Swing High", cur["sw_h"]),
    ) if v is not None]

    tol = atr * 0.65
    near_sup = min(sup_pairs, key=lambda x: abs(p - x[1])) if sup_pairs else None
    near_res = min(res_pairs, key=lambda x: abs(p - x[1])) if res_pairs else None
    at_sup = bool(near_sup and abs(p - near_sup[1]) <= tol)
    at_res = bool(near_res and abs(p - near_res[1]) <= tol)

    if at_sup and cur["c_bias"] == "BULL":
        zone_txt, zone_cls = "SUPPORT BUY ZONE", "b-buy"
        near_note = f"Near {near_sup[0]} ({fp(near_sup[1], symbol)})"
    elif at_res and cur["c_bias"] == "BEAR":
        zone_txt, zone_cls = "RESISTANCE SELL ZONE", "b-sell"
        near_note = f"Near {near_res[0]} ({fp(near_res[1], symbol)})"
    elif at_sup:
        zone_txt, zone_cls = "AT SUPPORT (Wait)", "b-wait"
        near_note = f"Near {near_sup[0]} ({fp(near_sup[1], symbol)})"
    elif at_res:
        zone_txt, zone_cls = "AT RESISTANCE (Wait)", "b-wait"
        near_note = f"Near {near_res[0]} ({fp(near_res[1], symbol)})"
    else:
        zone_txt, zone_cls = "MID-ZONE (Wait S/R)", "b-wait"
        nearest_fib = min(fib.items(), key=lambda x: abs(p - x[1]))
        near_note = f"Closest Fib {nearest_fib[0]} ({fp(nearest_fib[1], symbol)})"

    ref_sl = max(atr * 1.2, p * 0.0012)
    ce_t1, ce_t2 = p + ref_sl * 1.5, p + ref_sl * 2.0
    pe_t1, pe_t2 = p - ref_sl * 1.5, p - ref_sl * 2.0
    ce_strike = pick_strike(symbol, p, "BUY CE")
    pe_strike = pick_strike(symbol, p, "BUY PE")

    atm_val = int(round(float(p) / STEPS[symbol]) * STEPS[symbol]) if symbol in STEPS else 0
    ce_ltp = get_strike_ltp(df_oi, atm_val, "BUY CE")
    pe_ltp = get_strike_ltp(df_oi, atm_val, "BUY PE")

    ce_sub = f"Strike: {ce_strike} · LTP <b>₹{ce_ltp:.2f}</b>" if ce_ltp > 0 else f"Strike: {ce_strike}"
    pe_sub = f"Strike: {pe_strike} · LTP <b>₹{pe_ltp:.2f}</b>" if pe_ltp > 0 else f"Strike: {pe_strike}"
    ce_btn_lbl = f"🟢 {ce_strike} · ₹{ce_ltp:.0f}" if ce_ltp > 0 else f"🟢 {ce_strike}"
    pe_btn_lbl = f"🔴 {pe_strike} · ₹{pe_ltp:.0f}" if pe_ltp > 0 else f"🔴 {pe_strike}"

    now_s = datetime.now(IST).strftime("%H:%M:%S IST")
    tv_s = TV_MAP.get(symbol, ("NSE:" + symbol.replace(".NS", "") if symbol.endswith(".NS") else ""))
    tv_lnk = f'<a href="https://www.tradingview.com/chart/?symbol={tv_s}" target="_blank">Chart ↗</a>' if tv_s else '<a href="https://www.tradingview.com/chart/" target="_blank">TV ↗</a>'
    dot = '<span class="pulse"></span>' if ref_sec else ""
    if folder in ("India", "Indian Forex"):
        mkt_badge = '<span class="mkt-live">LIVE</span>' if is_india_market_open() else '<span class="mkt-off">CLOSED</span>'
    else:
        mkt_badge = '<span class="mkt-live">24H</span>'

    badge_h = asset_badge_html(pick, folder)
    st.markdown(f'<div class="bar"><span>{dot}{badge_h} · {exec_tf} · {now_s}{mkt_badge}{feed_tag}</span>{tv_lnk}</div>', unsafe_allow_html=True)

    chg_clr = "#00d09c" if cur["chg"] >= 0 else "#ff7b5f"
    st.markdown(
        f'<div class="g2-4">'
        f'<div class="cd"><div class="lb">Spot ({exec_tf})</div><div class="vl">{fp(p, symbol)}</div><div class="sb"><span style="color:{chg_clr};font-weight:700">{cur["chg"]:+.2f}%</span> · H:{fp(cur["dh"], symbol)} L:{fp(cur["dl"], symbol)}</div></div>'
        f'<div class="cd"><div class="lb">Setup · {near_note}</div><div class="vl-sm"><span class="{zone_cls}">{zone_txt}</span></div><div class="sb">{cur["candle"]}</div></div>'
        f'<div class="cd"><div class="lb">CE Target (1:1.5 / 1:2)</div><div class="vl-sm" style="color:#00d09c">{fp(ce_t1, symbol)} / {fp(ce_t2, symbol)}</div><div class="sb">{ce_sub}</div></div>'
        f'<div class="cd"><div class="lb">PE Target (1:1.5 / 1:2)</div><div class="vl-sm" style="color:#ff7b5f">{fp(pe_t1, symbol)} / {fp(pe_t2, symbol)}</div><div class="sb">{pe_sub}</div></div></div>',
        unsafe_allow_html=True,
    )

    setup_tag = st.session_state.get("sel_setup", "Support S/R")
    e1, e2, e3 = st.columns([1.15, 1.15, 0.65])
    with e1:
        st.markdown('<span class="row-3e"></span><span class="btn-ce"></span>', unsafe_allow_html=True)
        if st.button(ce_btn_lbl, key="btn_enter_ce", use_container_width=True):
            create_trade(pick, symbol, "BUY CE", p, st.session_state["sel_lot"], setup_tag, ce_ltp, atm_val, up_exp)
            st.toast(f"Entered {pick} {ce_strike}" + (f" @ ₹{ce_ltp:.2f}" if ce_ltp > 0 else ""))
            safe_rerun_app()
    with e2:
        st.markdown('<span class="btn-pe"></span>', unsafe_allow_html=True)
        if st.button(pe_btn_lbl, key="btn_enter_pe", use_container_width=True):
            create_trade(pick, symbol, "BUY PE", p, st.session_state["sel_lot"], setup_tag, pe_ltp, atm_val, up_exp)
            st.toast(f"Entered {pick} {pe_strike}" + (f" @ ₹{pe_ltp:.2f}" if pe_ltp > 0 else ""))
            safe_rerun_app()
    with e3:
        st.selectbox("Lot", [1, 2, 3, 4, 5, 10, 15, 20], key="sel_lot", label_visibility="collapsed")

    fib_html = ""
    for fk in ("0.236", "0.382", "0.500", "0.618", "0.786"):
        cls = "lf-hit" if abs(p - fib[fk]) <= tol else "lf"
        fib_html += f'<div class="lv {cls}">{fk}<br>{fp(fib[fk], symbol)}</div>'

    st.markdown(
        f'<div class="sec-h">Pivot Support & Resistance</div>'
        f'<div class="g3"><div class="lv lr">R1<br>{fp(r1, symbol)}</div><div class="lv lr">R2<br>{fp(r2, symbol)}</div><div class="lv lr">R3<br>{fp(r3, symbol)}</div></div>'
        f'<div class="lv lp">Pivot: {fp(pp, symbol)} &nbsp;|&nbsp; PDH: {fp(pdh, symbol)} &nbsp;|&nbsp; PDL: {fp(pdl, symbol)}</div>'
        f'<div class="g3"><div class="lv ls">S1<br>{fp(s1, symbol)}</div><div class="lv ls">S2<br>{fp(s2, symbol)}</div><div class="lv ls">S3<br>{fp(s3, symbol)}</div></div>'
        f'<div class="sec-h">Fibonacci (Swing {fp(cur["sw_l"], symbol)} – {fp(cur["sw_h"], symbol)})</div>'
        f'<div class="g5">{fib_html}</div>',
        unsafe_allow_html=True,
    )

def render_terminal():
    cat_keys = list(FOLDERS.keys())
    r1a, r1b = st.columns(2)
    with r1a:
        st.markdown('<span class="row-2"></span>', unsafe_allow_html=True)
        folder = st.selectbox("Folder", cat_keys, key="sel_folder", format_func=lambda k: f"{FOLDER_ICONS.get(k, '⚡')} {k}", label_visibility="collapsed")
    assets = list(FOLDERS[folder].keys())
    if st.session_state["sel_pick"] not in assets:
        st.session_state["sel_pick"] = assets[0]
    with r1b:
        pick = st.selectbox("Asset", assets, key="sel_pick", format_func=lambda a: f"{ASSET_BADGES[a][0]} · {a}" if a in ASSET_BADGES else a, label_visibility="collapsed")

    symbol = FOLDERS[folder][pick]
    if not symbol:
        hint = "INFY.NS" if folder == "India" else ("USDINR=X" if folder == "Indian Forex" else ("NZDUSD=X" if folder == "Forex" else ("LINK-USD" if folder == "Crypto" else "GC=F")))
        symbol = st.text_input("Custom Ticker", value=hint, label_visibility="collapsed").strip().upper()
    if not symbol:
        st.stop()

    r2a, r2b, r2c, r2d = st.columns([0.9, 1.1, 1.9, 0.55])
    with r2a:
        st.markdown('<span class="row-4t"></span>', unsafe_allow_html=True)
        exec_tf = st.selectbox("TF", ["1m", "5m", "15m", "1h", "1d"], key="sel_tf", label_visibility="collapsed")
    with r2b:
        ref_opt = st.selectbox("Auto", ["⚡ 2s", "⚡ 5s", "⚡ 15s", "⚡ 30s", "Off"], key="sel_ref", label_visibility="collapsed")
    with r2c:
        st.selectbox("Setup Tag", SETUP_TAGS, key="sel_setup", label_visibility="collapsed")
    with r2d:
        if st.button("⟳", key="desk_ref"):
            st.cache_data.clear()
            safe_rerun_app()

    render_verified_news(folder, pick, symbol)

    if folder != "India":
        render_tv_chart(symbol, exec_tf)

    ref_sec = {"⚡ 2s": 2, "⚡ 5s": 5, "⚡ 15s": 15, "⚡ 30s": 30, "Off": 0}[ref_opt]
    run_live_section(lambda: render_terminal_live(folder, pick, symbol, exec_tf, ref_sec), ref_sec)

def render_global_oi_proxy_live(asset_name, yf_sym, step_sz):
    df = fetch(yf_sym, "5d", "15m")
    ddf = fetch(yf_sym, "6mo", "1d")
    if df.empty or ddf.empty:
        st.error(f"{asset_name} ka live data abhi unavailable hai.")
        return

    cur = analyze_price_action(df, True)
    spot = cur["p"]
    pv = ddf.iloc[-2] if (ddf.index[-1].date() == datetime.now(IST).date() and len(ddf) >= 2) else ddf.iloc[-1]
    pdh, pdl, pdc = float(pv["High"]), float(pv["Low"]), float(pv["Close"])
    pp = (pdh + pdl + pdc) / 3
    r1, s1 = 2 * pp - pdl, 2 * pp - pdh
    r2, s2 = pp + (pdh - pdl), pp - (pdh - pdl)
    r3, s3 = pdh + 2 * (pp - pdl), pdl - 2 * (pdh - pp)

    w = df.tail(20).copy()
    is_bull = w["Close"].astype(float) >= w["Open"].astype(float)
    vol_s = w["Volume"].astype(float).fillna(0.0) if "Volume" in w.columns and float(w["Volume"].fillna(0).sum()) > 0 else (w["High"].astype(float) - w["Low"].astype(float)).abs()
    buy_v = float(vol_s[is_bull].sum())
    sell_v = float(vol_s[~is_bull].sum())
    tot_v = max(buy_v + sell_v, 1e-6)
    buy_pct = buy_v / tot_v * 100.0
    sell_pct = 100.0 - buy_pct

    bias_lbl = "BULLISH" if buy_pct >= 55 else ("BEARISH" if sell_pct >= 55 else "NEUTRAL")
    bias_clr = "#00d09c" if buy_pct >= 55 else ("#ff7b5f" if sell_pct >= 55 else "#facc15")

    if spot > pp and buy_pct >= 55:
        verdict = f"🚀 Buyers Dominant ({buy_pct:.0f}%): Support {fp(s1, yf_sym)} MAJBOOT hai · Upside target {fp(r1, yf_sym)} / {fp(r2, yf_sym)}"
        v_bdr = "#00d09c"
    elif spot < pp and sell_pct >= 55:
        verdict = f"🔻 Sellers Dominant ({sell_pct:.0f}%): Resistance {fp(r1, yf_sym)} MAJBOOT hai · Downside support {fp(s1, yf_sym)} / {fp(s2, yf_sym)}"
        v_bdr = "#ff7b5f"
    else:
        verdict = f"⚖️ Range Zone: Pivot {fp(pp, yf_sym)} ke paas battle chal rahi hai · Watch {fp(s1, yf_sym)} & {fp(r1, yf_sym)}"
        v_bdr = "#f5b841"

    now_s = datetime.now(IST).strftime("%H:%M:%S IST")
    st.markdown(
        f'<div class="bar"><span><span class="pulse"></span>{asset_badge_html(asset_name, "Oil / Gas / Metals")} · Spot <b>{fp(spot, yf_sym)}</b> · {now_s} <span class="mkt-live">24H S&R</span></span>'
        f'<span style="color:{bias_clr};font-weight:800">Buy {buy_pct:.0f}% / Sell {sell_pct:.0f}% ({bias_lbl})</span></div>'
        f'<div class="oi-alert" style="border-left-color:{v_bdr}">{verdict}</div>'
        f'<div class="g2-4">'
        f'<div class="cd"><div class="lb">Immediate Resistance (R1)</div><div class="vl" style="color:#ff7b5f">{fp(r1, yf_sym)}</div><div class="sb">R2: {fp(r2, yf_sym)} · PDH: {fp(pdh, yf_sym)}</div></div>'
        f'<div class="cd"><div class="lb">Immediate Support (S1)</div><div class="vl" style="color:#00d09c">{fp(s1, yf_sym)}</div><div class="sb">S2: {fp(s2, yf_sym)} · PDL: {fp(pdl, yf_sym)}</div></div>'
        f'<div class="cd"><div class="lb">Key Pivot Level</div><div class="vl-sm" style="color:#facc15">{fp(pp, yf_sym)}</div><div class="sb">{"Above Pivot (Bull)" if spot >= pp else "Below Pivot (Bear)"}</div></div>'
        f'<div class="cd"><div class="lb">Fib 0.618 / 0.500</div><div class="vl-sm" style="color:#60a5fa">{fp(cur["fib"]["0.618"], yf_sym)}</div><div class="sb">0.500: {fp(cur["fib"]["0.500"], yf_sym)}</div></div></div>',
        unsafe_allow_html=True,
    )

    lvls = [
        ("R3 (Major Res)", r3, "RES"),
        ("R2 (Strong Res)", r2, "RES"),
        ("R1 (Immediate Res)", r1, "RES"),
        ("Pivot Point", pp, "PIV"),
        ("S1 (Immediate Sup)", s1, "SUP"),
        ("S2 (Strong Sup)", s2, "SUP"),
        ("S3 (Major Sup)", s3, "SUP"),
    ]
    rows_h = []
    for name_l, val_l, kind in lvls:
        dist = val_l - spot
        dist_pct = (dist / spot * 100.0) if spot else 0.0
        if kind == "RES":
            st_b = '<span class="pill-wk-r">Testing / Weak</span>' if abs(dist_pct) < 0.25 else '<span class="pill-str-r">Strong Res</span>'
        elif kind == "SUP":
            st_b = '<span class="pill-wk-s">Testing / Weak</span>' if abs(dist_pct) < 0.25 else '<span class="pill-str-s">Strong Sup</span>'
        else:
            st_b = '<span class="pill-neu">Balance</span>'
        rows_h.append(
            f'<tr><td><b>{name_l}</b></td><td><b>{fp(val_l, yf_sym)}</b></td>'
            f'<td>{dist:+.2f} ({dist_pct:+.2f}%)</td><td>{st_b}</td></tr>'
        )
    st.markdown(
        f'<div class="sec-h">{asset_name} Live Support & Resistance Levels</div>'
        f'<table class="oi-tbl"><thead><tr><th>Zone</th><th>Price</th><th>Distance</th><th>Status</th></tr></thead>'
        f'<tbody>{"".join(rows_h)}</tbody></table>',
        unsafe_allow_html=True,
    )

    bins = np.round(w["Close"].astype(float) / step_sz) * step_sz
    prof = pd.DataFrame({"Price": bins, "Buy": np.where(is_bull, vol_s, 0.0), "Sell": np.where(~is_bull, vol_s, 0.0)}).groupby("Price", as_index=False).sum()
    fig = go.Figure([
        go.Bar(name="Sellers", x=prof["Price"], y=prof["Sell"], marker_color="#eb5b3c"),
        go.Bar(name="Buyers", x=prof["Price"], y=prof["Buy"], marker_color="#00d09c"),
    ])
    fig.add_vline(x=spot, line_dash="dash", line_color="#f5b841")
    fig.update_layout(
        barmode="group",
        title=dict(text=f"{asset_name} Buyer vs Seller Pressure by Price Zone", font=dict(size=11)),
        height=205,
        margin=dict(l=4, r=4, t=28, b=4),
        paper_bgcolor="#111827",
        plot_bgcolor="#111827",
        font=dict(color="#e2e8f0", size=9.5),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

def render_oi_live(idx_name, ikey, step, yf_s, exp_val):
    df_oi, spot, exp_lbl, err = fetch_oi(ikey, exp_val)
    if err:
        st.error(err)
        return
    if spot <= 0:
        yd = fetch(yf_s, "2d", "5m")
        if not yd.empty:
            spot = float(yd["Close"].iloc[-1])

    atm = int(round(spot / step) * step) if spot > 0 else float(df_oi["Strike"].median())
    up = df_oi[df_oi["Strike"] >= atm]
    dn = df_oi[df_oi["Strike"] <= atm]
    cw_r = (up if not up.empty else df_oi).sort_values("CE OI", ascending=False).iloc[0]
    pw_r = (dn if not dn.empty else df_oi).sort_values("PE OI", ascending=False).iloc[0]
    max_ce_add = df_oi.sort_values("CE Chg", ascending=False).iloc[0]
    max_pe_add = df_oi.sort_values("PE Chg", ascending=False).iloc[0]

    tot_ce = float(df_oi["CE OI"].sum())
    tot_pe = float(df_oi["PE OI"].sum())
    pcr = tot_pe / tot_ce if tot_ce > 0 else 0.0
    pcr_lbl = "BULLISH" if pcr >= 1.1 else ("BEARISH" if pcr <= 0.8 else "NEUTRAL")
    pcr_clr = "#00d09c" if pcr >= 1.1 else ("#ff7b5f" if pcr <= 0.8 else "#facc15")

    res_chg = float(cw_r["CE Chg"])
    sup_chg = float(pw_r["PE Chg"])
    res_state = "🔥 MAJBOOT (Writing)" if res_chg >= 0 else "⚠️ KAMZOR (Unwinding)"
    sup_state = "🛡️ MAJBOOT (Writing)" if sup_chg >= 0 else "⚠️ KAMZOR (Unwinding)"
    res_clr = "#ff7b5f" if res_chg >= 0 else "#facc15"
    sup_clr = "#00d09c" if sup_chg >= 0 else "#facc15"

    if res_chg < 0 and sup_chg > 0:
        verdict = f"🚀 Resistance {cw_r['Strike']:.0f} KAMZOR ho raha hai & Support {pw_r['Strike']:.0f} MAJBOOT hai → Upside Breakout bias"
        v_bdr = "#00d09c"
    elif sup_chg < 0 and res_chg > 0:
        verdict = f"🔻 Support {pw_r['Strike']:.0f} KAMZOR ho raha hai & Resistance {cw_r['Strike']:.0f} MAJBOOT hai → Downside Breakdown bias"
        v_bdr = "#ff7b5f"
    elif res_chg > 0 and sup_chg > 0:
        verdict = f"⚖️ Range-Bound: Support {pw_r['Strike']:.0f} aur Resistance {cw_r['Strike']:.0f} dono MAJBOOT ho rahe hain"
        v_bdr = "#f5b841"
    else:
        verdict = f"⚡ Dono side unwinding chal rahi hai — Sharp move ke liye {pw_r['Strike']:.0f} / {cw_r['Strike']:.0f} watch karein"
        v_bdr = "#38bdf8"

    now_s = datetime.now(IST).strftime("%H:%M:%S IST")
    st.markdown(
        f'<div class="bar"><span><span class="pulse"></span>{asset_badge_html(idx_name, "India")} · {exp_lbl} · Spot <b>{spot:.2f}</b> · {now_s}</span>'
        f'<span style="color:{pcr_clr};font-weight:800">PCR {pcr:.2f} ({pcr_lbl})</span></div>'
        f'<div class="oi-alert" style="border-left-color:{v_bdr}">{verdict}</div>'
        f'<div class="g2-4">'
        f'<div class="cd"><div class="lb">Resistance (Call Wall)</div><div class="vl" style="color:#ff7b5f">{cw_r["Strike"]:.0f}</div>'
        f'<div class="sb">OI {fmt_lakh(cw_r["CE OI"])} · Chg <b style="color:{res_clr}">{fmt_lakh(res_chg, True)}</b><br><span style="color:{res_clr};font-weight:700">{res_state}</span></div></div>'
        f'<div class="cd"><div class="lb">Support (Put Wall)</div><div class="vl" style="color:#00d09c">{pw_r["Strike"]:.0f}</div>'
        f'<div class="sb">OI {fmt_lakh(pw_r["PE OI"])} · Chg <b style="color:{sup_clr}">{fmt_lakh(sup_chg, True)}</b><br><span style="color:{sup_clr};font-weight:700">{sup_state}</span></div></div>'
        f'<div class="cd"><div class="lb">Sabse Tez Resistance (+CE)</div><div class="vl-sm" style="color:#ff7b5f">{max_ce_add["Strike"]:.0f}</div>'
        f'<div class="sb">Fresh Call Writing: <b>{fmt_lakh(max_ce_add["CE Chg"], True)}</b></div></div>'
        f'<div class="cd"><div class="lb">Sabse Tez Support (+PE)</div><div class="vl-sm" style="color:#00d09c">{max_pe_add["Strike"]:.0f}</div>'
        f'<div class="sb">Fresh Put Writing: <b>{fmt_lakh(max_pe_add["PE Chg"], True)}</b></div></div></div>',
        unsafe_allow_html=True,
    )

    near_df = df_oi[(df_oi["Strike"] >= atm - 5 * step) & (df_oi["Strike"] <= atm + 5 * step)].copy()
    if not near_df.empty:
        rows_h = []
        for _, r in near_df.iterrows():
            stk = float(r["Strike"])
            co, cc = float(r["CE OI"]), float(r["CE Chg"])
            po, pc = float(r["PE OI"]), float(r["PE Chg"])
            is_atm = abs(stk - atm) < 1e-6
            if co > po * 1.25:
                st_b = '<span class="pill-str-r">Strong Res</span>' if cc >= 0 else '<span class="pill-wk-r">Weak Res</span>'
            elif po > co * 1.25:
                st_b = '<span class="pill-str-s">Strong Sup</span>' if pc >= 0 else '<span class="pill-wk-s">Weak Sup</span>'
            else:
                st_b = '<span class="pill-neu">Battle Zone</span>'
            cc_clr = "#ff7b5f" if cc >= 0 else "#facc15"
            pc_clr = "#00d09c" if pc >= 0 else "#facc15"
            tr_cls = ' class="oi-atm"' if is_atm else ""
            atm_tag = " ★" if is_atm else ""
            rows_h.append(
                f'<tr{tr_cls}>'
                f'<td><b>{stk:.0f}{atm_tag}</b></td>'
                f'<td>{fmt_lakh(co)} <span style="color:{cc_clr}">({fmt_lakh(cc, True)})</span></td>'
                f'<td>{fmt_lakh(po)} <span style="color:{pc_clr}">({fmt_lakh(pc, True)})</span></td>'
                f'<td>{st_b}</td></tr>'
            )
        st.markdown(
            '<div class="sec-h">Live S&R Strength (ATM ±5 Strikes)</div>'
            '<table class="oi-tbl"><thead><tr><th>Strike</th><th>Call OI (Chg)</th><th>Put OI (Chg)</th><th>S&R Status</th></tr></thead>'
            f'<tbody>{"".join(rows_h)}</tbody></table>',
            unsafe_allow_html=True,
        )

    sub = df_oi[(df_oi["Strike"] >= atm - 8 * step) & (df_oi["Strike"] <= atm + 8 * step)]
    if sub.empty:
        sub = df_oi

    f1 = go.Figure([
        go.Bar(name="Call OI", x=sub["Strike"], y=sub["CE OI"] / 1e5, marker_color="#eb5b3c"),
        go.Bar(name="Put OI", x=sub["Strike"], y=sub["PE OI"] / 1e5, marker_color="#00d09c"),
    ])
    f1.add_vline(x=spot, line_dash="dash", line_color="#f5b841")
    f1.update_layout(
        barmode="group",
        title=dict(text="Total Open Interest (Lakhs)", font=dict(size=11)),
        height=205,
        margin=dict(l=4, r=4, t=28, b=4),
        paper_bgcolor="#111827",
        plot_bgcolor="#111827",
        font=dict(color="#e2e8f0", size=9.5),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(f1, use_container_width=True, config={"displayModeBar": False})

    f2 = go.Figure([
        go.Bar(name="Call Chg", x=sub["Strike"], y=sub["CE Chg"] / 1e5, marker_color="#ff7b5f"),
        go.Bar(name="Put Chg", x=sub["Strike"], y=sub["PE Chg"] / 1e5, marker_color="#34d399"),
    ])
    f2.add_vline(x=spot, line_dash="dash", line_color="#f5b841")
    f2.add_hline(y=0, line_color="#475569", line_width=1)
    f2.update_layout(
        barmode="group",
        title=dict(text="Live OI Change / Δ OI (Lakhs)", font=dict(size=11)),
        height=200,
        margin=dict(l=4, r=4, t=28, b=4),
        paper_bgcolor="#111827",
        plot_bgcolor="#111827",
        font=dict(color="#e2e8f0", size=9.5),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(f2, use_container_width=True, config={"displayModeBar": False})

def render_oi():
    oi_names = list(UP_IDX.keys()) + list(GLOBAL_OI_PROXY.keys())
    oc1, oc2, oc3 = st.columns([1.4, 1.4, 0.45])
    with oc1:
        st.markdown('<span class="row-3oi"></span>', unsafe_allow_html=True)
        idx_name = st.selectbox(
            "OI Asset",
            oi_names,
            index=0,
            key="oi_idx_sel",
            format_func=lambda a: f"{ASSET_BADGES[a][0]} · {a}" if a in ASSET_BADGES else a,
            label_visibility="collapsed",
        )

    if idx_name in GLOBAL_OI_PROXY:
        yf_sym, step_sz = GLOBAL_OI_PROXY[idx_name]
        with oc2:
            st.selectbox("Mode", ["Live S&R + Pressure"], key=f"oi_mode_{idx_name}", label_visibility="collapsed")
        with oc3:
            if st.button("⟳", key="oi_ref_btn"):
                fetch.clear()
                safe_rerun_app()
        run_live_section(lambda: render_global_oi_proxy_live(idx_name, yf_sym, step_sz), 15)
        return

    if not UP_TOK:
        st.warning("Indian Index OI ke liye `UPSTOX_ANALYTICS_TOKEN` Secrets mein add karein (Gold/Silver/Crude/BTC bina token chalenge).")
        return

    ikey, step, yf_s = UP_IDX[idx_name]
    exps, exp_err = fetch_expiries(ikey)
    exp_opts = (exps if exps else []) + ["Custom YYYY-MM-DD"]
    with oc2:
        exp_opt = st.selectbox("Expiry", exp_opts, key=f"oi_exp_{idx_name}", label_visibility="collapsed")
    with oc3:
        if st.button("⟳", key="oi_ref_btn"):
            fetch_expiries.clear()
            fetch_oi.clear()
            safe_rerun_app()

    if exp_err and not exps:
        st.warning(f"Auto expiry load nahi hui ({exp_err}). Custom date daalein.")
    exp_val = st.text_input("Expiry Date (YYYY-MM-DD)", value="", key="oi_exp_dt").strip() if exp_opt == "Custom YYYY-MM-DD" else exp_opt
    if not exp_val:
        st.info("Expiry date (YYYY-MM-DD) enter karein.")
        st.stop()

    run_live_section(lambda: render_oi_live(idx_name, ikey, step, yf_s, exp_val), 5)

def render_journal_live():
    all_t = st.session_state["trades"]
    open_t = [t for t in all_t if t.get("status") == "OPEN"]
    closed_t = [t for t in all_t if t.get("status") != "OPEN"]

    spots = {}
    opt_chains = {}
    for t in open_t:
        asset = t.get("asset", "")
        sym = t.get("symbol", "")
        exp = t.get("expiry", "")
        if asset in UP_IDX and UP_TOK:
            cache_k = (asset, exp)
            if cache_k not in opt_chains:
                ikey = UP_IDX[asset][0]
                if not exp:
                    exps, _ = fetch_expiries(ikey)
                    exp = exps[0] if exps else ""
                if exp:
                    df_c, sp_c, _, err_c = fetch_oi(ikey, exp)
                    if not err_c and not df_c.empty:
                        opt_chains[cache_k] = df_c
                        if sp_c > 0:
                            spots[sym] = round(sp_c, 2)
        if sym and sym not in spots:
            df_tmp = fetch(sym, "2d", "5m")
            if not df_tmp.empty:
                spots[sym] = round(float(df_tmp["Close"].iloc[-1]), 2)

    live_net_sum = live_tax_sum = 0.0
    live_ltps = {}
    for t in open_t:
        asset = t.get("asset", "")
        exp = t.get("expiry", "")
        stk_v = t.get("strike_val", 0)
        df_c = opt_chains.get((asset, exp), pd.DataFrame())
        cur_ltp = get_strike_ltp(df_c, stk_v, t.get("side", "BUY CE")) if (stk_v and not df_c.empty) else 0.0
        live_ltps[t["id"]] = cur_ltp
        _, _, tx, nt = floating_pnl(t, spots.get(t["symbol"], t["entry"]), cur_ltp)
        live_tax_sum += tx
        live_net_sum += nt

    closed_net_sum = sum(float(t.get("net_pnl", t.get("pnl", 0))) for t in closed_t)
    closed_tax_sum = sum(float(t.get("tax_rs", 0)) for t in closed_t)
    total_net = round(closed_net_sum + live_net_sum, 2)
    total_tax = round(closed_tax_sum + live_tax_sum, 2)
    wins = sum(1 for t in closed_t if float(t.get("net_pnl", t.get("pnl", 0))) > 0)
    win_rate = (wins / len(closed_t) * 100) if closed_t else 0.0

    st.markdown(
        f'<div class="g2-4">'
        f'<div class="cd"><div class="lb">Total Net P&L (After 20% Tax)</div><div class="vl" style="color:{"#00d09c" if total_net >= 0 else "#ff7b5f"}">{fmt_rs(total_net)}</div><div class="sb">Closed: {fmt_rs(closed_net_sum)}</div></div>'
        f'<div class="cd"><div class="lb">Live Floating P&L</div><div class="vl" style="color:{"#00d09c" if live_net_sum >= 0 else "#ff7b5f"}">{fmt_rs(live_net_sum)}</div><div class="sb">Open Trades: {len(open_t)}</div></div>'
        f'<div class="cd"><div class="lb">Total Trades</div><div class="vl">{len(all_t)}</div><div class="sb">Exited: {len(closed_t)} · Win: {win_rate:.0f}%</div></div>'
        f'<div class="cd"><div class="lb">20% Tax Deducted</div><div class="vl" style="color:#f5b841">{fmt_rs(total_tax, signed=False)}</div><div class="sb">Target Ref: 1:1.5 – 1:2</div></div></div>',
        unsafe_allow_html=True,
    )

    st.markdown(f'<div class="sec-h">Open / Running Trades ({len(open_t)})</div>', unsafe_allow_html=True)
    if open_t:
        for lt in reversed(open_t):
            cur_sp = spots.get(lt["symbol"], lt["entry"])
            cur_ltp = live_ltps.get(lt["id"], 0.0)
            pts, g_pnl, tx_rs, n_pnl = floating_pnl(lt, cur_sp, cur_ltp)
            dur = live_duration(lt.get("entry_dt", ""))
            clr = "#00d09c" if n_pnl >= 0 else "#ff7b5f"
            tag_h = f'<span class="tag">{lt.get("setup", "")}</span>' if lt.get("setup") else ""
            if float(lt.get("entry_ltp") or 0) > 0 and cur_ltp > 0:
                px_line = f'LTP ₹{lt["entry_ltp"]:.2f} → Live ₹{cur_ltp:.2f} ({pts:+.2f} pts) · Lot {lt["lot"]}'
            else:
                px_line = f'Spot {lt["entry"]:.2f} → Live {cur_sp:.2f} ({pts:+.2f} pts) · Lot {lt["lot"]}'
            st.markdown(
                f'<div class="t-card">'
                f'<div class="t-top"><span class="t-title">#{lt["id"]} {asset_badge_html(lt["asset"])} · {lt.get("strike", lt["side"])}{tag_h}</span>'
                f'<span class="t-pnl" style="color:{clr}">{fmt_rs(n_pnl)}</span></div>'
                f'<div class="t-meta">{px_line}<br>'
                f'Gross {fmt_rs(g_pnl)} · Tax -{fmt_rs(tx_rs, signed=False)} · {lt["date"]} {lt["entry_time"]} · Dur {dur}</div></div>',
                unsafe_allow_html=True,
            )
            ec = st.columns(1)[0]
            with ec:
                st.markdown('<span class="btn-exit"></span>', unsafe_allow_html=True)
                if st.button(f"Exit #{lt['id']} ({fmt_rs(n_pnl)})", key=f"ex_{lt['id']}"):
                    exit_trade(lt["id"], cur_sp, cur_ltp)
                    st.toast(f"Exited #{lt['id']} @ {fmt_rs(n_pnl)}")
                    safe_rerun_app()
    else:
        st.caption("Abhi koi open trade nahi hai. Desk par Support/Resistance setup dekh kar entry lein.")

def render_journal():
    h1, h2 = st.columns([4.2, 0.7])
    with h1:
        st.markdown(f'<span class="row-hdr"></span><div class="bar"><span><span class="pulse"></span><b>Trade Dashboard</b> · {datetime.now(IST).strftime("%H:%M:%S IST")}</span><span>20% Tax</span></div>', unsafe_allow_html=True)
    with h2:
        if st.button("⟳", key="log_ref"):
            st.cache_data.clear()
            safe_rerun_app()

    has_open = any(t.get("status") == "OPEN" for t in st.session_state["trades"])
    ref_sec = 5 if has_open else 0
    run_live_section(render_journal_live, ref_sec)

    closed_t = [t for t in st.session_state["trades"] if t.get("status") != "OPEN"]
    with st.expander(f"📜 Trade History ({len(closed_t)} Exited)", expanded=False):
        if closed_t:
            dates_avail = sorted({t.get("date", "") for t in closed_t if t.get("date")}, reverse=True)
            fc1, fc2 = st.columns(2)
            with fc1:
                st.markdown('<span class="row-2"></span>', unsafe_allow_html=True)
                flt = st.selectbox("Index Filter", ["All", "NIFTY 50", "BANKNIFTY", "Other"], label_visibility="collapsed")
            with fc2:
                day_flt = st.selectbox("Date Filter", ["All Dates"] + dates_avail, label_visibility="collapsed")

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
                csv_rows = []
                for t in reversed(rows_t):
                    net_v = round(float(t.get("net_pnl", t.get("pnl", 0))), 2)
                    grs_v = round(float(t.get("gross_pnl", t.get("pnl", 0))), 2)
                    tax_v = round(float(t.get("tax_rs", 0)), 2)
                    clr = "#00d09c" if net_v >= 0 else "#ff7b5f"
                    tag_h = f'<span class="tag">{t.get("setup", "")}</span>' if t.get("setup") else ""
                    if float(t.get("entry_ltp") or 0) > 0:
                        px_h = f'LTP ₹{t["entry_ltp"]} → ₹{t.get("exit_ltp", "-")}'
                    else:
                        px_h = f'Spot {t["entry"]} → {t.get("exit", "-")}'
                    st.markdown(
                        f'<div class="t-card">'
                        f'<div class="t-top"><span class="t-title">#{t["id"]} {asset_badge_html(t["asset"])} · {t.get("strike", "SPOT")}{tag_h}</span>'
                        f'<span class="t-pnl" style="color:{clr}">{fmt_rs(net_v)}</span></div>'
                        f'<div class="t-meta">{t["date"]} · {t["entry_time"]} → {t["exit_time"]} ({t["duration"]}) · Lot {t["lot"]}<br>'
                        f'{px_h} · Gross {fmt_rs(grs_v)} · Tax {fmt_rs(tax_v, signed=False)} · {t["status"]}</div></div>',
                        unsafe_allow_html=True,
                    )
                    csv_rows.append({
                        "ID": t["id"], "Date": t["date"], "Entry": t["entry_time"], "Exit": t["exit_time"],
                        "Dur": t["duration"], "Asset": t["asset"], "Strike": t.get("strike", "SPOT"),
                        "Setup": t.get("setup", ""), "Lot": t["lot"],
                        "Entry LTP": t.get("entry_ltp", 0), "Exit LTP": t.get("exit_ltp", "-"),
                        "Spot": t["entry"], "Exit Spot": t.get("exit", "-"), "Status": t["status"],
                        "Gross": grs_v, "Tax 20%": tax_v, "Net PnL": net_v,
                    })
                buf = io.StringIO()
                w = csv.DictWriter(buf, fieldnames=list(csv_rows[0].keys()))
                w.writeheader()
                w.writerows(csv_rows)
                st.download_button("⬇️ Download CSV", buf.getvalue(), file_name="trade_history_net.csv", mime="text/csv")
            else:
                st.caption("Is filter mein koi trade nahi hai.")
        else:
            st.caption("Abhi history clean hai. Kal se jo bhi trade exit karoge wo yahan save hoga.")

pg = st.session_state["page"]
if pg == "Terminal":
    render_terminal()
elif pg == "OI Chart":
    render_oi()
else:
    render_journal()

# Fixed horizontal 3-tab bottom navigation bar
n1, n2, n3 = st.columns(3)
with n1:
    st.markdown('<span class="nav-pin"></span>', unsafe_allow_html=True)
    if st.button("⚡ Desk", type="primary" if pg == "Terminal" else "secondary", key="nav_desk"):
        st.session_state["page"] = "Terminal"
        st.rerun()
with n2:
    if st.button("📊 OI", type="primary" if pg == "OI Chart" else "secondary", key="nav_oi"):
        st.session_state["page"] = "OI Chart"
        st.rerun()
with n3:
    if st.button("📒 Log", type="primary" if pg == "Journal" else "secondary", key="nav_log"):
        st.session_state["page"] = "Journal"
        st.rerun()
 html
import io
import json
import os
import re
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
import streamlit.components.v1 as components
import yfinance as yf

st.set_page_config(page_title="Nikhil Scalp Pro", page_icon="⚡", layout="wide")
IST = timezone(timedelta(hours=5, minutes=30))
HISTORY_FILE = "trades_history.json"
TAX_RATE = 0.20
WIPE_UPTO_DATE = "2026-12-28"

DEFAULTS = {
    "page": "Terminal",
    "trades": [],
    "history_loaded": False,
    "gh_sha": None,
    "sel_folder": "India",
    "sel_pick": "NIFTY 50",
    "sel_tf": "5m",
    "sel_ref": "⚡ 5s",
    "sel_lot": 1,
    "sel_setup": "Support S/R",
}
for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v

if not isinstance(st.session_state["trades"], list):
    st.session_state["trades"] = []

# Note: NSE/BSE lot size broker contract file se verify karke update karein
LOT_SIZE = {
    "^NSEI": 65,
    "^NSEBANK": 30,
    "NIFTY_FIN_SERVICE.NS": 60,
    "NIFTY_MID_SELECT.NS": 120,
    "^BSESN": 20,
}
STEPS = {"^NSEI": 50, "^NSEBANK": 100, "NIFTY_FIN_SERVICE.NS": 50, "NIFTY_MID_SELECT.NS": 25, "^BSESN": 100}
TV_MAP = {
    "^NSEI": "NSE:NIFTY",
    "^NSEBANK": "NSE:BANKNIFTY",
    "NIFTY_FIN_SERVICE.NS": "NSE:CNXFINANCE",
    "NIFTY_MID_SELECT.NS": "NSE:NIFTY_MID_SELECT",
    "^BSESN": "BSE:SENSEX",
    "USDINR=X": "FX_IDC:USDINR",
    "GBPINR=X": "FX_IDC:GBPINR",
    "EURINR=X": "FX_IDC:EURINR",
    "JPYINR=X": "FX_IDC:JPYINR",
    "EURUSD=X": "FX:EURUSD",
    "GBPUSD=X": "FX:GBPUSD",
    "USDJPY=X": "FX:USDJPY",
    "AUDUSD=X": "FX:AUDUSD",
    "USDCAD=X": "FX:USDCAD",
    "GC=F": "OANDA:XAUUSD",
    "SI=F": "OANDA:XAGUSD",
    "CL=F": "TVC:USOIL",
    "BZ=F": "TVC:UKOIL",
    "NG=F": "NYMEX:NG1!",
    "HG=F": "COMEX:HG1!",
    "BTC-USD": "BINANCE:BTCUSDT",
    "ETH-USD": "BINANCE:ETHUSDT",
    "SOL-USD": "BINANCE:SOLUSDT",
    "BNB-USD": "BINANCE:BNBUSDT",
    "XRP-USD": "BINANCE:XRPUSDT",
    "DOGE-USD": "BINANCE:DOGEUSDT",
    "ADA-USD": "BINANCE:ADAUSDT",
}
UP_IDX = {
    "NIFTY 50": ("NSE_INDEX|Nifty 50", 50, "^NSEI"),
    "BANKNIFTY": ("NSE_INDEX|Nifty Bank", 100, "^NSEBANK"),
    "FINNIFTY": ("NSE_INDEX|Nifty Fin Service", 50, "NIFTY_FIN_SERVICE.NS"),
    "MIDCPNIFTY": ("NSE_INDEX|NIFTY MID SELECT", 25, "NIFTY_MID_SELECT.NS"),
    "SENSEX": ("BSE_INDEX|SENSEX", 100, "^BSESN"),
}
GLOBAL_OI_PROXY = {
    "Gold (XAU/USD)": ("GC=F", 10.0),
    "Silver (XAG/USD)": ("SI=F", 0.5),
    "WTI Crude Oil": ("CL=F", 1.0),
    "BTC/USD": ("BTC-USD", 500.0),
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
    "Indian Forex": {
        "USD/INR": "USDINR=X", "GBP/INR": "GBPINR=X", "EUR/INR": "EURINR=X",
        "JPY/INR": "JPYINR=X", "Custom INR FX": "",
    },
    "Forex": {
        "EUR/USD": "EURUSD=X", "GBP/USD": "GBPUSD=X", "USD/JPY": "USDJPY=X",
        "AUD/USD": "AUDUSD=X", "USD/CAD": "USDCAD=X", "Custom": "",
    },
    "Crypto": {
        "BTC/USD": "BTC-USD", "ETH/USD": "ETH-USD", "SOL/USD": "SOL-USD", "BNB/USD": "BNB-USD",
        "XRP/USD": "XRP-USD", "DOGE/USD": "DOGE-USD", "ADA/USD": "ADA-USD", "Custom": "",
    },
    "Oil / Gas / Metals": {
        "Gold": "GC=F", "Silver": "SI=F", "WTI Crude Oil": "CL=F",
        "Brent Crude": "BZ=F", "Natural Gas": "NG=F", "Copper": "HG=F", "Custom": "",
    },
}

VERIFIED_SOURCES = (
    "reuters", "bloomberg", "economic times", "moneycontrol", "livemint", "mint",
    "business standard", "cnbc", "financial express", "ndtv profit", "bq prime",
    "business today", "businessline", "pti", "yahoo finance", "marketwatch",
    "wall street journal", "wsj", "financial times", "coindesk", "cointelegraph",
    "fxstreet", "investing.com", "nse", "bse", "sebi", "barron's", "forbes",
)

NEWS_QUERIES = {
    "NIFTY 50": "Nifty 50 NSE India stock market",
    "BANKNIFTY": "Bank Nifty India banking stocks",
    "FINNIFTY": "FinNifty NSE India",
    "MIDCPNIFTY": "Nifty Midcap India stocks",
    "SENSEX": "BSE Sensex India stock market",
    "USD/INR": "USD INR rupee forex RBI India",
    "GBP/INR": "GBP INR rupee forex India",
    "EUR/INR": "EUR INR rupee forex India",
    "JPY/INR": "JPY INR rupee forex India",
    "BTC/USD": "Bitcoin BTC crypto market",
    "ETH/USD": "Ethereum ETH crypto market",
    "Gold": "Gold price MCX COMEX bullion",
    "Silver": "Silver price MCX COMEX",
    "WTI Crude Oil": "WTI crude oil prices",
    "Brent Crude": "Brent crude oil prices",
    "Natural Gas": "Natural gas prices MCX",
    "Copper": "Copper prices commodities",
}

ASSET_BADGES = {
    "NIFTY 50": ("N50", "#38bdf8"),
    "BANKNIFTY": ("BNK", "#a78bfa"),
    "FINNIFTY": ("FIN", "#34d399"),
    "MIDCPNIFTY": ("MID", "#f59e0b"),
    "SENSEX": ("BSX", "#f97316"),
    "RELIANCE": ("RIL", "#60a5fa"),
    "HDFCBANK": ("HDB", "#3b82f6"),
    "ICICIBANK": ("ICI", "#fb923c"),
    "SBIN": ("SBI", "#0ea5e9"),
    "INFY": ("INF", "#22d3ee"),
    "TCS": ("TCS", "#818cf8"),
    "AXISBANK": ("AXS", "#f472b6"),
    "KOTAKBANK": ("KTK", "#fb7185"),
    "USD/INR": ("₹$", "#00d09c"),
    "GBP/INR": ("₹£", "#38bdf8"),
    "EUR/INR": ("₹€", "#f5b841"),
    "JPY/INR": ("₹¥", "#c084fc"),
    "EUR/USD": ("€$", "#60a5fa"),
    "GBP/USD": ("£$", "#34d399"),
    "USD/JPY": ("$¥", "#f472b6"),
    "AUD/USD": ("A$", "#fbbf24"),
    "USD/CAD": ("C$", "#fb7185"),
    "BTC/USD": ("₿", "#f59e0b"),
    "ETH/USD": ("Ξ", "#818cf8"),
    "SOL/USD": ("◎", "#2dd4bf"),
    "BNB/USD": ("BNB", "#eab308"),
    "XRP/USD": ("XRP", "#38bdf8"),
    "DOGE/USD": ("Ð", "#facc15"),
    "ADA/USD": ("ADA", "#60a5fa"),
    "Gold": ("Au", "#facc15"),
    "Gold (XAU/USD)": ("Au", "#facc15"),
    "Silver": ("Ag", "#cbd5e1"),
    "Silver (XAG/USD)": ("Ag", "#cbd5e1"),
    "WTI Crude Oil": ("WTI", "#fb7b5f"),
    "Brent Crude": ("BRT", "#f97316"),
    "Natural Gas": ("GAS", "#38bdf8"),
    "Copper": ("Cu", "#d97706"),
}
FOLDER_ICONS = {
    "India": "🇮🇳",
    "Indian Forex": "₹",
    "Forex": "🌐",
    "Crypto": "₿",
    "Oil / Gas / Metals": "◆",
}
SETUP_TAGS = ["Support S/R", "Resistance S/R", "Pivot Level", "Fib 0.618", "Fib 0.500", "Breakout", "Candle"]

def asset_badge_html(name, folder="India"):
    code, clr = ASSET_BADGES.get(name, (FOLDER_ICONS.get(folder, "⚡"), "#94a3b8"))
    return (
        f'<span class="a-logo" style="border-color:{clr}55;color:{clr};background:{clr}18">{code}</span>'
        f'<b>{name}</b>'
    )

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

def safe_rerun_app():
    try:
        st.rerun(scope="app")
    except TypeError:
        st.rerun()

def gh_headers():
    return {"Authorization": f"Bearer {GH_TOKEN}", "Accept": "application/vnd.github+json"}

def save_history():
    trades = st.session_state["trades"]
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(trades, f, indent=2)
    except Exception:
        pass
    if not GH_TOKEN:
        return False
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
            return True
    except Exception:
        pass
    return False

def load_history():
    if st.session_state["history_loaded"]:
        return
    st.session_state["history_loaded"] = True
    data = []
    if GH_TOKEN:
        try:
            url = f"https://api.github.com/repos/{GH_REPO}/contents/{HISTORY_FILE}"
            r = requests.get(url, headers=gh_headers(), timeout=10)
            if r.status_code == 200:
                payload = r.json()
                st.session_state["gh_sha"] = payload.get("sha")
                raw = base64.b64decode(payload.get("content", "")).decode("utf-8")
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    data = parsed
        except Exception:
            pass
    elif os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                parsed = json.load(f)
            if isinstance(parsed, list):
                data = parsed
        except Exception:
            pass

    cleaned = [t for t in data if str(t.get("date", "")) > WIPE_UPTO_DATE]
    st.session_state["trades"] = cleaned
    if len(cleaned) != len(data):
        save_history()

load_history()

def get_bg_css():
    for fn in ("bg.jpg", "bg.jpeg", "bg.png", "bg.webp"):
        try:
            if os.path.exists(fn):
                ext = fn.split(".")[-1].replace("jpg", "jpeg")
                with open(fn, "rb") as f:
                    b64 = base64.b64encode(f.read()).decode()
                return (
                    f'.stApp{{background:linear-gradient(rgba(11,15,23,.84),rgba(11,15,23,.93)),'
                    f'url("data:image/{ext};base64,{b64}") center/cover fixed no-repeat!important}}'
                )
        except Exception:
            pass
    return ".stApp{background:#0b0f17!important}"

st.markdown(f"""<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@500;600;700;800&display=swap');
{get_bg_css()}
html, body, .stApp {{
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif !important;
  color: #f1f5f9 !important;
  font-variant-numeric: tabular-nums !important;
}}
.block-container {{
  padding: 0.25rem 0.45rem 4.6rem !important;
  max-width: 780px !important;
}}
header[data-testid="stHeader"],
footer,
#MainMenu,
[data-testid="stToolbar"],
[data-testid="stDecoration"],
[data-testid="stStatusWidget"] {{
  display: none !important;
}}
div[data-testid="stVerticalBlock"] {{
  gap: 0.28rem !important;
}}
div[data-testid="stPlotlyChart"] {{
  margin: 0 !important;
  overflow: hidden !important;
}}
div[data-testid="stSelectbox"] label {{
  display: none !important;
}}

/* Ultra-slim top select boxes */
div[data-testid="stSelectbox"] div[data-baseweb="select"] {{
  min-height: 24px !important;
}}
div[data-baseweb="select"] > div {{
  background: #131b2b !important;
  border: 1px solid #222e45 !important;
  border-radius: 7px !important;
  min-height: 24px !important;
  max-height: 24px !important;
  height: 24px !important;
  padding: 0 4px !important;
  font-size: 10.5px !important;
  font-weight: 600 !important;
  color: #e2e8f0 !important;
  line-height: 22px !important;
}}
div[data-baseweb="select"] > div > div {{
  padding: 0 2px !important;
  min-height: 22px !important;
  line-height: 22px !important;
}}
div[data-baseweb="select"] svg {{
  fill: #94a3b8 !important;
  width: 12px !important;
  height: 12px !important;
}}
div[data-testid="stTextInput"] input {{
  background: #131b2b !important;
  border: 1px solid #222e45 !important;
  border-radius: 7px !important;
  color: #f1f5f9 !important;
  font-size: 11px !important;
  min-height: 24px !important;
  height: 24px !important;
  padding: 0 6px !important;
}}

/* Hide CSS marker elements completely */
div[data-testid="stElementContainer"]:has(.row-2),
div[data-testid="stElementContainer"]:has(.row-3oi),
div[data-testid="stElementContainer"]:has(.row-4t),
div[data-testid="stElementContainer"]:has(.row-3e),
div[data-testid="stElementContainer"]:has(.row-hdr),
div[data-testid="stElementContainer"]:has(.nav-pin),
div[data-testid="stElementContainer"]:has(.btn-ce),
div[data-testid="stElementContainer"]:has(.btn-pe),
div[data-testid="stElementContainer"]:has(.btn-exit),
div[data-testid="element-container"]:has(.row-2),
div[data-testid="element-container"]:has(.row-3oi),
div[data-testid="element-container"]:has(.row-4t),
div[data-testid="element-container"]:has(.row-3e),
div[data-testid="element-container"]:has(.row-hdr),
div[data-testid="element-container"]:has(.nav-pin),
div[data-testid="element-container"]:has(.btn-ce),
div[data-testid="element-container"]:has(.btn-pe),
div[data-testid="element-container"]:has(.btn-exit) {{
  display: none !important;
  margin: 0 !important;
  padding: 0 !important;
}}
.row-nhdr {{
  display: none !important;
}}

/* Force true horizontal rows on mobile */
div[data-testid="stHorizontalBlock"]:has(.row-2),
div[data-testid="stHorizontalBlock"]:has(.row-3oi),
div[data-testid="stHorizontalBlock"]:has(.row-4t),
div[data-testid="stHorizontalBlock"]:has(.row-hdr),
div[data-testid="stHorizontalBlock"]:has(.row-nhdr) {{
  display: flex !important;
  flex-direction: row !important;
  flex-wrap: nowrap !important;
  align-items: center !important;
  gap: 5px !important;
  margin: 0 !important;
}}
div[data-testid="stHorizontalBlock"]:has(.row-3e) {{
  display: flex !important;
  flex-direction: row !important;
  flex-wrap: nowrap !important;
  align-items: center !important;
  gap: 5px !important;
  margin-top: 4px !important;
  margin-bottom: 4px !important;
}}
div[data-testid="stHorizontalBlock"]:has(.row-2) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(.row-2) > div[data-testid="column"] {{
  flex: 1 1 0 !important;
  min-width: 0 !important;
  width: auto !important;
  padding: 0 !important;
}}
div[data-testid="stHorizontalBlock"]:has(.row-3oi) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(.row-3oi) > div[data-testid="column"],
div[data-testid="stHorizontalBlock"]:has(.row-4t) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(.row-4t) > div[data-testid="column"],
div[data-testid="stHorizontalBlock"]:has(.row-3e) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(.row-3e) > div[data-testid="column"],
div[data-testid="stHorizontalBlock"]:has(.row-hdr) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(.row-hdr) > div[data-testid="column"],
div[data-testid="stHorizontalBlock"]:has(.row-nhdr) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(.row-nhdr) > div[data-testid="column"] {{
  min-width: 0 !important;
  width: auto !important;
  padding: 0 !important;
}}
div[data-testid="stHorizontalBlock"]:has(.row-3oi) > div:nth-child(1) {{ flex: 0 0 43% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-3oi) > div:nth-child(2) {{ flex: 0 0 43% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-3oi) > div:nth-child(3) {{ flex: 1 1 0 !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-3oi) div.stButton > button {{
  min-height: 24px !important;
  height: 24px !important;
  padding: 0 4px !important;
  font-size: 11px !important;
  border-radius: 7px !important;
}}

div[data-testid="stHorizontalBlock"]:has(.row-4t) > div:nth-child(1) {{ flex: 0 0 18% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-4t) > div:nth-child(2) {{ flex: 0 0 24% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-4t) > div:nth-child(3) {{ flex: 0 0 44% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-4t) > div:nth-child(4) {{ flex: 1 1 0 !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-4t) div.stButton > button,
div[data-testid="stHorizontalBlock"]:has(.row-nhdr) div.stButton > button {{
  min-height: 24px !important;
  height: 24px !important;
  padding: 0 4px !important;
  font-size: 11px !important;
  border-radius: 7px !important;
}}
div[data-testid="stHorizontalBlock"]:has(.row-nhdr) > div:nth-child(1) {{ flex: 0 0 86% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-nhdr) > div:nth-child(2) {{ flex: 1 1 0 !important; }}

div[data-testid="stHorizontalBlock"]:has(.row-3e) > div:nth-child(1) {{ flex: 0 0 41% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-3e) > div:nth-child(2) {{ flex: 0 0 41% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-3e) > div:nth-child(3) {{ flex: 1 1 0 !important; }}

div[data-testid="stHorizontalBlock"]:has(.row-hdr) > div:nth-child(1) {{ flex: 0 0 86% !important; }}
div[data-testid="stHorizontalBlock"]:has(.row-hdr) > div:nth-child(2) {{ flex: 1 1 0 !important; }}

/* Verified News Cards */
.vnews-hdr {{
  font-size: 10px;
  font-weight: 800;
  color: #00d09c;
  letter-spacing: 0.3px;
  text-transform: uppercase;
  padding: 2px 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}}
.vnews-wrap {{
  display: flex;
  flex-direction: row;
  gap: 6px;
  overflow-x: auto;
  scroll-snap-type: x mandatory;
  -webkit-overflow-scrolling: touch;
  padding-bottom: 3px;
  margin-bottom: 2px;
}}
.vnews-wrap::-webkit-scrollbar {{
  height: 3px;
}}
.vnews-wrap::-webkit-scrollbar-thumb {{
  background: #26334d;
  border-radius: 4px;
}}
.vnews-card {{
  flex: 0 0 84%;
  max-width: 320px;
  scroll-snap-align: start;
  background: #111827;
  border: 1px solid #1f2937;
  border-left: 3px solid #00d09c;
  border-radius: 9px;
  padding: 6px 8px;
}}
.vnews-top {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 6px;
  margin-bottom: 2px;
}}
.vnews-src {{
  font-size: 9px;
  font-weight: 800;
  color: #00d09c;
  background: rgba(0, 208, 156, 0.12);
  border: 1px solid rgba(0, 208, 156, 0.35);
  border-radius: 5px;
  padding: 0 5px;
}}
.vnews-time {{
  font-size: 9px;
  color: #64748b;
  font-weight: 600;
}}
.vnews-title {{
  font-size: 11.5px;
  font-weight: 700;
  color: #f8fafc;
  line-height: 1.25;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}}
.vnews-title a {{
  color: #f8fafc !important;
  text-decoration: none !important;
}}
.vnews-desc {{
  font-size: 10px;
  color: #94a3b8;
  line-height: 1.25;
  margin-top: 2px;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}}

/* OI S&R Status Banner & Compact Table */
.oi-alert {{
  background: #111827;
  border: 1px solid #26334d;
  border-left: 3px solid #f5b841;
  border-radius: 9px;
  padding: 6px 9px;
  font-size: 11px;
  font-weight: 700;
  color: #f8fafc;
  line-height: 1.3;
  margin: 3px 0;
}}
.oi-tbl {{
  width: 100%;
  border-collapse: collapse;
  font-size: 10px;
  background: #111827;
  border: 1px solid #1f2937;
  border-radius: 10px;
  overflow: hidden;
  margin-top: 3px;
}}
.oi-tbl th {{
  background: #182235;
  color: #94a3b8;
  font-weight: 800;
  padding: 5px 4px;
  text-align: center;
  border-bottom: 1px solid #26334d;
}}
.oi-tbl td {{
  padding: 5px 4px;
  text-align: center;
  border-bottom: 1px solid #1a2234;
  color: #e2e8f0;
  font-weight: 600;
}}
.oi-atm {{
  background: rgba(245, 184, 65, 0.14) !important;
}}
.pill-str-r {{ background: rgba(235, 91, 60, 0.2); color: #ff7b5f; padding: 1px 5px; border-radius: 5px; font-weight: 800; font-size: 9px; }}
.pill-wk-r {{ background: rgba(245, 184, 65, 0.18); color: #facc15; padding: 1px 5px; border-radius: 5px; font-weight: 800; font-size: 9px; }}
.pill-str-s {{ background: rgba(0, 208, 156, 0.2); color: #00d09c; padding: 1px 5px; border-radius: 5px; font-weight: 800; font-size: 9px; }}
.pill-wk-s {{ background: rgba(245, 184, 65, 0.18); color: #facc15; padding: 1px 5px; border-radius: 5px; font-weight: 800; font-size: 9px; }}
.pill-neu {{ background: #1e293b; color: #94a3b8; padding: 1px 5px; border-radius: 5px; font-weight: 700; font-size: 9px; }}

/* Fixed native-style bottom navigation bar */
div[data-testid="stHorizontalBlock"]:has(.nav-pin) {{
  position: fixed !important;
  bottom: 0 !important;
  left: 0 !important;
  right: 0 !important;
  z-index: 9999 !important;
  background: rgba(11, 15, 23, 0.96) !important;
  backdrop-filter: blur(18px) !important;
  -webkit-backdrop-filter: blur(18px) !important;
  border-top: 1px solid #1f2937 !important;
  padding: 6px 10px calc(7px + env(safe-area-inset-bottom)) !important;
  margin: 0 !important;
  display: flex !important;
  flex-direction: row !important;
  flex-wrap: nowrap !important;
  align-items: center !important;
  gap: 7px !important;
}}
div[data-testid="stHorizontalBlock"]:has(.nav-pin) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(.nav-pin) > div[data-testid="column"] {{
  flex: 1 1 0 !important;
  min-width: 0 !important;
  width: auto !important;
  padding: 0 !important;
}}
div[data-testid="stHorizontalBlock"]:has(.nav-pin) div.stButton > button {{
  width: 100% !important;
  min-height: 38px !important;
  border-radius: 10px !important;
  font-size: 12px !important;
  font-weight: 700 !important;
  letter-spacing: 0.2px !important;
  padding: 4px 4px !important;
  white-space: nowrap !important;
}}
div[data-testid="stHorizontalBlock"]:has(.nav-pin) div.stButton > button[kind="primary"] {{
  background: rgba(0, 208, 156, 0.16) !important;
  border: 1px solid rgba(0, 208, 156, 0.55) !important;
  color: #00d09c !important;
}}
div[data-testid="stHorizontalBlock"]:has(.nav-pin) div.stButton > button[kind="secondary"] {{
  background: transparent !important;
  border: 1px solid transparent !important;
  color: #94a3b8 !important;
}}

/* General & Action Buttons */
div.stButton > button,
div.stDownloadButton > button {{
  width: 100% !important;
  border-radius: 9px !important;
  background: #131b2b !important;
  border: 1px solid #26334d !important;
  color: #e2e8f0 !important;
  font-size: 11.5px !important;
  font-weight: 700 !important;
  min-height: 33px !important;
  padding: 3px 5px !important;
  white-space: nowrap !important;
  transition: transform 0.08s ease, border-color 0.15s ease !important;
}}
div.stButton > button:active {{
  transform: scale(0.98) !important;
}}
div[data-testid="stColumn"]:has(.btn-ce) div.stButton > button {{
  background: rgba(0, 208, 156, 0.14) !important;
  border: 1px solid rgba(0, 208, 156, 0.55) !important;
  color: #00d09c !important;
}}
div[data-testid="stColumn"]:has(.btn-pe) div.stButton > button {{
  background: rgba(235, 91, 60, 0.14) !important;
  border: 1px solid rgba(235, 91, 60, 0.55) !important;
  color: #ff7b5f !important;
}}
div[data-testid="stColumn"]:has(.btn-exit) div.stButton > button {{
  background: rgba(235, 91, 60, 0.18) !important;
  border: 1px solid rgba(235, 91, 60, 0.65) !important;
  color: #ff947d !important;
}}

/* Top Bar & Cards */
.bar {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 10.5px;
  color: #cbd5e1;
  background: #111827;
  border: 1px solid #1f2937;
  border-radius: 9px;
  padding: 5px 9px;
  margin-top: 2px;
}}
.a-logo {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 22px;
  height: 16px;
  padding: 0 4px;
  margin-right: 4px;
  border-radius: 5px;
  border: 1px solid #334155;
  font-size: 9px;
  font-weight: 800;
  letter-spacing: 0.3px;
  vertical-align: middle;
}}
.bar a {{
  color: #60a5fa;
  text-decoration: none;
  font-weight: 700;
  white-space: nowrap;
}}
.mkt-live {{
  color: #00d09c;
  font-weight: 700;
  font-size: 9px;
  background: rgba(0, 208, 156, 0.12);
  padding: 1px 5px;
  border-radius: 5px;
  margin-left: 4px;
}}
.mkt-off {{
  color: #94a3b8;
  font-weight: 700;
  font-size: 9px;
  background: rgba(148, 163, 184, 0.12);
  padding: 1px 5px;
  border-radius: 5px;
  margin-left: 4px;
}}
.pulse {{
  display: inline-block;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #00d09c;
  margin-right: 4px;
  box-shadow: 0 0 8px #00d09c;
  animation: pl 1.6s infinite;
}}
@keyframes pl {{
  0% {{ opacity: 1; transform: scale(1); }}
  50% {{ opacity: 0.35; transform: scale(0.8); }}
  100% {{ opacity: 1; transform: scale(1); }}
}}
.pct-hdr {{
  font-size: 9.5px;
  font-weight: 700;
  color: #cbd5e1;
  background: #0d1321;
  border: 1px solid #1f2937;
  border-bottom: none;
  border-radius: 8px 8px 0 0;
  padding: 4px 8px;
  margin-top: 4px;
  display: flex;
  justify-content: space-between;
  align-items: center;
}}
.g2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 5px; margin-top: 3px; margin-bottom: 4px; }}
.g2-4 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 5px; margin-top: 3px; margin-bottom: 4px; }}
.g3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 5px; margin-top: 3px; }}
.g5 {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 4px; margin-top: 3px; }}
.cd {{
  background: #111827;
  border: 1px solid #1f2937;
  border-radius: 10px;
  padding: 6px 9px;
}}
.lb {{
  font-size: 9.5px;
  color: #94a3b8;
  font-weight: 700;
  letter-spacing: 0.35px;
  text-transform: uppercase;
}}
.vl {{
  font-size: 16.5px;
  font-weight: 800;
  color: #f8fafc;
  line-height: 1.18;
  margin-top: 1px;
  letter-spacing: -0.2px;
}}
.vl-sm {{
  font-size: 13.5px;
  font-weight: 800;
  line-height: 1.2;
  margin-top: 1px;
}}
.sb {{
  font-size: 10px;
  color: #94a3b8;
  margin-top: 2px;
  line-height: 1.2;
}}
.b-buy {{
  display: inline-block;
  color: #042f2e;
  background: #00d09c;
  border-radius: 6px;
  padding: 1px 7px;
  font-size: 10.5px;
  font-weight: 800;
}}
.b-sell {{
  display: inline-block;
  color: #450a0a;
  background: #ff7b5f;
  border-radius: 6px;
  padding: 1px 7px;
  font-size: 10.5px;
  font-weight: 800;
}}
.b-wait {{
  display: inline-block;
  color: #422006;
  background: #f5b841;
  border-radius: 6px;
  padding: 1px 7px;
  font-size: 10.5px;
  font-weight: 800;
}}
.lv {{
  border-radius: 8px;
  padding: 4px 2px;
  text-align: center;
  font-size: 10.5px;
  font-weight: 700;
  line-height: 1.2;
  border: 1px solid transparent;
}}
.lr {{ background: rgba(235, 91, 60, 0.14); color: #ff947d; border-color: rgba(235, 91, 60, 0.25); }}
.lp {{ background: rgba(245, 184, 65, 0.14); color: #facc15; border-color: rgba(245, 184, 65, 0.28); margin-top: 3px; }}
.ls {{ background: rgba(0, 208, 156, 0.13); color: #5eead4; border-color: rgba(0, 208, 156, 0.24); }}
.lf {{ background: rgba(96, 165, 250, 0.13); color: #93c5fd; border-color: rgba(96, 165, 250, 0.24); }}
.lf-hit {{ background: rgba(245, 184, 65, 0.22); color: #fde047; border-color: rgba(245, 184, 65, 0.55); }}
.sec-h {{
  font-size: 10px;
  font-weight: 800;
  color: #cbd5e1;
  margin: 4px 0 2px 2px;
  letter-spacing: 0.35px;
  text-transform: uppercase;
}}
.t-card {{
  background: #111827;
  border: 1px solid #1f2937;
  border-radius: 11px;
  padding: 7px 9px;
  margin-bottom: 4px;
}}
.t-top {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}}
.t-title {{
  font-size: 12.5px;
  font-weight: 800;
  color: #f1f5f9;
}}
.t-pnl {{
  font-size: 13.5px;
  font-weight: 800;
  white-space: nowrap;
}}
.t-meta {{
  font-size: 10.5px;
  color: #94a3b8;
  margin-top: 2px;
  line-height: 1.25;
}}
.tag {{
  display: inline-block;
  font-size: 9px;
  font-weight: 700;
  padding: 1px 5px;
  border-radius: 5px;
  background: #1e293b;
  color: #cbd5e1;
  margin-left: 4px;
}}
div[data-testid="stExpander"] {{
  background: #111827 !important;
  border: 1px solid #1f2937 !important;
  border-radius: 11px !important;
}}
div[data-testid="stExpander"] summary {{
  font-size: 12px !important;
  font-weight: 700 !important;
  color: #e2e8f0 !important;
}}

/* Laptop & Desktop wide responsive scaling (never breaks mobile) */
@media (min-width: 768px) {{
  .block-container {{
    max-width: 1180px !important;
    padding: 0.6rem 1.2rem 5.0rem !important;
  }}
  .g2-4 {{
    grid-template-columns: repeat(4, 1fr) !important;
    gap: 8px !important;
  }}
  .vnews-card {{
    flex: 1 1 0 !important;
    min-width: 210px !important;
    max-width: none !important;
  }}
  div[data-testid="stHorizontalBlock"]:has(.nav-pin) {{
    max-width: 480px !important;
    left: 50% !important;
    right: auto !important;
    transform: translateX(-50%) !important;
    bottom: 10px !important;
    border-radius: 14px !important;
    border: 1px solid #26334d !important;
    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.55) !important;
    padding: 6px 8px !important;
  }}
}}
</style>""", unsafe_allow_html=True)

def fp(v, sym):
    if v is None or (isinstance(v, float) and (np.isnan(v) or np.isinf(v))):
        return "N/A"
    if sym in ("EURUSD=X", "GBPUSD=X", "AUDUSD=X", "USDCAD=X", "XRP-USD", "DOGE-USD", "ADA-USD"):
        return f"{v:.4f}"
    if sym in ("USDJPY=X", "USDINR=X", "GBPINR=X", "EURINR=X", "JPYINR=X"):
        return f"{v:.3f}"
    return f"{v:.2f}"

def calc_tax_net(gross_pnl):
    gross = round(float(gross_pnl), 2)
    if abs(gross) < 0.01:
        gross = 0.0
    tax = round(gross * TAX_RATE, 2) if gross > 0 else 0.0
    if abs(tax) < 0.01:
        tax = 0.0
    net = round(gross - tax, 2)
    if abs(net) < 0.01:
        net = 0.0
    return gross, tax, net

def fmt_rs(v, signed=True):
    val = round(float(v), 2)
    if abs(val) < 0.01:
        val = 0.0
    if signed:
        return f"₹{val:+,.2f}" if val != 0 else "₹0.00"
    return f"₹{abs(val):,.2f}"

def fmt_lakh(v, signed=False):
    val = float(v) / 1e5
    if signed:
        return f"{val:+.2f}L"
    return f"{val:.2f}L"

def is_india_market_open():
    now = datetime.now(IST)
    if now.weekday() >= 5:
        return False
    mins = now.hour * 60 + now.minute
    return (9 * 60 + 15) <= mins <= (15 * 60 + 30)

def pick_strike(sym, spot, side):
    if sym not in STEPS or not spot:
        return "SPOT"
    step = STEPS[sym]
    atm = int(round(float(spot) / step) * step)
    return f"{atm} PE" if side == "BUY PE" else f"{atm} CE"

@st.cache_data(ttl=2)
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

def _is_verified_source(src_name):
    sl = (src_name or "").strip().lower()
    if not sl:
        return False
    return any(v in sl for v in VERIFIED_SOURCES)

def _clean_html(txt):
    if not txt:
        return ""
    s = html.unescape(re.sub(r"<[^>]+>", " ", str(txt)))
    s = re.sub(r"\s+", " ", s).strip()
    return s[:130] + ("..." if len(s) > 130 else "")

@st.cache_data(ttl=55)
def fetch_verified_news(folder, pick, symbol):
    items = []
    seen = set()

    try:
        raw_news = yf.Ticker(symbol).news or []
        for n in raw_news:
            content = n.get("content") or n
            title = (content.get("title") or n.get("title") or "").strip()
            src = ((content.get("provider") or {}).get("displayName") or n.get("publisher") or "").strip()
            desc = _clean_html(content.get("summary") or content.get("description") or "")
            link = ((content.get("canonicalUrl") or {}).get("url") or content.get("url") or n.get("link") or "").strip()
            pub = str(content.get("pubDate") or "")[:16].replace("T", " ")
            if not title or title in seen or not _is_verified_source(src):
                continue
            seen.add(title)
            items.append({"src": src, "title": title, "desc": desc, "link": link, "time": pub or "Live"})
            if len(items) >= 5:
                return items[:5]
    except Exception:
        pass

    queries = [NEWS_QUERIES.get(pick) or (f"{pick} stock market India" if folder == "India" else f"{pick} market news")]
    if folder == "India":
        queries.append("NSE BSE Nifty India stock market")
    elif folder == "Indian Forex":
        queries.append("USD INR RBI forex India")
    elif folder == "Crypto":
        queries.append("Bitcoin Ethereum crypto market")
    else:
        queries.append("Gold Crude Oil Forex market")

    hl = "en-IN&gl=IN&ceid=IN:en" if folder in ("India", "Indian Forex") else "en-US&gl=US&ceid=US:en"
    for q in queries:
        if len(items) >= 5:
            break
        try:
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote_plus(q)}&hl={hl}"
            r = requests.get(url, timeout=8)
            if r.status_code != 200:
                continue
            root = ET.fromstring(r.text)
            for node in root.findall(".//item")[:25]:
                raw_title = (node.findtext("title") or "").strip()
                src_el = node.find("source")
                src = (src_el.text or "").strip() if src_el is not None else ""
                if not src and " - " in raw_title:
                    src = raw_title.rsplit(" - ", 1)[-1].strip()
                if not _is_verified_source(src):
                    continue
                title = re.sub(r"\s+-\s+[^-]+$", "", raw_title).strip()
                if not title or title in seen:
                    continue
                link = (node.findtext("link") or "").strip()
                desc = _clean_html(node.findtext("description") or "")
                if desc.lower().startswith(title.lower()[:30]):
                    desc = f"Verified report from {src} covering {pick} market movement."
                pub_raw = (node.findtext("pubDate") or "").strip()
                pub_lbl = " ".join(pub_raw.split()[:4]) if pub_raw else "Live"
                seen.add(title)
                items.append({"src": src, "title": title, "desc": desc, "link": link, "time": pub_lbl})
                if len(items) >= 5:
                    break
        except Exception:
            continue

    return items[:5]

@st.cache_data(ttl=300)
def fetch_expiries(ikey):
    if not UP_TOK:
        return [], "Token missing"
    hdr = {"Accept": "application/json", "Authorization": f"Bearer {UP_TOK}"}
    try:
        r = requests.get(
            "https://api.upstox.com/v2/option/contract",
            params={"instrument_key": ikey},
            headers=hdr,
            timeout=10,
        )
        if r.status_code != 200:
            return [], f"Upstox Error {r.status_code}"
        raw = r.json().get("data") or []
        today_s = datetime.now(IST).strftime("%Y-%m-%d")
        exps = sorted({str(x.get("expiry") or "")[:10] for x in raw if x.get("expiry")})
        upcoming = [e for e in exps if e >= today_s]
        return (upcoming if upcoming else exps)[:8], ""
    except Exception as e:
        return [], f"Expiry fetch error: {e}"

@st.cache_data(ttl=2)
def fetch_oi(ikey, exp_date):
    if not UP_TOK:
        return pd.DataFrame(), 0.0, "", "Token missing"
    hdr = {"Accept": "application/json", "Authorization": f"Bearer {UP_TOK}"}
    try:
        r = requests.get(
            "https://api.upstox.com/v2/option/chain",
            params={"instrument_key": ikey, "expiry_date": exp_date},
            headers=hdr,
            timeout=8,
        )
        if r.status_code != 200:
            return pd.DataFrame(), 0.0, "", f"Upstox Error {r.status_code}"
        raw = r.json().get("data") or []
        if not raw:
            return pd.DataFrame(), 0.0, "", f"Expiry {exp_date} ka option chain khaali hai."
        spot = float(raw[0].get("underlying_spot_price") or 0)
        exp_lbl = str(raw[0].get("expiry") or exp_date)
        recs = []
        for x in raw:
            cm = (x.get("call_options") or {}).get("market_data") or {}
            pm = (x.get("put_options") or {}).get("market_data") or {}
            co = float(cm.get("oi") or 0)
            cp = float(cm.get("prev_oi") or 0)
            po = float(pm.get("oi") or 0)
            pp = float(pm.get("prev_oi") or 0)
            recs.append({
                "Strike": float(x["strike_price"]),
                "CE OI": co,
                "CE Chg": co - cp,
                "CE LTP": float(cm.get("ltp") or 0),
                "PE LTP": float(pm.get("ltp") or 0),
                "PE Chg": po - pp,
                "PE OI": po,
            })
        return pd.DataFrame(recs).sort_values("Strike").reset_index(drop=True), spot, exp_lbl, ""
    except Exception as e:
        return pd.DataFrame(), 0.0, "", f"Connection Error: {e}"

def get_upstox_live_bundle(pick):
    if not UP_TOK or pick not in UP_IDX:
        return 0.0, pd.DataFrame(), ""
    ikey, _, _ = UP_IDX[pick]
    exps, _ = fetch_expiries(ikey)
    if not exps:
        return 0.0, pd.DataFrame(), ""
    df_oi, spot, exp_lbl, err = fetch_oi(ikey, exps[0])
    if err or df_oi.empty:
        return 0.0, pd.DataFrame(), ""
    return spot, df_oi, exp_lbl

def get_strike_ltp(df_oi, strike_val, side):
    if df_oi.empty or not strike_val:
        return 0.0
    col = "CE LTP" if side == "BUY CE" else "PE LTP"
    if col not in df_oi.columns:
        return 0.0
    row = df_oi[df_oi["Strike"] == float(strike_val)]
    if row.empty:
        return 0.0
    return round(float(row[col].iloc[0]), 2)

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

    o1, h1, l1, c1 = float(o.iloc[-1]), float(h.iloc[-1]), float(l.iloc[-1]), float(c.iloc[-1])
    o0, c0 = float(o.iloc[-2]), float(c.iloc[-2])
    body = abs(c1 - o1)
    rng = max(h1 - l1, 1e-6)
    up_wick = h1 - max(o1, c1)
    dn_wick = min(o1, c1) - l1

    if c0 < o0 and c1 > o1 and c1 >= o0 and o1 <= c0:
        candle, c_bias = "Bullish Engulfing ↑", "BULL"
    elif c0 > o0 and c1 < o1 and c1 <= o0 and o1 >= c0:
        candle, c_bias = "Bearish Engulfing ↓", "BEAR"
    elif c1 > o1 and dn_wick >= body * 1.3 and dn_wick / rng >= 0.45:
        candle, c_bias = "Bullish Hammer ↑", "BULL"
    elif c1 < o1 and up_wick >= body * 1.3 and up_wick / rng >= 0.45:
        candle, c_bias = "Bearish Shooting Star ↓", "BEAR"
    elif c1 > o1 and body / rng >= 0.55:
        candle, c_bias = "Strong Green ↑", "BULL"
    elif c1 < o1 and body / rng >= 0.55:
        candle, c_bias = "Strong Red ↓", "BEAR"
    else:
        candle, c_bias = "Indecision / Doji", "NEUTRAL"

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

def floating_pnl(trade, cur_spot, cur_opt_ltp=0.0):
    lot_qty = LOT_SIZE.get(trade.get("symbol", ""), 1) * int(trade.get("lot", 1))
    entry_ltp = float(trade.get("entry_ltp") or 0)

    if entry_ltp > 0 and cur_opt_ltp > 0:
        pts = round(float(cur_opt_ltp) - entry_ltp, 2)
        if abs(pts) < 0.01:
            pts = 0.0
        gross, tax, net = calc_tax_net(pts * lot_qty)
        return pts, gross, tax, net

    entry = round(float(trade.get("entry") or 0), 2)
    live = round(float(cur_spot or entry), 2)
    if entry <= 0:
        return 0.0, 0.0, 0.0, 0.0
    side = trade.get("side", "BUY CE")
    pts = round((live - entry) if side == "BUY CE" else (entry - live), 2)
    if abs(pts) < 0.01:
        pts = 0.0
    delta_proxy = 0.50 if trade.get("symbol") in LOT_SIZE else 1.0
    gross, tax, net = calc_tax_net(pts * lot_qty * delta_proxy)
    return pts, gross, tax, net

def create_trade(asset_name, sym, side, spot_price, lot_cnt=1, setup_tag="Support S/R", opt_ltp=0.0, strike_val=0, expiry_str=""):
    now_dt = datetime.now(IST)
    entry_px = round(float(spot_price), 2)
    strike = pick_strike(sym, entry_px, side)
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
        "strike_val": int(strike_val) if strike_val else 0,
        "expiry": expiry_str,
        "side": side,
        "lot": int(lot_cnt),
        "setup": setup_tag,
        "entry": entry_px,
        "entry_ltp": round(float(opt_ltp), 2) if opt_ltp else 0.0,
        "exit": "-",
        "exit_ltp": "-",
        "status": "OPEN",
        "gross_pnl": 0.0,
        "tax_rs": 0.0,
        "net_pnl": 0.0,
    }
    st.session_state["trades"].append(trade)
    save_history()

def exit_trade(tid, cur_spot, cur_opt_ltp=0.0):
    now_dt = datetime.now(IST)
    for t in st.session_state["trades"]:
        if t["id"] == tid and t["status"] == "OPEN":
            live_px = round(float(cur_spot), 2) if cur_spot else t["entry"]
            _, gross, tax, net = floating_pnl(t, live_px, cur_opt_ltp)
            t["exit_time"] = now_dt.strftime("%H:%M:%S")
            t["exit"] = live_px
            if cur_opt_ltp > 0:
                t["exit_ltp"] = round(float(cur_opt_ltp), 2)
            t["duration"] = live_duration(t.get("entry_dt", ""))
            t["status"] = "EXITED"
            t["gross_pnl"] = gross
            t["tax_rs"] = tax
            t["net_pnl"] = net
            save_history()
            break

def run_live_section(fn, ref_sec):
    if hasattr(st, "fragment") and ref_sec > 0:
        st.fragment(run_every=f"{ref_sec}s")(fn)()
    else:
        fn()

def _verified_news_body(folder, pick, symbol):
    nh1, nh2 = st.columns([5.2, 0.9])
    with nh1:
        now_t = datetime.now(IST).strftime("%H:%M:%S")
        st.markdown(
            f'<span class="row-nhdr"></span>'
            f'<div class="vnews-hdr">✓ Verified News ({html.escape(pick)}) · Swipe 5 · Auto 1m · {now_t}</div>',
            unsafe_allow_html=True,
        )
    with nh2:
        if st.button("⟳", key="news_ref_btn", help="News refresh karein"):
            fetch_verified_news.clear()
            safe_rerun_app()

    items = fetch_verified_news(folder, pick, symbol)
    if not items:
        st.caption("Verified sources se abhi koi naya update nahi aaya.")
        return

    cards = []
    for n in items[:5]:
        src_e = html.escape(n["src"])
        tm_e = html.escape(n["time"])
        tt_e = html.escape(n["title"])
        ds_e = html.escape(n["desc"]) if n.get("desc") else ""
        if n.get("link"):
            lk_e = html.escape(n["link"], quote=True)
            t_html = f'<a href="{lk_e}" target="_blank">{tt_e} ↗</a>'
        else:
            t_html = tt_e
        d_html = f'<div class="vnews-desc">{ds_e}</div>' if ds_e else ""
        cards.append(
            f'<div class="vnews-card">'
            f'<div class="vnews-top"><span class="vnews-src">✓ {src_e}</span><span class="vnews-time">{tm_e}</span></div>'
            f'<div class="vnews-title">{t_html}</div>{d_html}</div>'
        )
    st.markdown('<div class="vnews-wrap">' + "".join(cards) + "</div>", unsafe_allow_html=True)

def render_verified_news(folder, pick, symbol):
    if hasattr(st, "fragment"):
        st.fragment(run_every="60s")(_verified_news_body)(folder, pick, symbol)
    else:
        _verified_news_body(folder, pick, symbol)

def render_live_chart(df, p, symbol, pp=None):
    cdf = df.tail(40).copy()
    if cdf.empty:
        return
    is_intra = len(cdf) > 1 and (cdf.index[-1] - cdf.index[0]).days < 5
    x_lbl = cdf.index.strftime("%H:%M") if is_intra else cdf.index.strftime("%d %b")
    pct_s = (cdf["Close"].astype(float).pct_change().fillna(0.0) * 100.0).replace([np.inf, -np.inf], 0.0)
    hover_txt = [
        f"{t}<br>O: {fp(o, symbol)} | C: {fp(c, symbol)}<br>Prev Candle Move: {pc:+.2f}%"
        for t, o, c, pc in zip(x_lbl, cdf["Open"], cdf["Close"], pct_s)
    ]

    fig = go.Figure(
        data=[
            go.Candlestick(
                x=x_lbl,
                open=cdf["Open"],
                high=cdf["High"],
                low=cdf["Low"],
                close=cdf["Close"],
                increasing_line_color="#00d09c",
                increasing_fillcolor="#00d09c",
                decreasing_line_color="#ff7b5f",
                decreasing_fillcolor="#ff7b5f",
                text=hover_txt,
                hoverinfo="text",
                name=symbol,
            )
        ]
    )
    fig.add_hline(y=p, line_dash="dot", line_color="#f5b841", line_width=1)
    if pp is not None:
        fig.add_hline(y=pp, line_dash="dash", line_color="#60a5fa", line_width=1, opacity=0.55)

    last_pct = float(pct_s.iloc[-1])
    last_clr = "#00d09c" if last_pct >= 0 else "#ff7b5f"
    fig.add_annotation(
        x=x_lbl[-1],
        y=p,
        text=f"LIVE {last_pct:+.2f}%",
        showarrow=False,
        xanchor="right",
        yanchor="bottom",
        font=dict(color=last_clr, size=9.5, family="Inter"),
        bgcolor="rgba(17,24,39,0.88)",
        bordercolor=last_clr,
        borderwidth=1,
        borderpad=2,
    )
    fig.update_layout(
        height=175,
        margin=dict(l=2, r=2, t=4, b=4),
        paper_bgcolor="#111827",
        plot_bgcolor="#111827",
        font=dict(color="#94a3b8", size=9),
        xaxis=dict(rangeslider=dict(visible=False), showgrid=False, nticks=5),
        yaxis=dict(side="right", showgrid=True, gridcolor="#1f2937"),
        showlegend=False,
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

def render_tv_chart(symbol, exec_tf):
    tv_sym = TV_MAP.get(symbol)
    if not tv_sym:
        if symbol.endswith("=X"):
            tv_sym = "FX_IDC:" + symbol.replace("=X", "")
        elif symbol.endswith("-USD"):
            tv_sym = "BINANCE:" + symbol.replace("-USD", "USDT")
        else:
            tv_sym = symbol

    tf_map = {"1m": "1", "5m": "5", "15m": "15", "1h": "60", "1d": "D"}
    itv = tf_map.get(exec_tf, "5")
    cid = "tv_" + re.sub(r"[^a-zA-Z0-9]", "_", f"{tv_sym}_{itv}")

    html_code = f"""
    <div class="tradingview-widget-container" style="height:190px;width:100%;border-radius:9px;overflow:hidden;border:1px solid #1f2937;">
      <div id="{cid}" style="height:190px;width:100%;"></div>
      <script src="https://s3.tradingview.com/tv.js"></script>
      <script>
        new TradingView.widget({{
          "autosize": true,
          "symbol": "{tv_sym}",
          "interval": "{itv}",
          "timezone": "Asia/Kolkata",
          "theme": "dark",
          "style": "1",
          "locale": "en",
          "backgroundColor": "#111827",
          "gridColor": "#1f2937",
          "hide_top_toolbar": true,
          "hide_legend": false,
          "save_image": false,
          "container_id": "{cid}"
        }});
      </script>
    </div>
    """
    components.html(html_code, height=194)

def render_pct_move_panel(df):
    cdf = df.tail(34).copy()
    if len(cdf) < 3:
        return
    is_intra = (cdf.index[-1] - cdf.index[0]).days < 5
    x_lbl = cdf.index.strftime("%H:%M") if is_intra else cdf.index.strftime("%d %b")

    signed_pct = (cdf["Close"].astype(float).pct_change().fillna(0.0) * 100.0).replace([np.inf, -np.inf], 0.0)
    abs_pct = signed_pct.abs()
    avg_pct = abs_pct.rolling(10, min_periods=1).mean()

    cur_signed = float(signed_pct.iloc[-1])
    cur_avg = float(avg_pct.iloc[-1])
    mv_clr = "#38bdf8" if cur_signed >= 0 else "#ff7b5f"

    st.markdown(
        f'<div class="pct-hdr">'
        f'<span>Per-Candle % Move (Above Zero)</span>'
        f'<span>Move: <b style="color:{mv_clr}">{cur_signed:+.2f}%</b> &nbsp;|&nbsp; Avg: <b style="color:#facc15">{cur_avg:.2f}%</b></span>'
        f'</div>',
        unsafe_allow_html=True,
    )

    hover_txt = [f"{t}<br>Prev Candle Move: {s:+.2f}%<br>Avg: {a:.2f}%" for t, s, a in zip(x_lbl, signed_pct, avg_pct)]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=x_lbl,
            y=abs_pct,
            marker_color="#29b6f6",
            marker_line_width=0,
            opacity=0.92,
            text=hover_txt,
            hoverinfo="text",
            name="% Move",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x_lbl,
            y=avg_pct,
            mode="lines",
            line=dict(color="#facc15", width=1.5, shape="spline", smoothing=1.1),
            hoverinfo="skip",
            name="Avg Line",
        )
    )

    vals = abs_pct.values
    candidates = sorted(range(1, len(vals) - 1), key=lambda idx: vals[idx], reverse=True)
    chosen = []
    for idx in candidates:
        if vals[idx] <= 0:
            break
        if all(abs(idx - c) >= 4 for c in chosen) and abs(idx - (len(vals) - 1)) >= 4:
            chosen.append(idx)
        if len(chosen) >= 2:
            break
    mark_idxs = sorted(chosen + [len(vals) - 1])

    for idx in mark_idxs:
        s_val = float(signed_pct.iloc[idx])
        a_val = float(abs_pct.iloc[idx])
        fig.add_annotation(
            x=x_lbl[idx],
            y=a_val,
            text=f"{s_val:+.2f}%",
            showarrow=False,
            yshift=9,
            font=dict(color="#e2e8f0", size=8, family="Inter"),
            bgcolor="rgba(15, 23, 42, 0.90)",
            bordercolor="#334155",
            borderwidth=1,
            borderpad=2,
        )

    y_max = max(float(abs_pct.max()) * 1.48, 0.15)
    fig.update_layout(
        height=98,
        margin=dict(l=2, r=2, t=6, b=4),
        paper_bgcolor="#0d1321",
        plot_bgcolor="#0d1321",
        showlegend=False,
        bargap=0.18,
        xaxis=dict(showgrid=False, nticks=6, tickfont=dict(color="#64748b", size=8)),
        yaxis=dict(
            side="right",
            showgrid=True,
            gridcolor="#1a2234",
            ticksuffix="%",
            tickformat=".2f",
            tickfont=dict(color="#64748b", size=8),
            range=[0, y_max],
        ),
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

def render_candle_tape(df):
    cdf = df.tail(7).copy()
    if len(cdf) < 2:
        return
    pct_all = (cdf["Close"].astype(float).pct_change().fillna(0.0) * 100.0).replace([np.inf, -np.inf], 0.0)
    cdf = cdf.iloc[1:]
    pct_s = pct_all.iloc[1:]
    is_intra = len(cdf) > 1 and (cdf.index[-1] - cdf.index[0]).days < 5
    x_lbl = cdf.index.strftime("%H:%M") if is_intra else cdf.index.strftime("%d %b")
    tail_n = len(cdf)
    cells = []
    for i in range(tail_n):
        is_last = i == (tail_n - 1)
        t_lbl = "LIVE" if is_last else x_lbl[i]
        pc = float(pct_s.iloc[i])
        clr = "#00d09c" if pc >= 0 else "#ff7b5f"
        bg = "rgba(0,208,156,0.12)" if pc >= 0 else "rgba(235,91,60,0.12)"
        bdr = "rgba(0,208,156,0.5)" if is_last and pc >= 0 else ("rgba(235,91,60,0.5)" if is_last else "#1f2937")
        cells.append(
            f'<div style="background:{bg};border:1px solid {bdr};border-radius:7px;padding:4px 2px;text-align:center;line-height:1.25;">'
            f'<div style="font-size:8.5px;color:#94a3b8;font-weight:700;">{t_lbl}</div>'
            f'<div style="font-size:10px;color:{clr};font-weight:800;margin-top:1px;">{pc:+.2f}%</div></div>'
        )
    st.markdown(
        f'<div style="display:grid;grid-template-columns:repeat({tail_n},1fr);gap:4px;margin:4px 0 6px 0;">'
        + "".join(cells)
        + "</div>",
        unsafe_allow_html=True,
    )

def render_terminal_live(folder, pick, symbol, exec_tf, ref_sec):
    per = "5d" if exec_tf in ("1m", "5m") else ("1mo" if exec_tf == "15m" else "6mo")
    df = fetch(symbol, per, exec_tf)
    if df.empty or len(df) < 15:
        st.error(f"{symbol} ({exec_tf}) ka data abhi unavailable hai.")
        return

    up_spot, df_oi, up_exp = get_upstox_live_bundle(pick) if folder == "India" else (0.0, pd.DataFrame(), "")
    feed_tag = ""
    if up_spot > 0:
        df = df.copy()
        last_idx = df.index[-1]
        df.at[last_idx, "Close"] = up_spot
        df.at[last_idx, "High"] = max(float(df.at[last_idx, "High"]), up_spot)
        df.at[last_idx, "Low"] = min(float(df.at[last_idx, "Low"]), up_spot)
        feed_tag = '<span class="mkt-live">UPSTOX REAL</span>'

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

    if folder == "India":
        render_live_chart(df, p, symbol, pp)

    render_pct_move_panel(df)
    render_candle_tape(df)

    sup_pairs = [(lbl, v) for lbl, v in (
        ("S1", s1), ("S2", s2), ("S3", s3), ("PDL", pdl),
        ("Fib 0.618", fib["0.618"]), ("Fib 0.500", fib["0.500"]),
        ("Fib 0.786", fib["0.786"]), ("Swing Low", cur["sw_l"]),
    ) if v is not None]
    res_pairs = [(lbl, v) for lbl, v in (
        ("R1", r1), ("R2", r2), ("R3", r3), ("PDH", pdh),
        ("Fib 0.382", fib["0.382"]), ("Fib 0.236", fib["0.236"]),
        ("Swing High", cur["sw_h"]),
    ) if v is not None]

    tol = atr * 0.65
    near_sup = min(sup_pairs, key=lambda x: abs(p - x[1])) if sup_pairs else None
    near_res = min(res_pairs, key=lambda x: abs(p - x[1])) if res_pairs else None
    at_sup = bool(near_sup and abs(p - near_sup[1]) <= tol)
    at_res = bool(near_res and abs(p - near_res[1]) <= tol)

    if at_sup and cur["c_bias"] == "BULL":
        zone_txt, zone_cls = "SUPPORT BUY ZONE", "b-buy"
        near_note = f"Near {near_sup[0]} ({fp(near_sup[1], symbol)})"
    elif at_res and cur["c_bias"] == "BEAR":
        zone_txt, zone_cls = "RESISTANCE SELL ZONE", "b-sell"
        near_note = f"Near {near_res[0]} ({fp(near_res[1], symbol)})"
    elif at_sup:
        zone_txt, zone_cls = "AT SUPPORT (Wait)", "b-wait"
        near_note = f"Near {near_sup[0]} ({fp(near_sup[1], symbol)})"
    elif at_res:
        zone_txt, zone_cls = "AT RESISTANCE (Wait)", "b-wait"
        near_note = f"Near {near_res[0]} ({fp(near_res[1], symbol)})"
    else:
        zone_txt, zone_cls = "MID-ZONE (Wait S/R)", "b-wait"
        nearest_fib = min(fib.items(), key=lambda x: abs(p - x[1]))
        near_note = f"Closest Fib {nearest_fib[0]} ({fp(nearest_fib[1], symbol)})"

    ref_sl = max(atr * 1.2, p * 0.0012)
    ce_t1, ce_t2 = p + ref_sl * 1.5, p + ref_sl * 2.0
    pe_t1, pe_t2 = p - ref_sl * 1.5, p - ref_sl * 2.0
    ce_strike = pick_strike(symbol, p, "BUY CE")
    pe_strike = pick_strike(symbol, p, "BUY PE")

    atm_val = int(round(float(p) / STEPS[symbol]) * STEPS[symbol]) if symbol in STEPS else 0
    ce_ltp = get_strike_ltp(df_oi, atm_val, "BUY CE")
    pe_ltp = get_strike_ltp(df_oi, atm_val, "BUY PE")

    ce_sub = f"Strike: {ce_strike} · LTP <b>₹{ce_ltp:.2f}</b>" if ce_ltp > 0 else f"Strike: {ce_strike}"
    pe_sub = f"Strike: {pe_strike} · LTP <b>₹{pe_ltp:.2f}</b>" if pe_ltp > 0 else f"Strike: {pe_strike}"
    ce_btn_lbl = f"🟢 {ce_strike} · ₹{ce_ltp:.0f}" if ce_ltp > 0 else f"🟢 {ce_strike}"
    pe_btn_lbl = f"🔴 {pe_strike} · ₹{pe_ltp:.0f}" if pe_ltp > 0 else f"🔴 {pe_strike}"

    now_s = datetime.now(IST).strftime("%H:%M:%S IST")
    tv_s = TV_MAP.get(symbol, ("NSE:" + symbol.replace(".NS", "") if symbol.endswith(".NS") else ""))
    tv_lnk = f'<a href="https://www.tradingview.com/chart/?symbol={tv_s}" target="_blank">Chart ↗</a>' if tv_s else '<a href="https://www.tradingview.com/chart/" target="_blank">TV ↗</a>'
    dot = '<span class="pulse"></span>' if ref_sec else ""
    if folder in ("India", "Indian Forex"):
        mkt_badge = '<span class="mkt-live">LIVE</span>' if is_india_market_open() else '<span class="mkt-off">CLOSED</span>'
    else:
        mkt_badge = '<span class="mkt-live">24H</span>'

    badge_h = asset_badge_html(pick, folder)
    st.markdown(f'<div class="bar"><span>{dot}{badge_h} · {exec_tf} · {now_s}{mkt_badge}{feed_tag}</span>{tv_lnk}</div>', unsafe_allow_html=True)

    chg_clr = "#00d09c" if cur["chg"] >= 0 else "#ff7b5f"
    st.markdown(
        f'<div class="g2-4">'
        f'<div class="cd"><div class="lb">Spot ({exec_tf})</div><div class="vl">{fp(p, symbol)}</div><div class="sb"><span style="color:{chg_clr};font-weight:700">{cur["chg"]:+.2f}%</span> · H:{fp(cur["dh"], symbol)} L:{fp(cur["dl"], symbol)}</div></div>'
        f'<div class="cd"><div class="lb">Setup · {near_note}</div><div class="vl-sm"><span class="{zone_cls}">{zone_txt}</span></div><div class="sb">{cur["candle"]}</div></div>'
        f'<div class="cd"><div class="lb">CE Target (1:1.5 / 1:2)</div><div class="vl-sm" style="color:#00d09c">{fp(ce_t1, symbol)} / {fp(ce_t2, symbol)}</div><div class="sb">{ce_sub}</div></div>'
        f'<div class="cd"><div class="lb">PE Target (1:1.5 / 1:2)</div><div class="vl-sm" style="color:#ff7b5f">{fp(pe_t1, symbol)} / {fp(pe_t2, symbol)}</div><div class="sb">{pe_sub}</div></div></div>',
        unsafe_allow_html=True,
    )

    setup_tag = st.session_state.get("sel_setup", "Support S/R")
    e1, e2, e3 = st.columns([1.15, 1.15, 0.65])
    with e1:
        st.markdown('<span class="row-3e"></span><span class="btn-ce"></span>', unsafe_allow_html=True)
        if st.button(ce_btn_lbl, key="btn_enter_ce", use_container_width=True):
            create_trade(pick, symbol, "BUY CE", p, st.session_state["sel_lot"], setup_tag, ce_ltp, atm_val, up_exp)
            st.toast(f"Entered {pick} {ce_strike}" + (f" @ ₹{ce_ltp:.2f}" if ce_ltp > 0 else ""))
            safe_rerun_app()
    with e2:
        st.markdown('<span class="btn-pe"></span>', unsafe_allow_html=True)
        if st.button(pe_btn_lbl, key="btn_enter_pe", use_container_width=True):
            create_trade(pick, symbol, "BUY PE", p, st.session_state["sel_lot"], setup_tag, pe_ltp, atm_val, up_exp)
            st.toast(f"Entered {pick} {pe_strike}" + (f" @ ₹{pe_ltp:.2f}" if pe_ltp > 0 else ""))
            safe_rerun_app()
    with e3:
        st.selectbox("Lot", [1, 2, 3, 4, 5, 10, 15, 20], key="sel_lot", label_visibility="collapsed")

    fib_html = ""
    for fk in ("0.236", "0.382", "0.500", "0.618", "0.786"):
        cls = "lf-hit" if abs(p - fib[fk]) <= tol else "lf"
        fib_html += f'<div class="lv {cls}">{fk}<br>{fp(fib[fk], symbol)}</div>'

    st.markdown(
        f'<div class="sec-h">Pivot Support & Resistance</div>'
        f'<div class="g3"><div class="lv lr">R1<br>{fp(r1, symbol)}</div><div class="lv lr">R2<br>{fp(r2, symbol)}</div><div class="lv lr">R3<br>{fp(r3, symbol)}</div></div>'
        f'<div class="lv lp">Pivot: {fp(pp, symbol)} &nbsp;|&nbsp; PDH: {fp(pdh, symbol)} &nbsp;|&nbsp; PDL: {fp(pdl, symbol)}</div>'
        f'<div class="g3"><div class="lv ls">S1<br>{fp(s1, symbol)}</div><div class="lv ls">S2<br>{fp(s2, symbol)}</div><div class="lv ls">S3<br>{fp(s3, symbol)}</div></div>'
        f'<div class="sec-h">Fibonacci (Swing {fp(cur["sw_l"], symbol)} – {fp(cur["sw_h"], symbol)})</div>'
        f'<div class="g5">{fib_html}</div>',
        unsafe_allow_html=True,
    )

def render_terminal():
    cat_keys = list(FOLDERS.keys())
    r1a, r1b = st.columns(2)
    with r1a:
        st.markdown('<span class="row-2"></span>', unsafe_allow_html=True)
        folder = st.selectbox("Folder", cat_keys, key="sel_folder", format_func=lambda k: f"{FOLDER_ICONS.get(k, '⚡')} {k}", label_visibility="collapsed")
    assets = list(FOLDERS[folder].keys())
    if st.session_state["sel_pick"] not in assets:
        st.session_state["sel_pick"] = assets[0]
    with r1b:
        pick = st.selectbox("Asset", assets, key="sel_pick", format_func=lambda a: f"{ASSET_BADGES[a][0]} · {a}" if a in ASSET_BADGES else a, label_visibility="collapsed")

    symbol = FOLDERS[folder][pick]
    if not symbol:
        hint = "INFY.NS" if folder == "India" else ("USDINR=X" if folder == "Indian Forex" else ("NZDUSD=X" if folder == "Forex" else ("LINK-USD" if folder == "Crypto" else "GC=F")))
        symbol = st.text_input("Custom Ticker", value=hint, label_visibility="collapsed").strip().upper()
    if not symbol:
        st.stop()

    r2a, r2b, r2c, r2d = st.columns([0.9, 1.1, 1.9, 0.55])
    with r2a:
        st.markdown('<span class="row-4t"></span>', unsafe_allow_html=True)
        exec_tf = st.selectbox("TF", ["1m", "5m", "15m", "1h", "1d"], key="sel_tf", label_visibility="collapsed")
    with r2b:
        ref_opt = st.selectbox("Auto", ["⚡ 2s", "⚡ 5s", "⚡ 15s", "⚡ 30s", "Off"], key="sel_ref", label_visibility="collapsed")
    with r2c:
        st.selectbox("Setup Tag", SETUP_TAGS, key="sel_setup", label_visibility="collapsed")
    with r2d:
        if st.button("⟳", key="desk_ref"):
            st.cache_data.clear()
            safe_rerun_app()

    render_verified_news(folder, pick, symbol)

    if folder != "India":
        render_tv_chart(symbol, exec_tf)

    ref_sec = {"⚡ 2s": 2, "⚡ 5s": 5, "⚡ 15s": 15, "⚡ 30s": 30, "Off": 0}[ref_opt]
    run_live_section(lambda: render_terminal_live(folder, pick, symbol, exec_tf, ref_sec), ref_sec)

def render_global_oi_proxy_live(asset_name, yf_sym, step_sz):
    df = fetch(yf_sym, "5d", "15m")
    ddf = fetch(yf_sym, "6mo", "1d")
    if df.empty or ddf.empty:
        st.error(f"{asset_name} ka live data abhi unavailable hai.")
        return

    cur = analyze_price_action(df, True)
    spot = cur["p"]
    pv = ddf.iloc[-2] if (ddf.index[-1].date() == datetime.now(IST).date() and len(ddf) >= 2) else ddf.iloc[-1]
    pdh, pdl, pdc = float(pv["High"]), float(pv["Low"]), float(pv["Close"])
    pp = (pdh + pdl + pdc) / 3
    r1, s1 = 2 * pp - pdl, 2 * pp - pdh
    r2, s2 = pp + (pdh - pdl), pp - (pdh - pdl)
    r3, s3 = pdh + 2 * (pp - pdl), pdl - 2 * (pdh - pp)

    # Buyer vs Seller Volume / Activity Pressure (Last 20 candles)
    w = df.tail(20).copy()
    is_bull = w["Close"].astype(float) >= w["Open"].astype(float)
    vol_s = w["Volume"].astype(float).fillna(0.0) if "Volume" in w.columns and float(w["Volume"].fillna(0).sum()) > 0 else (w["High"].astype(float) - w["Low"].astype(float)).abs()
    buy_v = float(vol_s[is_bull].sum())
    sell_v = float(vol_s[~is_bull].sum())
    tot_v = max(buy_v + sell_v, 1e-6)
    buy_pct = buy_v / tot_v * 100.0
    sell_pct = 100.0 - buy_pct

    bias_lbl = "BULLISH" if buy_pct >= 55 else ("BEARISH" if sell_pct >= 55 else "NEUTRAL")
    bias_clr = "#00d09c" if buy_pct >= 55 else ("#ff7b5f" if sell_pct >= 55 else "#facc15")

    if spot > pp and buy_pct >= 55:
        verdict = f"🚀 Buyers Dominant ({buy_pct:.0f}%): Support {fp(s1, yf_sym)} MAJBOOT hai · Upside target {fp(r1, yf_sym)} / {fp(r2, yf_sym)}"
        v_bdr = "#00d09c"
    elif spot < pp and sell_pct >= 55:
        verdict = f"🔻 Sellers Dominant ({sell_pct:.0f}%): Resistance {fp(r1, yf_sym)} MAJBOOT hai · Downside support {fp(s1, yf_sym)} / {fp(s2, yf_sym)}"
        v_bdr = "#ff7b5f"
    else:
        verdict = f"⚖️ Range Zone: Pivot {fp(pp, yf_sym)} ke paas battle chal rahi hai · Watch {fp(s1, yf_sym)} & {fp(r1, yf_sym)}"
        v_bdr = "#f5b841"

    now_s = datetime.now(IST).strftime("%H:%M:%S IST")
    st.markdown(
        f'<div class="bar"><span><span class="pulse"></span>{asset_badge_html(asset_name, "Oil / Gas / Metals")} · Spot <b>{fp(spot, yf_sym)}</b> · {now_s} <span class="mkt-live">24H S&R</span></span>'
        f'<span style="color:{bias_clr};font-weight:800">Buy {buy_pct:.0f}% / Sell {sell_pct:.0f}% ({bias_lbl})</span></div>'
        f'<div class="oi-alert" style="border-left-color:{v_bdr}">{verdict}</div>'
        f'<div class="g2-4">'
        f'<div class="cd"><div class="lb">Immediate Resistance (R1)</div><div class="vl" style="color:#ff7b5f">{fp(r1, yf_sym)}</div><div class="sb">R2: {fp(r2, yf_sym)} · PDH: {fp(pdh, yf_sym)}</div></div>'
        f'<div class="cd"><div class="lb">Immediate Support (S1)</div><div class="vl" style="color:#00d09c">{fp(s1, yf_sym)}</div><div class="sb">S2: {fp(s2, yf_sym)} · PDL: {fp(pdl, yf_sym)}</div></div>'
        f'<div class="cd"><div class="lb">Key Pivot Level</div><div class="vl-sm" style="color:#facc15">{fp(pp, yf_sym)}</div><div class="sb">{"Above Pivot (Bull)" if spot >= pp else "Below Pivot (Bear)"}</div></div>'
        f'<div class="cd"><div class="lb">Fib 0.618 / 0.500</div><div class="vl-sm" style="color:#60a5fa">{fp(cur["fib"]["0.618"], yf_sym)}</div><div class="sb">0.500: {fp(cur["fib"]["0.500"], yf_sym)}</div></div></div>',
        unsafe_allow_html=True,
    )

    # Key S&R Strength Table
    lvls = [
        ("R3 (Major Res)", r3, "RES"),
        ("R2 (Strong Res)", r2, "RES"),
        ("R1 (Immediate Res)", r1, "RES"),
        ("Pivot Point", pp, "PIV"),
        ("S1 (Immediate Sup)", s1, "SUP"),
        ("S2 (Strong Sup)", s2, "SUP"),
        ("S3 (Major Sup)", s3, "SUP"),
    ]
    rows_h = []
    for name_l, val_l, kind in lvls:
        dist = val_l - spot
        dist_pct = (dist / spot * 100.0) if spot else 0.0
        if kind == "RES":
            st_b = '<span class="pill-wk-r">Testing / Weak</span>' if abs(dist_pct) < 0.25 else '<span class="pill-str-r">Strong Res</span>'
        elif kind == "SUP":
            st_b = '<span class="pill-wk-s">Testing / Weak</span>' if abs(dist_pct) < 0.25 else '<span class="pill-str-s">Strong Sup</span>'
        else:
            st_b = '<span class="pill-neu">Balance</span>'
        rows_h.append(
            f'<tr><td><b>{name_l}</b></td><td><b>{fp(val_l, yf_sym)}</b></td>'
            f'<td>{dist:+.2f} ({dist_pct:+.2f}%)</td><td>{st_b}</td></tr>'
        )
    st.markdown(
        f'<div class="sec-h">{asset_name} Live Support & Resistance Levels</div>'
        f'<table class="oi-tbl"><thead><tr><th>Zone</th><th>Price</th><th>Distance</th><th>Status</th></tr></thead>'
        f'<tbody>{"".join(rows_h)}</tbody></table>',
        unsafe_allow_html=True,
    )

    # Buyer vs Seller Pressure Bar Chart by Price Bucket
    bins = np.round(w["Close"].astype(float) / step_sz) * step_sz
    prof = pd.DataFrame({"Price": bins, "Buy": np.where(is_bull, vol_s, 0.0), "Sell": np.where(~is_bull, vol_s, 0.0)}).groupby("Price", as_index=False).sum()
    fig = go.Figure([
        go.Bar(name="Sellers", x=prof["Price"], y=prof["Sell"], marker_color="#eb5b3c"),
        go.Bar(name="Buyers", x=prof["Price"], y=prof["Buy"], marker_color="#00d09c"),
    ])
    fig.add_vline(x=spot, line_dash="dash", line_color="#f5b841")
    fig.update_layout(
        barmode="group",
        title=dict(text=f"{asset_name} Buyer vs Seller Pressure by Price Zone", font=dict(size=11)),
        height=205,
        margin=dict(l=4, r=4, t=28, b=4),
        paper_bgcolor="#111827",
        plot_bgcolor="#111827",
        font=dict(color="#e2e8f0", size=9.5),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

def render_oi_live(idx_name, ikey, step, yf_s, exp_val):
    df_oi, spot, exp_lbl, err = fetch_oi(ikey, exp_val)
    if err:
        st.error(err)
        return
    if spot <= 0:
        yd = fetch(yf_s, "2d", "5m")
        if not yd.empty:
            spot = float(yd["Close"].iloc[-1])

    atm = int(round(spot / step) * step) if spot > 0 else float(df_oi["Strike"].median())
    up = df_oi[df_oi["Strike"] >= atm]
    dn = df_oi[df_oi["Strike"] <= atm]
    cw_r = (up if not up.empty else df_oi).sort_values("CE OI", ascending=False).iloc[0]
    pw_r = (dn if not dn.empty else df_oi).sort_values("PE OI", ascending=False).iloc[0]
    max_ce_add = df_oi.sort_values("CE Chg", ascending=False).iloc[0]
    max_pe_add = df_oi.sort_values("PE Chg", ascending=False).iloc[0]

    tot_ce = float(df_oi["CE OI"].sum())
    tot_pe = float(df_oi["PE OI"].sum())
    pcr = tot_pe / tot_ce if tot_ce > 0 else 0.0
    pcr_lbl = "BULLISH" if pcr >= 1.1 else ("BEARISH" if pcr <= 0.8 else "NEUTRAL")
    pcr_clr = "#00d09c" if pcr >= 1.1 else ("#ff7b5f" if pcr <= 0.8 else "#facc15")

    res_chg = float(cw_r["CE Chg"])
    sup_chg = float(pw_r["PE Chg"])
    res_state = "🔥 MAJBOOT (Writing)" if res_chg >= 0 else "⚠️ KAMZOR (Unwinding)"
    sup_state = "🛡️ MAJBOOT (Writing)" if sup_chg >= 0 else "⚠️ KAMZOR (Unwinding)"
    res_clr = "#ff7b5f" if res_chg >= 0 else "#facc15"
    sup_clr = "#00d09c" if sup_chg >= 0 else "#facc15"

    if res_chg < 0 and sup_chg > 0:
        verdict = f"🚀 Resistance {cw_r['Strike']:.0f} KAMZOR ho raha hai & Support {pw_r['Strike']:.0f} MAJBOOT hai → Upside Breakout bias"
        v_bdr = "#00d09c"
    elif sup_chg < 0 and res_chg > 0:
        verdict = f"🔻 Support {pw_r['Strike']:.0f} KAMZOR ho raha hai & Resistance {cw_r['Strike']:.0f} MAJBOOT hai → Downside Breakdown bias"
        v_bdr = "#ff7b5f"
    elif res_chg > 0 and sup_chg > 0:
        verdict = f"⚖️ Range-Bound: Support {pw_r['Strike']:.0f} aur Resistance {cw_r['Strike']:.0f} dono MAJBOOT ho rahe hain"
        v_bdr = "#f5b841"
    else:
        verdict = f"⚡ Dono side unwinding chal rahi hai — Sharp move ke liye {pw_r['Strike']:.0f} / {cw_r['Strike']:.0f} watch karein"
        v_bdr = "#38bdf8"

    now_s = datetime.now(IST).strftime("%H:%M:%S IST")
    st.markdown(
        f'<div class="bar"><span><span class="pulse"></span>{asset_badge_html(idx_name, "India")} · {exp_lbl} · Spot <b>{spot:.2f}</b> · {now_s}</span>'
        f'<span style="color:{pcr_clr};font-weight:800">PCR {pcr:.2f} ({pcr_lbl})</span></div>'
        f'<div class="oi-alert" style="border-left-color:{v_bdr}">{verdict}</div>'
        f'<div class="g2-4">'
        f'<div class="cd"><div class="lb">Resistance (Call Wall)</div><div class="vl" style="color:#ff7b5f">{cw_r["Strike"]:.0f}</div>'
        f'<div class="sb">OI {fmt_lakh(cw_r["CE OI"])} · Chg <b style="color:{res_clr}">{fmt_lakh(res_chg, True)}</b><br><span style="color:{res_clr};font-weight:700">{res_state}</span></div></div>'
        f'<div class="cd"><div class="lb">Support (Put Wall)</div><div class="vl" style="color:#00d09c">{pw_r["Strike"]:.0f}</div>'
        f'<div class="sb">OI {fmt_lakh(pw_r["PE OI"])} · Chg <b style="color:{sup_clr}">{fmt_lakh(sup_chg, True)}</b><br><span style="color:{sup_clr};font-weight:700">{sup_state}</span></div></div>'
        f'<div class="cd"><div class="lb">Sabse Tez Resistance (+CE)</div><div class="vl-sm" style="color:#ff7b5f">{max_ce_add["Strike"]:.0f}</div>'
        f'<div class="sb">Fresh Call Writing: <b>{fmt_lakh(max_ce_add["CE Chg"], True)}</b></div></div>'
        f'<div class="cd"><div class="lb">Sabse Tez Support (+PE)</div><div class="vl-sm" style="color:#00d09c">{max_pe_add["Strike"]:.0f}</div>'
        f'<div class="sb">Fresh Put Writing: <b>{fmt_lakh(max_pe_add["PE Chg"], True)}</b></div></div></div>',
        unsafe_allow_html=True,
    )

    near_df = df_oi[(df_oi["Strike"] >= atm - 5 * step) & (df_oi["Strike"] <= atm + 5 * step)].copy()
    if not near_df.empty:
        rows_h = []
        for _, r in near_df.iterrows():
            stk = float(r["Strike"])
            co, cc = float(r["CE OI"]), float(r["CE Chg"])
            po, pc = float(r["PE OI"]), float(r["PE Chg"])
            is_atm = abs(stk - atm) < 1e-6
            if co > po * 1.25:
                st_b = '<span class="pill-str-r">Strong Res</span>' if cc >= 0 else '<span class="pill-wk-r">Weak Res</span>'
            elif po > co * 1.25:
                st_b = '<span class="pill-str-s">Strong Sup</span>' if pc >= 0 else '<span class="pill-wk-s">Weak Sup</span>'
            else:
                st_b = '<span class="pill-neu">Battle Zone</span>'
            cc_clr = "#ff7b5f" if cc >= 0 else "#facc15"
            pc_clr = "#00d09c" if pc >= 0 else "#facc15"
            tr_cls = ' class="oi-atm"' if is_atm else ""
            atm_tag = " ★" if is_atm else ""
            rows_h.append(
                f'<tr{tr_cls}>'
                f'<td><b>{stk:.0f}{atm_tag}</b></td>'
                f'<td>{fmt_lakh(co)} <span style="color:{cc_clr}">({fmt_lakh(cc, True)})</span></td>'
                f'<td>{fmt_lakh(po)} <span style="color:{pc_clr}">({fmt_lakh(pc, True)})</span></td>'
                f'<td>{st_b}</td></tr>'
            )
        st.markdown(
            '<div class="sec-h">Live S&R Strength (ATM ±5 Strikes)</div>'
            '<table class="oi-tbl"><thead><tr><th>Strike</th><th>Call OI (Chg)</th><th>Put OI (Chg)</th><th>S&R Status</th></tr></thead>'
            f'<tbody>{"".join(rows_h)}</tbody></table>',
            unsafe_allow_html=True,
        )

    sub = df_oi[(df_oi["Strike"] >= atm - 8 * step) & (df_oi["Strike"] <= atm + 8 * step)]
    if sub.empty:
        sub = df_oi

    f1 = go.Figure([
        go.Bar(name="Call OI", x=sub["Strike"], y=sub["CE OI"] / 1e5, marker_color="#eb5b3c"),
        go.Bar(name="Put OI", x=sub["Strike"], y=sub["PE OI"] / 1e5, marker_color="#00d09c"),
    ])
    f1.add_vline(x=spot, line_dash="dash", line_color="#f5b841")
    f1.update_layout(
        barmode="group",
        title=dict(text="Total Open Interest (Lakhs)", font=dict(size=11)),
        height=205,
        margin=dict(l=4, r=4, t=28, b=4),
        paper_bgcolor="#111827",
        plot_bgcolor="#111827",
        font=dict(color="#e2e8f0", size=9.5),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(f1, use_container_width=True, config={"displayModeBar": False})

    f2 = go.Figure([
        go.Bar(name="Call Chg", x=sub["Strike"], y=sub["CE Chg"] / 1e5, marker_color="#ff7b5f"),
        go.Bar(name="Put Chg", x=sub["Strike"], y=sub["PE Chg"] / 1e5, marker_color="#34d399"),
    ])
    f2.add_vline(x=spot, line_dash="dash", line_color="#f5b841")
    f2.add_hline(y=0, line_color="#475569", line_width=1)
    f2.update_layout(
        barmode="group",
        title=dict(text="Live OI Change / Δ OI (Lakhs)", font=dict(size=11)),
        height=200,
        margin=dict(l=4, r=4, t=28, b=4),
        paper_bgcolor="#111827",
        plot_bgcolor="#111827",
        font=dict(color="#e2e8f0", size=9.5),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(f2, use_container_width=True, config={"displayModeBar": False})

def render_oi():
    oi_names = list(UP_IDX.keys()) + list(GLOBAL_OI_PROXY.keys())
    oc1, oc2, oc3 = st.columns([1.4, 1.4, 0.45])
    with oc1:
        st.markdown('<span class="row-3oi"></span>', unsafe_allow_html=True)
        idx_name = st.selectbox(
            "OI Asset",
            oi_names,
            index=0,
            key="oi_idx_sel",
            format_func=lambda a: f"{ASSET_BADGES[a][0]} · {a}" if a in ASSET_BADGES else a,
            label_visibility="collapsed",
        )

    if idx_name in GLOBAL_OI_PROXY:
        yf_sym, step_sz = GLOBAL_OI_PROXY[idx_name]
        with oc2:
            st.selectbox("Mode", ["Live S&R + Pressure"], key=f"oi_mode_{idx_name}", label_visibility="collapsed")
        with oc3:
            if st.button("⟳", key="oi_ref_btn"):
                fetch.clear()
                safe_rerun_app()
        run_live_section(lambda: render_global_oi_proxy_live(idx_name, yf_sym, step_sz), 10)
        return

    if not UP_TOK:
        st.warning("Indian Index OI ke liye `UPSTOX_ANALYTICS_TOKEN` Secrets mein add karein (Gold/Silver/Crude/BTC bina token chalenge).")
        return

    ikey, step, yf_s = UP_IDX[idx_name]
    exps, exp_err = fetch_expiries(ikey)
    exp_opts = (exps if exps else []) + ["Custom YYYY-MM-DD"]
    with oc2:
        exp_opt = st.selectbox("Expiry", exp_opts, key=f"oi_exp_{idx_name}", label_visibility="collapsed")
    with oc3:
        if st.button("⟳", key="oi_ref_btn"):
            fetch_expiries.clear()
            fetch_oi.clear()
            safe_rerun_app()

    if exp_err and not exps:
        st.warning(f"Auto expiry load nahi hui ({exp_err}). Custom date daalein.")
    exp_val = st.text_input("Expiry Date (YYYY-MM-DD)", value="", key="oi_exp_dt").strip() if exp_opt == "Custom YYYY-MM-DD" else exp_opt
    if not exp_val:
        st.info("Expiry date (YYYY-MM-DD) enter karein.")
        st.stop()

    run_live_section(lambda: render_oi_live(idx_name, ikey, step, yf_s, exp_val), 5)

def render_journal_live():
    all_t = st.session_state["trades"]
    open_t = [t for t in all_t if t.get("status") == "OPEN"]
    closed_t = [t for t in all_t if t.get("status") != "OPEN"]

    spots = {}
    opt_chains = {}
    for t in open_t:
        asset = t.get("asset", "")
        sym = t.get("symbol", "")
        exp = t.get("expiry", "")
        if asset in UP_IDX and UP_TOK:
            cache_k = (asset, exp)
            if cache_k not in opt_chains:
                ikey = UP_IDX[asset][0]
                if not exp:
                    exps, _ = fetch_expiries(ikey)
                    exp = exps[0] if exps else ""
                if exp:
                    df_c, sp_c, _, err_c = fetch_oi(ikey, exp)
                    if not err_c and not df_c.empty:
                        opt_chains[cache_k] = df_c
                        if sp_c > 0:
                            spots[sym] = round(sp_c, 2)
        if sym and sym not in spots:
            df_tmp = fetch(sym, "2d", "5m")
            if not df_tmp.empty:
                spots[sym] = round(float(df_tmp["Close"].iloc[-1]), 2)

    live_net_sum = live_tax_sum = 0.0
    live_ltps = {}
    for t in open_t:
        asset = t.get("asset", "")
        exp = t.get("expiry", "")
        stk_v = t.get("strike_val", 0)
        df_c = opt_chains.get((asset, exp), pd.DataFrame())
        cur_ltp = get_strike_ltp(df_c, stk_v, t.get("side", "BUY CE")) if (stk_v and not df_c.empty) else 0.0
        live_ltps[t["id"]] = cur_ltp
        _, _, tx, nt = floating_pnl(t, spots.get(t["symbol"], t["entry"]), cur_ltp)
        live_tax_sum += tx
        live_net_sum += nt

    closed_net_sum = sum(float(t.get("net_pnl", t.get("pnl", 0))) for t in closed_t)
    closed_tax_sum = sum(float(t.get("tax_rs", 0)) for t in closed_t)
    total_net = round(closed_net_sum + live_net_sum, 2)
    total_tax = round(closed_tax_sum + live_tax_sum, 2)
    wins = sum(1 for t in closed_t if float(t.get("net_pnl", t.get("pnl", 0))) > 0)
    win_rate = (wins / len(closed_t) * 100) if closed_t else 0.0

    st.markdown(
        f'<div class="g2-4">'
        f'<div class="cd"><div class="lb">Total Net P&L (After 20% Tax)</div><div class="vl" style="color:{"#00d09c" if total_net >= 0 else "#ff7b5f"}">{fmt_rs(total_net)}</div><div class="sb">Closed: {fmt_rs(closed_net_sum)}</div></div>'
        f'<div class="cd"><div class="lb">Live Floating P&L</div><div class="vl" style="color:{"#00d09c" if live_net_sum >= 0 else "#ff7b5f"}">{fmt_rs(live_net_sum)}</div><div class="sb">Open Trades: {len(open_t)}</div></div>'
        f'<div class="cd"><div class="lb">Total Trades</div><div class="vl">{len(all_t)}</div><div class="sb">Exited: {len(closed_t)} · Win: {win_rate:.0f}%</div></div>'
        f'<div class="cd"><div class="lb">20% Tax Deducted</div><div class="vl" style="color:#f5b841">{fmt_rs(total_tax, signed=False)}</div><div class="sb">Target Ref: 1:1.5 – 1:2</div></div></div>',
        unsafe_allow_html=True,
    )

    st.markdown(f'<div class="sec-h">Open / Running Trades ({len(open_t)})</div>', unsafe_allow_html=True)
    if open_t:
        for lt in reversed(open_t):
            cur_sp = spots.get(lt["symbol"], lt["entry"])
            cur_ltp = live_ltps.get(lt["id"], 0.0)
            pts, g_pnl, tx_rs, n_pnl = floating_pnl(lt, cur_sp, cur_ltp)
            dur = live_duration(lt.get("entry_dt", ""))
            clr = "#00d09c" if n_pnl >= 0 else "#ff7b5f"
            tag_h = f'<span class="tag">{lt.get("setup", "")}</span>' if lt.get("setup") else ""
            if float(lt.get("entry_ltp") or 0) > 0 and cur_ltp > 0:
                px_line = f'LTP ₹{lt["entry_ltp"]:.2f} → Live ₹{cur_ltp:.2f} ({pts:+.2f} pts) · Lot {lt["lot"]}'
            else:
                px_line = f'Spot {lt["entry"]:.2f} → Live {cur_sp:.2f} ({pts:+.2f} pts) · Lot {lt["lot"]}'
            st.markdown(
                f'<div class="t-card">'
                f'<div class="t-top"><span class="t-title">#{lt["id"]} {asset_badge_html(lt["asset"])} · {lt.get("strike", lt["side"])}{tag_h}</span>'
                f'<span class="t-pnl" style="color:{clr}">{fmt_rs(n_pnl)}</span></div>'
                f'<div class="t-meta">{px_line}<br>'
                f'Gross {fmt_rs(g_pnl)} · Tax -{fmt_rs(tx_rs, signed=False)} · {lt["date"]} {lt["entry_time"]} · Dur {dur}</div></div>',
                unsafe_allow_html=True,
            )
            ec = st.columns(1)[0]
            with ec:
                st.markdown('<span class="btn-exit"></span>', unsafe_allow_html=True)
                if st.button(f"Exit #{lt['id']} ({fmt_rs(n_pnl)})", key=f"ex_{lt['id']}"):
                    exit_trade(lt["id"], cur_sp, cur_ltp)
                    st.toast(f"Exited #{lt['id']} @ {fmt_rs(n_pnl)}")
                    safe_rerun_app()
    else:
        st.caption("Abhi koi open trade nahi hai. Desk par Support/Resistance setup dekh kar entry lein.")

def render_journal():
    h1, h2 = st.columns([4.2, 0.7])
    with h1:
        st.markdown(f'<span class="row-hdr"></span><div class="bar"><span><span class="pulse"></span><b>Trade Dashboard</b> · {datetime.now(IST).strftime("%H:%M:%S IST")}</span><span>20% Tax</span></div>', unsafe_allow_html=True)
    with h2:
        if st.button("⟳", key="log_ref"):
            st.cache_data.clear()
            safe_rerun_app()

    has_open = any(t.get("status") == "OPEN" for t in st.session_state["trades"])
    ref_sec = 5 if has_open else 0
    run_live_section(render_journal_live, ref_sec)

    closed_t = [t for t in st.session_state["trades"] if t.get("status") != "OPEN"]
    with st.expander(f"📜 Trade History ({len(closed_t)} Exited)", expanded=False):
        if closed_t:
            dates_avail = sorted({t.get("date", "") for t in closed_t if t.get("date")}, reverse=True)
            fc1, fc2 = st.columns(2)
            with fc1:
                st.markdown('<span class="row-2"></span>', unsafe_allow_html=True)
                flt = st.selectbox("Index Filter", ["All", "NIFTY 50", "BANKNIFTY", "Other"], label_visibility="collapsed")
            with fc2:
                day_flt = st.selectbox("Date Filter", ["All Dates"] + dates_avail, label_visibility="collapsed")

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
                csv_rows = []
                for t in reversed(rows_t):
                    net_v = round(float(t.get("net_pnl", t.get("pnl", 0))), 2)
                    grs_v = round(float(t.get("gross_pnl", t.get("pnl", 0))), 2)
                    tax_v = round(float(t.get("tax_rs", 0)), 2)
                    clr = "#00d09c" if net_v >= 0 else "#ff7b5f"
                    tag_h = f'<span class="tag">{t.get("setup", "")}</span>' if t.get("setup") else ""
                    if float(t.get("entry_ltp") or 0) > 0:
                        px_h = f'LTP ₹{t["entry_ltp"]} → ₹{t.get("exit_ltp", "-")}'
                    else:
                        px_h = f'Spot {t["entry"]} → {t.get("exit", "-")}'
                    st.markdown(
                        f'<div class="t-card">'
                        f'<div class="t-top"><span class="t-title">#{t["id"]} {asset_badge_html(t["asset"])} · {t.get("strike", "SPOT")}{tag_h}</span>'
                        f'<span class="t-pnl" style="color:{clr}">{fmt_rs(net_v)}</span></div>'
                        f'<div class="t-meta">{t["date"]} · {t["entry_time"]} → {t["exit_time"]} ({t["duration"]}) · Lot {t["lot"]}<br>'
                        f'{px_h} · Gross {fmt_rs(grs_v)} · Tax {fmt_rs(tax_v, signed=False)} · {t["status"]}</div></div>',
                        unsafe_allow_html=True,
                    )
                    csv_rows.append({
                        "ID": t["id"], "Date": t["date"], "Entry": t["entry_time"], "Exit": t["exit_time"],
                        "Dur": t["duration"], "Asset": t["asset"], "Strike": t.get("strike", "SPOT"),
                        "Setup": t.get("setup", ""), "Lot": t["lot"],
                        "Entry LTP": t.get("entry_ltp", 0), "Exit LTP": t.get("exit_ltp", "-"),
                        "Spot": t["entry"], "Exit Spot": t.get("exit", "-"), "Status": t["status"],
                        "Gross": grs_v, "Tax 20%": tax_v, "Net PnL": net_v,
                    })
                buf = io.StringIO()
                w = csv.DictWriter(buf, fieldnames=list(csv_rows[0].keys()))
                w.writeheader()
                w.writerows(csv_rows)
                st.download_button("⬇️ Download CSV", buf.getvalue(), file_name="trade_history_net.csv", mime="text/csv")
            else:
                st.caption("Is filter mein koi trade nahi hai.")
        else:
            st.caption("Abhi history clean hai. Kal se jo bhi trade exit karoge wo yahan save hoga.")

pg = st.session_state["page"]
if pg == "Terminal":
    render_terminal()
elif pg == "OI Chart":
    render_oi()
else:
    render_journal()

# Fixed horizontal 3-tab bottom navigation bar
n1, n2, n3 = st.columns(3)
with n1:
    st.markdown('<span class="nav-pin"></span>', unsafe_allow_html=True)
    if st.button("⚡ Desk", type="primary" if pg == "Terminal" else "secondary", key="nav_desk"):
        st.session_state["page"] = "Terminal"
        st.rerun()
with n2:
    if st.button("📊 OI", type="primary" if pg == "OI Chart" else "secondary", key="nav_oi"):
        st.session_state["page"] = "OI Chart"
        st.rerun()
with n3:
    if st.button("📒 Log", type="primary" if pg == "Journal" else "secondary", key="nav_log"):
        st.session_state["page"] = "Journal"
        st.rerun()
