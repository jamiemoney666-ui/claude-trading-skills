"""Offline end-to-end tests for analyze_correlations.py with a fake FMP client."""

import sys

import analyze_correlations
import pytest
from fakes import FakeFMP, read_reports


def _run(monkeypatch, argv, fake=None):
    monkeypatch.setattr(
        analyze_correlations, "client_from_args", lambda args: fake or FakeFMP(missing={"BAD"})
    )
    monkeypatch.setattr(sys, "argv", ["c", *argv])
    analyze_correlations.main()


def test_portfolio_shares_benchmark_candidate(monkeypatch, tmp_path):
    csv = tmp_path / "h.csv"
    csv.write_text("symbol,shares\nAAPL,100\nMSFT,50\nNVDA,80\nXOM,200\nBAD,10\n")
    _run(
        monkeypatch,
        [
            "--portfolio",
            str(csv),
            "--benchmark",
            "SPY",
            "--candidate",
            "GLD",
            "--heatmap",
            "--output-dir",
            str(tmp_path),
        ],
    )
    data = read_reports(tmp_path, "correlation")
    res = data["results"]
    assert res["n"] == 4 and "portfolio_beta" in res
    assert res["candidate"]["symbol"] == "GLD"
    assert 0 <= res["diversification_score"] <= 100
    assert any("BAD" in w for w in data["warnings"])


def test_symbols_with_weights_and_spearman(monkeypatch, tmp_path):
    _run(
        monkeypatch,
        [
            "--symbols",
            "AAPL,MSFT,XOM",
            "--weights",
            "50,30,20",
            "--method",
            "spearman",
            "--lookback",
            "126",
            "--output-dir",
            str(tmp_path),
        ],
    )
    data = read_reports(tmp_path, "correlation")
    w = {p["symbol"]: p["weight_pct"] for p in data["results"]["positions"]}
    assert abs(w["AAPL"] - 50) < 1e-6


@pytest.mark.parametrize("header", ["symbol,weight", "ticker,value", "symbol"])
def test_load_portfolio_bases(tmp_path, header):
    f = tmp_path / "p.csv"
    rows = "\n".join(f"{s},{v}" if "," in header else s for s, v in (("A", 1), ("B", 3)))
    f.write_text(header + "\n" + rows + "\n")

    class Args:
        portfolio, symbols, weights = str(f), None, None

    syms, vals, basis = analyze_correlations.load_portfolio(Args)
    assert syms == ["A", "B"] and basis in ("weight", "value", "equal")


def test_errors(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "argv", ["c"])
    with pytest.raises(SystemExit):
        analyze_correlations.main()
    with pytest.raises(SystemExit):
        _run(monkeypatch, ["--symbols", "AAPL,BAD", "--output-dir", str(tmp_path)])
    with pytest.raises(SystemExit):
        _run(monkeypatch, ["--symbols", "AAPL,MSFT", "--weights", "1"])
