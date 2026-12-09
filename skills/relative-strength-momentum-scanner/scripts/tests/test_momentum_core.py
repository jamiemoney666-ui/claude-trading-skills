#!/usr/bin/env python3
"""Offline tests for momentum_core using synthetic price series."""

import math
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import momentum_core as mc  # noqa: E402


def make_bars(closes, volumes=None, spread=0.01):
    d0 = date(2025, 1, 1)
    out = []
    for i, c in enumerate(closes):
        out.append(
            {
                "date": (d0 + timedelta(days=i)).isoformat(),
                "open": c,
                "high": c * (1 + spread),
                "low": c * (1 - spread),
                "close": c,
                "volume": (volumes[i] if volumes else 1_000_000),
            }
        )
    return out


def trend(n, start, daily):
    return [start * (1 + daily) ** i for i in range(n)]


def test_percentile_rank_bounds():
    pop = list(range(100))
    assert mc.percentile_rank(1000, pop) == 99
    assert mc.percentile_rank(-5, pop) == 1
    assert 45 <= mc.percentile_rank(50, pop) <= 55


def test_weighted_score_orders_by_strength():
    strong = trend(300, 100, 0.003)
    weak = trend(300, 100, 0.0005)
    assert mc.weighted_rs_score(strong) > mc.weighted_rs_score(weak)


def test_recent_quarter_weighted_more():
    # same total gain, but A's gain is in the latest quarter
    gain = trend(64, 100, 0.004)  # 64 points = 63 bars of gains
    a = [100.0] * 190 + gain[1:]  # gain in latest quarter (253 points)
    b = gain + [gain[-1]] * 189  # gain in oldest quarter (253 points)
    assert len(a) == len(b) == 253 and abs(a[-1] - b[-1]) < 1e-9
    assert mc.weighted_rs_score(a) > mc.weighted_rs_score(b)


def test_stage2_uptrend_and_stage4_downtrend():
    up = make_bars(trend(320, 50, 0.003))
    down = make_bars(trend(320, 150, -0.003))
    assert mc.stage_analysis(up)["stage"] == 2
    assert mc.stage_analysis(down)["stage"] == 4


def test_trend_template_passes_on_clean_uptrend():
    up = make_bars(trend(320, 50, 0.003))
    tt = mc.trend_template(up)
    assert tt["trend_template_passed"] is True
    assert tt["trend_template_score"] == 7


def test_momentum_states():
    accel = trend(200, 100, 0.0005) + trend(80, 100 * 1.0005**200, 0.006)[1:]
    assert mc.momentum_acceleration(accel)["momentum_state"] == "ACCELERATING"
    rev = trend(200, 100, 0.004) + trend(70, 100 * 1.004**200, -0.006)[1:]
    assert mc.momentum_acceleration(rev)["momentum_state"] in ("REVERSING", "WEAK")


def test_confirmed_breakout():
    # uptrend, then 40-bar flat base between 95 and 100, then breakout on 2.5x volume
    closes = trend(200, 50, 0.0035)
    top = closes[-1]
    base = [top * (0.97 + 0.03 * math.sin(i / 3)) for i in range(40)]
    closes = closes + base
    vols = [1_000_000] * len(closes)
    bars = make_bars(closes, vols, spread=0.005)
    pivot = max(b["high"] for b in bars[-40:])
    bars.append(
        {
            "date": "2026-01-01",
            "open": pivot,
            "high": pivot * 1.03,
            "low": pivot * 0.995,
            "close": pivot * 1.025,
            "volume": 2_500_000,
        }
    )
    r = mc.detect_breakout(bars)
    assert r["breakout_status"] == "CONFIRMED_BREAKOUT", r
    # same bar on low volume
    bars[-1]["volume"] = 900_000
    assert mc.detect_breakout(bars)["breakout_status"] == "LOW_VOLUME_BREAKOUT"
    # far above pivot
    bars[-1].update(close=pivot * 1.09, high=pivot * 1.10, volume=2_500_000)
    assert mc.detect_breakout(bars)["breakout_status"] == "EXTENDED"


def test_analyze_symbol_with_benchmark():
    stock = make_bars(trend(320, 50, 0.003))
    bench = make_bars(trend(320, 400, 0.001))
    r = mc.analyze_symbol(stock, bench)
    assert r["rs_vs_benchmark"] > 0
    assert r["excess_return_3m"] > 0
    assert r["rs_line_new_high"] is True


def test_short_history_flagged():
    r = mc.analyze_symbol(make_bars(trend(200, 50, 0.003)))
    assert r["rs_score_partial_history"] is True and r["rs_score"] is not None
    assert "error" in mc.analyze_symbol(make_bars(trend(100, 50, 0.003)))


if __name__ == "__main__":
    fns = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for f in fns:
        f()
        print("ok", f.__name__)
    print(f"{len(fns)} tests passed")
