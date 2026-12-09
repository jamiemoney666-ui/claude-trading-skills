"""Offline end-to-end tests for scan_swing_setups.py with a fake FMP client."""

import sys

import pytest
import scan_swing_setups
from fakes import FakeFMP, read_reports

SYMS = [
    "AAPL",
    "MSFT",
    "NVDA",
    "AMD",
    "META",
    "AVGO",
    "ORCL",
    "CRM",
    "CSCO",
    "TXN",
    "AMAT",
    "SO",
    "PG",
    "MPC",
    "DE",
]


def _run(monkeypatch, argv, fake=None):
    monkeypatch.setattr(
        scan_swing_setups, "client_from_args", lambda args: fake or FakeFMP(missing={"BAD"})
    )
    monkeypatch.setattr(sys, "argv", ["s", *argv])
    scan_swing_setups.main()


def test_scan_with_sizing(monkeypatch, tmp_path):
    wl = tmp_path / "wl.txt"
    wl.write_text("\n".join(SYMS[5:]) + "\nBAD\n")
    _run(
        monkeypatch,
        [
            *SYMS[:5],
            "--universe-file",
            str(wl),
            "--account",
            "50000",
            "--risk-pct",
            "1",
            "--min-dollar-volume",
            "0",
            "--output-dir",
            str(tmp_path),
        ],
    )
    data = read_reports(tmp_path, "swing_setups")
    assert data["results"], "expected at least one setup in 15 synthetic charts"
    for p in data["results"]:
        assert p["entry"] > p["stop"]
        assert p["dollar_risk"] <= 500 + 1e-6
    assert any("BAD" in w for w in data["warnings"])
    assert data["summary"]["volume_profiles"]


def test_setup_filter_and_liquidity_skip(monkeypatch, tmp_path):
    _run(
        monkeypatch,
        [*SYMS, "--setups", "flag,pullback", "--min-price", "1e9", "--output-dir", str(tmp_path)],
    )
    data = read_reports(tmp_path, "swing_setups")
    assert data["results"] == [] and any("skipped" in w for w in data["warnings"])


def test_requires_symbols(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["s"])
    with pytest.raises(SystemExit) as exc:
        scan_swing_setups.main()
    assert exc.value.code == 2
