#!/usr/bin/env python3
"""
Swing-trade setup detection, volume profile and trade planning (pure functions).
Bars: list of {"date","open","high","low","close","volume"} oldest first.
"""

from __future__ import annotations

import math
from collections.abc import Sequence


# ------------------------------------------------------------ indicators
def sma(vals: Sequence[float], n: int, end: int | None = None) -> float | None:
    end = len(vals) - 1 if end is None else end
    if end + 1 < n:
        return None
    return sum(vals[end - n + 1 : end + 1]) / n


def ema_series(vals: Sequence[float], n: int) -> list[float]:
    k = 2 / (n + 1)
    out, e = [], None
    for v in vals:
        e = v if e is None else v * k + e * (1 - k)
        out.append(e)
    return out


def atr(bars: Sequence[dict], n: int = 14) -> float | None:
    if len(bars) <= n:
        return None
    trs = [
        max(b["high"] - b["low"], abs(b["high"] - p["close"]), abs(b["low"] - p["close"]))
        for p, b in zip(bars[-n - 1 : -1], bars[-n:])
    ]
    return sum(trs) / n


def rsi(closes: Sequence[float], n: int = 14) -> float | None:
    """Wilder RSI on the full series."""
    if len(closes) <= n:
        return None
    gains = [max(0, closes[i] - closes[i - 1]) for i in range(1, len(closes))]
    losses = [max(0, closes[i - 1] - closes[i]) for i in range(1, len(closes))]
    ag, al = sum(gains[:n]) / n, sum(losses[:n]) / n
    for g, loss in zip(gains[n:], losses[n:]):
        ag, al = (ag * (n - 1) + g) / n, (al * (n - 1) + loss) / n
    if al == 0:
        return 100.0
    return 100 - 100 / (1 + ag / al)


def swing_highs(bars: Sequence[dict], left: int = 5, right: int = 5) -> list[float]:
    out = []
    for i in range(left, len(bars) - right):
        h = bars[i]["high"]
        if all(h >= bars[j]["high"] for j in range(i - left, i + right + 1)):
            out.append(h)
    return out


# --------------------------------------------------------- volume profile
def volume_profile(
    bars: Sequence[dict], lookback: int = 60, bins: int = 40, value_area: float = 0.70
) -> dict:
    """Distribute each bar's volume evenly across its high-low range."""
    w = bars[-lookback:]
    lo, hi = min(b["low"] for b in w), max(b["high"] for b in w)
    if hi <= lo:
        return {}
    step = (hi - lo) / bins
    hist = [0.0] * bins
    for b in w:
        a = int((b["low"] - lo) / step)
        z = min(bins - 1, int((b["high"] - lo) / step))
        a = min(a, z)
        share = b["volume"] / (z - a + 1)
        for k in range(a, z + 1):
            hist[k] += share
    total = sum(hist)
    poc = max(range(bins), key=lambda k: hist[k])
    # expand value area from POC
    lo_i = hi_i = poc
    acc = hist[poc]
    while acc < total * value_area and (lo_i > 0 or hi_i < bins - 1):
        up = hist[hi_i + 1] if hi_i < bins - 1 else -1
        dn = hist[lo_i - 1] if lo_i > 0 else -1
        if up >= dn:
            hi_i += 1
            acc += up
        else:
            lo_i -= 1
            acc += dn
    mid = lambda k: lo + (k + 0.5) * step  # noqa: E731
    avg = total / bins
    hvn = [
        mid(k)
        for k in range(1, bins - 1)
        if hist[k] > hist[k - 1] and hist[k] >= hist[k + 1] and hist[k] > 1.3 * avg
    ]
    lvn = [
        mid(k)
        for k in range(1, bins - 1)
        if hist[k] < hist[k - 1] and hist[k] <= hist[k + 1] and hist[k] < 0.6 * avg
    ]
    return {
        "poc": mid(poc),
        "vah": lo + (hi_i + 1) * step,
        "val": lo + lo_i * step,
        "hvn": hvn,
        "lvn": lvn,
        "range_low": lo,
        "range_high": hi,
        "lookback": len(w),
    }


# ---------------------------------------------------------------- setups
def _ctx(bars):
    closes = [b["close"] for b in bars]
    vols = [b["volume"] for b in bars]
    e20 = ema_series(closes, 20)
    return {
        "closes": closes,
        "vols": vols,
        "price": closes[-1],
        "ema20": e20[-1],
        "sma50": sma(closes, 50),
        "sma200": sma(closes, 200),
        "sma50_prev": sma(closes, 50, len(closes) - 11),
        "atr": atr(bars, 14),
        "avg_vol50": sma(vols, 50),
    }


