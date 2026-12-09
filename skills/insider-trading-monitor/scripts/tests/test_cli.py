"""Offline end-to-end tests for monitor_insiders.py with a fake FMP client."""

import sys
from datetime import date, timedelta

import monitor_insiders
import pytest
from fakes import FakeFMP, read_reports


def _row(sym, days_ago, name, role, ttype, shares=10_000):
    d = (date.today() - timedelta(days=days_ago)).isoformat()
    return {
        "symbol": sym,
        "transactionDate": d,
        "filingDate": d,
        "reportingName": name,
        "reportingCik": name,
        "typeOfOwner": role,
        "transactionType": ttype,
        "securitiesTransacted": shares,
        "price": 50,
        "securitiesOwned": 60_000,
        "url": "https://www.sec.gov/x",
    }


ROWS = {
    "BUY": [
        _row("BUY", 5, "A", "officer: Chief Executive Officer", "P-Purchase"),
        _row("BUY", 9, "B", "director", "P-Purchase"),
        _row("BUY", 12, "C", "officer: Chief Financial Officer", "P-Purchase"),
        _row("BUY", 40, "D", "director", "S-Sale"),
    ],
    "SELL": [
        _row("SELL", 5, "X", "director", "S-Sale"),
        _row("SELL", 7, "Y", "director", "S-Sale"),
        _row("SELL", 9, "Z", "officer: President", "S-Sale"),
    ],
}


def _run(monkeypatch, argv):
    monkeypatch.setattr(
        monitor_insiders, "client_from_args", lambda args: FakeFMP(insider_rows=ROWS)
    )
    monkeypatch.setattr(sys, "argv", ["m", *argv])
    monitor_insiders.main()


def test_symbols_mode(monkeypatch, tmp_path):
    wl = tmp_path / "wl.txt"
    wl.write_text("SELL\nEMPTY\n")
    _run(monkeypatch, ["BUY", "--universe-file", str(wl), "--output-dir", str(tmp_path)])
    data = read_reports(tmp_path, "insider_monitor")
    by = {r["symbol"]: r for r in data["results"]}
    assert by["BUY"]["signal"] == "STRONG_BUY_CLUSTER"
    assert by["SELL"]["signal"] in ("SELL_CLUSTER", "BROAD_SELLING")
    assert any("EMPTY" in w for w in data["warnings"])
    assert data["summary"]["strong_buy_clusters"] == 1


def test_latest_mode_with_min_score(monkeypatch, tmp_path):
    _run(monkeypatch, ["--latest", "--min-score", "25", "--output-dir", str(tmp_path)])
    data = read_reports(tmp_path, "insider_monitor")
    assert [r["symbol"] for r in data["results"]] == ["BUY"]


def test_requires_input(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["m"])
    with pytest.raises(SystemExit) as exc:
        monitor_insiders.main()
    assert exc.value.code == 2


def test_money_format():
    assert monitor_insiders.money(2.5e9) == "$2.50B"
    assert monitor_insiders.money(-1.5e6) == "-$1.50M"
    assert monitor_insiders.money(5e3) == "$5K"
