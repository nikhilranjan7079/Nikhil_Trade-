from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional
import time
import streamlit as st


@dataclass(frozen=True)
class AssetOIProfile:
    symbol: str
    segment: str  # "NSE_FO" | "MCX_FO" | "CRYPTO_PERP" | "SPOT_NO_OI"
    instrument_key: Optional[str] = None
    expiry: Optional[str] = None


DEFAULT_PROFILES: Dict[str, AssetOIProfile] = {
    "NIFTY": AssetOIProfile("NIFTY 50", "NSE_FO", "NSE_INDEX|Nifty 50", "CURRENT_WEEKLY"),
    "BANKNIFTY": AssetOIProfile("BANKNIFTY", "NSE_FO", "NSE_INDEX|Nifty Bank", "CURRENT_MONTHLY"),
    "GOLDM": AssetOIProfile("MCX GOLDM", "MCX_FO", "MCX_FO|<ACTIVE_GOLDM_KEY>", "05 Feb, 27"),
    "GOLD": AssetOIProfile("MCX GOLD", "MCX_FO", "MCX_FO|<ACTIVE_GOLD_KEY>", "05 Feb, 27"),
    "SILVER": AssetOIProfile("MCX SILVER", "MCX_FO", "MCX_FO|<ACTIVE_SILVER_KEY>", "05 Mar, 27"),
    "CRUDEOIL": AssetOIProfile("MCX CRUDEOIL", "MCX_FO", "MCX_FO|<ACTIVE_CRUDE_KEY>", "JAN"),
    "XAUUSD": AssetOIProfile("XAU/USD", "SPOT_NO_OI"),
    "EURUSD": AssetOIProfile("EUR/USD", "SPOT_NO_OI"),
    "USDINR": AssetOIProfile("USD/INR", "SPOT_NO_OI"),
    "BTCUSDT": AssetOIProfile("BTC/USDT", "CRYPTO_PERP"),
}


