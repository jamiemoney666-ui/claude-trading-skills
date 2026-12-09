#!/usr/bin/env python3
"""
Indicator catalog, transformations and economic-cycle scoring for the
Macro Indicator Dashboard. Pure functions, no network access.

Series format everywhere: list of (date_str, value) tuples, oldest first.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from statistics import mean

Series = Sequence[tuple[str, float]]

# --------------------------------------------------------------- catalog
# transform: level | yoy (% change vs 12 months earlier) | diff (change vs prior obs)
# good: "up" if higher is better for the economy, "down" if lower is better, None if ambiguous
CATALOG: dict[str, dict] = {
    # Policy & rates
    "FEDFUNDS": {
        "name": "Fed Funds Rate (effective, monthly)",
        "cat": "Policy & Rates",
        "freq": "M",
        "units": "%",
        "transform": "level",
        "good": None,
    },
    "DGS2": {
        "name": "2-Year Treasury Yield",
        "cat": "Policy & Rates",
        "freq": "D",
        "units": "%",
        "transform": "level",
        "good": None,
    },
    "DGS10": {
        "name": "10-Year Treasury Yield",
        "cat": "Policy & Rates",
        "freq": "D",
        "units": "%",
        "transform": "level",
        "good": None,
    },
    "T10Y2Y": {
        "name": "Yield Curve 10Y-2Y",
        "cat": "Policy & Rates",
        "freq": "D",
        "units": "pp",
        "transform": "level",
        "good": "up",
    },
    "T10Y3M": {
        "name": "Yield Curve 10Y-3M",
        "cat": "Policy & Rates",
        "freq": "D",
        "units": "pp",
        "transform": "level",
        "good": "up",
    },
    # Inflation
    "CPIAUCSL": {
        "name": "CPI (headline) YoY",
        "cat": "Inflation",
        "freq": "M",
        "units": "%",
        "transform": "yoy",
        "good": "down",
    },
    "CPILFESL": {
        "name": "Core CPI YoY",
        "cat": "Inflation",
        "freq": "M",
        "units": "%",
        "transform": "yoy",
        "good": "down",
    },
    "PCEPILFE": {
        "name": "Core PCE YoY (Fed target)",
        "cat": "Inflation",
        "freq": "M",
        "units": "%",
        "transform": "yoy",
        "good": "down",
    },
    "PPIFIS": {
        "name": "PPI Final Demand YoY",
        "cat": "Inflation",
        "freq": "M",
        "units": "%",
        "transform": "yoy",
        "good": "down",
    },
    "T5YIE": {
        "name": "5Y Breakeven Inflation",
        "cat": "Inflation",
        "freq": "D",
        "units": "%",
        "transform": "level",
        "good": None,
    },
    # Labor
    "PAYEMS": {
        "name": "Nonfarm Payrolls (monthly change, k)",
        "cat": "Labor",
        "freq": "M",
        "units": "k",
        "transform": "diff",
        "good": "up",
    },
    "UNRATE": {
        "name": "Unemployment Rate",
        "cat": "Labor",
        "freq": "M",
        "units": "%",
        "transform": "level",
        "good": "down",
    },
    "ICSA": {
        "name": "Initial Jobless Claims",
        "cat": "Labor",
        "freq": "W",
        "units": "",
        "transform": "level",
        "good": "down",
    },
    "SAHMREALTIME": {
        "name": "Sahm Rule Indicator",
        "cat": "Labor",
        "freq": "M",
        "units": "pp",
        "transform": "level",
        "good": "down",
    },
    # Growth
    "A191RL1Q225SBEA": {
        "name": "Real GDP Growth (q/q SAAR)",
        "cat": "Growth",
        "freq": "Q",
        "units": "%",
        "transform": "level",
        "good": "up",
    },
    "INDPRO": {
        "name": "Industrial Production YoY",
        "cat": "Growth",
        "freq": "M",
        "units": "%",
        "transform": "yoy",
        "good": "up",
    },
    "RSAFS": {
        "name": "Retail Sales YoY (nominal)",
        "cat": "Growth",
        "freq": "M",
        "units": "%",
        "transform": "yoy",
        "good": "up",
    },
    "CFNAIMA3": {
        "name": "Chicago Fed Activity Index (3m avg)",
        "cat": "Growth",
        "freq": "M",
        "units": "",
        "transform": "level",
        "good": "up",
    },
    "PERMIT": {
        "name": "Building Permits YoY",
        "cat": "Growth",
        "freq": "M",
        "units": "%",
        "transform": "yoy",
        "good": "up",
    },
    # Sentiment & financial conditions
    "UMCSENT": {
        "name": "UMich Consumer Sentiment",
        "cat": "Sentiment & Financial",
        "freq": "M",
        "units": "",
        "transform": "level",
        "good": "up",
    },
    "BAMLH0A0HYM2": {
        "name": "High-Yield Credit Spread (OAS)",
        "cat": "Sentiment & Financial",
        "freq": "D",
        "units": "%",
        "transform": "level",
        "good": "down",
    },
    "NFCI": {
        "name": "Chicago Fed Financial Conditions",
        "cat": "Sentiment & Financial",
        "freq": "W",
        "units": "",
        "transform": "level",
        "good": "down",
    },
    "VIXCLS": {
        "name": "VIX",
        "cat": "Sentiment & Financial",
        "freq": "D",
        "units": "",
        "transform": "level",
        "good": "down",
    },
    "USREC": {
        "name": "NBER Recession Flag",
        "cat": "Sentiment & Financial",
        "freq": "M",
        "units": "",
        "transform": "level",
        "good": "down",
    },
}

CORE_SET = [
    "FEDFUNDS",
    "T10Y2Y",
    "T10Y3M",
    "CPILFESL",
    "PCEPILFE",
    "PAYEMS",
    "UNRATE",
    "ICSA",
    "SAHMREALTIME",
    "A191RL1Q225SBEA",
    "INDPRO",
    "CFNAIMA3",
    "BAMLH0A0HYM2",
    "UMCSENT",
]

PHASES = ["Early Cycle", "Mid Cycle", "Late Cycle", "Recession"]

# Historical sector tendencies by phase (Fidelity-style business-cycle framework).
# Tendencies, not rules: they fail regularly, especially when a theme (e.g. AI capex) dominates.
SECTOR_MAP = {
    "Early Cycle": {
        "overweight": [
            "Consumer Discretionary",
            "Financials",
            "Industrials",
            "Real Estate",
            "Materials",
            "Small caps",
        ],
        "underweight": ["Utilities", "Consumer Staples", "Health Care"],
        "posture": "Risk-on. Add cyclicals and smaller caps; credit spreads tightening supports equities.",
    },
    "Mid Cycle": {
        "overweight": ["Information Technology", "Communication Services", "Industrials"],
        "underweight": ["Utilities", "Materials"],
        "posture": "Stay invested; favour quality growth. Corrections are usually buyable; sector leadership rotates.",
    },
    "Late Cycle": {
        "overweight": ["Energy", "Materials", "Health Care", "Consumer Staples", "Utilities"],
        "underweight": ["Information Technology", "Consumer Discretionary", "Financials"],
        "posture": "Reduce beta, raise quality, tighten stops; inflation hedges help. Watch yield curve and credit spreads.",
    },
    "Recession": {
        "overweight": [
            "Consumer Staples",
            "Utilities",
            "Health Care",
            "Long-duration Treasuries",
            "Cash",
        ],
        "underweight": ["Industrials", "Materials", "Consumer Discretionary", "Financials"],
        "posture": "Defensive. Preserve capital; prepare a buy list — equities usually bottom before the economy does.",
    },
}


# ------------------------------------------------------------ transforms
def _d(s: str) -> date:
    return date.fromisoformat(s[:10])


def value_on_or_before(series: Series, target: date) -> float | None:
    lo, hi, found = 0, len(series) - 1, None
    while lo <= hi:
        mid = (lo + hi) // 2
        if _d(series[mid][0]) <= target:
            found = series[mid][1]
            lo = mid + 1
        else:
            hi = mid - 1
    return found


def yoy_series(series: Series) -> list[tuple[str, float]]:
    out = []
    for dt, v in series:
        prev = value_on_or_before(series, _d(dt) - timedelta(days=365))
        first = _d(series[0][0])
        if prev and _d(dt) - timedelta(days=365) >= first:
            out.append((dt, (v / prev - 1) * 100))
    return out


def diff_series(series: Series) -> list[tuple[str, float]]:
    return [(series[i][0], series[i][1] - series[i - 1][1]) for i in range(1, len(series))]


def transformed(series_id: str, series: Series) -> list[tuple[str, float]]:
    t = CATALOG.get(series_id, {}).get("transform", "level")
    if t == "yoy":
        return yoy_series(series)
    if t == "diff":
        return diff_series(series)
    return list(series)


def change_over(series: Series, days: int) -> float | None:
    if not series:
        return None
    prev = value_on_or_before(series, _d(series[-1][0]) - timedelta(days=days))
    return None if prev is None else series[-1][1] - prev


def trailing(series: Series, days: int) -> list[float]:
    if not series:
        return []
    cutoff = _d(series[-1][0]) - timedelta(days=days)
    return [v for d, v in series if _d(d) > cutoff]


def summarize(series_id: str, raw: Series) -> dict:
    """Latest value, changes and trend for one indicator (transformed view)."""
    meta = CATALOG.get(series_id, {"name": series_id, "cat": "Other", "units": "", "good": None})
    s = transformed(series_id, raw)
    if not s:
        return {"id": series_id, "name": meta["name"], "error": "no data"}
    last_d, last_v = s[-1]
    prev_v = s[-2][1] if len(s) > 1 else None
    last12 = trailing(s, 365)
    c3, c12 = change_over(s, 92), change_over(s, 365)
    direction = None
    if c3 is not None:
        scale = max(abs(mean(last12)) * 0.02, 0.05) if last12 else 0.05
        direction = "rising" if c3 > scale else "falling" if c3 < -scale else "flat"
    signal = None
    if meta.get("good") and direction in ("rising", "falling"):
        better = (direction == "rising") == (meta["good"] == "up")
        signal = "improving" if better else "deteriorating"
    return {
        "id": series_id,
        "name": meta["name"],
        "category": meta["cat"],
        "units": meta["units"],
        "date": last_d,
        "value": last_v,
        "previous": prev_v,
        "change_prev": last_v - prev_v if prev_v is not None else None,
        "change_3m": c3,
        "change_12m": c12,
        "avg_12m": mean(last12) if last12 else None,
        "min_12m": min(last12) if last12 else None,
        "max_12m": max(last12) if last12 else None,
        "direction_3m": direction,
        "signal": signal,
        "history_24m": [v for dd, v in s if _d(dd) > _d(last_d) - timedelta(days=730)],
    }


def moving_avg_last(series: Series, n: int) -> float | None:
    if len(series) < n:
        return None
    return mean(v for _, v in series[-n:])


# ---------------------------------------------------------- cycle scoring
# Each rule takes the data dict and returns None (indicator unavailable) or a
# tuple (indicator_id, reading, votes, risk) where votes maps phase -> points and
# risk is None or (weight, 0..1 recession-risk reading). The rules are listed in
# references/economic_cycle_indicators.md.
Rule = tuple[str, str, dict, "tuple[float, float] | None"]


def _rule_yield_curve(data: dict) -> Rule | None:
    yc_id = "T10Y3M" if data.get("T10Y3M") else "T10Y2Y" if data.get("T10Y2Y") else None
    if not yc_id:
        return None
    yc = data[yc_id]
    now = yc[-1][1]
    min12, min24 = min(trailing(yc, 365)), min(trailing(yc, 730))
    if now < 0:
        return yc_id, f"inverted at {now:+.2f}pp", {"Late Cycle": 2, "Recession": 0.5}, (2, 0.8)
    if min24 < 0:
        return (
            yc_id,
            f"re-steepened to {now:+.2f}pp after inversion (24m low {min24:+.2f})",
            {"Recession": 1.5, "Late Cycle": 1, "Early Cycle": 0.5},
            (2, 0.9 if min12 < 0 else 0.6),
        )
    if now > 1.5:
        return yc_id, f"steep at {now:+.2f}pp", {"Early Cycle": 2}, (2, 0.1)
    return (
        yc_id,
        f"positive, normal slope {now:+.2f}pp",
        {"Mid Cycle": 1.5, "Early Cycle": 0.5},
        (2, 0.25),
    )


def _rule_sahm(data: dict) -> Rule | None:
    if not data.get("SAHMREALTIME"):
        return None
    s = data["SAHMREALTIME"][-1][1]
    if s >= 0.5:
        return "SAHMREALTIME", f"{s:.2f} ≥ 0.50 (triggered)", {"Recession": 3}, (3, 1.0)
    if s >= 0.3:
        return (
            "SAHMREALTIME",
            f"{s:.2f} rising toward 0.50",
            {"Late Cycle": 1.5, "Recession": 0.5},
            (3, 0.6),
        )
    return "SAHMREALTIME", f"{s:.2f} (benign)", {"Mid Cycle": 1, "Early Cycle": 0.5}, (3, 0.1)


def _rule_unemployment(data: dict) -> Rule | None:
    u = data.get("UNRATE")
    if not u or len(u) <= 24:
        return None
    now, low12, hi24 = u[-1][1], min(trailing(u, 365)), max(trailing(u, 730))
    c6 = change_over(u, 183) or 0
    if hi24 - now >= 0.5 and c6 < 0:
        return "UNRATE", f"{now:.1f}% falling from {hi24:.1f}% peak", {"Early Cycle": 2}, None
    if now - low12 >= 0.5:
        return (
            "UNRATE",
            f"{now:.1f}% up {now - low12:.1f}pp from 12m low",
            {"Recession": 1.5, "Late Cycle": 1},
            None,
        )
    if now - low12 >= 0.3:
        return "UNRATE", f"{now:.1f}% drifting up from {low12:.1f}%", {"Late Cycle": 1.5}, None
    return "UNRATE", f"{now:.1f}% near cycle low", {"Mid Cycle": 1.5, "Late Cycle": 0.5}, None


def _rule_payrolls(data: dict) -> Rule | None:
    if not data.get("PAYEMS") or len(data["PAYEMS"]) <= 4:
        return None
    avg3 = mean(v for _, v in diff_series(data["PAYEMS"])[-3:])
    if avg3 < 0:
        return "PAYEMS", f"3m avg {avg3:+.0f}k (job losses)", {"Recession": 2.5}, (2, 1.0)
    if avg3 < 75:
        return (
            "PAYEMS",
            f"3m avg {avg3:+.0f}k (weak)",
            {"Late Cycle": 1.5, "Recession": 0.5},
            (2, 0.6),
        )
    if avg3 < 200:
        return (
            "PAYEMS",
            f"3m avg {avg3:+.0f}k (moderate)",
            {"Mid Cycle": 1.5, "Late Cycle": 0.5},
            (2, 0.2),
        )
    return "PAYEMS", f"3m avg {avg3:+.0f}k (strong)", {"Early Cycle": 1, "Mid Cycle": 1}, (2, 0.05)


def _rule_ism(pmi: float, prev: float | None) -> Rule:
    rising = prev is not None and pmi > prev
    tag = "ISM PMI (user)"
    if pmi < 45:
        return tag, f"{pmi:.1f} deep contraction", {"Recession": 2.5}, None
    if pmi < 50:
        votes = {"Early Cycle": 1.5} if rising else {"Late Cycle": 1, "Recession": 1}
        return tag, f"{pmi:.1f} contraction, {'rising' if rising else 'not rising'}", votes, None
    if pmi < 55:
        votes = (
            {"Mid Cycle": 1.5} if rising or prev is None else {"Mid Cycle": 1, "Late Cycle": 0.5}
        )
        return tag, f"{pmi:.1f} expansion", votes, None
    votes = {"Early Cycle": 1, "Mid Cycle": 1} if rising else {"Late Cycle": 1.5}
    return tag, f"{pmi:.1f} strong expansion", votes, None


def _rule_cfnai(data: dict) -> Rule | None:
    c = data.get("CFNAIMA3")
    if not c:
        return None
    now, ch = c[-1][1], change_over(c, 92) or 0
    if now < -0.7:
        return "CFNAIMA3", f"{now:+.2f} < -0.70 (recession signal)", {"Recession": 2.5}, (2, 1.0)
    if now < 0 and ch > 0.2:
        return "CFNAIMA3", f"{now:+.2f} below trend but improving", {"Early Cycle": 1.5}, (2, 0.35)
    if now < 0:
        return (
            "CFNAIMA3",
            f"{now:+.2f} below-trend growth",
            {"Late Cycle": 1.5, "Recession": 0.5},
            (2, 0.5),
        )
    votes = {"Mid Cycle": 1, "Early Cycle": 1 if ch > 0.2 else 0}
    return "CFNAIMA3", f"{now:+.2f} above-trend growth", votes, (2, 0.1)


def _rule_inflation(data: dict) -> Rule | None:
    infl_id = "PCEPILFE" if data.get("PCEPILFE") else "CPILFESL" if data.get("CPILFESL") else None
    y = yoy_series(data[infl_id]) if infl_id else []
    if not y:
        return None
    now, ch = y[-1][1], change_over(y, 183) or 0
    if now > 3 and ch > 0.2:
        return infl_id, f"{now:.1f}% YoY and rising", {"Late Cycle": 2}, None
    if now > 3:
        return infl_id, f"{now:.1f}% YoY, easing", {"Late Cycle": 1, "Recession": 0.5}, None
    if ch < -0.3:
        return infl_id, f"{now:.1f}% YoY, falling", {"Recession": 0.5, "Early Cycle": 1}, None
    return infl_id, f"{now:.1f}% YoY, contained", {"Mid Cycle": 1, "Early Cycle": 0.5}, None


def _rule_fed(data: dict) -> Rule | None:
    ff = data.get("FEDFUNDS")
    if not ff:
        return None
    ch = change_over(ff, 183) or 0
    if ch > 0.5:
        return (
            "FEDFUNDS",
            f"{ff[-1][1]:.2f}% hiking ({ch:+.2f}pp in 6m)",
            {"Late Cycle": 1.5, "Mid Cycle": 0.5},
            None,
        )
    if ch < -0.5:
        return (
            "FEDFUNDS",
            f"{ff[-1][1]:.2f}% easing ({ch:+.2f}pp in 6m)",
            {"Recession": 1, "Early Cycle": 1},
            None,
        )
    return "FEDFUNDS", f"{ff[-1][1]:.2f}% on hold", {"Mid Cycle": 1}, None


def _rule_credit(data: dict) -> Rule | None:
    hy = data.get("BAMLH0A0HYM2")
    if not hy:
        return None
    now, ch = hy[-1][1], change_over(hy, 183) or 0
    sid = "BAMLH0A0HYM2"
    if now > 6:
        return sid, f"{now:.2f}% (stress)", {"Recession": 2.5}, (3, 1.0)
    if ch > 1:
        return (
            sid,
            f"{now:.2f}%, +{ch:.2f}pp in 6m (widening)",
            {"Late Cycle": 1, "Recession": 1},
            (3, 0.7),
        )
    if ch < -1 and now > 4:
        return sid, f"{now:.2f}%, tightening from stress", {"Early Cycle": 2}, (3, 0.3)
    if now < 3.5:
        return sid, f"{now:.2f}% tight", {"Mid Cycle": 1, "Late Cycle": 0.5}, (3, 0.1)
    return sid, f"{now:.2f}% normal", {"Mid Cycle": 1}, (3, 0.25)


def _rule_claims(data: dict) -> Rule | None:
    ic = data.get("ICSA")
    if not ic or len(ic) <= 52:
        return None
    avg4 = mean(v for _, v in ic[-4:])
    vals = [v for _, v in ic[-52:]]
    low = min(mean(vals[i : i + 4]) for i in range(len(vals) - 3))
    rise = (avg4 / low - 1) * 100
    reading = f"4wk avg {avg4:,.0f}, " + (
        f"+{rise:.0f}% vs 12m low" if rise > 10 else "near 12m low"
    )
    if rise > 20:
        return "ICSA", reading, {"Recession": 2}, (2, 0.9)
    if rise > 10:
        return "ICSA", reading, {"Late Cycle": 1.5}, (2, 0.5)
    return "ICSA", reading, {"Mid Cycle": 1}, (2, 0.1)


def _rule_gdp(data: dict) -> Rule | None:
    gdp = data.get("A191RL1Q225SBEA")
    if not gdp:
        return None
    now = gdp[-1][1]
    prev = gdp[-2][1] if len(gdp) > 1 else now
    sid = "A191RL1Q225SBEA"
    if now < 0 and prev < 0:
        return (
            sid,
            f"{now:+.1f}% after {prev:+.1f}% (two negative quarters)",
            {"Recession": 2},
            None,
        )
    if now < 0:
        return sid, f"{now:+.1f}% (negative quarter)", {"Recession": 1, "Late Cycle": 0.5}, None
    if now > 3 and prev < 1.5:
        return sid, f"{now:+.1f}% rebounding from {prev:+.1f}%", {"Early Cycle": 1.5}, None
    if now > 1.5:
        return sid, f"{now:+.1f}% solid", {"Mid Cycle": 1}, None
    return sid, f"{now:+.1f}% sluggish", {"Late Cycle": 1}, None


def _rule_permits(data: dict) -> Rule | None:
    y = yoy_series(data["PERMIT"]) if data.get("PERMIT") else []
    if not y:
        return None
    now = y[-1][1]
    if now < -15:
        return "PERMIT", f"{now:+.0f}% YoY", {"Late Cycle": 1, "Recession": 1}, None
    if now > 10:
        return "PERMIT", f"{now:+.0f}% YoY", {"Early Cycle": 1}, None
    return None


def _rule_sentiment(data: dict) -> Rule | None:
    u = data.get("UMCSENT")
    if not u:
        return None
    now, ch = u[-1][1], change_over(u, 183) or 0
    if now < 60 and ch > 5:
        return "UMCSENT", f"{now:.1f}, recovering from lows", {"Early Cycle": 1}, None
    if now < 60:
        return "UMCSENT", f"{now:.1f}, depressed", {"Recession": 0.5, "Late Cycle": 0.5}, None
    return None


def _confidence(share: float, margin: float) -> str:
    if share >= 0.45 and margin >= 3:
        return "High"
    if share >= 0.33 and margin >= 1.5:
        return "Medium"
    return "Low"


def score_cycle(
    data: dict[str, Series], ism_pmi: float | None = None, ism_pmi_prev: float | None = None
) -> dict:
    """
    Vote-based phase classification. Each rule adds points to one or more phases
    and records the evidence. Returns phase, confidence, scores, evidence and a
    0-100 recession-risk gauge.
    """
    activity = (lambda d: _rule_ism(ism_pmi, ism_pmi_prev)) if ism_pmi is not None else _rule_cfnai
    rules = [
        _rule_yield_curve,
        _rule_sahm,
        _rule_unemployment,
        _rule_payrolls,
        activity,
        _rule_inflation,
        _rule_fed,
        _rule_credit,
        _rule_claims,
        _rule_gdp,
        _rule_permits,
        _rule_sentiment,
    ]
    pts = {p: 0.0 for p in PHASES}
    evidence: list[dict] = []
    risk: list[tuple[float, float]] = []
    for rule in rules:
        out = rule(data)
        if out is None:
            continue
        indicator, reading, votes, r = out
        for phase, w in votes.items():
            pts[phase] += w
        evidence.append(
            {
                "indicator": indicator,
                "reading": reading,
                "votes": {k: v for k, v in votes.items() if v},
            }
        )
        if r:
            risk.append(r)

    total = sum(pts.values()) or 1
    ranked = sorted(pts.items(), key=lambda kv: kv[1], reverse=True)
    phase, top = ranked[0]
    margin = top - ranked[1][1]
    risk_score = (
        round(100 * sum(w * x for w, x in risk) / sum(w for w, _ in risk)) if risk else None
    )
    return {
        "phase": phase,
        "confidence": _confidence(top / total, margin),
        "scores": {p: round(v, 1) for p, v in pts.items()},
        "score_share": {p: round(100 * v / total) for p, v in pts.items()},
        "runner_up": ranked[1][0],
        "margin": round(margin, 1),
        "recession_risk_score": risk_score,
        "evidence": evidence,
        "sector_implications": SECTOR_MAP[phase],
        "indicators_used": len(evidence),
    }


def check_alerts(
    summaries: dict[str, dict], data: dict[str, Series], rules: list[dict]
) -> list[dict]:
    """
    rules: [{"series": "T10Y3M", "op": "<", "value": 0, "severity": "warning", "message": "..."},
            {"series": "BAMLH0A0HYM2", "metric": "change_3m", "op": ">", "value": 1.0, ...}]
    metric defaults to "value" (latest transformed value). Special metric "avg4" for weekly series.
    """
    ops = {
        "<": lambda a, b: a < b,
        "<=": lambda a, b: a <= b,
        ">": lambda a, b: a > b,
        ">=": lambda a, b: a >= b,
    }
    out = []
    for r in rules:
        s = summaries.get(r["series"])
        if not s or "error" in s:
            continue
        metric = r.get("metric", "value")
        if metric == "avg4":
            raw = data.get(r["series"], [])
            val = mean(v for _, v in raw[-4:]) if len(raw) >= 4 else None
        else:
            val = s.get(metric)
        if val is None:
            continue
        if ops[r["op"]](val, r["value"]):
            out.append(
                {
                    "series": r["series"],
                    "name": s["name"],
                    "metric": metric,
                    "current": val,
                    "threshold": f"{r['op']} {r['value']}",
                    "severity": r.get("severity", "warning"),
                    "message": r.get("message", ""),
                }
            )
    order = {"critical": 0, "warning": 1, "info": 2}
    return sorted(out, key=lambda a: order.get(a["severity"], 3))
