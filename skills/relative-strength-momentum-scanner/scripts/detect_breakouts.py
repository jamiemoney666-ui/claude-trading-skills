#!/usr/bin/env python3
"""
Detect volume-confirmed breakouts from consolidation bases.

For each symbol: finds the base pivot (highest high of the prior 20-65 bars
whose depth is <= --max-depth), then classifies today's bar as
CONFIRMED_BREAKOUT / LOW_VOLUME_BREAKOUT / EXTENDED / NEAR_PIVOT /
FAILED_BREAKOUT / NO_SETUP and adds trend + RS context.

Examples
  python detect_breakouts.py NVDA AMD AVGO
  python detect_breakouts.py --universe-file watchlist.txt --vol-mult 1.5
  python detect_breakouts.py --universe-file leaders.txt --only confirmed,near
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fmp_client import FMPError, add_common_args, client_from_args  # noqa: E402
from momentum_core import (  # noqa: E402
    align_to_benchmark,
    detect_breakout,
    rs_line_stats,
    stage_analysis,
    trend_template,
)
from report_utils import envelope, md_table, pct, save_report  # noqa: E402

SKILL = "relative-strength-momentum-scanner"
ONLY_MAP = {
    "confirmed": "CONFIRMED_BREAKOUT",
    "lowvol": "LOW_VOLUME_BREAKOUT",
    "near": "NEAR_PIVOT",
    "extended": "EXTENDED",
    "failed": "FAILED_BREAKOUT",
}
ORDER = [
    "CONFIRMED_BREAKOUT",
    "LOW_VOLUME_BREAKOUT",
    "NEAR_PIVOT",
    "FAILED_BREAKOUT",
    "EXTENDED",
    "NO_SETUP",
]


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("symbols", nargs="*", help="Tickers")
    ap.add_argument("--universe-file", help="Ticker list (one per line)")
    ap.add_argument("--benchmark", default="SPY")
    ap.add_argument(
        "--vol-mult",
        type=float,
        default=1.4,
        help="Breakout volume vs 50d avg (default 1.4 = +40%%)",
    )
    ap.add_argument(
        "--max-extension",
        type=float,
        default=5.0,
        help="Max %% above pivot for a valid entry (default 5)",
    )
    ap.add_argument("--max-depth", type=float, default=35.0, help="Max base depth %% (default 35)")
    ap.add_argument("--base-min", type=int, default=20, help="Min base length in bars (default 20)")
    ap.add_argument("--base-max", type=int, default=65, help="Max base length in bars (default 65)")
    ap.add_argument("--only", help="Filter statuses: " + ",".join(ONLY_MAP))
    add_common_args(ap)
    args = ap.parse_args()

    syms = [s.upper() for s in args.symbols]
    if args.universe_file:
        syms += [
            ln.strip().upper()
            for ln in Path(args.universe_file).read_text().splitlines()
            if ln.strip() and not ln.startswith("#")
        ]
    syms = list(dict.fromkeys(syms))
    if not syms:
        ap.error("give tickers or --universe-file")

    client = client_from_args(args)
    warnings: list[str] = []
    try:
        bench = client.historical_prices(args.benchmark, days=420)
    except FMPError as e:
        bench = []
        warnings.append(f"benchmark unavailable, RS context skipped: {e}")

    results = []
    for sym in syms:
        try:
            bars = client.historical_prices(sym, days=420)
        except FMPError as e:
            warnings.append(f"{sym}: {e}")
            continue
        if len(bars) < args.base_max + 52:
            warnings.append(f"{sym}: insufficient history ({len(bars)} bars)")
            continue
        r = {"symbol": sym, "date": bars[-1]["date"], "price": bars[-1]["close"]}
        r.update(
            detect_breakout(
                bars,
                args.base_min,
                args.base_max,
                args.vol_mult,
                args.max_extension,
                args.max_depth,
            )
        )
        r.update({k: v for k, v in stage_analysis(bars).items() if k in ("stage", "stage_name")})
        tt = trend_template(bars)
        r["trend_template_score"] = tt.get("trend_template_score")
        if bench:
            sb, bc = align_to_benchmark(bars, bench)
            rl = rs_line_stats([b["close"] for b in sb], bc)
            r["rs_line_new_high"] = rl.get("rs_line_new_high")
            r["rs_line_pct_from_high"] = rl.get("rs_line_pct_from_high")
        # quality score 0-100 for ranking confirmed/near setups
        q = 0
        q += (
            30
            if r["breakout_status"] == "CONFIRMED_BREAKOUT"
            else 15
            if r["breakout_status"] == "NEAR_PIVOT"
            else 0
        )
        q += 20 if r.get("stage") == 2 else 0
        q += min(15, 2 * (r.get("trend_template_score") or 0))
        q += (
            15
            if r.get("rs_line_new_high")
            else 5
            if (r.get("rs_line_pct_from_high") or -99) > -5
            else 0
        )
        q += 10 if (r.get("atr_contraction_10_50") or 9) < 0.8 else 0
        q += 10 if r.get("base_depth_pct", 99) <= 20 else 0
        r["setup_quality"] = q
        results.append(r)

    if args.only:
        wanted = {ONLY_MAP[o.strip()] for o in args.only.split(",") if o.strip() in ONLY_MAP}
        results = [r for r in results if r["breakout_status"] in wanted]
    results.sort(
        key=lambda r: (
            ORDER.index(r["breakout_status"]) if r["breakout_status"] in ORDER else 9,
            -r["setup_quality"],
        )
    )

    md = [
        f"# Breakout Detection — {len(results)} symbols\n",
        f"Criteria: volume ≥ {args.vol_mult}× 50-day avg, close in upper half of range, "
        f"≤ {args.max_extension}% above pivot, base {args.base_min}-{args.base_max} bars, depth ≤ {args.max_depth}%\n",
    ]
    md.append(
        md_table(
            [
                "Symbol",
                "Status",
                "Quality",
                "Price",
                "Pivot",
                "vs Pivot",
                "Vol×",
                "Base",
                "Stage",
                "RS line",
                "Stop",
            ],
            [
                [
                    r["symbol"],
                    r["breakout_status"],
                    r["setup_quality"],
                    r["price"],
                    r.get("pivot"),
                    pct(r.get("pct_vs_pivot")),
                    r.get("breakout_volume_ratio"),
                    f"{r.get('base_length_days')}d/{r.get('base_depth_pct', 0):.0f}%",
                    r.get("stage"),
                    "NEW HIGH"
                    if r.get("rs_line_new_high")
                    else pct(r.get("rs_line_pct_from_high")),
                    r.get("suggested_stop"),
                ]
                for r in results
            ],
        )
    )
    md.append(
        "\nStatus guide: CONFIRMED = actionable per checklist · LOW_VOLUME = wait for volume · "
        "NEAR_PIVOT = set alert at pivot · EXTENDED = don't chase · FAILED = respect the stop"
    )
    if warnings:
        md.append("\n## Warnings\n" + "\n".join(f"- {w}" for w in warnings))
    md.append(f"\n_{client.usage()}_")

    data = envelope(
        SKILL,
        "detect_breakouts.py",
        vars(args) | {"api_key": None},
        results,
        summary={s: sum(1 for r in results if r["breakout_status"] == s) for s in ORDER},
        warnings=warnings,
    )
    jp, mp = save_report(data, "\n".join(md), args.output_dir, "breakouts")
    print("\n".join(md))
    print(f"\nSaved: {jp}\n       {mp}")


if __name__ == "__main__":
    main()
