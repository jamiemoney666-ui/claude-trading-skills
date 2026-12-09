#!/usr/bin/env python3
"""
Shared Financial Modeling Prep (FMP) client for Claude Trading Skills.

Features
- API key from --api-key CLI argument or FMP_API_KEY environment variable
- Uses only the FMP "stable" API (https://financialmodelingprep.com/stable)
- Hand-written, standard-library client shared by the new momentum/short-interest/
  insider/swing/correlation skills; a candidate for scripts/fmp_client/registry.py
- Price bars are read through the vendored _price_bars.read_price helper, so
  missing or invalid OHLCV fields drop the bar instead of becoming zero
- Retry with exponential backoff + jitter on HTTP 429, 5xx and network errors,
  honouring the Retry-After header when present
- Light rate limiting between calls (min_interval seconds)
- Optional on-disk cache (default 12h TTL) so re-runs do not burn the
  free-tier daily call budget (250 calls/day)
- Standard library only (urllib) - no third-party dependencies

This file is copied into each skill's scripts/ folder so every skill stays
self-contained. Keep the copies identical.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path
from typing import Any

try:
    from _price_bars import read_price
except ImportError:  # pragma: no cover - the helper is vendored next to this file
    sys.stderr.write("ERROR: _price_bars.py missing next to fmp_client.py; reinstall the skill.\n")
    sys.exit(2)

BASE_URL = os.environ.get("FMP_BASE_URL", "https://financialmodelingprep.com/stable")
RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class FMPError(RuntimeError):
    """Raised when the FMP API returns an error that retries cannot fix."""


def get_api_key(cli_key: str | None = None, env_var: str = "FMP_API_KEY") -> str:
    """Return the API key from the CLI argument or the environment, or exit with help."""
    key = cli_key or os.environ.get(env_var)
    if not key:
        sys.stderr.write(
            f"ERROR: No FMP API key. Pass --api-key or set {env_var}.\n"
            "  Get a free key at https://site.financialmodelingprep.com/developer/docs\n"
            f"  export {env_var}=your_key_here\n"
        )
        sys.exit(2)
    return key


class FMPClient:
    def __init__(
        self,
        api_key: str,
        base_url: str = BASE_URL,
        max_retries: int = 5,
        backoff_base: float = 1.0,
        backoff_max: float = 60.0,
        timeout: float = 30.0,
        min_interval: float = 0.25,
        cache_dir: str | os.PathLike | None = None,
        cache_ttl_hours: float = 12.0,
        verbose: bool = False,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self.backoff_max = backoff_max
        self.timeout = timeout
        self.min_interval = min_interval
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.cache_ttl = cache_ttl_hours * 3600
        self.verbose = verbose
        self.calls_made = 0
        self.cache_hits = 0
        self.skipped_bars = 0
        self._last_call = 0.0
        if self.cache_dir:
            self.cache_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ core
    def _log(self, msg: str) -> None:
        if self.verbose:
            sys.stderr.write(f"[fmp] {msg}\n")

    def _cache_path(self, endpoint: str, params: dict) -> Path | None:
        if not self.cache_dir:
            return None
        raw = endpoint + json.dumps(params, sort_keys=True)
        return self.cache_dir / (hashlib.sha1(raw.encode()).hexdigest() + ".json")

    def _sleep_backoff(self, attempt: int, retry_after: str | None) -> None:
        if retry_after:
            try:
                delay = float(retry_after)
            except ValueError:
                delay = self.backoff_base * (2**attempt)
        else:
            delay = self.backoff_base * (2**attempt)
        delay = min(delay, self.backoff_max) + random.uniform(0, 0.5)
        self._log(f"retrying in {delay:.1f}s (attempt {attempt + 1}/{self.max_retries})")
        time.sleep(delay)

    def get(self, endpoint: str, use_cache: bool = True, **params: Any) -> Any:
        """GET {base_url}/{endpoint}?params. Returns parsed JSON."""
        params = {k: v for k, v in params.items() if v is not None}
        cpath = self._cache_path(endpoint, params) if use_cache else None
        if cpath and cpath.exists() and time.time() - cpath.stat().st_mtime < self.cache_ttl:
            self.cache_hits += 1
            return json.loads(cpath.read_text())

        query = urllib.parse.urlencode({**params, "apikey": self.api_key})
        url = f"{self.base_url}/{endpoint.lstrip('/')}?{query}"
        last_err: Exception | None = None

        for attempt in range(self.max_retries + 1):
            wait = self.min_interval - (time.time() - self._last_call)
            if wait > 0:
                time.sleep(wait)
            self._last_call = time.time()
            try:
                self.calls_made += 1
                req = urllib.request.Request(
                    url, headers={"User-Agent": "claude-trading-skills/1.0"}
                )
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                if isinstance(data, dict) and "Error Message" in data:
                    msg = data["Error Message"]
                    if "limit" in msg.lower() and attempt < self.max_retries:
                        last_err = FMPError(msg)
                        self._sleep_backoff(attempt, None)
                        continue
                    raise FMPError(f"{endpoint}: {msg}")
                if cpath:
                    cpath.write_text(json.dumps(data))
                return data
            except urllib.error.HTTPError as e:
                last_err = e
                if e.code in RETRYABLE_STATUS and attempt < self.max_retries:
                    self._sleep_backoff(
                        attempt, e.headers.get("Retry-After") if e.headers else None
                    )
                    continue
                body = ""
                try:
                    body = e.read().decode("utf-8")[:300]
                except Exception:
                    pass
                hint = ""
                if e.code in (401, 403):
                    hint = " (check the API key, and whether your FMP plan covers this endpoint)"
                raise FMPError(f"{endpoint}: HTTP {e.code}{hint} {body}") from e
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                last_err = e
                if attempt < self.max_retries:
                    self._sleep_backoff(attempt, None)
                    continue
                raise FMPError(f"{endpoint}: network error {e}") from e
            except json.JSONDecodeError as e:
                raise FMPError(f"{endpoint}: invalid JSON response") from e
        raise FMPError(f"{endpoint}: failed after {self.max_retries} retries: {last_err}")

    # ------------------------------------------------------------- helpers
    def historical_prices(self, symbol: str, days: int = 400) -> list[dict]:
        """Daily OHLCV, oldest first. `days` is calendar days of history."""
        start = (date.today() - timedelta(days=days)).isoformat()
        data = self.get("historical-price-eod/full", symbol=symbol, **{"from": start})
        rows = data.get("historical", []) if isinstance(data, dict) else (data or [])
        out = []
        for r in rows:
            o, h, lo, c = (read_price(r, f) for f in ("open", "high", "low", "close"))
            v = read_price(r, "volume", allow_zero=True)
            if None in (o, h, lo, c, v) or not r.get("date"):
                self.skipped_bars += 1
                continue
            out.append(
                {
                    "date": str(r["date"])[:10],
                    "open": float(o),
                    "high": float(h),
                    "low": float(lo),
                    "close": float(c),
                    "volume": float(v),
                }
            )
        out.sort(key=lambda x: x["date"])
        return out

    def profile(self, symbol: str) -> dict:
        data = self.get("profile", symbol=symbol)
        return data[0] if isinstance(data, list) and data else {}

    def screener(self, **filters: Any) -> list[dict]:
        """company-screener, e.g. sector='Technology', marketCapMoreThan=2e9, limit=100."""
        filters.setdefault("isEtf", "false")
        filters.setdefault("isFund", "false")
        filters.setdefault("isActivelyTrading", "true")
        data = self.get("company-screener", **filters)
        return data if isinstance(data, list) else []

    def shares_float(self, symbol: str) -> dict:
        data = self.get("shares-float", symbol=symbol)
        return data[0] if isinstance(data, list) and data else {}

    def insider_trades(self, symbol: str, limit: int = 100, page: int = 0) -> list[dict]:
        data = self.get("insider-trading/search", symbol=symbol, limit=limit, page=page)
        return data if isinstance(data, list) else []

    def usage(self) -> str:
        msg = f"FMP API calls: {self.calls_made} (cache hits: {self.cache_hits})"
        if self.skipped_bars:
            msg += f"; {self.skipped_bars} price bars skipped for missing/invalid OHLCV"
        return msg


def add_common_args(parser) -> None:
    """Standard CLI options shared by all FMP-based scripts."""
    parser.add_argument("--api-key", help="FMP API key (default: $FMP_API_KEY)")
    parser.add_argument(
        "--output-dir", default="reports", help="Directory for reports (default: reports/)"
    )
    parser.add_argument(
        "--cache-dir", default=".fmp_cache", help="On-disk API cache (default: .fmp_cache/)"
    )
    parser.add_argument("--no-cache", action="store_true", help="Disable the on-disk API cache")
    parser.add_argument(
        "--verbose", action="store_true", help="Log API calls and retries to stderr"
    )


def client_from_args(args) -> FMPClient:
    return FMPClient(
        get_api_key(args.api_key),
        cache_dir=None if args.no_cache else args.cache_dir,
        verbose=args.verbose,
    )
