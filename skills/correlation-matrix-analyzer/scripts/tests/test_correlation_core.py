#!/usr/bin/env python3
"""Offline tests for correlation_core with simulated factor returns."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import correlation_core as cc  # noqa: E402

rng = np.random.default_rng(7)


def factor_returns(T=500):
    tech = rng.normal(0, 0.015, T)
    energy = rng.normal(0, 0.015, T)
    cols = [tech + rng.normal(0, 0.005, T) for _ in range(3)]  # 3 tech names, ρ≈0.9
    cols += [energy + rng.normal(0, 0.005, T)]  # energy
    cols += [rng.normal(0, 0.01, T)]  # independent
    return np.column_stack(cols)


def test_clusters_and_concentration_warning():
    R = factor_returns()
    syms = ["NVDA", "AMD", "AVGO", "XOM", "GLD"]
    res = cc.analyze(syms, R, np.array([1, 1, 1, 1, 1.0]))
    tech = next(c for c in res["clusters"] if "NVDA" in c["members"])
    assert set(tech["members"]) == {"NVDA", "AMD", "AVGO"}
    assert tech["avg_internal_corr"] > 0.8
    assert any("Hidden concentration" in w for w in res["warnings"])
    assert len(res["high_corr_pairs"]) == 3


def test_risk_contributions_sum_to_100():
    R = factor_returns()
    res = cc.analyze(["A", "B", "C", "D", "E"], R, np.array([0.3, 0.2, 0.2, 0.2, 0.1]))
    assert abs(sum(p["risk_contrib_pct"] for p in res["positions"]) - 100) < 1e-6


def test_effective_bets_bounds():
    T, n = 600, 6
    indep = rng.normal(0, 0.01, (T, n))
    rd = cc.risk_decomposition(indep, np.ones(n) / n)
    assert 5.0 < rd["enb_weighted"] <= 6.0 + 1e-9
    one = np.column_stack([rng.normal(0, 0.01, T)] * n) + rng.normal(0, 1e-4, (T, n))
    rd1 = cc.risk_decomposition(one, np.ones(n) / n)
    assert rd1["enb_weighted"] < 1.2


def test_score_orders_portfolios():
    indep = rng.normal(0, 0.01, (500, 6))
    corr = factor_returns()
    s_indep = cc.analyze(list("ABCDEF"), indep, np.ones(6))["diversification_score"]
    s_corr = cc.analyze(list("ABCDE"), corr, np.ones(5))["diversification_score"]
    assert s_indep > s_corr


def test_align_returns():
    a = [{"date": f"2026-01-{d:02d}", "close": 100 + d} for d in range(1, 21)]
    b = [{"date": f"2026-01-{d:02d}", "close": 50 + d} for d in range(3, 21)]
    syms, dates, R = cc.align_returns({"A": a, "B": b}, 100)
    assert R.shape == (17, 2) and dates[0] == "2026-01-04"


if __name__ == "__main__":
    fns = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for fn in fns:
        fn()
        print("ok", fn.__name__)
    print(f"{len(fns)} tests passed")
