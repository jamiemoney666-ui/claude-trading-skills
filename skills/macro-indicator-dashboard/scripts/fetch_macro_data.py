#!/usr/bin/env python3
"""
Fetch macro indicators from FRED and save them for analysis.

Saves data/macro_data_latest.json (and a dated copy):
  {"fetched_at": ..., "start": ..., "series": {"UNRATE": [["2024-01-01", 3.7], ...], ...}}

Examples
  python fetch_macro_data.py                         # full catalog (~24 series, ~24 calls)
  python fetch_macro_data.py --core                  # 14 core series
  python fetch_macro_data.py --series UNRATE,CPILFESL,T10Y3M
  python fetch_macro_data.py --category Inflation
  python fetch_macro_data.py --list                  # show the catalog
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fred_client import FredClient, FredError, get_fred_key  # noqa: E402
from macro_core import CATALOG, CORE_SET, summarize  # noqa: E402
from report_utils import md_table  # noqa: E402


def add_fetch_args(ap: argparse.ArgumentParser) -> None:
    ap.add_argument("--fred-api-key", help="FRED API key (default: $FRED_API_KEY)")
    ap.add_argument("--series", help="Comma-separated FRED series IDs (any FRED ID works)")
    ap.add_argument("--category", help="Catalog category, e.g. Inflation, Labor, Growth")
    ap.add_argument("--core", action="store_true", help="Only the 14 core series")
    ap.add_argument(
        "--start",
        default=f"{date.today().year - 6}-01-01",
        help="Observation start (default: 6 years ago)",
    )
    ap.add_argument(
        "--data-dir", default="data", help="Where to store fetched data (default data/)"
    )
    ap.add_argument("--cache-dir", default=".fred_cache")
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--verbose", action="store_true")


def select_series(args) -> list[str]:
    if args.series:
        return [s.strip().upper() for s in args.series.split(",") if s.strip()]
    if args.category:
        ids = [k for k, v in CATALOG.items() if v["cat"].lower().startswith(args.category.lower())]
        if not ids:
            sys.exit(
                f"Unknown category. Choose from: {sorted({v['cat'] for v in CATALOG.values()})}"
            )
        return ids
    if args.core:
        return list(CORE_SET)
    return list(CATALOG)


def fetch(args) -> tuple[dict, list[str]]:
    client = FredClient(
        get_fred_key(args.fred_api_key),
        cache_dir=None if args.no_cache else args.cache_dir,
        verbose=args.verbose,
    )
    ids = select_series(args)
    series, warnings = {}, []
    for sid in ids:
        try:
            obs = client.observations(sid, start=args.start)
            if obs:
                series[sid] = obs
            else:
                warnings.append(f"{sid}: no observations")
        except FredError as e:
            warnings.append(f"{sid}: {e}")
        sys.stderr.write(".")
    sys.stderr.write(f"\n{client.usage()}\n")
    payload = {
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "start": args.start,
        "series": series,
        "warnings": warnings,
    }
    d = Path(args.data_dir)
    d.mkdir(parents=True, exist_ok=True)
    (d / "macro_data_latest.json").write_text(json.dumps(payload))
    (d / f"macro_data_{date.today().isoformat()}.json").write_text(json.dumps(payload))
    return payload, warnings


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    add_fetch_args(ap)
    ap.add_argument("--list", action="store_true", help="Print the indicator catalog and exit")
    args = ap.parse_args()

    if args.list:
        print(
            md_table(
                ["Series ID", "Name", "Category", "Freq", "Transform"],
                [[k, v["name"], v["cat"], v["freq"], v["transform"]] for k, v in CATALOG.items()],
            )
        )
        print(f"\nCore set: {', '.join(CORE_SET)}")
        return

    payload, warnings = fetch(args)
    rows = []
    for sid, obs in payload["series"].items():
        s = summarize(sid, obs)
        if "error" in s:
            continue
        rows.append([sid, s["name"], s["date"], s["value"], s["change_3m"], s["direction_3m"]])
    print(md_table(["ID", "Indicator", "As of", "Latest", "Δ3M", "Trend"], rows))
    for w in warnings:
        print(f"WARNING: {w}")
    print(
        f"\nSaved {len(payload['series'])} series to {Path(args.data_dir) / 'macro_data_latest.json'}"
    )


if __name__ == "__main__":
    main()
