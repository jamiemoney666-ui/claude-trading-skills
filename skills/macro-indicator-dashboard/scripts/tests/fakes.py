"""Offline fakes shared by this skill's CLI tests (copied per skill; no network)."""

import hashlib
import json
import random
from datetime import date, timedelta


def synthetic_bars(symbol: str, n: int = 300, drift: float | None = None) -> list[dict]:
    rnd = random.Random(int(hashlib.md5(symbol.encode()).hexdigest()[:8], 16))
    drift = rnd.uniform(-0.001, 0.003) if drift is None else drift
    vol = rnd.uniform(0.01, 0.025)
    p = rnd.uniform(20, 200)
    out, d = [], date(2026, 12, 1) - timedelta(days=int(n * 1.45))
    while len(out) < n:
        d += timedelta(days=1)
        if d.weekday() >= 5:
            continue
        o = p
        p = max(1.0, p * (1 + drift + vol * rnd.gauss(0, 1)))
        out.append(
            {
                "date": d.isoformat(),
                "open": o,
                "high": max(o, p) * 1.01,
                "low": min(o, p) * 0.99,
                "close": p,
                "volume": rnd.uniform(0.5, 1.5) * 2e6,
            }
        )
    return out


class FakeFMP:
    """Stands in for fmp_client.FMPClient."""

    def __init__(self, missing=(), insider_rows=None, screener_rows=None):
        self.missing = set(missing)
        self.insider_rows = insider_rows or {}
        self.screener_rows = screener_rows or []
        self.calls = 0

    def historical_prices(self, symbol, days=400):
        self.calls += 1
        if symbol in self.missing:
            from fmp_client import FMPError

            raise FMPError(f"{symbol}: HTTP 404")
        return synthetic_bars(symbol)

    def screener(self, **filters):
        return list(self.screener_rows)

    def shares_float(self, symbol):
        return {"symbol": symbol, "floatShares": 4e7, "outstandingShares": 5e7}

    def insider_trades(self, symbol, limit=100, page=0):
        return list(self.insider_rows.get(symbol, [])) if page == 0 else []

    def get(self, endpoint, **params):
        if endpoint == "insider-trading/latest":
            rows = [r for v in self.insider_rows.values() for r in v]
            return rows if params.get("page", 0) == 0 else []
        return []

    def usage(self):
        return f"FMP API calls: {self.calls} (fake)"


def read_reports(tmp_path, prefix):
    files = sorted(tmp_path.glob(f"{prefix}_*.json"))
    assert files, f"no {prefix} report written"
    data = json.loads(files[-1].read_text())
    for key in (
        "skill",
        "script",
        "generated_at",
        "parameters",
        "summary",
        "results",
        "warnings",
        "disclaimer",
    ):
        assert key in data
    assert sorted(tmp_path.glob(f"{prefix}_*.md"))
    return data
