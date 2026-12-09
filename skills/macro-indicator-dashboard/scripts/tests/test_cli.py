"""Offline end-to-end tests: fake FRED transport through fetch -> analyze -> dashboard."""

import io
import json
import sys
import urllib.error
import urllib.parse
from datetime import date

import analyze_economic_cycle
import fetch_macro_data
import fred_client
import generate_dashboard
import pytest

LEVELS = {
    "T10Y2Y": 0.6,
    "T10Y3M": 0.4,
    "UNRATE": 4.1,
    "FEDFUNDS": 3.5,
    "BAMLH0A0HYM2": 3.2,
    "CFNAIMA3": 0.05,
    "NFCI": -0.5,
    "SAHMREALTIME": 0.1,
    "UMCSENT": 70,
    "VIXCLS": 16,
    "ICSA": 220000,
    "DGS10": 4.1,
    "DGS2": 3.6,
    "T5YIE": 2.3,
    "USREC": 0,
    "A191RL1Q225SBEA": 2.1,
}


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _observations(series_id):
    out, base = [], LEVELS.get(series_id)
    for i in range(84):  # monthly, 7 years
        y, m = 2020 + i // 12, i % 12 + 1
        v = base if base is not None else 100 * 1.002**i * (1000 if series_id == "PAYEMS" else 1)
        if series_id == "PAYEMS":
            v = 140000 + 150 * i
        out.append({"date": date(y, m, 1).isoformat(), "value": "." if i == 3 else str(v)})
    if series_id == "ICSA":  # weekly
        out = [
            {"date": f"2026-{1 + w // 5:02d}-{1 + (w % 5) * 5:02d}", "value": "220000"}
            for w in range(55)
        ]
    return out


@pytest.fixture
def fake_fred(monkeypatch):
    calls = []

    def urlopen(url, timeout=None):
        assert timeout
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        calls.append(q["series_id"][0])
        if q["series_id"][0] == "BROKEN":
            raise urllib.error.HTTPError(
                url, 400, "bad", {}, io.BytesIO(b'{"error_message": "bad series"}')
            )
        return _Resp(json.dumps({"observations": _observations(q["series_id"][0])}).encode())

    monkeypatch.setattr(fred_client.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(fred_client.time, "sleep", lambda s: None)  # skip 0.6s pacing
    monkeypatch.setenv("FRED_API_KEY", "test-key")
    return calls


def _argv(monkeypatch, *argv):
    monkeypatch.setattr(sys, "argv", ["x", *argv])


def test_list_catalog(monkeypatch, capsys):
    _argv(monkeypatch, "--list")
    fetch_macro_data.main()
    assert "SAHMREALTIME" in capsys.readouterr().out


def test_fetch_core_and_custom_series(monkeypatch, tmp_path, fake_fred, capsys):
    _argv(monkeypatch, "--series", "UNRATE,BROKEN", "--data-dir", str(tmp_path), "--no-cache")
    fetch_macro_data.main()
    out = capsys.readouterr().out
    assert "UNRATE" in out and "WARNING: BROKEN" in out
    saved = json.loads((tmp_path / "macro_data_latest.json").read_text())
    assert list(saved["series"]) == ["UNRATE"]
    assert len(saved["series"]["UNRATE"]) == 83  # '.' value dropped


def test_fetch_unknown_category(monkeypatch, tmp_path, fake_fred):
    _argv(monkeypatch, "--category", "nope", "--data-dir", str(tmp_path))
    with pytest.raises(SystemExit):
        fetch_macro_data.main()


def test_missing_key_exits_2(monkeypatch):
    monkeypatch.delenv("FRED_API_KEY", raising=False)
    with pytest.raises(SystemExit) as exc:
        fred_client.get_fred_key(None)
    assert exc.value.code == 2


def test_analyze_then_dashboard_reuses_data(monkeypatch, tmp_path, fake_fred):
    data_dir, out_dir = tmp_path / "data", tmp_path / "reports"
    _argv(
        monkeypatch,
        "--data-dir",
        str(data_dir),
        "--output-dir",
        str(out_dir),
        "--cache-dir",
        str(tmp_path / "c"),
        "--ism-pmi",
        "51",
        "--ism-pmi-prev",
        "50",
    )
    analyze_economic_cycle.main()
    n_calls = len(fake_fred)
    assert n_calls == 14  # core set
    cyc = json.loads(next(out_dir.glob("economic_cycle_*.json")).read_text())
    assert cyc["results"]["phase"] in ("Early Cycle", "Mid Cycle", "Late Cycle", "Recession")

    monkeypatch.setitem(sys.modules, "matplotlib", None)
    _argv(monkeypatch, "--data-dir", str(data_dir), "--output-dir", str(out_dir), "--charts")
    generate_dashboard.main()
    assert len(fake_fred) == n_calls  # fresh saved data reused, no refetch
    dash = json.loads(next(out_dir.glob("macro_dashboard_*.json")).read_text())
    assert dash["summary"]["phase"] == cyc["summary"]["phase"]
    assert any("matplotlib" in w for w in dash["warnings"])
    md = next(out_dir.glob("macro_dashboard_*.md")).read_text()
    assert "## Labor" in md and "Cycle:" in md


def test_dashboard_refresh_full_catalog(monkeypatch, tmp_path, fake_fred):
    _argv(
        monkeypatch,
        "--refresh",
        "--data-dir",
        str(tmp_path),
        "--output-dir",
        str(tmp_path),
        "--no-cache",
    )
    generate_dashboard.main()
    assert len(fake_fred) == 24
    dash = json.loads(next(tmp_path.glob("macro_dashboard_*.json")).read_text())
    assert len(dash["results"]["indicators"]) == 24


def test_fred_retry_on_429(monkeypatch, tmp_path):
    seq = [urllib.error.HTTPError("u", 429, "slow", {}, None), _Resp(b'{"observations": []}')]

    def urlopen(url, timeout=None):
        item = seq.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(fred_client.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(fred_client.time, "sleep", lambda s: None)
    c = fred_client.FredClient("k", cache_dir=None, min_interval=0)
    assert c.observations("UNRATE") == [] and c.calls == 2
