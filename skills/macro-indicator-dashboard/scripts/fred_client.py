#!/usr/bin/env python3
"""
Minimal FRED (Federal Reserve Economic Data) client.

- API key from --fred-api-key or FRED_API_KEY (free: https://fred.stlouisfed.org/docs/api/api_key.html)
- FRED allows 120 requests/minute per key; we pace at 0.6s/request
- Exponential backoff with jitter on 429/5xx/network errors
- On-disk cache (default 6h) so repeated dashboard runs are instant
- Standard library only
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
from pathlib import Path

FRED_BASE = os.environ.get("FRED_BASE_URL", "https://api.stlouisfed.org")
RETRYABLE = {429, 500, 502, 503, 504}


class FredError(RuntimeError):
    pass


def get_fred_key(cli_key: str | None) -> str:
    key = cli_key or os.environ.get("FRED_API_KEY")
    if not key:
        sys.stderr.write(
            "ERROR: No FRED API key. Pass --fred-api-key or set FRED_API_KEY.\n"
            "  Free key (instant): https://fred.stlouisfed.org/docs/api/api_key.html\n"
        )
        sys.exit(2)
    return key


class FredClient:
    def __init__(
        self,
        api_key: str,
        cache_dir: str | None = ".fred_cache",
        cache_ttl_hours: float = 6,
        max_retries: int = 5,
        min_interval: float = 0.6,
        timeout: float = 30,
        verbose: bool = False,
    ):
        self.api_key = api_key
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.cache_ttl = cache_ttl_hours * 3600
        self.max_retries = max_retries
        self.min_interval = min_interval
        self.timeout = timeout
        self.verbose = verbose
        self.calls = 0
        self.cache_hits = 0
        self._last = 0.0
        if self.cache_dir:
            self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _get(self, path: str, params: dict) -> dict:
        cpath = None
        if self.cache_dir:
            h = hashlib.sha1((path + json.dumps(params, sort_keys=True)).encode()).hexdigest()
            cpath = self.cache_dir / f"{h}.json"
            if cpath.exists() and time.time() - cpath.stat().st_mtime < self.cache_ttl:
                self.cache_hits += 1
                return json.loads(cpath.read_text())
        url = f"{FRED_BASE}{path}?" + urllib.parse.urlencode(
            {**params, "api_key": self.api_key, "file_type": "json"}
        )
        for attempt in range(self.max_retries + 1):
            wait = self.min_interval - (time.time() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.time()
            try:
                self.calls += 1
                with urllib.request.urlopen(url, timeout=self.timeout) as r:
                    data = json.loads(r.read().decode())
                if cpath:
                    cpath.write_text(json.dumps(data))
                return data
            except urllib.error.HTTPError as e:
                if e.code in RETRYABLE and attempt < self.max_retries:
                    delay = min(60, 2**attempt) + random.uniform(0, 0.5)
                    if self.verbose:
                        sys.stderr.write(f"[fred] HTTP {e.code}, retry in {delay:.1f}s\n")
                    time.sleep(delay)
                    continue
                try:
                    msg = json.loads(e.read().decode()).get("error_message", "")
                except Exception:
                    msg = ""
                raise FredError(f"HTTP {e.code} {msg}") from e
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                if attempt < self.max_retries:
                    time.sleep(min(60, 2**attempt))
                    continue
                raise FredError(f"network error: {e}") from e
        raise FredError("retries exhausted")

    def observations(self, series_id: str, start: str = "2015-01-01") -> list[tuple[str, float]]:
        """[(date, value), ...] oldest first; FRED missing values ('.') dropped."""
        data = self._get(
            "/fred/series/observations", {"series_id": series_id, "observation_start": start}
        )
        out = []
        for o in data.get("observations", []):
            try:
                out.append((o["date"], float(o["value"])))
            except (ValueError, KeyError):
                continue
        return out

    def usage(self) -> str:
        return f"FRED API calls: {self.calls} (cache hits: {self.cache_hits})"