def resolve_oi_profile(symbol: str, custom_map: Optional[Dict[str, AssetOIProfile]] = None) -> AssetOIProfile:
    key = (symbol or "").upper().replace("/", "").replace(" ", "")
    catalog = custom_map or DEFAULT_PROFILES
    if key in catalog:
        return catalog[key]
    if "MCX" in key or key.startswith(("GOLD", "SILVER", "CRUDE")):
        return AssetOIProfile(symbol, "MCX_FO")
    if key.endswith(("USDT", "USDC", "PERP")):
        return AssetOIProfile(symbol, "CRYPTO_PERP")
    if key in {"NIFTY", "NIFTY50", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"}:
        return AssetOIProfile(symbol, "NSE_FO")
    return AssetOIProfile(symbol, "SPOT_NO_OI")


@st.cache_data(ttl=25, show_spinner=False)
def _proxy_seller_metrics(symbol: str, df_signature: str, last_high: float, last_low: float, last_close: float, vol_ratio: float) -> Dict[str, Any]:
    rng = max(last_high - last_low, 1e-9)
    upper_wick_pct = round(max(0.0, (last_high - max(last_close, last_low)) / rng) * 100, 1)
    lower_wick_pct = round(max(0.0, (min(last_close, last_high) - last_low) / rng) * 100, 1)

    if upper_wick_pct >= 45 and vol_ratio >= 1.3:
        seller_state = "Heavy Rejection (Sellers Active)"
    elif vol_ratio >= 1.5 and last_close < (last_high + last_low) / 2:
        seller_state = "Supply Push (Volume Selling)"
    elif lower_wick_pct >= 45 and vol_ratio >= 1.3:
        seller_state = "Dip Buying / Absorption"
    else:
        seller_state = "Balanced / Range"

    return {
        "mode": "PROXY_NO_OI",
        "symbol": symbol,
        "seller_state": seller_state,
        "upper_wick_pct": upper_wick_pct,
        "lower_wick_pct": lower_wick_pct,
        "vol_ratio": round(vol_ratio, 2),
        "sig": df_signature,
        "ts": int(time.time()),
    }


def build_oi_state(
    symbol: str,
    df: Any = None,
    upstox_fo_fetcher: Optional[Callable[[AssetOIProfile], Dict[str, Any]]] = None,
    mcx_fo_fetcher: Optional[Callable[[AssetOIProfile], Dict[str, Any]]] = None,
    crypto_oi_fetcher: Optional[Callable[[AssetOIProfile], Dict[str, Any]]] = None,
    custom_map: Optional[Dict[str, AssetOIProfile]] = None,
) -> Dict[str, Any]:
    profile = resolve_oi_profile(symbol, custom_map=custom_map)

    try:
        if profile.segment == "NSE_FO" and upstox_fo_fetcher is not None:
            data = upstox_fo_fetcher(profile)
            return {"ok": True, "mode": "LIVE_OI", "profile": profile, "data": data}

        if profile.segment == "MCX_FO" and mcx_fo_fetcher is not None:
            data = mcx_fo_fetcher(profile)
            return {"ok": True, "mode": "MCX_OI", "profile": profile, "data": data}

        if profile.segment == "CRYPTO_PERP" and crypto_oi_fetcher is not None:
            data = crypto_oi_fetcher(profile)
            return {"ok": True, "mode": "CRYPTO_OI", "profile": profile, "data": data}
    except Exception as exc:
        fallback = _extract_proxy_from_df(profile.symbol, df)
        fallback["error"] = str(exc)
        return {"ok": False, "mode": "PROXY_NO_OI", "profile": profile, "data": fallback}

    return {"ok": True, "mode": "PROXY_NO_OI", "profile": profile, "data": _extract_proxy_from_df(profile.symbol, df)}


def _extract_proxy_from_df(symbol: str, df: Any) -> Dict[str, Any]:
    if df is None or getattr(df, "empty", True):
        return _proxy_seller_metrics(symbol, "empty", 1.0, 0.0, 0.5, 1.0)

    highs = df["High"] if "High" in df else df["high"]
    lows = df["Low"] if "Low" in df else df["low"]
    closes = df["Close"] if "Close" in df else df["close"]
    vols = df["Volume"] if "Volume" in df else (df["volume"] if "volume" in df else None)

    last_high = float(highs.iloc[-1])
    last_low = float(lows.iloc[-1])
    last_close = float(closes.iloc[-1])
    if vols is not None and len(vols) >= 20:
        avg_vol = max(float(vols.tail(20).mean()), 1e-9)
        vol_ratio = float(vols.iloc[-1]) / avg_vol
    else:
        vol_ratio = 1.0

    sig = f"{len(df)}:{round(last_close, 4)}"
    return _proxy_seller_metrics(symbol, sig, last_high, last_low, last_close, vol_ratio)


def render_oi_card(state: Dict[str, Any]) -> None:
    mode = state["mode"]
    profile: AssetOIProfile = state["profile"]
    data = state["data"]

    if not state.get("ok", True) and data.get("error"):
        st.caption(f"OI fallback active ({profile.segment}): {data['error']}")

    if mode == "LIVE_OI":
        c1, c2, c3 = st.columns(3)
        c1.metric("Call OI", f"{int(data.get('call_oi', 0)):,}", f"{int(data.get('chg_call_oi', 0)):+,}")
        c2.metric("Put OI", f"{int(data.get('put_oi', 0)):,}", f"{int(data.get('chg_put_oi', 0)):+,}")
        c3.metric("PCR", data.get("pcr", "-"))
        return

    if mode == "MCX_OI":
        c1, c2, c3 = st.columns(3)
        c1.metric("Futures OI", f"{int(data.get('oi', 0)):,}", f"{int(data.get('chg_oi', 0)):+,}")
        c2.metric("Expiry", profile.expiry or "-")
        c3.metric("Segment", "MCX FO")
        return

    if mode == "CRYPTO_OI":
        c1, c2, c3 = st.columns(3)
        c1.metric("Perp OI", f"{float(data.get('oi', 0)):,.0f}")
        c2.metric("Funding", str(data.get("funding", "-")))
        c3.metric("Vol Ratio", f"{data.get('vol_ratio', 1.0)}x")
        return

    c1, c2, c3 = st.columns(3)
    c1.metric("Seller Zone", data["seller_state"])
    c2.metric("Upper Wick", f"{data['upper_wick_pct']}%")
    c3.metric("Vol Ratio", f"{data['vol_ratio']}x")
