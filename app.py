import os
import json
from datetime import datetime, timezone, timedelta
import requests
import numpy as np
import pandas as pd
import yfinance as yf
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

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
    return df.dropna().copy()


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df["EMA9"] = df["Close"].ewm(span=9, adjust=False).mean()
    df["EMA21"] = df["Close"].ewm(span=21, adjust=False).mean()
    delta = df["Close"].diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0, np.nan)
    df["RSI"] = 100 - (100 / (1 + rs))
    tr = pd.concat([
        df["High"] - df["Low"],
        (df["High"] - df["Close"].shift()).abs(),
        (df["Low"] - df["Close"].shift()).abs(),
    ], axis=1).max(axis=1)
    df["ATR"] = tr.rolling(14).mean()
    return df


def ask_gemini(prompt: str):
    if not GEMINI_API_KEY:
        return "API Key Streamlit Secrets mein set nahi hai."
    key = GEMINI_API_KEY.strip()
    if key.startswith("Gsk_"):
        key = "g" + key[1:]
    try:
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        models_resp = requests.get("https://api.groq.com/openai/v1/models", headers=headers, timeout=15)
        if models_resp.status_code != 200:
            return f"Groq Models Error {models_resp.status_code}: {models_resp.text}"
        all_models = [m["id"] for m in models_resp.json().get("data", []) if m.get("active", True) and "id" in m]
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


