import os
import time
import html
import requests
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime
from zoneinfo import ZoneInfo
from google import genai

IST = ZoneInfo("Asia/Kolkata")

# GitHub Secrets se load hoga
TG_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TG_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

SYMBOL = os.getenv("SYMBOL", "^NSEI")               # ^NSEI (NIFTY) ya ^NSEBANK (BANKNIFTY)
NAME = "NIFTY" if SYMBOL == "^NSEI" else "BANKNIFTY"
STEP = 50 if NAME == "NIFTY" else 100

ALERT_MODE = os.getenv("ALERT_MODE", "EVERY_MINUTE").upper()  # EVERY_MINUTE ya SHIFT_ONLY
SPOT_JUMP_LIMIT = float(os.getenv("SPOT_JUMP_LIMIT", "25"))   # 1-min sharp move alert
VIX_JUMP_LIMIT = float(os.getenv("VIX_JUMP_LIMIT", "0.35"))
COOLDOWN_MINUTES = int(os.getenv("COOLDOWN_MINUTES", "15"))
SESSION_END_HHMM = os.getenv("SESSION_END_HHMM", "15:32")


def send_telegram(msg: str):
    if not TG_BOT_TOKEN or not TG_CHAT_ID:
        print("Telegram credentials missing.")
        return
    url = f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage"
    try:
        r = requests.post(
            url,
            json={"chat_id": TG_CHAT_ID, "text": msg, "parse_mode": "HTML"},
            timeout=10,
        )
        if r.status_code != 200:
            print("Telegram error:", r.status_code, r.text)
    except Exception as e:
        print("Telegram exception:", e)


def clean_df(df: pd.DataFrame) -> pd.DataFrame:
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    return df.dropna(subset=["Close"])


def fetch_india_vix():
    try:
        vdf = clean_df(yf.Ticker("^INDIAVIX").history(period="2d", interval="5m"))
        if not vdf.empty:
            curr = round(float(vdf["Close"].iloc[-1]), 2)
            prev = round(float(vdf["Close"].iloc[0]), 2)
            return curr, round(curr - prev, 2)
    except Exception:
        pass
    return None, None


def fetch_fii_dii():
    try:
        sess = requests.Session()
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Referer": "https://www.nseindia.com/reports/fii-dii",
        }
        sess.get("https://www.nseindia.com", headers=headers, timeout=8)
        r = sess.get("https://www.nseindia.com/api/fiidiiTradeReact", headers=headers, timeout=10)
        if r.status_code == 200:
            return " | ".join(
                f"{x.get('category','')}: ₹{x.get('netValue','0')} Cr ({x.get('date','')})"
                for x in r.json()
            )
    except Exception:
        pass
    return "EOD data auto-fetch unavailable"


def ai_quick_note(context: str) -> str:
    if not GEMINI_API_KEY:
        return ""
    try:
        client = genai.Client(api_key=GEMINI_API_KEY)
        prompt = (
            "Niche diye gaye live Indian market setup par sirf 2 chhoti Hinglish lines mein sharp view aur main risk batao (plain text, no markdown):\n"
            + context
        )
        res = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        return html.escape(res.text.strip())
    except Exception:
        return ""


def get_live_analysis():
    df5 = clean_df(yf.Ticker(SYMBOL).history(period="5d", interval="5m"))
    df1 = clean_df(yf.Ticker(SYMBOL).history(period="1d", interval="1m"))
    if df5.empty:
        return None

    spot = round(float(df1["Close"].iloc[-1]), 2) if not df1.empty else round(float(df5["Close"].iloc[-1]), 2)

    df5["EMA20"] = df5["Close"].ewm(span=20, adjust=False).mean()
    df5["EMA50"] = df5["Close"].ewm(span=50, adjust=False).mean()

    delta = df5["Close"].diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    df5["RSI"] = 100 - (100 / (1 + gain / loss.replace(0, np.nan)))

    ema20 = round(float(df5["EMA20"].iloc[-1]), 2)
    ema50 = round(float(df5["EMA50"].iloc[-1]), 2)
    rsi = round(float(df5["RSI"].iloc[-1]), 2) if pd.notna(df5["RSI"].iloc[-1]) else 50.0

    if ema20 > ema50 and rsi >= 58:
        trend = "Strong Bullish"
    elif ema20 > ema50:
        trend = "Bullish"
    elif ema20 < ema50 and rsi <= 42:
        trend = "Strong Bearish"
    else:
        trend = "Bearish"

    window = 5
    highs = df5["High"][df5["High"] == df5["High"].rolling(window * 2 + 1, center=True).max()].dropna()
    lows = df5["Low"][df5["Low"] == df5["Low"].rolling(window * 2 + 1, center=True).min()].dropna()

    resistances = sorted({round(float(x), 1) for x in highs if x > spot})[:2]
    supports = sorted({round(float(x), 1) for x in lows if x < spot}, reverse=True)[:2]

    sup_1 = supports[0] if supports else round(spot - STEP, 1)
    res_1 = resistances[0] if resistances else round(spot + STEP, 1)

    return {
        "spot": spot,
        "ema20": ema20,
        "ema50": ema50,
        "rsi": rsi,
        "trend": trend,
        "sup_1": sup_1,
        "res_1": res_1,
        "supports": supports,
        "resistances": resistances,
    }


