"""Fake-transport tests for the stable-only fmp_client (no network)."""

import io
import json
import urllib.error

import fmp_client
import pytest


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _fake_urlopen(responses, seen):
    def urlopen(req, timeout=None):
        assert timeout, "every request must carry a timeout"
        seen.append(req.full_url)
        item = responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return _Resp(json.dumps(item).encode())

    return urlopen


def _client(**kw):
    return fmp_client.FMPClient("k", backoff_base=0, min_interval=0, **kw)


def test_historical_prices_uses_stable_endpoint_and_drops_invalid_bars(monkeypatch):
    rows = [
        {"date": "2026-01-03", "open": 11, "high": 12, "low": 10, "close": 11.5, "volume": 900},
        {"date": "2026-01-02", "open": 10, "high": 11, "low": None, "close": 10.5, "volume": 800},
        {"date": "2026-01-01", "open": 9, "high": 10, "low": 8, "close": 9.5, "volume": 0},
    ]
    seen = []
    monkeypatch.setattr(fmp_client.urllib.request, "urlopen", _fake_urlopen([rows], seen))
    c = _client()
    bars = c.historical_prices("AAPL", days=30)
    assert "/stable/historical-price-eod/full?" in seen[0] and "api/v3" not in seen[0]
    assert [b["date"] for b in bars] == [
        "2026-01-01",
        "2026-01-03",
    ]  # oldest first, bad bar dropped
    assert bars[0]["volume"] == 0.0  # zero volume is valid, missing low is not
    assert c.skipped_bars == 1 and "skipped" in c.usage()


def test_retries_429_then_succeeds(monkeypatch):
    err = urllib.error.HTTPError("u", 429, "Too Many", {"Retry-After": "0"}, None)
    seen = []
    monkeypatch.setattr(
        fmp_client.urllib.request, "urlopen", _fake_urlopen([err, [{"symbol": "X"}]], seen)
    )
    monkeypatch.setattr(fmp_client.time, "sleep", lambda s: None)
    assert _client().get("profile", symbol="X") == [{"symbol": "X"}]
    assert len(seen) == 2


def test_auth_error_is_not_retried_and_redacts_nothing_sensitive(monkeypatch):
    err = urllib.error.HTTPError("u", 403, "Forbidden", {}, io.BytesIO(b"plan"))
    seen = []
    monkeypatch.setattr(fmp_client.urllib.request, "urlopen", _fake_urlopen([err], seen))
    with pytest.raises(fmp_client.FMPError) as exc:
        _client().get("insider-trading/search", symbol="X")
    assert "HTTP 403" in str(exc.value) and "apikey" not in str(exc.value)
    assert len(seen) == 1


def test_disk_cache_avoids_second_call(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(fmp_client.urllib.request, "urlopen", _fake_urlopen([[{"a": 1}]], seen))
    c = _client(cache_dir=tmp_path)
    assert c.get("profile", symbol="X") == c.get("profile", symbol="X")
    assert len(seen) == 1 and c.cache_hits == 1
