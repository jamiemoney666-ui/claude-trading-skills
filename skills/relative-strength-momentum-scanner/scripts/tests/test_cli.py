"""Offline end-to-end runs of the three CLIs with a fake FMP client."""

import sys

import calculate_rs_rating
import detect_breakouts
import pytest
import screen_momentum_stocks
from fakes import FakeFMP, read_reports


def _run(module, monkeypatch, argv, fake):
    monkeypatch.setattr(module, "client_from_args", lambda args: fake)
    monkeypatch.setattr(sys, "argv", [module.__name__, *argv])
    module.main()


def test_calculate_rs_rating_with_universe(monkeypatch, tmp_path, capsys):
    fake = FakeFMP(missing={"BAD"})
    _run(
        calculate_rs_rating,
        monkeypatch,
        ["NVDA", "BAD", "--universe", "AAPL,MSFT,AMZN,BAD", "--output-dir", str(tmp_path)],
        fake,
    )
    data = read_reports(tmp_path, "rs_rating_NVDA_BAD")
    nvda = data["results"][0]
    assert nvda["symbol"] == "NVDA" and 1 <= nvda["rs_rating"] <= 99
    assert any("BAD" in w for w in data["warnings"])
    assert "RS Rating" in capsys.readouterr().out


def test_calculate_rs_rating_reference_universe_without_rank(monkeypatch, tmp_path):
    _run(
        calculate_rs_rating,
        monkeypatch,
        ["AMD", "--reference-universe", "--output-dir", str(tmp_path)],
        FakeFMP(),
    )
    data = read_reports(tmp_path, "rs_rating_AMD")
    assert data["results"][0]["rs_rating_universe_size"] > 90


def test_screen_reference_universe_filters(monkeypatch, tmp_path):
    _run(
        screen_momentum_stocks,
        monkeypatch,
        [
            "--reference-universe",
            "--min-rs",
            "60",
            "--stage",
            "2",
            "--top",
            "5",
            "--output-dir",
            str(tmp_path),
        ],
        FakeFMP(),
    )
    data = read_reports(tmp_path, "momentum_screen")
    assert all(r["rs_rating"] >= 60 and r["stage"] == 2 for r in data["results"])
    assert data["summary"]["universe_size"] > 90
    assert data["summary"]["sector_leadership"]


def test_screen_sector_screener_and_files(monkeypatch, tmp_path):
    wl = tmp_path / "wl.txt"
    wl.write_text("# comment\nAAA\nBBB\n")
    rows = [
        {"symbol": s, "companyName": s, "sector": "Technology", "industry": "x", "marketCap": 1e10}
        for s in ("CCC", "DDD", "EEE")
    ]
    _run(
        screen_momentum_stocks,
        monkeypatch,
        [
            "--sector",
            "Technology",
            "--universe-file",
            str(wl),
            "--sector-etfs",
            "--symbols",
            "ZZZ",
            "--min-dollar-volume",
            "1",
            "--output-dir",
            str(tmp_path),
        ],
        FakeFMP(screener_rows=rows, missing={"ZZZ"}),
    )
    data = read_reports(tmp_path, "momentum_screen")
    syms = {r["symbol"] for r in data["results"]}
    assert {"CCC", "AAA", "XLK"} <= syms and "ZZZ" not in syms


def test_screen_requires_universe(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["screen"])
    with pytest.raises(SystemExit) as exc:
        screen_momentum_stocks.main()
    assert exc.value.code == 2


def test_detect_breakouts_file_and_filter(monkeypatch, tmp_path):
    wl = tmp_path / "wl.txt"
    wl.write_text("AMD\nNVDA\nBAD\n")
    _run(
        detect_breakouts,
        monkeypatch,
        ["AAPL", "--universe-file", str(wl), "--output-dir", str(tmp_path)],
        FakeFMP(missing={"BAD"}),
    )
    data = read_reports(tmp_path, "breakouts")
    assert {r["symbol"] for r in data["results"]} == {"AAPL", "AMD", "NVDA"}
    assert all(0 <= r["setup_quality"] <= 100 for r in data["results"])
    _run(
        detect_breakouts,
        monkeypatch,
        ["AAPL", "--only", "confirmed", "--output-dir", str(tmp_path)],
        FakeFMP(),
    )