def uptrend(c) -> bool:
    ok = c["sma50"] and c["price"] > c["sma50"] and c["sma50_prev"] and c["sma50"] > c["sma50_prev"]
    if c["sma200"]:
        ok = ok and c["sma50"] > c["sma200"]
    return bool(ok)


def detect_setups(bars: Sequence[dict]) -> list[dict]:
    if len(bars) < 60:
        return []
    c = _ctx(bars)
    out = []
    last, prev = bars[-1], bars[-2]
    a = c["atr"] or 0
    up = uptrend(c)

    # 1. Pullback to rising 20 EMA / 50 SMA
    if up:
        hi10 = max(b["high"] for b in bars[-10:])
        depth = (hi10 - c["price"]) / hi10 * 100
        recent_low = min(b["low"] for b in bars[-3:])
        for name, ma in (("20EMA", c["ema20"]), ("50SMA", c["sma50"])):
            if ma and recent_low <= ma * 1.015 and c["price"] >= ma * 0.995 and 3 <= depth <= 15:
                pull_vol = sum(c["vols"][-5:]) / 5
                out.append(
                    {
                        "setup": f"PULLBACK_{name}",
                        "trigger": last["high"],
                        "stop": min(recent_low, ma - 0.5 * a),
                        "notes": f"{depth:.1f}% off 10-day high, tagged {name}; pullback volume "
                        f"{pull_vol / c['avg_vol50']:.2f}× avg",
                        "volume_dry_up": pull_vol < c["avg_vol50"],
                    }
                )
                break

    # 2. Bull flag: pole >= 15% within <= 15 bars, then 3-15 bar tight flag retracing <= 50%
    for flag_len in range(3, 16):
        pole_end = len(bars) - 1 - flag_len
        if pole_end < 20:
            break
        pole_start_idx = min(range(pole_end - 15, pole_end), key=lambda i: bars[i]["low"])
        pole_low, pole_high = bars[pole_start_idx]["low"], bars[pole_end]["high"]
        if pole_high / pole_low - 1 < 0.15:
            continue
        flag = bars[pole_end + 1 :]
        f_hi, f_lo = max(b["high"] for b in flag), min(b["low"] for b in flag)
        retrace = (pole_high - f_lo) / (pole_high - pole_low)
        if (
            f_hi <= pole_high * 1.01
            and retrace <= 0.5
            and (f_hi - f_lo) <= 0.5 * (pole_high - pole_low)
        ):
            fv = sum(b["volume"] for b in flag) / len(flag)
            pv = sum(b["volume"] for b in bars[pole_start_idx : pole_end + 1]) / (
                pole_end - pole_start_idx + 1
            )
            out.append(
                {
                    "setup": "BULL_FLAG",
                    "trigger": f_hi,
                    "stop": f_lo,
                    "notes": f"pole +{(pole_high / pole_low - 1) * 100:.0f}%, {flag_len}-bar flag retracing "
                    f"{retrace * 100:.0f}%, flag volume {fv / pv:.2f}× pole volume",
                    "volume_dry_up": fv < pv,
                    "measured_move": f_hi + (pole_high - pole_low),
                }
            )
            break

    # 3. Inside day / NR7 in an uptrend
    if up:
        inside = last["high"] <= prev["high"] and last["low"] >= prev["low"]
        ranges = [b["high"] - b["low"] for b in bars[-7:]]
        nr7 = ranges[-1] == min(ranges)
        if inside or nr7:
            out.append(
                {
                    "setup": "INSIDE_DAY" if inside else "NR7",
                    "trigger": last["high"],
                    "stop": last["low"],
                    "notes": "volatility contraction bar in uptrend",
                    "volume_dry_up": last["volume"] < c["avg_vol50"],
                }
            )

    # 4. Tight base just below 20-bar high
    hi20 = max(b["high"] for b in bars[-21:-1])
    lo20 = min(b["low"] for b in bars[-21:-1])
    if up and (hi20 - lo20) / hi20 <= 0.15 and c["price"] >= hi20 * 0.98 and c["price"] <= hi20:
        out.append(
            {
                "setup": "BASE_BREAKOUT",
                "trigger": hi20,
                "stop": max(lo20, hi20 - 2.5 * a),
                "notes": f"20-bar range {(hi20 - lo20) / hi20 * 100:.1f}%, price within 2% of top",
                "volume_dry_up": sum(c["vols"][-5:]) / 5 < c["avg_vol50"],
            }
        )

    # 5. Oversold bounce above 200 SMA (RSI(2) < 10)
    r2 = rsi(c["closes"][-60:], 2)
    if c["sma200"] and c["price"] > c["sma200"] and r2 is not None and r2 < 10:
        out.append(
            {
                "setup": "OVERSOLD_BOUNCE",
                "trigger": last["high"],
                "stop": c["price"] - 2 * a,
                "notes": f"RSI(2) {r2:.1f} with price above the 200-day MA; mean-reversion, short holding period",
                "volume_dry_up": None,
                "mean_reversion_target": sma(c["closes"], 5),
            }
        )
    for s in out:
        s["uptrend"] = up
    return out


