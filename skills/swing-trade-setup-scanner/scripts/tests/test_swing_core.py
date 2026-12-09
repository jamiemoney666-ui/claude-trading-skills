#!/usr/bin/env python3
"""Offline tests for swing_core with synthetic bars."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import swing_core as sc  # noqa: E402


def mk(closes, vol=1e6, spread=0.01):
    return [
        {
            "date": f"d{i:04d}",
            "open": c,
            "high": c * (1 + spread),
            "low": c * (1 - spread),
            "close": c,
            "volume": vol,
        }
        for i, c in enumerate(closes)
    ]


def test_rsi_extremes():
    assert sc.rsi([float(i) for i in range(1, 40)], 14) == 100.0
    assert sc.rsi([float(40 - i) for i in range(40)], 2) < 5


def test_volume_profile_poc():
    bars = mk([100.0] * 50 + [120.0] * 10)
    vp = sc.volume_profile(bars, 60)
    assert abs(vp["poc"] - 100) < 2
    assert vp["val"] <= vp["poc"] <= vp["vah"]


def test_bull_flag_detected_and_planned():
    closes = [50 + i * 0.05 for i in range(200)]
    base = closes[-1]
    pole = [base * (1 + 0.025 * k) for k in range(1, 11)]  # ~28% pole in 10 bars
    top = pole[-1]
    flag = [top * f for f in (0.98, 0.97, 0.975, 0.965, 0.97)]  # tight, shallow flag
    bars = mk(closes + pole + flag, spread=0.005)
    for b in bars[-5:]:
        b["volume"] = 5e5
    setups = sc.detect_setups(bars)
    names = [s["setup"] for s in setups]
    assert "BULL_FLAG" in names, names
    flag_setup = next(s for s in setups if s["setup"] == "BULL_FLAG")
    plan = sc.plan_trade(bars, flag_setup, sc.volume_profile(bars), account=50_000, risk_pct=1)
    assert plan["entry"] > plan["stop"]
    assert plan["dollar_risk"] <= 500 + 1e-6
    assert plan["target_2r"] == round(plan["entry"] + 2 * plan["risk_per_share"], 2)


def test_pullback_to_20ema():
    closes = [50 * 1.004**i for i in range(220)]
    peak = closes[-1]
    closes += [peak * f for f in (0.985, 0.97, 0.96, 0.955)]
    bars = mk(closes, spread=0.004)
    ema = sc.ema_series([b["close"] for b in bars], 20)[-1]
    bars[-1]["low"] = ema * 1.0  # tag the EMA
    bars[-1]["close"] = max(bars[-1]["close"], ema * 1.001)
    names = [s["setup"] for s in sc.detect_setups(bars)]
    assert any(n.startswith("PULLBACK") for n in names), names


def test_position_cap():
    bars = mk([100.0 + i * 0.1 for i in range(260)])
    setup = {"setup": "TEST", "trigger": 126.0, "stop": 125.0, "uptrend": True}
    plan = sc.plan_trade(bars, setup, {}, account=100_000, risk_pct=1, max_position_pct=10)
    assert plan["capped_by_max_position"] is True
    assert plan["position_value"] <= 10_000 + 1e-6


def test_no_setups_in_downtrend_except_oversold():
    bars = mk([200 * 0.996**i for i in range(260)])
    names = [s["setup"] for s in sc.detect_setups(bars)]
    assert not any(n.startswith(("PULLBACK", "INSIDE", "NR7", "BASE")) for n in names)


if __name__ == "__main__":
    fns = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for fn in fns:
        fn()
        print("ok", fn.__name__)
    print(f"{len(fns)} tests passed")