def evaluate_setup(info: dict, spot_move: float):
    spot = info["spot"]
    atm = int(round(spot / STEP) * STEP)

    # Bullish Breakout / Strong Momentum Setup
    if info["trend"] == "Strong Bullish" and spot > info["ema20"] and spot_move >= 10:
        strike = atm - STEP  # 1-Step ITM Call
        risk = round(max(min(spot - info["sup_1"], STEP * 1.0), STEP * 0.6), 1)
        return {
            "signal": "BULLISH",
            "option": f"{NAME} {strike} CE (1-Step ITM)",
            "entry_spot": spot,
            "sl_spot": round(spot - risk, 1),
            "t1_spot": round(spot + risk * 1.5, 1),
            "t2_spot": round(spot + risk * 2.5, 1),
            "t1_hit": False,
        }

    # Bearish Breakdown / Strong Momentum Setup
    if info["trend"] == "Strong Bearish" and spot < info["ema20"] and spot_move <= -10:
        strike = atm + STEP  # 1-Step ITM Put
        risk = round(max(min(info["res_1"] - spot, STEP * 1.0), STEP * 0.6), 1)
        return {
            "signal": "BEARISH",
            "option": f"{NAME} {strike} PE (1-Step ITM)",
            "entry_spot": spot,
            "sl_spot": round(spot + risk, 1),
            "t1_spot": round(spot - risk * 1.5, 1),
            "t2_spot": round(spot - risk * 2.5, 1),
            "t1_hit": False,
        }

    return None


def track_active_trade(trade: dict, spot: float, now: datetime):
    now_str = now.strftime("%H:%M")
    is_bull = trade["signal"] == "BULLISH"
    pts = round(spot - trade["entry_spot"], 1) if is_bull else round(trade["entry_spot"] - spot, 1)

    if (now.hour, now.minute) >= (15, 20):
        send_telegram(
            f"⏰ <b>INTRADAY CLOSE EXIT ({now_str} IST)</b>\n"
            f"📌 {trade['option']} | Spot: {spot} ({pts:+.1f} spot pts)\n"
            f"Market close hone wala hai — position exit karein."
        )
        return None

    t2_done = (spot >= trade["t2_spot"]) if is_bull else (spot <= trade["t2_spot"])
    if t2_done:
        send_telegram(
            f"🚀 <b>TARGET 2 HIT! ({now_str} IST)</b>\n"
            f"📌 <b>Option:</b> {trade['option']}\n"
            f"💰 Spot: {trade['entry_spot']} → {spot} (<b>+{pts} spot pts</b>)"
        )
        return None

    t1_done = (spot >= trade["t1_spot"]) if is_bull else (spot <= trade["t1_spot"])
    if not trade["t1_hit"] and t1_done:
        trade["t1_hit"] = True
        trade["sl_spot"] = trade["entry_spot"]
        send_telegram(
            f"🎯 <b>TARGET 1 HIT! ({now_str} IST)</b>\n"
            f"📌 <b>Option:</b> {trade['option']}\n"
            f"💰 Spot: {trade['entry_spot']} → {spot} (<b>+{pts} spot pts</b>)\n"
            f"🛡️ 50% profit book karein aur SL cost par trail karein. Next Target Spot: {trade['t2_spot']}"
        )
        return trade

    sl_done = (spot <= trade["sl_spot"]) if is_bull else (spot >= trade["sl_spot"])
    if sl_done:
        tag = "COST-TO-COST TRAIL EXIT" if trade["t1_hit"] else "STOP LOSS HIT"
        send_telegram(
            f"🛑 <b>{tag} ({now_str} IST)</b>\n"
            f"📌 <b>Option:</b> {trade['option']}\n"
            f"💰 Spot: {trade['entry_spot']} → {spot} ({pts:+.1f} spot pts)"
        )
        return None

    return trade


