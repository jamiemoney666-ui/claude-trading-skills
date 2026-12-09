#!/usr/bin/env python3
"""
Pure calculation functions for the Relative Strength Momentum Scanner.
No network access here - everything takes OHLCV bar lists (oldest first):
    [{"date": "2026-01-02", "open":.., "high":.., "low":.., "close":.., "volume":..}, ...]

See references/rs_rating_methodology.md for the reasoning behind each metric.
"""

from __future__ import annotations

from collections.abc import Sequence

# Trading-day lookbacks
Q = 63  # ~1 quarter
M = 21  # ~1 month
YEAR = 252
RS_WEIGHTS = (0.4, 0.2, 0.2, 0.2)  # most recent quarter first (IBD-style)


# ---------------------------------------------------------------- basics
def sma(values: Sequence[float], n: int, end: int | None = None) -> float | None:
    """Simple moving average of the n values ending at index `end` (inclusive, default last)."""
    end = len(values) - 1 if end is None else end
    if end + 1 < n or end < 0:
        return None
    window = values[end - n + 1 : end + 1]
    return sum(window) / n


def roc(closes: Sequence[float], n: int, end: int | None = None) -> float | None:
    """Rate of change in % over n bars ending at `end`."""
    end = len(closes) - 1 if end is None else end
    if end - n < 0 or closes[end - n] == 0:
        return None
    return (closes[end] / closes[end - n] - 1) * 100


def atr(bars: Sequence[dict], n: int = 14, end: int | None = None) -> float | None:
    end = len(bars) - 1 if end is None else end
    if end < n:
        return None
    trs = []
    for i in range(end - n + 1, end + 1):
        hi, lo, pc = bars[i]["high"], bars[i]["low"], bars[i - 1]["close"]
        trs.append(max(hi - lo, abs(hi - pc), abs(lo - pc)))
    return sum(trs) / n


def percentile_rank(value: float, population: Sequence[float]) -> int:
    """IBD-style 1-99 rank: share of the population the value beats."""
    pop = [p for p in population if p is not None]
    if not pop:
        return 0
    below = sum(1 for p in pop if p < value)
    equal = sum(1 for p in pop if p == value)
    pct = (below + 0.5 * equal) / len(pop) * 100
    return max(1, min(99, int(round(pct))))


# ------------------------------------------------------ relative strength
def weighted_rs_score(closes: Sequence[float], end: int | None = None) -> float | None:
    """
    IBD-style weighted 12-month performance.
    Splits the last 252 bars into four quarters and weights their returns
    40% (latest quarter) / 20% / 20% / 20%. Returned as a growth multiple - 1, in %.
    """
    end = len(closes) - 1 if end is None else end
    if end - YEAR < 0:
        return None
    score = 0.0
    for k, w in enumerate(RS_WEIGHTS):
        a, b = end - (k + 1) * Q, end - k * Q
        if closes[a] <= 0:
            return None
        score += w * (closes[b] / closes[a] - 1)
    return score * 100


