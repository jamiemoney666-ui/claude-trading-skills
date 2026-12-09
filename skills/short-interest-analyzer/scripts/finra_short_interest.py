#!/usr/bin/env python3
"""
Fetch FINRA consolidated short interest (Rule 4560, twice-monthly) for symbols.

Source: FINRA Query API, public dataset otcMarket/consolidatedShortInterest
(covers exchange-listed and OTC equities; no API key needed for public datasets).
FMP does not provide short interest, which is why this skill uses FINRA directly.

Also supports FINRA's free daily Reg SHO short-sale *volume* files (not the same as
short interest - see references/short_interest_guide.md).

Examples
  python finra_short_interest.py GME AMC --cycles 12
  python finra_short_interest.py GME --daily-volume-days 10
  python finra_short_interest.py --csv finra_download.csv GME     # offline: parse a CSV you downloaded
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import random
import time
import urllib.error
import urllib.request
from datetime import date, timedelta
from pathlib import Path

FINRA_API = os.environ.get("FINRA_BASE_URL", "https://api.finra.org")
DATASET = "/data/group/otcMarket/name/consolidatedShortInterest"
REGSHO_URL = "https://cdn.finra.org/equity/regsho/daily/CNMSshvol{ymd}.txt"
FIELDS = [
    "symbolCode",
    "issueName",
    "settlementDate",
    "currentShortPositionQuantity",
    "previousShortPositionQuantity",
    "averageDailyVolumeQuantity",
    "daysToCoverQuantity",
    "changePercent",
    "stockSplitFlag",
    "revisionFlag",
]


class FinraError(RuntimeError):
    pass


def _post(url: str, payload: dict, retries: int = 4, timeout: float = 30) -> list:
    body = json.dumps(payload).encode()
    for attempt in range(retries + 1):
        req = urllib.request.Request(
            url,
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "claude-trading-skills/1.0",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read().decode()
                return json.loads(raw) if raw.strip() else []
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(min(30, 2**attempt) + random.random())
                continue
            raise FinraError(f"FINRA HTTP {e.code}: {e.read().decode()[:200]}") from e
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt < retries:
                time.sleep(min(30, 2**attempt))
                continue
            raise FinraError(f"FINRA network error: {e}") from e
    return []


def _norm(row: dict) -> dict:
    def num(k):
        try:
            return float(row.get(k)) if row.get(k) not in (None, "") else None
        except (TypeError, ValueError):
            return None

    return {
        "symbol": (row.get("symbolCode") or "").upper(),
        "name": row.get("issueName"),
        "settlement_date": str(row.get("settlementDate"))[:10],
        "short_interest": num("currentShortPositionQuantity"),
        "previous_short_interest": num("previousShortPositionQuantity"),
        "avg_daily_volume": num("averageDailyVolumeQuantity"),
        "days_to_cover": num("daysToCoverQuantity"),
        "change_pct": num("changePercent"),
        "split_flag": row.get("stockSplitFlag"),
        "revised": row.get("revisionFlag") == "R",
    }


def fetch_short_interest(symbol: str, cycles: int = 12) -> list[dict]:
    """Most recent `cycles` settlement reports, oldest first."""
    since = (date.today() - timedelta(days=16 * cycles + 30)).isoformat()
    payload = {
        "fields": FIELDS,
        "compareFilters": [
            {"compareType": "EQUAL", "fieldName": "symbolCode", "fieldValue": symbol.upper()},
            {"compareType": "GTE", "fieldName": "settlementDate", "fieldValue": since},
        ],
        "limit": cycles * 2 + 5,
        "sortFields": ["-settlementDate"],
    }
    rows = [_norm(r) for r in _post(FINRA_API + DATASET, payload)]
    rows = [r for r in rows if r["symbol"] == symbol.upper() and r["short_interest"] is not None]
    dedup = {r["settlement_date"]: r for r in rows}
    return sorted(dedup.values(), key=lambda r: r["settlement_date"])[-cycles:]


def load_csv(path: str, symbol: str) -> list[dict]:
    """Parse a FINRA short interest CSV/pipe file downloaded from finra.org."""
    text = Path(path).read_text()
    delim = "|" if text.count("|") > text.count(",") else ","
    rows = [_norm(r) for r in csv.DictReader(text.splitlines(), delimiter=delim)]
    rows = [r for r in rows if r["symbol"] == symbol.upper() and r["short_interest"] is not None]
    return sorted(rows, key=lambda r: r["settlement_date"])


def fetch_daily_short_volume(symbol: str, days: int = 10) -> list[dict]:
    """Daily Reg SHO short-sale volume ratio from FINRA CDN files (consolidated NMS)."""
    out, d, tried = [], date.today(), 0
    while len(out) < days and tried < days * 2 + 10:
        d -= timedelta(days=1)
        tried += 1
        if d.weekday() >= 5:
            continue
        url = REGSHO_URL.format(ymd=d.strftime("%Y%m%d"))
        try:
            with urllib.request.urlopen(url, timeout=20) as r:
                for line in r.read().decode().splitlines():
                    parts = line.split("|")
                    if len(parts) >= 5 and parts[1] == symbol.upper():
                        sv, tv = float(parts[2]), float(parts[4])
                        out.append(
                            {
                                "date": d.isoformat(),
                                "short_volume": sv,
                                "total_volume": tv,
                                "short_volume_ratio": sv / tv * 100 if tv else None,
                            }
                        )
                        break
        except urllib.error.HTTPError:
            continue  # holiday / not yet published
        except urllib.error.URLError as e:
            raise FinraError(f"cannot reach cdn.finra.org: {e}") from e
    return sorted(out, key=lambda r: r["date"])


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("symbols", nargs="+")
    ap.add_argument(
        "--cycles", type=int, default=12, help="Settlement reports to fetch (default 12 ≈ 6 months)"
    )
    ap.add_argument("--csv", help="Parse a downloaded FINRA file instead of calling the API")
    ap.add_argument(
        "--daily-volume-days", type=int, default=0, help="Also fetch N days of Reg SHO short volume"
    )
    args = ap.parse_args()
    for sym in args.symbols:
        rows = load_csv(args.csv, sym) if args.csv else fetch_short_interest(sym, args.cycles)
        print(f"\n{sym}: {len(rows)} reports")
        for r in rows:
            print(
                f"  {r['settlement_date']}  SI {r['short_interest']:>14,.0f}  DTC {r['days_to_cover'] or 0:>5.2f}  "
                f"chg {r['change_pct'] or 0:+6.1f}%"
            )
        if args.daily_volume_days:
            for v in fetch_daily_short_volume(sym, args.daily_volume_days):
                print(f"  {v['date']} short vol ratio {v['short_volume_ratio']:.1f}%")


if __name__ == "__main__":
    main()