# ------------------------------------------------------------- planning
def plan_trade(
    bars: Sequence[dict],
    setup: dict,
    profile: dict,
    account: float | None = None,
    risk_pct: float = 1.0,
    max_position_pct: float = 25.0,
) -> dict:
    c = _ctx(bars)
    a = c["atr"] or 0
    entry = round(setup["trigger"] * 1.001 + 0.01, 2)
    stop = round(setup["stop"], 2)
    if entry - stop < 0.5 * a:  # stop too tight for noise
        stop = round(entry - 0.5 * a, 2)
    risk = entry - stop
    plan = {
        **setup,
        "entry": entry,
        "stop": stop,
        "risk_per_share": risk,
        "risk_pct": risk / entry * 100 if entry else None,
        "risk_atr": risk / a if a else None,
    }
    if risk <= 0:
        plan["valid"] = False
        plan["invalid_reason"] = "stop above entry"
        return plan
    plan["target_2r"] = round(entry + 2 * risk, 2)
    plan["target_3r"] = round(entry + 3 * risk, 2)
    # structural resistance above entry: swing highs, HVNs, VAH, 52w high
    levels = [h for h in swing_highs(bars[-250:]) if h > entry * 1.005]
    levels += [h for h in profile.get("hvn", []) if h > entry * 1.005]
    if profile.get("vah", 0) > entry * 1.005:
        levels.append(profile["vah"])
    hi52 = max(b["high"] for b in bars[-252:])
    if hi52 > entry * 1.005:
        levels.append(hi52)
    if setup.get("measured_move"):
        levels.append(setup["measured_move"])
    if setup.get("mean_reversion_target") and setup["mean_reversion_target"] > entry:
        levels.append(setup["mean_reversion_target"])
    plan["next_resistance"] = round(min(levels), 2) if levels else None
    plan["rr_to_resistance"] = (
        (plan["next_resistance"] - entry) / risk if plan["next_resistance"] else None
    )
    plan["blue_sky"] = not levels
    plan["valid"] = plan["risk_atr"] is None or plan["risk_atr"] <= 3.5
    if not plan["valid"]:
        plan["invalid_reason"] = f"stop {plan['risk_atr']:.1f} ATR away (> 3.5)"
    if account:
        by_risk = math.floor(account * risk_pct / 100 / risk)
        by_cap = math.floor(account * max_position_pct / 100 / entry)
        plan["shares"] = max(0, min(by_risk, by_cap))
        plan["position_value"] = plan["shares"] * entry
        plan["dollar_risk"] = plan["shares"] * risk
        plan["capped_by_max_position"] = by_cap < by_risk
    # quality 0-100
    q = 0
    q += 25 if setup.get("uptrend") else 0
    q += 15 if setup.get("volume_dry_up") else 0
    rr = plan["rr_to_resistance"]
    q += (
        25
        if plan["blue_sky"] or (rr and rr >= 3)
        else 15
        if rr and rr >= 2
        else 5
        if rr and rr >= 1.5
        else 0
    )
    q += (
        15
        if plan["risk_atr"] and plan["risk_atr"] <= 1.5
        else 8
        if plan["risk_atr"] and plan["risk_atr"] <= 2.5
        else 0
    )
    q += 10 if c["sma200"] and c["price"] > c["sma200"] else 0
    q += 10 if setup["setup"] in ("BULL_FLAG", "BASE_BREAKOUT", "PULLBACK_20EMA") else 5
    plan["quality"] = q if plan["valid"] else 0
    return plan