def build_tv_chart(cdf: pd.DataFrame) -> str:
    cdf = add_indicators(cdf).copy()
    cdf = cdf[~cdf.index.duplicated(keep="last")].sort_index()
    seen_t, keep_idx = set(), []
    ts_all = []
    for i, ts in enumerate(cdf.index):
        t = int(pd.Timestamp(ts).timestamp()) + 19800
        if t not in seen_t:
            seen_t.add(t)
            keep_idx.append(i)
            ts_all.append(t)
    cdf = cdf.iloc[keep_idx].copy()

    cl, hi, lo, op = cdf["Close"], cdf["High"], cdf["Low"], cdf["Open"]
    e50 = cl.ewm(span=50, adjust=False).mean()
    e200 = cl.ewm(span=200, adjust=False).mean()
    s20, s50 = cl.rolling(20).mean(), cl.rolling(50).mean()
    std20 = cl.rolling(20).std()
    bbu, bbm, bbd = s20 + 2 * std20, s20, s20 - 2 * std20

    tr = pd.concat([hi - lo, (hi - cl.shift()).abs(), (lo - cl.shift()).abs()], axis=1).max(axis=1)
    atr10, atr20 = tr.rolling(10).mean(), tr.rolling(20).mean()
    last_atr = float(atr10.dropna().iloc[-1]) if not atr10.dropna().empty else float(cl.iloc[-1]) * 0.005

    hl2 = (hi.values + lo.values) / 2.0
    ca, a10 = cl.values, atr10.values
    ub, lb = hl2 + 3.0 * a10, hl2 - 3.0 * a10
    st_val, st_dir = np.full(len(ca), np.nan), np.ones(len(ca))
    for i in range(1, len(ca)):
        if np.isnan(a10[i]):
            continue
        if np.isfinite(ub[i - 1]):
            ub[i] = ub[i] if (ub[i] < ub[i - 1] or ca[i - 1] > ub[i - 1]) else ub[i - 1]
        if np.isfinite(lb[i - 1]):
            lb[i] = lb[i] if (lb[i] > lb[i - 1] or ca[i - 1] < lb[i - 1]) else lb[i - 1]
        st_dir[i] = (-1 if ca[i] < lb[i] else 1) if st_dir[i - 1] == 1 else (1 if ca[i] > ub[i] else -1)
        st_val[i] = lb[i] if st_dir[i] == 1 else ub[i]

    dcu, dcd = hi.rolling(20).max(), lo.rolling(20).min()
    kc_m = cl.ewm(span=20, adjust=False).mean()
    kcu, kcd = kc_m + 1.5 * atr20, kc_m - 1.5 * atr20

    has_vol = bool("Volume" in cdf and float(cdf["Volume"].sum()) > 0)
    vw = (((hi + lo + cl) / 3.0) * cdf["Volume"]).cumsum() / cdf["Volume"].replace(0, np.nan).cumsum() if has_vol else pd.Series(np.nan, index=cdf.index)

    dl = cl.diff()
    gn = dl.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    ls = (-dl.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rsi14 = 100 - (100 / (1 + gn / ls.replace(0, np.nan)))

    ml = cl.ewm(span=12, adjust=False).mean() - cl.ewm(span=26, adjust=False).mean()
    ms = ml.ewm(span=9, adjust=False).mean()
    mh = ml - ms

    d_dates = pd.to_datetime(cdf.index).date
    uniq_d = sorted(set(d_dates))
    psrc = cdf[d_dates == uniq_d[-2]] if len(uniq_d) >= 2 else cdf.tail(30)
    phi, plo, pcl = float(psrc["High"].max()), float(psrc["Low"].min()), float(psrc["Close"].iloc[-1])
    pp = round((phi + plo + pcl) / 3.0, 2)
    piv = {"r2": round(pp + (phi - plo), 2), "r1": round(2 * pp - plo, 2), "p": pp, "s1": round(2 * pp - phi, 2), "s2": round(pp - (phi - plo), 2)}

    def sarr(arr):
        return [{"time": t, "value": round(float(v), 2)} for t, v in zip(ts_all, arr) if np.isfinite(v)]

    candles = [{"time": t, "open": round(float(o), 2), "high": round(float(h), 2), "low": round(float(l), 2), "close": round(float(c), 2)} for t, o, h, l, c in zip(ts_all, op.values, hi.values, lo.values, cl.values)]
    st_arr = [{"time": t, "value": round(float(v), 2), "color": "#26a69a" if d == 1 else "#ef5350"} for t, v, d in zip(ts_all, st_val, st_dir) if np.isfinite(v)]
    vol_arr = [{"time": t, "value": float(v), "color": "rgba(38,166,154,0.45)" if c >= o else "rgba(239,83,80,0.45)"} for t, v, o, c in zip(ts_all, cdf["Volume"].values, op.values, cl.values) if np.isfinite(v) and v > 0] if has_vol else []
    mh_arr = [{"time": t, "value": round(float(v), 2), "color": "#26a69a" if v >= 0 else "#ef5350"} for t, v in zip(ts_all, mh.values) if np.isfinite(v)]

    payload = {
        "c": candles, "e9": sarr(cdf["EMA9"].values), "e21": sarr(cdf["EMA21"].values),
        "e50": sarr(e50.values), "e200": sarr(e200.values), "s20": sarr(s20.values), "s50": sarr(s50.values),
        "vw": sarr(vw.values), "bbu": sarr(bbu.values), "bbm": sarr(bbm.values), "bbd": sarr(bbd.values),
        "st": st_arr, "dcu": sarr(dcu.values), "dcd": sarr(dcd.values), "kcu": sarr(kcu.values), "kcd": sarr(kcd.values),
        "vol": vol_arr, "rsi": sarr(rsi14.values), "ml": sarr(ml.values), "ms": sarr(ms.values), "mh": mh_arr,
        "piv": piv, "atr": round(last_atr, 2), "hv": has_vol,
    }

    html = """
<style>
*{box-sizing:border-box}
body{margin:0;padding:0;background:#131722;color:#d1d4dc;font-family:-apple-system,BlinkMacSystemFont,sans-serif}
.tb{display:flex;align-items:center;gap:4px;padding:5px 6px;background:#1e222d;border-bottom:1px solid #2a2e39;flex-wrap:wrap}
.ib{background:#2a2e39;color:#d1d4dc;border:none;border-radius:4px;padding:4px 7px;font-size:11px;font-weight:600;cursor:pointer}
.ib.on{background:#2962ff;color:#fff}
.drop{position:relative;display:inline-block}
.dm{display:none;position:absolute;top:27px;left:0;background:#1e222d;border:1px solid #363a45;border-radius:6px;padding:5px;z-index:99;width:215px;max-height:270px;overflow-y:auto;box-shadow:0 6px 18px rgba(0,0,0,.65)}
.dm.show{display:block}
.di{display:flex;align-items:center;justify-content:space-between;padding:4px 6px;font-size:11.5px;border-radius:4px;cursor:pointer}
.di:hover{background:#2a2e39}
.di input{accent-color:#2962ff}
#hint{font-size:10.5px;color:#ffeb3b;margin-left:auto;font-weight:600}
.wrap{display:flex;width:100%}
.lb{width:34px;background:#1e222d;border-right:1px solid #2a2e39;display:flex;flex-direction:column;align-items:center;padding:4px 0;gap:3px;flex-shrink:0}
.t{width:27px;height:26px;background:none;color:#b2b5be;border:none;border-radius:4px;font-size:13px;cursor:pointer;display:flex;align-items:center;justify-content:center}
.t:hover{background:#2a2e39;color:#fff}
.t.on{background:#2962ff;color:#fff}
.t.mag.on{background:#52440f;color:#ffeb3b}
.t.del{color:#ff5252}
.ch{flex:1;min-width:0;display:flex;flex-direction:column}
.cb{position:relative;width:100%;height:415px}
#tvc{width:100%;height:415px}
#cv{position:absolute;top:0;left:0;width:100%;height:415px;pointer-events:none;z-index:10}
#leg{position:absolute;top:5px;left:6px;z-index:15;pointer-events:none;font-size:10.5px;background:rgba(19,23,34,.78);padding:2px 6px;border-radius:4px}
.sp{width:100%;height:100px;border-top:1px solid #2a2e39;display:none;position:relative}
.pl{position:absolute;top:2px;left:6px;font-size:9.5px;color:#9598a1;z-index:5;pointer-events:none}
</style>
<div class="tb">
  <div class="drop">
    <button class="ib on" onclick="togM()">fx Indicators (15) ▾</button>
    <div class="dm" id="im">
      <label class="di"><span>EMA 9 (Blue)</span><input type="checkbox" checked onchange="togS('e9',this.checked)"></label>
      <label class="di"><span>EMA 21 (Orange)</span><input type="checkbox" checked onchange="togS('e21',this.checked)"></label>
      <label class="di"><span>EMA 50 (Purple)</span><input type="checkbox" onchange="togS('e50',this.checked)"></label>
      <label class="di"><span>EMA 200 (White)</span><input type="checkbox" onchange="togS('e200',this.checked)"></label>
      <label class="di"><span>SMA 20 (Cyan)</span><input type="checkbox" onchange="togS('s20',this.checked)"></label>
      <label class="di"><span>SMA 50 (Lime)</span><input type="checkbox" onchange="togS('s50',this.checked)"></label>
      <label class="di"><span id="vwLbl">VWAP (Yellow)</span><input type="checkbox" id="chk_vw" onchange="syncT('vw','qVW',this.checked)"></label>
      <label class="di"><span>Bollinger Bands</span><input type="checkbox" onchange="togG(['bbu','bbm','bbd'],this.checked)"></label>
      <label class="di"><span>Supertrend (10,3)</span><input type="checkbox" id="chk_st" onchange="syncT('st','qST',this.checked)"></label>
      <label class="di"><span>Donchian Channel</span><input type="checkbox" onchange="togG(['dcu','dcd'],this.checked)"></label>
      <label class="di"><span>Keltner Channel</span><input type="checkbox" onchange="togG(['kcu','kcd'],this.checked)"></label>
      <label class="di"><span>Pivot Points (P/R/S)</span><input type="checkbox" onchange="togPiv(this.checked)"></label>
      <label class="di"><span>Volume</span><input type="checkbox" checked onchange="togS('vol',this.checked)"></label>
      <label class="di"><span>RSI (14) Pane</span><input type="checkbox" id="chk_rsi" onchange="syncP('rsiP','qRSI',this.checked)"></label>
      <label class="di"><span>MACD (12,26,9) Pane</span><input type="checkbox" id="chk_macd" onchange="syncP('macdP','qMACD',this.checked)"></label>
    </div>
  </div>
  <button class="ib" id="qST" onclick="qBtn('st','qST','chk_st')">ST</button>
  <button class="ib" id="qVW" onclick="qBtn('vw','qVW','chk_vw')">VWAP</button>
  <button class="ib" id="qRSI" onclick="qPBtn('rsiP','qRSI','chk_rsi')">RSI</button>
  <button class="ib" id="qMACD" onclick="qPBtn('macdP','qMACD','chk_macd')">MACD</button>
  <span id="hint">Cursor | Magnet ON</span>
</div>
<div class="wrap">
  <div class="lb">
    <button class="t on" id="m_none" onclick="setM(null)" title="Cursor">⌖</button>
    <button class="t" id="m_trend" onclick="setM('trend')" title="Trendline">╱</button>
    <button class="t" id="m_ray" onclick="setM('ray')" title="Ray">↗</button>
    <button class="t" id="m_hline" onclick="setM('hline')" title="Horizontal S/R">─</button>
    <button class="t" id="m_fib" onclick="setM('fib')" title="Fib Retracement">≡</button>
    <button class="t" id="m_chan" onclick="setM('chan')" title="Parallel Channel">⫽</button>
    <button class="t" id="m_long" onclick="setM('long')" style="color:#26a69a" title="Long Position">▲</button>
    <button class="t" id="m_short" onclick="setM('short')" style="color:#ef5350" title="Short Position">▼</button>
    <button class="t" id="m_meas" onclick="setM('meas')" title="Measure">📏</button>
    <button class="t" id="m_mark" onclick="setM('mark')" title="Pin Marker">📍</button>
    <button class="t mag on" id="bMag" onclick="togMag()" title="Magnet Snap">🧲</button>
    <button class="t" onclick="undo()" title="Undo">↩</button>
    <button class="t del" onclick="clr()" title="Clear All">🗑</button>
  </div>
  <div class="ch">
    <div class="cb"><div id="leg"></div><div id="tvc"></div><canvas id="cv"></canvas></div>
    <div class="sp" id="rsiP"><div class="pl">RSI (14)</div></div>
    <div class="sp" id="macdP"><div class="pl">MACD (12,26,9)</div></div>
  </div>
</div>
<script src="https://unpkg.com/lightweight-charts@4.2.3/dist/lightweight-charts.standalone.production.js"></script>
<script>
const D = __DATA__;
if (!D.hv) document.getElementById('vwLbl').innerText = 'VWAP (No Vol Data)';
const el = document.getElementById('tvc'), cv = document.getElementById('cv'), ctx = cv.getContext('2d'), leg = document.getElementById('leg');
const baseOpts = {
  layout: { background: { color: '#131722' }, textColor: '#d1d4dc' },
  grid: { vertLines: { color: '#1e222d' }, horzLines: { color: '#1e222d' } },
  crosshair: { mode: LightweightCharts.CrosshairMode.Normal },
  rightPriceScale: { borderColor: '#2a2e39' },
  timeScale: { borderColor: '#2a2e39', timeVisible: true, secondsVisible: false }
};
const chart = LightweightCharts.createChart(el, baseOpts);
const cs = chart.addCandlestickSeries({ upColor: '#26a69a', downColor: '#ef5350', borderVisible: false, wickUpColor: '#26a69a', wickDownColor: '#ef5350' });
cs.setData(D.c);
const addL = (d, col, w, vis, ls) => {
  const s = chart.addLineSeries({ color: col, lineWidth: w, visible: vis, lineStyle: ls || 0, priceLineVisible: false, lastValueVisible: false });
  s.setData(d); return s;
};
const S = {
  e9: addL(D.e9, '#2962ff', 1.5, true), e21: addL(D.e21, '#ff9800', 1.5, true),
  e50: addL(D.e50, '#ab47bc', 1.5, false), e200: addL(D.e200, '#e0e0e0', 2, false),
  s20: addL(D.s20, '#00bcd4', 1.5, false, 2), s50: addL(D.s50, '#8bc34a', 1.5, false, 2),
  vw: addL(D.vw, '#ffeb3b', 1.5, false),
  bbu: addL(D.bbu, 'rgba(0,188,212,0.75)', 1, false), bbm: addL(D.bbm, 'rgba(0,188,212,0.45)', 1, false, 2), bbd: addL(D.bbd, 'rgba(0,188,212,0.75)', 1, false),
  st: addL(D.st, '#26a69a', 2, false),
  dcu: addL(D.dcu, '#f06292', 1, false, 2), dcd: addL(D.dcd, '#f06292', 1, false, 2),
  kcu: addL(D.kcu, '#64b5f6', 1, false, 1), kcd: addL(D.kcd, '#64b5f6', 1, false, 1)
};
S.vol = chart.addHistogramSeries({ priceFormat: { type: 'volume' }, priceScaleId: '', visible: true });
S.vol.priceScale().applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });
S.vol.setData(D.vol);

const rsiC = LightweightCharts.createChart(document.getElementById('rsiP'), baseOpts);
const rsiS = rsiC.addLineSeries({ color: '#ab47bc', lineWidth: 1.5, priceLineVisible: false });
rsiS.setData(D.rsi);
[70, 50, 30].forEach(p => rsiS.createPriceLine({ price: p, color: p === 70 ? '#ef5350' : (p === 30 ? '#26a69a' : '#555'), lineWidth: 1, lineStyle: 2, axisLabelVisible: false }));

const macdC = LightweightCharts.createChart(document.getElementById('macdP'), baseOpts);
const mhS = macdC.addHistogramSeries({ priceLineVisible: false }); mhS.setData(D.mh);
const mlS = macdC.addLineSeries({ color: '#2962ff', lineWidth: 1.5, priceLineVisible: false }); mlS.setData(D.ml);
const msS = macdC.addLineSeries({ color: '#ff9800', lineWidth: 1.5, priceLineVisible: false }); msS.setData(D.ms);

function setLeg(b) {
  if (!b) return;
  const c = b.close >= b.open ? '#26a69a' : '#ef5350';
  leg.innerHTML = 'O <b style="color:' + c + '">' + b.open + '</b> H <b style="color:' + c + '">' + b.high + '</b> L <b style="color:' + c + '">' + b.low + '</b> C <b style="color:' + c + '">' + b.close + '</b>';
}
if (D.c.length) setLeg(D.c[D.c.length - 1]);
chart.subscribeCrosshairMove(p => { if (p && p.seriesData) { const b = p.seriesData.get(cs); if (b) setLeg(b); } });

let syncing = false;
function syncAll(src, r) {
  if (syncing || !r) return;
  syncing = true;
  [chart, rsiC, macdC].forEach(c => { if (c !== src) { try { c.timeScale().setVisibleLogicalRange(r); } catch (e) {} } });
  syncing = false;
}
chart.timeScale().subscribeVisibleLogicalRangeChange(r => { syncAll(chart, r); rd(); });

function togM() { document.getElementById('im').classList.toggle('show'); }
document.addEventListener('click', e => { if (!e.target.closest('.drop')) document.getElementById('im').classList.remove('show'); });
function togS(k, v) { S[k].applyOptions({ visible: v }); }
function togG(ks, v) { ks.forEach(k => S[k].applyOptions({ visible: v })); }
function syncT(k, bid, v) { S[k].applyOptions({ visible: v }); document.getElementById(bid).classList.toggle('on', v); }
function qBtn(k, bid, cid) { const v = !document.getElementById(bid).classList.contains('on'); document.getElementById(cid).checked = v; syncT(k, bid, v); }
function syncP(pid, bid, v) {
  document.getElementById(pid).style.display = v ? 'block' : 'none';
  document.getElementById(bid).classList.toggle('on', v);
  if (v) {
    const w = el.clientWidth, r = chart.timeScale().getVisibleLogicalRange();
    const sc = pid === 'rsiP' ? rsiC : macdC;
    sc.applyOptions({ width: w, height: 100 });
    if (r) try { sc.timeScale().setVisibleLogicalRange(r); } catch (e) {}
  }
}
function qPBtn(pid, bid, cid) { const v = !document.getElementById(bid).classList.contains('on'); document.getElementById(cid).checked = v; syncP(pid, bid, v); }
let pLs = [];
function togPiv(v) {
  pLs.forEach(l => cs.removePriceLine(l)); pLs = [];
  if (v) {
    [['r2','#ef5350','R2'],['r1','#ff6b6b','R1'],['p','#ffeb3b','P'],['s1','#26a69a','S1'],['s2','#00e676','S2']].forEach(([k, c, t]) => {
      pLs.push(cs.createPriceLine({ price: D.piv[k], color: c, lineWidth: 1, lineStyle: 2, title: t }));
    });
  }
}

let mode = null, mag = true, p1 = null, drw = [], mks = [];
const H = {
  trend: 'Trend: Tap 2 candles', ray: 'Ray: Tap 2 candles', hline: 'H-Line: Tap chart',
  fib: 'Fib: Tap High & Low', chan: 'Channel: Tap 2 candles', long: 'Long: Tap Entry',
  short: 'Short: Tap Entry', meas: 'Measure: Tap 2 points', mark: 'Marker: Tap candle'
};
function defHint() { return mag ? 'Cursor | Magnet ON' : 'Cursor'; }
function togMag() { mag = !mag; document.getElementById('bMag').classList.toggle('on', mag); if (!mode) document.getElementById('hint').innerText = defHint(); }
function setM(m) {
  mode = m; p1 = null;
  document.getElementById('im').classList.remove('show');
  document.querySelectorAll('.lb .t').forEach(x => { if (x.id !== 'bMag') x.classList.remove('on'); });
  const a = document.getElementById('m_' + (m || 'none')); if (a) a.classList.add('on');
  document.getElementById('hint').innerText = m ? H[m] : defHint();
  rd();
}
function undo() {
  const x = drw.pop(); p1 = null;
  if (x && x.t === 'mk') { mks.pop(); cs.setMarkers(mks.slice().sort((a, b) => a.time - b.time)); }
  rd();
}
function clr() { drw = []; mks = []; p1 = null; cs.setMarkers([]); setM(null); rd(); }
function xy(p) { const x = chart.timeScale().logicalToCoordinate(p.l), y = cs.priceToCoordinate(p.p); return (x === null || y === null) ? null : { x, y }; }
function pill(txt, x, y, bg, fg) {
  ctx.font = 'bold 10px sans-serif';
  const tw = ctx.measureText(txt).width + 8;
  ctx.fillStyle = bg; ctx.fillRect(x, y - 10, tw, 14);
  ctx.fillStyle = fg; ctx.fillText(txt, x + 4, y);
}
function rd() {
  const w = el.clientWidth, h = el.clientHeight;
  if (!w || !h) return;
  const dpr = window.devicePixelRatio || 1;
  if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) {
    cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr);
  }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  const pw = (chart.timeScale && typeof chart.timeScale().width === 'function' && chart.timeScale().width() > 0) ? chart.timeScale().width() : (w - 65);
  const ph = Math.max(0, h - 26);
  ctx.save(); ctx.beginPath(); ctx.rect(0, 0, pw, ph); ctx.clip();
  if (p1) { const q = xy(p1); if (q) { ctx.fillStyle = '#ffeb3b'; ctx.beginPath(); ctx.arc(q.x, q.y, 4.5, 0, 6.283); ctx.fill(); } }
  drw.forEach(d => {
    if (d.t === 'hline') {
      const y = cs.priceToCoordinate(d.a.p); if (y === null) return;
      ctx.strokeStyle = '#ffeb3b'; ctx.lineWidth = 1.4; ctx.setLineDash([5, 4]);
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(pw, y); ctx.stroke(); ctx.setLineDash([]);
      pill('S/R ' + d.a.p.toFixed(2), 6, y - 3, '#ffeb3b', '#000');
    } else if (d.t === 'trend' || d.t === 'ray') {
      const a = xy(d.a), b = xy(d.b); if (!a || !b) return;
      ctx.strokeStyle = '#2962ff'; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(a.x, a.y);
      if (d.t === 'ray') {
        if (b.x === a.x) ctx.lineTo(a.x, b.y >= a.y ? ph : 0);
        else { const ex = b.x > a.x ? pw : 0; ctx.lineTo(ex, a.y + ((b.y - a.y) / (b.x - a.x)) * (ex - a.x)); }
      } else ctx.lineTo(b.x, b.y);
      ctx.stroke();
      ctx.fillStyle = '#2962ff';
      ctx.beginPath(); ctx.arc(a.x, a.y, 3.2, 0, 6.283); ctx.arc(b.x, b.y, 3.2, 0, 6.283); ctx.fill();
    } else if (d.t === 'chan') {
      const a = xy(d.a), b = xy(d.b); if (!a || !b) return;
      const off = Math.max(Math.abs(d.b.p - d.a.p) * 0.35, D.atr * 2);
      const a2 = xy({ l: d.a.l, p: d.a.p + off }), b2 = xy({ l: d.b.l, p: d.b.p + off }); if (!a2 || !b2) return;
      ctx.fillStyle = 'rgba(41,98,255,0.12)';
      ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.lineTo(b2.x, b2.y); ctx.lineTo(a2.x, a2.y); ctx.closePath(); ctx.fill();
      ctx.strokeStyle = '#2962ff'; ctx.lineWidth = 1.6;
      ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.moveTo(a2.x, a2.y); ctx.lineTo(b2.x, b2.y); ctx.stroke();
    } else if (d.t === 'fib') {
      const a = xy(d.a), b = xy(d.b); if (!a || !b) return;
      const x1 = Math.max(0, Math.min(a.x, b.x)), x2 = Math.min(pw, Math.max(a.x, b.x, x1 + 170));
      const df = d.a.p - d.b.p;
      ctx.strokeStyle = 'rgba(255,235,59,0.5)'; ctx.lineWidth = 1; ctx.setLineDash([4, 3]);
      ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke(); ctx.setLineDash([]);
      let py = null;
      [[0,'#787b86','rgba(120,123,134,0.10)'],[0.236,'#ef5350','rgba(239,83,80,0.12)'],[0.382,'#ff9800','rgba(255,152,0,0.12)'],[0.5,'#4caf50','rgba(76,175,80,0.16)'],[0.618,'#00bcd4','rgba(0,188,212,0.16)'],[0.786,'#2962ff','rgba(41,98,255,0.12)'],[1,'#787b86','rgba(120,123,134,0.10)']].forEach(([r, c, bg]) => {
        const pr = d.b.p + df * r, y = cs.priceToCoordinate(pr); if (y === null) return;
        if (py !== null) { ctx.fillStyle = bg; ctx.fillRect(x1, Math.min(py, y), x2 - x1, Math.abs(y - py)); }
        py = y;
        ctx.strokeStyle = c; ctx.lineWidth = (r === 0.5 || r === 0.618) ? 1.6 : 1;
        ctx.beginPath(); ctx.moveTo(x1, y); ctx.lineTo(x2, y); ctx.stroke();
        pill(r.toFixed(3).replace(/0+$/, '').replace(/\.$/, '') + ' (' + pr.toFixed(1) + ')', x1 + 3, y - 3, 'rgba(19,23,34,0.78)', c);
      });
    } else if (d.t === 'long' || d.t === 'short') {
      const a = xy(d.a); if (!a) return;
      const L = d.t === 'long', tg = L ? d.a.p + 3 * D.atr : d.a.p - 3 * D.atr, sl = L ? d.a.p - 1.5 * D.atr : d.a.p + 1.5 * D.atr;
      const yT = cs.priceToCoordinate(tg), yS = cs.priceToCoordinate(sl); if (yT === null || yS === null) return;
      const bw = Math.min(130, pw - a.x);
      ctx.fillStyle = 'rgba(38,166,154,0.24)'; ctx.fillRect(a.x, Math.min(a.y, yT), bw, Math.abs(a.y - yT));
      ctx.fillStyle = 'rgba(239,83,80,0.24)'; ctx.fillRect(a.x, Math.min(a.y, yS), bw, Math.abs(a.y - yS));
      ctx.strokeStyle = '#d1d4dc'; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(a.x + bw, a.y); ctx.stroke();
      pill('T: ' + tg.toFixed(1), a.x + 3, yT + (L ? 12 : -4), '#26a69a', '#fff');
      pill('SL: ' + sl.toFixed(1), a.x + 3, yS + (L ? -4 : 12), '#ef5350', '#fff');
      pill('1:2', a.x + 3, a.y + 4, '#2962ff', '#fff');
    } else if (d.t === 'meas') {
      const a = xy(d.a), b = xy(d.b); if (!a || !b) return;
      const dp = d.b.p - d.a.p, pct = ((dp / d.a.p) * 100).toFixed(2), bars = Math.abs(Math.round(d.b.l - d.a.l)), col = dp >= 0 ? '#26a69a' : '#ef5350';
      ctx.fillStyle = dp >= 0 ? 'rgba(38,166,154,0.20)' : 'rgba(239,83,80,0.20)';
      ctx.fillRect(Math.min(a.x, b.x), Math.min(a.y, b.y), Math.abs(b.x - a.x), Math.abs(b.y - a.y));
      ctx.strokeStyle = col; ctx.lineWidth = 1.2; ctx.strokeRect(Math.min(a.x, b.x), Math.min(a.y, b.y), Math.abs(b.x - a.x), Math.abs(b.y - a.y));
      pill(dp.toFixed(2) + ' (' + pct + '%) | ' + bars + ' bars', Math.min(a.x, b.x) + 3, Math.max(14, Math.min(a.y, b.y) - 5), col, '#fff');
    }
  });
  ctx.restore();
}

chart.subscribeClick(param => {
  document.getElementById('im').classList.remove('show');
  if (!mode || !param.point) return;
  let pr = cs.coordinateToPrice(param.point.y), lg = chart.timeScale().coordinateToLogical(param.point.x);
  if (pr === null || lg === null) return;
  if (mag && D.c.length) {
    const i = Math.max(0, Math.min(D.c.length - 1, Math.round(lg)));
    const b = D.c[i]; lg = i; pr = pr >= (b.high + b.low) / 2 ? b.high : b.low;
  }
  const pt = { l: lg, p: pr };
  if (mode === 'mark') {
    const i = Math.max(0, Math.min(D.c.length - 1, Math.round(lg)));
    mks.push({ time: D.c[i].time, position: 'aboveBar', color: '#ffeb3b', shape: 'arrowDown', text: pr.toFixed(0) });
    cs.setMarkers(mks.slice().sort((a, b) => a.time - b.time));
    drw.push({ t: 'mk' }); setM(null);
  } else if (mode === 'hline' || mode === 'long' || mode === 'short') {
    drw.push({ t: mode, a: pt }); setM(null);
  } else if (!p1) {
    p1 = pt; document.getElementById('hint').innerText = 'Point 1 locked! Tap 2nd'; rd();
  } else {
    drw.push({ t: mode, a: p1, b: pt }); p1 = null; setM(null);
  }
});

chart.timeScale().fitContent(); rd();
window.addEventListener('resize', () => {
  const w = el.clientWidth;
  chart.applyOptions({ width: w }); rsiC.applyOptions({ width: w }); macdC.applyOptions({ width: w }); rd();
});
</script>
"""
    return html.replace("__DATA__", json.dumps(payload))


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
    sl, t1, t2 = price - 1.5 * atr, price + 1.5 * atr, price + 3.0 * atr
elif ema9 < ema21 and 30 <= rsi <= 55:
    signal = "SELL (Bearish)"
    sl, t1, t2 = price + 1.5 * atr, price - 1.5 * atr, price - 3.0 * atr
else:
    signal = "WAIT (Sideways / Overextended)"
    sl, t1, t2 = support, resistance, resistance + atr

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
            if highs[i] == np.max(highs[i - 2:i + 3]):
                sw_highs.append(float(highs[i]))
            if lows[i] == np.min(lows[i - 2:i + 3]):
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

        vol_sum = float(ldf["Volume"].sum()) if "Volume" in ldf else 0.0
        if vol_sum > 0:
            vwap_val = float((ldf["Close"] * ldf["Volume"]).sum() / vol_sum)
            vwap_txt = f"{vwap_val:.1f} ({'↑' if cur_p > vwap_val else '↓'})"
            avg_vol = float(ldf["Volume"].tail(20).mean())
            cur_vol = float(last["Volume"])
            vol_txt = "HIGH 🔥" if (avg_vol > 0 and cur_vol > avg_vol * 1.5) else "Normal"
        else:
            vwap_txt, vol_txt = "N/A", "N/A"

        try:
            vdf = yf.download("^INDIAVIX", period="2d", interval="1d", progress=False)
            if isinstance(vdf.columns, pd.MultiIndex):
                vdf.columns = vdf.columns.get_level_values(0)
            vix_txt = f"{float(vdf['Close'].iloc[-1]):.2f}" if not vdf.empty else "N/A"
        except Exception:
            vix_txt = "N/A"

        try:
            ddf = yf.download(symbol, period="5d", interval="1d", progress=False)
            if isinstance(ddf.columns, pd.MultiIndex):
                ddf.columns = ddf.columns.get_level_values(0)
            if len(ddf) >= 2:
                pdh_txt, pdl_txt = f"{float(ddf['High'].iloc[-2]):.1f}", f"{float(ddf['Low'].iloc[-2]):.1f}"
            else:
                pdh_txt, pdl_txt = "N/A", "N/A"
        except Exception:
            pdh_txt, pdl_txt = "N/A", "N/A"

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

        sl_dist = max(cur_atr * 1.5, cur_p * 0.002)
        qty = max(1, int(risk_rs / sl_dist))
        ist_now = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%I:%M:%S %p")
        sig_col = "#00c853" if sig == "BUY" else ("#ff5252" if sig == "SELL" else "#ffb300")
        box_html = (
            '<div style="background:#161b22;border:1px solid #2d333b;border-radius:10px;padding:10px 12px;margin-bottom:8px;font-family:sans-serif;">'
            '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">'
            f'<div><span style="font-size:18px;font-weight:700;color:#fff;">{cur_p:.2f}</span>'
            f'<span style="background:{sig_col};color:#000;font-size:11px;font-weight:700;padding:2px 7px;border-radius:5px;margin-left:6px;">{sig}</span></div>'
            f'<span style="font-size:11px;color:#8b949e;">15s | {ist_now}</span></div>'
            f'<div style="font-size:12px;font-weight:600;color:{sr_col};margin-bottom:6px;">{sr_status}</div>'
            '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:6px;text-align:center;margin-bottom:5px;font-size:11px;background:#0d1117;padding:5px;border-radius:6px;color:#c9d1d9;">'
            f'<div><b>VIX:</b> {vix_txt}</div><div><b>1H:</b> {mtf_txt}</div><div><b>Vol:</b> {vol_txt}</div></div>'
            '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:6px;text-align:center;margin-bottom:5px;font-size:11px;background:#0d1117;padding:5px;border-radius:6px;color:#c9d1d9;">'
            f'<div><b>PDH:</b> {pdh_txt}</div><div><b>PDL:</b> {pdl_txt}</div><div><b>VWAP:</b> {vwap_txt}</div></div>'
            '<div style="display:flex;justify-content:space-between;font-size:11px;background:#1c2128;padding:5px 8px;border-radius:6px;margin-bottom:6px;color:#e6edf3;">'
            f'<span><b>Qty (₹{risk_rs} risk):</b> {qty}</span><span><b>SL:</b> {sl_dist:.1f} pts</span></div>'
            '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:6px;text-align:center;margin-bottom:6px;">'
            f'<div style="background:#261619;border-radius:6px;padding:5px 2px;"><div style="font-size:10px;color:#ff6b6b;">R1</div><div style="font-size:13px;font-weight:700;color:#fff;">{r1:.2f}</div></div>'
            f'<div style="background:#261619;border-radius:6px;padding:5px 2px;"><div style="font-size:10px;color:#ff6b6b;">R2</div><div style="font-size:13px;font-weight:700;color:#fff;">{r2:.2f}</div></div>'
            f'<div style="background:#261619;border-radius:6px;padding:5px 2px;"><div style="font-size:10px;color:#ff6b6b;">R3</div><div style="font-size:13px;font-weight:700;color:#fff;">{r3:.2f}</div></div></div>'
            '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:6px;text-align:center;">'
            f'<div style="background:#13261d;border-radius:6px;padding:5px 2px;"><div style="font-size:10px;color:#26a69a;">S1</div><div style="font-size:13px;font-weight:700;color:#fff;">{s1:.2f}</div></div>'
            f'<div style="background:#13261d;border-radius:6px;padding:5px 2px;"><div style="font-size:10px;color:#26a69a;">S2</div><div style="font-size:13px;font-weight:700;color:#fff;">{s2:.2f}</div></div>'
            f'<div style="background:#13261d;border-radius:6px;padding:5px 2px;"><div style="font-size:10px;color:#26a69a;">S3</div><div style="font-size:13px;font-weight:700;color:#fff;">{s3:.2f}</div></div></div></div>'
        )
        st.markdown(box_html, unsafe_allow_html=True)

    live_dynamic_sr()

    tv_link_sym = (
        "NSE:NIFTY" if symbol == "^NSEI" else
        ("NSE:BANKNIFTY" if symbol == "^NSEBANK" else
         ("BSE:SENSEX" if symbol == "^BSESN" else
          ("NSE:" + symbol.replace(".NS", "") if symbol.endswith(".NS") else symbol)))
    )
    st.markdown(
        f'<div style="text-align:right;margin-bottom:4px;"><a href="https://www.tradingview.com/chart/?symbol={tv_link_sym}" target="_blank" style="color:#2962ff;font-size:12px;text-decoration:none;font-weight:600;">Open {tv_link_sym} on TradingView ↗</a></div>',
        unsafe_allow_html=True,
    )

    cdf = fetch_data(symbol, period, interval)
    if not cdf.empty:
        components.html(build_tv_chart(cdf), height=660, scrolling=True)

    st.subheader("Trade Setup Summary")
    st.code(summary_text)
    if st.button("📩 Test / Send Summary to Telegram"):
        ok, msg = send_telegram(summary_text)
        st.success(msg) if ok else st.error(msg)

with tab2:
    st.subheader("Gemini AI Market View")
    if st.button("🤖 Generate AI Analysis"):
        with st.spinner("AI chart analyze kar raha hai..."):
            prompt = (
                "Tum ek disciplined Indian stock/market technical analyst ho. "
                "Is data ke basis par Hinglish mein short, clear analysis do "
                f"(Trend, Key Levels, Risk Warning):\n{summary_text}"
            )
            st.session_state["last_ai"] = ask_gemini(prompt)
    if "last_ai" in st.session_state:
        st.write(st.session_state["last_ai"])
        if st.button("📩 Send AI Analysis to Telegram"):
            ok, msg = send_telegram(f"AI Analysis ({symbol}):\n\n{st.session_state['last_ai'][:3500]}")
            st.success(msg) if ok else st.error(msg)
