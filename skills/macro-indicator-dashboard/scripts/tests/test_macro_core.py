#!/usr/bin/env python3
"""Offline tests for macro_core with hand-built scenarios."""

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import macro_core as m  # noqa: E402


def monthly(values, start_year=2020):
    out = []
    y, mo = start_year, 1
    for v in values:
        out.append((date(y, mo, 1).isoformat(), float(v)))
        mo += 1
        if mo > 12:
            y, mo = y + 1, 1
    return out


def weekly(values, start=date(2020, 1, 6)):
    from datetime import timedelta

    return [((start + timedelta(weeks=i)).isoformat(), float(v)) for i, v in enumerate(values)]


def test_yoy_and_diff():
    s = monthly([100 * 1.01**i for i in range(25)])
    y = m.yoy_series(s)
    assert abs(y[-1][1] - (1.01**12 - 1) * 100) < 1e-6
    d = m.diff_series(monthly([100, 103, 101]))
    assert [v for _, v in d] == [3, -2]


def test_summarize_direction_and_signal():
    s = monthly([3.5] * 24 + [3.7, 3.9, 4.1, 4.3])
    r = m.summarize("UNRATE", s)
    assert r["direction_3m"] == "rising" and r["signal"] == "deteriorating"


def scenario(phase):
    n = 48
    if phase == "recession":
        return {
            "T10Y3M": monthly([-0.5] * 30 + [0.2] * 18),
            "SAHMREALTIME": monthly([0.1] * 44 + [0.4, 0.5, 0.6, 0.7]),
            "UNRATE": monthly([3.6] * 40 + [3.8, 4.0, 4.2, 4.4, 4.6, 4.8, 5.0, 5.2]),
            "PAYEMS": monthly([150000 + 100 * i for i in range(45)] + [154300, 154200, 154000]),
            "CFNAIMA3": monthly([0] * 44 + [-0.5, -0.8, -1.0, -1.2]),
            "BAMLH0A0HYM2": monthly([3.5] * 42 + [4.5, 5.5, 6.5, 7, 7.5, 8]),
            "ICSA": weekly([210000] * 180 + [300000] * 20),
            "A191RL1Q225SBEA": monthly([2.0] * 46 + [-1.0, -1.5]),
            "FEDFUNDS": monthly([5.0] * 42 + [4.5, 4.0, 3.5, 3.0, 2.5, 2.0]),
        }
    if phase == "mid":
        return {
            "T10Y3M": monthly([0.9] * n),
            "SAHMREALTIME": monthly([0.1] * n),
            "UNRATE": monthly([3.8] * n),
            "PAYEMS": monthly([150000 + 150 * i for i in range(n)]),
            "CFNAIMA3": monthly([0.1] * n),
            "BAMLH0A0HYM2": monthly([3.3] * n),
            "ICSA": weekly([215000] * 200),
            "A191RL1Q225SBEA": monthly([2.2] * n),
            "FEDFUNDS": monthly([3.0] * n),
            "PCEPILFE": monthly([100 * 1.0017**i for i in range(n)]),
        }
    if phase == "late":
        return {
            "T10Y3M": monthly([1.0] * 30 + [-0.3] * 18),
            "SAHMREALTIME": monthly([0.1] * 44 + [0.25, 0.3, 0.32, 0.35]),
            "UNRATE": monthly([3.5] * 44 + [3.6, 3.7, 3.8, 3.85]),
            "PAYEMS": monthly(
                [150000 + 150 * i for i in range(44)] + [156650, 156700, 156740, 156780]
            ),
            "CFNAIMA3": monthly([0.2] * 40 + [-0.1, -0.2, -0.25, -0.3] * 2),
            "FEDFUNDS": monthly([2.0] * 40 + [2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 5.0, 5.0]),
            "PCEPILFE": monthly([100 * 1.0035**i for i in range(n)]),
            "ICSA": weekly([200000] * 190 + [228000] * 10),
        }
    if phase == "early":
        return {
            "T10Y3M": monthly([-0.2] * 10 + [2.0] * 38),
            "SAHMREALTIME": monthly([0.2] * n),
            "UNRATE": monthly(
                [4.0] * 30
                + [8.0] * 6
                + [7.5, 7.2, 7.0, 6.8, 6.6, 6.4, 6.2, 6.0, 5.8, 5.6, 5.4, 5.2]
            ),
            "PAYEMS": monthly([140000 + 300 * i for i in range(n)]),
            "CFNAIMA3": monthly([-1.0] * 44 + [-0.6, -0.4, -0.2, -0.1]),
            "BAMLH0A0HYM2": monthly([8.0] * 40 + [7, 6.5, 6, 5.5, 5, 4.8, 4.6, 4.5]),
            "FEDFUNDS": monthly([2.0] * 40 + [1.5, 1.0, 0.5, 0.25, 0.25, 0.25, 0.25, 0.25]),
        }


def test_phase_classification():
    assert m.score_cycle(scenario("recession"))["phase"] == "Recession"
    assert m.score_cycle(scenario("mid"))["phase"] == "Mid Cycle"
    assert m.score_cycle(scenario("late"))["phase"] == "Late Cycle"
    assert m.score_cycle(scenario("early"))["phase"] == "Early Cycle"


def test_risk_gauge_ordering():
    assert (
        m.score_cycle(scenario("recession"))["recession_risk_score"]
        > m.score_cycle(scenario("mid"))["recession_risk_score"]
    )


def test_alerts():
    data = {"T10Y3M": monthly([0.5] * 20 + [-0.4]), "SAHMREALTIME": monthly([0.1] * 20 + [0.55])}
    sums = {k: m.summarize(k, v) for k, v in data.items()}
    rules = [
        {"series": "T10Y3M", "op": "<", "value": 0, "severity": "warning"},
        {"series": "SAHMREALTIME", "op": ">=", "value": 0.5, "severity": "critical"},
        {"series": "MISSING", "op": ">", "value": 0},
    ]
    a = m.check_alerts(sums, data, rules)
    assert [x["series"] for x in a] == ["SAHMREALTIME", "T10Y3M"]


if __name__ == "__main__":
    fns = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for f in fns:
        f()
        print("ok", f.__name__)
    print(f"{len(fns)} tests passed")
