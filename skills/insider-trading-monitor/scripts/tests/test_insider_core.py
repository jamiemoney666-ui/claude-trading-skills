#!/usr/bin/env python3
"""Offline tests for insider_core."""

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import insider_core as ic  # noqa: E402

TODAY = date(2026, 12, 1)


def row(days_ago, name, role, ttype, shares=10_000, price=50.0, owned=100_000):
    d = (TODAY - timedelta(days=days_ago)).isoformat()
    return {
        "transactionDate": d,
        "filingDate": d,
        "reportingName": name,
        "reportingCik": name,
        "typeOfOwner": role,
        "transactionType": ttype,
        "securitiesTransacted": shares,
        "price": price,
        "securitiesOwned": owned,
    }


def test_roles():
    assert ic.role_weight("officer: Chief Executive Officer")[1] == "CEO/Chair/President"
    assert ic.role_weight("officer: Chief Financial Officer")[1] == "CFO"
    assert ic.role_weight("director")[1] == "Director"
    assert ic.role_weight("10 percent owner")[1] == "10% Owner"


def test_cluster_buy_detected():
    rows = [
        row(10, "A", "officer: Chief Executive Officer", "P-Purchase", owned=60_000),
        row(15, "B", "director", "P-Purchase"),
        row(20, "C", "officer: Chief Financial Officer", "P-Purchase"),
        row(90, "D", "director", "S-Sale"),
        row(5, "A", "officer: Chief Executive Officer", "A-Award", shares=50_000, price=0),
    ]
    r = ic.analyze(rows, today=TODAY)
    assert len(r["buy_clusters"]) == 1 and r["buy_clusters"][0]["n_insiders"] == 3
    assert r["signal"] == "STRONG_BUY_CLUSTER", r
    assert r["non_market_transactions"] == 1


def test_no_cluster_when_spread_out():
    rows = [
        row(10, "A", "director", "P-Purchase"),
        row(60, "B", "director", "P-Purchase"),
        row(120, "C", "director", "P-Purchase"),
    ]
    assert ic.analyze(rows, today=TODAY)["buy_clusters"] == []


def test_routine_selling():
    rows = [row(10, "A", "director", "S-Sale"), row(40, "B", "director", "S-Sale")]
    r = ic.analyze(rows, today=TODAY)
    assert r["signal"] == "ROUTINE_SELLING" and r["signal_score"] <= 0


def test_lookback_filter_and_pct_holdings():
    rows = [
        row(400, "A", "director", "P-Purchase"),
        row(3, "B", "director", "P-Purchase", shares=25_000, owned=125_000),
    ]
    r = ic.analyze(rows, days=180, today=TODAY)
    assert r["n_open_market_buys"] == 1
    assert abs(r["notable_trades"][0]["pct_of_holdings"] - 25.0) < 1e-9


if __name__ == "__main__":
    fns = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for fn in fns:
        fn()
        print("ok", fn.__name__)
    print(f"{len(fns)} tests passed")