def main():
    end_h, end_m = map(int, SESSION_END_HHMM.split(":"))
    now = datetime.now(IST)
    if now.weekday() >= 5:
        print("Weekend hai, market band hai.")
        return

    fii_dii = fetch_fii_dii()
    send_telegram(
        f"🟢 <b>{NAME} 100% FREE BOT STARTED</b> ({now.strftime('%H:%M')} IST)\n"
        f"<b>Mode:</b> {ALERT_MODE} | <b>Auto Trade Tracker:</b> ON\n"
        f"<b>Latest FII/DII (EOD):</b> {html.escape(fii_dii)}"
    )

    prev_spot = None
    prev_vix = None
    prev_sup = None
    prev_res = None
    active_trade = None
    last_setup_time = None

    while True:
        now = datetime.now(IST)
        if (now.hour, now.minute) < (9, 15):
            time.sleep(20)
            continue
        if (now.hour, now.minute) >= (end_h, end_m):
            send_telegram(f"🔴 <b>{NAME} Session Ended</b> ({now.strftime('%H:%M')} IST)")
            break

        try:
            info = get_live_analysis()
            vix, vix_chg = fetch_india_vix()
            if not info:
                time.sleep(60)
                continue

            spot = info["spot"]

            # 1. Active trade ka SL/Target track karein
            if active_trade is not None:
                active_trade = track_active_trade(active_trade, spot, now)

            spot_move = round(spot - prev_spot, 1) if prev_spot is not None else 0.0
            shifts = []

            if prev_spot is not None:
                if abs(spot_move) >= SPOT_JUMP_LIMIT:
                    dir_tag = "Sharp Rally 📈" if spot_move > 0 else "Sharp Fall 📉"
                    shifts.append(f"⚡ <b>1m {dir_tag}:</b> {prev_spot} → {spot} ({spot_move:+.1f} pts)")
                if prev_res and spot > prev_res:
                    shifts.append(f"🟢 <b>Resistance Breakout:</b> Spot crossed {prev_res}")
                if prev_sup and spot < prev_sup:
                    shifts.append(f"🔴 <b>Support Breakdown:</b> Spot broke below {prev_sup}")
                if vix and prev_vix and abs(vix - prev_vix) >= VIX_JUMP_LIMIT:
                    shifts.append(f"🌪️ <b>India VIX Spike:</b> {prev_vix} → {vix}")

            # 2. Naya Setup check karein (9:25 AM - 3:05 PM)
            in_window = (9, 25) <= (now.hour, now.minute) <= (15, 5)
            cd_ok = (last_setup_time is None) or ((now - last_setup_time).total_seconds() >= COOLDOWN_MINUTES * 60)

            if active_trade is None and in_window and cd_ok and prev_spot is not None:
                setup = evaluate_setup(info, spot_move)
                if setup:
                    active_trade = setup
                    last_setup_time = now
                    emoji = "🟢" if setup["signal"] == "BULLISH" else "🔴"
                    note = ai_quick_note(
                        f"{NAME} {setup['signal']} Spot {spot}, RSI {info['rsi']}, EMA20 {info['ema20']}, "
                        f"Sup {info['sup_1']}, Res {info['res_1']}, VIX {vix}"
                    )
                    ai_blk = f"\n🤖 <b>AI View:</b> {note}\n" if note else ""
                    send_telegram(
                        f"{emoji} <b>{NAME} {setup['signal']} TRADE SETUP</b> ({now.strftime('%H:%M')} IST)\n"
                        f"━━━━━━━━━━━━━━━━━━━━\n"
                        f"📌 <b>Best Option:</b> {setup['option']}\n"
                        f"💰 <b>Spot Entry:</b> {setup['entry_spot']}\n"
                        f"🛑 <b>Spot SL:</b> {setup['sl_spot']} (Option SL: ~12%)\n"
                        f"🎯 <b>Spot Target 1:</b> {setup['t1_spot']} (1:1.5)\n"
                        f"🎯 <b>Spot Target 2:</b> {setup['t2_spot']} (1:2.5)\n"
                        f"━━━━━━━━━━━━━━━━━━━━\n"
                        f"📊 Trend: {info['trend']} | RSI: {info['rsi']} | VIX: {vix}"
                        f"{ai_blk}"
                        f"⚠️ Groww par is 1-Step ITM strike ka LTP dekh kar strict SL lagayein."
                    )

            # 3. 1-Min Pulse ya Shift Alert
            vix_txt = f"{vix} ({vix_chg:+.2f})" if vix is not None else "N/A"
            if shifts or ALERT_MODE == "EVERY_MINUTE":
                header = f"🚨 <b>{NAME} BREAKOUT / SHIFT</b>" if shifts else f"⏱️ <b>{NAME} 1-Min Pulse</b>"
                tr_txt = ""
                if active_trade:
                    p_now = round(spot - active_trade["entry_spot"], 1) if active_trade["signal"] == "BULLISH" else round(active_trade["entry_spot"] - spot, 1)
                    tr_txt = f"\n📌 <b>Active:</b> {active_trade['option']} ({p_now:+.1f} spot pts | SL {active_trade['sl_spot']})\n"

                body = (
                    f"{header} ({now.strftime('%H:%M')} IST)\n"
                    f"<b>Spot:</b> {spot} ({spot_move:+.1f}) | <b>VIX:</b> {vix_txt}\n"
                    f"<b>Trend:</b> {info['trend']} | <b>RSI:</b> {info['rsi']}\n"
                    f"<b>Sup:</b> {info['sup_1']} | <b>Res:</b> {info['res_1']}"
                    f"{tr_txt}"
                )
                if shifts:
                    body += "\n<b>⚠️ ALERTS:</b>\n" + "\n".join(shifts)
                send_telegram(body)

            prev_spot = spot
            prev_vix = vix
            prev_sup = info["sup_1"]
            prev_res = info["res_1"]

        except Exception as e:
            print(f"[{now.strftime('%H:%M:%S')}] Error:", e)

        time.sleep(60)


if __name__ == "__main__":
    main()