def weighted_rs_score_partial(closes: Sequence[float]) -> float | None:
    """Fallback for recent listings with 126-251 bars: re-weights available quarters."""
    n = len(closes) - 1
    quarters = min(4, n // Q)
    if quarters < 2:
        return None
    ws = RS_WEIGHTS[:quarters]
    total = sum(ws)
    score = 0.0
    for k, w in enumerate(ws):
        a, b = n - (k + 1) * Q, n - k * Q
        score += (w / total) * (closes[b] / closes[a] - 1)
    return score * 100


def align_to_benchmark(
    bars: Sequence[dict], bench: Sequence[dict]
) -> tuple[list[dict], list[float]]:
    """Return stock bars and benchmark closes restricted to common dates."""
    bmap = {b["date"]: b["close"] for b in bench}
    sb, bc = [], []
    for b in bars:
        if b["date"] in bmap:
            sb.append(b)
            bc.append(bmap[b["date"]])
    return sb, bc


def rs_line_stats(closes: Sequence[float], bench_closes: Sequence[float]) -> dict:
    """RS line = stock / benchmark. Flags new highs (incl. 'RS leads price' blue-dot signal)."""
    rs = [c / b for c, b in zip(closes, bench_closes) if b]
    if len(rs) < 60:
        return {}
    look = min(YEAR, len(rs))
    window = rs[-look:]
    rs_high = max(window)
    price_high = max(closes[-look:])
    rs_new_high = rs[-1] >= rs_high * 0.999
    price_new_high = closes[-1] >= price_high * 0.999
    slope = (rs[-1] / rs[-M] - 1) * 100 if len(rs) > M else None
    return {
        "rs_line_pct_from_high": (rs[-1] / rs_high - 1) * 100,
        "rs_line_new_high": rs_new_high,
        "rs_leads_price": rs_new_high and not price_new_high,
        "rs_line_1m_change_pct": slope,
        "rs_line_series": rs[-126:],
    }


# ------------------------------------------------------ momentum change
def momentum_acceleration(closes: Sequence[float]) -> dict:
    """
    Compare 3-month ROC now vs one month ago, and 1-month ROC vs the prior month.
    Classification:
      ACCELERATING  - 3m ROC up >= 3 pts and latest month not weaker than prior month (1 pt tolerance)
      STEADY        - 3m ROC roughly unchanged (|delta| < 3 pts)
      DECELERATING  - 3m ROC falling but still positive
      REVERSING     - 3m ROC turned negative after being positive
      WEAK          - 3m ROC negative and not improving
    """
    if len(closes) < Q + M + 2:
        return {"momentum_state": "INSUFFICIENT_DATA"}
    r3_now = roc(closes, Q)
    r3_prev = roc(closes, Q, end=len(closes) - 1 - M)
    r1_now = roc(closes, M)
    r1_prev = roc(closes, M, end=len(closes) - 1 - M)
    delta = r3_now - r3_prev
    if r3_now > 0 and delta >= 3 and r1_now >= r1_prev - 1:
        state = "ACCELERATING"
    elif abs(delta) < 3 and r3_now > 0:
        state = "STEADY"
    elif r3_now > 0:
        state = "DECELERATING"
    elif r3_prev > 0 >= r3_now:
        state = "REVERSING"
    else:
        state = "IMPROVING" if delta >= 3 else "WEAK"
    return {
        "roc_3m": r3_now,
        "roc_3m_prev": r3_prev,
        "roc_3m_delta": delta,
        "roc_1m": r1_now,
        "roc_1m_prev": r1_prev,
        "momentum_state": state,
    }


# --------------------------------------------------------- stage analysis
def stage_analysis(bars: Sequence[dict]) -> dict:
    """
    Weinstein-style stage using the 150-day (~30-week) moving average.
      Stage 2 (Markup):        price > MA150, MA150 rising, MA50 > MA150
      Stage 4 (Decline):       price < MA150, MA150 falling
      Stage 1 (Accumulation):  MA150 flat, prior trend down, price near MA
      Stage 3 (Distribution):  MA150 flat, prior trend up, price near MA
    'Flat' = MA150 changed less than 2% over the last 21 bars.
    """
    closes = [b["close"] for b in bars]
    if len(closes) < 150 + M:
        return {"stage": None, "stage_name": "INSUFFICIENT_DATA"}
    ma150 = sma(closes, 150)
    ma150_prev = sma(closes, 150, end=len(closes) - 1 - M)
    ma50 = sma(closes, 50)
    if ma150 is None or ma150_prev is None:
        return {"stage": None, "stage_name": "INSUFFICIENT_DATA"}
    slope = (ma150 / ma150_prev - 1) * 100
    prior_idx = len(closes) - 1 - 126
    ma150_prior = sma(closes, 150, end=prior_idx) if prior_idx >= 149 else None
    prior_trend = None
    if ma150_prior:
        prior_trend = (ma150_prev / ma150_prior - 1) * 100
    price = closes[-1]
    flat = abs(slope) < 2

    if price > ma150 and slope >= 2 and ma50 and ma50 > ma150:
        stage, name = 2, "Stage 2 - Markup"
    elif price < ma150 and slope <= -2:
        stage, name = 4, "Stage 4 - Decline"
    elif flat and prior_trend is not None and prior_trend > 5:
        stage, name = 3, "Stage 3 - Distribution"
    elif flat and prior_trend is not None and prior_trend < -5:
        stage, name = 1, "Stage 1 - Accumulation"
    elif flat:
        stage, name = (
            (1, "Stage 1 - Accumulation") if price >= ma150 else (3, "Stage 3 - Distribution")
        )
    elif slope >= 2:
        stage, name = 2, "Stage 2 - Markup (pullback below MA150)"
    else:
        stage, name = 4, "Stage 4 - Decline (bounce above MA150)"
    return {
        "stage": stage,
        "stage_name": name,
        "ma150_slope_1m_pct": slope,
        "ma150_prior_trend_pct": prior_trend,
    }


def trend_template(bars: Sequence[dict]) -> dict:
    """Minervini-style trend template (8 checks; RS check done by caller)."""
    closes = [b["close"] for b in bars]
    if len(closes) < 220:
        return {"trend_template_passed": None, "trend_template_score": None}
    price = closes[-1]
    ma50, ma150, ma200 = sma(closes, 50), sma(closes, 150), sma(closes, 200)
    ma200_prev = sma(closes, 200, end=len(closes) - 1 - M)
    look = closes[-YEAR:]
    hi52, lo52 = max(look), min(look)
    checks = {
        "price_above_ma150_ma200": price > ma150 and price > ma200,
        "ma150_above_ma200": ma150 > ma200,
        "ma200_rising_1m": ma200 > ma200_prev,
        "ma50_above_ma150_ma200": ma50 > ma150 and ma50 > ma200,
        "price_above_ma50": price > ma50,
        "price_30pct_above_52w_low": price >= lo52 * 1.30,
        "price_within_25pct_of_52w_high": price >= hi52 * 0.75,
    }
    return {
        "trend_template_checks": checks,
        "trend_template_score": sum(checks.values()),
        "trend_template_passed": all(checks.values()),
        "ma50": ma50,
        "ma150": ma150,
        "ma200": ma200,
        "high_52w": hi52,
        "low_52w": lo52,
        "pct_from_52w_high": (price / hi52 - 1) * 100,
        "pct_above_52w_low": (price / lo52 - 1) * 100,
    }


# ------------------------------------------------------------ volume/base
def volume_stats(bars: Sequence[dict]) -> dict:
    if len(bars) < 51:
        return {}
    vols = [b["volume"] for b in bars]
    avg50 = sum(vols[-51:-1]) / 50
    up = sum(
        bars[i]["volume"]
        for i in range(len(bars) - 50, len(bars))
        if bars[i]["close"] > bars[i - 1]["close"]
    )
    down = sum(
        bars[i]["volume"]
        for i in range(len(bars) - 50, len(bars))
        if bars[i]["close"] < bars[i - 1]["close"]
    )
    return {
        "avg_volume_50d": avg50,
        "volume_ratio_today": bars[-1]["volume"] / avg50 if avg50 else None,
        "up_down_volume_ratio_50d": up / down if down else None,
        "avg_dollar_volume_50d": avg50 * bars[-1]["close"],
    }


def detect_breakout(
    bars: Sequence[dict],
    base_min: int = 20,
    base_max: int = 65,
    vol_mult: float = 1.4,
    max_extension: float = 5.0,
    max_depth: float = 35.0,
) -> dict:
    """
    Pivot = highest high of the base window (bars -base_max-1 .. -2), searched for the
    longest window in [base_min, base_max] whose depth <= max_depth.
    Status:
      CONFIRMED_BREAKOUT    close > pivot, volume >= vol_mult x 50d avg, close in upper half of day, <= max_extension% above pivot
      LOW_VOLUME_BREAKOUT   close > pivot but volume below threshold (needs confirmation)
      EXTENDED              close > pivot by more than max_extension% (chasing risk)
      NEAR_PIVOT            within 3% below pivot - watchlist
      FAILED_BREAKOUT       closed above pivot in last 10 bars but now back below it
      NO_SETUP              none of the above
    """
    if len(bars) < base_max + 52:
        return {"breakout_status": "INSUFFICIENT_DATA"}
    last = bars[-1]
    vs = volume_stats(bars)
    avg50 = vs["avg_volume_50d"]
    chosen = None
    for length in range(base_max, base_min - 1, -5):
        window = bars[-length - 1 : -1]
        hi = max(b["high"] for b in window)
        lo = min(b["low"] for b in window)
        depth = (hi - lo) / hi * 100
        if depth <= max_depth:
            chosen = (length, hi, lo, depth)
            break
    if not chosen:
        window = bars[-base_min - 1 : -1]
        hi = max(b["high"] for b in window)
        lo = min(b["low"] for b in window)
        chosen = (base_min, hi, lo, (hi - lo) / hi * 100)
    length, pivot, base_low, depth = chosen

    rng = last["high"] - last["low"]
    close_pos = (last["close"] - last["low"]) / rng if rng else 0.5
    vol_ratio = last["volume"] / avg50 if avg50 else 0
    ext = (last["close"] / pivot - 1) * 100
    a10, a50 = atr(bars, 10), atr(bars, 50)
    contraction = a10 / a50 if a10 and a50 else None

    recent_above = any(b["close"] > pivot for b in bars[-11:-1])
    if last["close"] > pivot:
        if ext > max_extension:
            status = "EXTENDED"
        elif vol_ratio >= vol_mult and close_pos >= 0.5:
            status = "CONFIRMED_BREAKOUT"
        else:
            status = "LOW_VOLUME_BREAKOUT"
    elif recent_above and last["close"] < pivot * 0.99:
        status = "FAILED_BREAKOUT"
    elif ext >= -3:
        status = "NEAR_PIVOT"
    else:
        status = "NO_SETUP"
    return {
        "breakout_status": status,
        "pivot": pivot,
        "base_length_days": length,
        "base_depth_pct": depth,
        "base_low": base_low,
        "pct_vs_pivot": ext,
        "breakout_volume_ratio": vol_ratio,
        "close_position_in_range": close_pos,
        "atr_contraction_10_50": contraction,
        "buy_zone_upper": pivot * (1 + max_extension / 100),
        "suggested_stop": max(base_low, pivot * 0.92)
        if status in ("CONFIRMED_BREAKOUT", "LOW_VOLUME_BREAKOUT", "NEAR_PIVOT", "EXTENDED")
        else None,
    }


# -------------------------------------------------------------- summary
def analyze_symbol(bars: Sequence[dict], bench_bars: Sequence[dict] | None = None) -> dict:
    """All per-symbol metrics except universe-relative RS Rating."""
    if bench_bars:
        bars, bench_closes = align_to_benchmark(bars, bench_bars)
    else:
        bench_closes = None
    closes = [b["close"] for b in bars]
    res: dict = {
        "bars": len(bars),
        "last_date": bars[-1]["date"] if bars else None,
        "price": closes[-1] if closes else None,
    }
    if len(closes) < 130:
        res["error"] = f"insufficient history ({len(closes)} bars, need >= 130)"
        return res
    score = weighted_rs_score(closes)
    res["rs_score"] = score if score is not None else weighted_rs_score_partial(closes)
    res["rs_score_partial_history"] = score is None
    res.update(
        {
            "return_1m": roc(closes, M),
            "return_3m": roc(closes, Q),
            "return_6m": roc(closes, 2 * Q),
            "return_12m": roc(closes, YEAR) if len(closes) > YEAR else None,
        }
    )
    if bench_closes:
        bscore = weighted_rs_score(bench_closes) or weighted_rs_score_partial(bench_closes)
        res["benchmark_rs_score"] = bscore
        if bscore is not None and res["rs_score"] is not None:
            res["rs_vs_benchmark"] = ((1 + res["rs_score"] / 100) / (1 + bscore / 100) - 1) * 100
        for lbl, n in (("1m", M), ("3m", Q), ("6m", 2 * Q), ("12m", YEAR)):
            s, b = roc(closes, n), roc(bench_closes, n)
            res[f"excess_return_{lbl}"] = s - b if s is not None and b is not None else None
        res.update(rs_line_stats(closes, bench_closes))
    res.update(momentum_acceleration(closes))
    res.update(stage_analysis(bars))
    res.update(trend_template(bars))
    res.update(volume_stats(bars))
    res.update(detect_breakout(bars))
    return res
