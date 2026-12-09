"""Offline end-to-end tests: fake FINRA transport and fake FMP client."""

import io
import json
import sys
import urllib.error

import analyze_short_interest
import finra_short_interest as finra
import pytest
from fakes import FakeFMP, read_reports


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _finra_rows(symbol, n=6, growth=0.05):
    return [
        {
            "symbolCode": symbol,
            "issueName": symbol,
            "settlementDate": f"2026-{m:02d}-15",
            "currentShortPositionQuantity": 1e7 * (1 + growth) ** m,
            "averageDailyVolumeQuantity": 2e6,
            "daysToCoverQuantity": 5 + m / 10,
            "changePercent": growth * 100,
        }
        for m in range(1, n + 1)
    ]


def test_fetch_short_interest_posts_symbol_filter(monkeypatch):
    seen = []

    def urlopen(req, timeout=None):
        assert timeout
        seen.append(json.loads(req.data))
        return _Resp(json.dumps(_finra_rows("GME") + _finra_rows("OTHER")).encode())

    monkeypatch.setattr(finra.urllib.request, "urlopen", urlopen)
    rows = finra.fetch_short_interest("gme", cycles=4)
    assert [r["symbol"] for r in rows] == ["GME"] * 4
    assert rows[0]["settlement_date"] < rows[-1]["settlement_date"]
    flt = seen[0]["compareFilters"][0]
    assert flt == {"compareType": "EQUAL", "fieldName": "symbolCode", "fieldValue": "GME"}


def test_post_retries_then_raises(monkeypatch):
    calls = []

    def urlopen(req, timeout=None):
        calls.append(1)
        raise urllib.error.HTTPError("u", 503, "down", {}, io.BytesIO(b"x"))

    monkeypatch.setattr(finra.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(finra.time, "sleep", lambda s: None)
    with pytest.raises(finra.FinraError):
        finra._post("http://x", {}, retries=2)
    assert len(calls) == 3


def test_daily_short_volume_parses_pipe_file(monkeypatch):
    body = "Date|Symbol|ShortVolume|ShortExemptVolume|TotalVolume|Market\n20261201|GME|400|0|1000|B,Q,N\n"

    def urlopen(url, timeout=None):
        if "20261129" in url or "20261130" in url:
            raise urllib.error.HTTPError(url, 403, "no file", {}, None)
        return _Resp(body.encode())

    monkeypatch.setattr(finra.urllib.request, "urlopen", urlopen)
    rows = finra.fetch_daily_short_volume("GME", days=2)
    assert len(rows) == 2 and rows[0]["short_volume_ratio"] == 40.0


def test_finra_cli_prints_history(monkeypatch, capsys, tmp_path):
    f = tmp_path / "si.txt"
    f.write_text(
        "symbolCode|settlementDate|currentShortPositionQuantity|daysToCoverQuantity|changePercent\n"
        "XYZ|2026-11-14|100|2|1\n"
    )
    monkeypatch.setattr(sys, "argv", ["finra", "XYZ", "--csv", str(f)])
    finra.main()
    assert "XYZ: 1 reports" in capsys.readouterr().out


def test_analyze_cli_end_to_end(monkeypatch, tmp_path):
    monkeypatch.setattr(
        analyze_short_interest,
        "fetch_short_interest",
        lambda sym, cycles: [finra._norm(r) for r in _finra_rows(sym)] if sym != "NONE" else [],
    )
    monkeypatch.setattr(
        analyze_short_interest, "client_from_args", lambda args: FakeFMP(missing={"ERR"})
    )
    wl = tmp_path / "wl.txt"
    wl.write_text("GME\nNONE\n")
    monkeypatch.setattr(
        sys, "argv", ["a", "AMC", "ERR", "--universe-file", str(wl), "--output-dir", str(tmp_path)]
    )
    analyze_short_interest.main()
    data = read_reports(tmp_path, "short_interest")
    syms = {r["symbol"] for r in data["results"]}
    assert {"GME", "AMC"} <= syms
    assert all(0 <= r["squeeze_score"] <= 100 for r in data["results"])
    assert any("NONE" in w for w in data["warnings"])


def test_analyze_cli_finra_error_is_warning(monkeypatch, tmp_path):
    def boom(sym, cycles):
        raise finra.FinraError("blocked")

    monkeypatch.setattr(analyze_short_interest, "fetch_short_interest", boom)
    monkeypatch.setattr(analyze_short_interest, "client_from_args", lambda args: FakeFMP())
    monkeypatch.setattr(
        sys, "argv", ["a", "GME", "--min-score", "10", "--output-dir", str(tmp_path)]
    )
    analyze_short_interest.main()
    data = read_reports(tmp_path, "short_interest")
    assert data["results"] == [] and any("blocked" in w for w in data["warnings"])
