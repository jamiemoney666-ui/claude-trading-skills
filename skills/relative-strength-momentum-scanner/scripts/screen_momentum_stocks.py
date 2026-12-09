#!/usr/bin/env python3
"""
Screen a universe for relative-strength leaders and rank them with an
IBD-style 1-99 RS Rating, sector-relative RS, momentum state and stage.

Universe sources (pick one or combine):
  --symbols AAPL,MSFT,...        explicit list
  --universe-file tickers.txt    one ticker per line (or JSON list)
  --sector Technology            FMP company-screener (use --min-market-cap, --limit)
  --reference-universe           assets/reference_universe.json (~100 large caps)
  --sector-etfs                  the 11 SPDR sector ETFs (sector rotation view)

API budget: 1 call per symbol + 1 for the benchmark (+1 per screener query).
Responses are cached on disk for 12h, so re-runs the same day are free.

Examples
  python screen_momentum_stocks.py --reference-universe --min-rs 80
  python screen_momentum_stocks.py --sector Technology --min-market-cap 2e9 --limit 80 --stage 2
  python screen_momentum_stocks.py --sector-etfs
  python screen_momentum_stocks.py --universe-file my_watchlist.txt --top 15
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fmp_client import FMPError, add_common_args, client_from_args  # noqa: E402
from momentum_core import analyze_symbol, percentile_rank  # noqa: E402
from report_utils import envelope, md_table, pct, save_report  # noqa: E402

SKILL = "relative-strength-momentum-scanner"
ASSETS = Path(__file__).resolve().parent.parent / "assets"
SECTOR_ETFS = {
    "XLK": "Technology",
    "XLC": "Communication Services",
    "XLY": "Consumer Cyclical",
    "XLP": "Consumer Defensive",
    "XLE": "Energy",
    "XLF": "Financial Services",
    "XLV": "Healthcare",
    "XLI": "Industrials",
    "XLB": "Basic Materials",
    "XLRE": "Real Estate",
    "XLU": "Utilities",
}


def build_universe(args, client, warnings) -> dict[str, dict]:
    """Return {symbol: {"sector":..., "industry":..., "name":...}}."""
    uni: dict[str, dict] = {}
    if args.symbols:
        for s in args.symbols.split(","):
            if s.strip():
                uni[s.strip().upper()] = {}
    if args.universe_file:
        p = Path(args.universe_file)
        if p.suffix == ".json":
            data = json.loads(p.read_text())
            items = data["symbols"] if isinstance(data, dict) else data
        else:
            items = [
                ln.strip()
                for ln in p.read_text().splitlines()
                if ln.strip() and not ln.startswith("#")
            ]
        for s in items:
            uni[s.upper()] = {}
    if args.reference_universe:
        data = json.loads((ASSETS / "reference_universe.json").read_text())
        for sector, syms in data["sectors"].items():
            for s in syms:
                uni[s] = {"sector": sector}
    if args.sector_etfs:
        for s, sector in SECTOR_ETFS.items():
            uni[s] = {"sector": sector, "name": f"{sector} Select Sector SPDR"}
    if args.sector:
        filt = {
            "sector": args.sector,
            "marketCapMoreThan": int(args.min_market_cap),
            "volumeMoreThan": int(args.min_volume),
            "limit": args.limit,
            "exchange": "NASDAQ,NYSE,AMEX",
        }
        try:
            rows = client.screener(**filt)
        except FMPError as e:
            warnings.append(f"screener failed: {e}")
            rows = []
        rows.sort(key=lambda r: r.get("marketCap") or 0, reverse=True)
        for r in rows[: args.limit]:
            uni[r["symbol"]] = {
                "sector": r.get("sector"),
                "industry": r.get("industry"),
                "name": r.get("companyName"),
                "market_cap": r.get("marketCap"),
            }
    return uni


def analyze_universe(universe: dict, bench: list, client, warnings: list) -> list[dict]:
    """Per-symbol metrics for every universe member with enough history."""
    rows = []
    for i, (sym, meta) in enumerate(universe.items(), 1):
        try:
            bars = client.historical_prices(sym, days=420)
        except FMPError as e:
            warnings.append(f"{sym}: {e}")
            continue
        if not bars:
            warnings.append(f"{sym}: no data")
            continue
        r = analyze_symbol(bars, bench)
        r.pop("rs_line_series", None)
        r.update({"symbol": sym, **meta})
        if "error" in r:
            warnings.append(f"{sym}: {r['error']}")
            continue
        rows.append(r)
        if i % 20 == 0:
            sys.stderr.write(f"  processed {i}/{len(universe)}\n")
    return rows


def rank_rows(rows: list[dict]) -> list[dict]:
    """Add RS Rating and sector-relative rank in place; return the sector summary."""
    scores = [r["rs_score"] for r in rows if r.get("rs_score") is not None]
    for r in rows:
        r["rs_rating"] = (
            percentile_rank(r["rs_score"], scores) if r.get("rs_score") is not None else None
        )
    # sector-relative ranks
    by_sector: dict[str, list[dict]] = {}
    for r in rows:
        by_sector.setdefault(r.get("sector") or "Unknown", []).append(r)
    for members in by_sector.values():
        ss = [m["rs_score"] for m in members if m.get("rs_score") is not None]
        for m in members:
            if m.get("rs_score") is not None and len(ss) >= 3:
                m["sector_rs_rank"] = percentile_rank(m["rs_score"], ss)
    sector_summary = sorted(
        [
            {
                "sector": s,
                "count": len(m),
                "median_rs_rating": round(
                    statistics.median([x["rs_rating"] for x in m if x.get("rs_rating")] or [0])
                ),
                "pct_stage2": 100 * sum(1 for x in m if x.get("stage") == 2) / len(m),
            }
            for s, m in by_sector.items()
        ],
        key=lambda d: d["median_rs_rating"],
        reverse=True,
    )
    return sector_summary


def apply_filters(rows: list[dict], args) -> list[dict]:
    """Apply --min-rs / --stage / --min-dollar-volume and sort by RS."""
    rows = [r for r in rows if (r.get("rs_rating") or 0) >= args.min_rs]
    if args.stage:
        rows = [r for r in rows if r.get("stage") == args.stage]
    if args.min_dollar_volume:
        rows = [r for r in rows if (r.get("avg_dollar_volume_50d") or 0) >= args.min_dollar_volume]
    rows.sort(key=lambda r: (r.get("rs_rating") or 0, r.get("rs_score") or 0), reverse=True)
    return rows


def build_markdown(rows, universe_rows, sector_summary, warnings, args, usage: str) -> list[str]:
    # ---- markdown
    md = [
        f"# Relative Strength Momentum Screen — benchmark {args.benchmark}\n",
        f"Universe {len(universe_rows)} stocks · shown {len(rows)} after filters "
        f"(RS ≥ {args.min_rs}{', stage ' + str(args.stage) if args.stage else ''})\n",
    ]
    md.append("## Leaders\n")
    md.append(
        md_table(
            [
                "#",
                "Symbol",
                "Sector",
                "RS",
                "Sec RS",
                "3M",
                "6M",
                "12M",
                "Momentum",
                "Stage",
                "TT",
                "Breakout",
            ],
            [
                [
                    i,
                    r["symbol"],
                    (r.get("sector") or "")[:18],
                    r.get("rs_rating"),
                    r.get("sector_rs_rank"),
                    pct(r.get("return_3m"), 0),
                    pct(r.get("return_6m"), 0),
                    pct(r.get("return_12m"), 0),
                    r.get("momentum_state"),
                    r.get("stage"),
                    f"{r.get('trend_template_score')}/7",
                    r.get("breakout_status"),
                ]
                for i, r in enumerate(rows[: args.top], 1)
            ],
        )
    )
    accel = [
        r
        for r in rows
        if r.get("momentum_state") == "ACCELERATING" and (r.get("rs_rating") or 0) >= 70
    ]
    if accel:
        md.append("\n## Accelerating momentum (RS ≥ 70)\n")
        md.append(
            ", ".join(
                f"**{r['symbol']}** (Δ3M ROC {pct(r['roc_3m_delta'], 0)})" for r in accel[:15]
            )
        )
    bo = [r for r in rows if r.get("breakout_status") in ("CONFIRMED_BREAKOUT", "NEAR_PIVOT")]
    if bo:
        md.append("\n## Breakouts & near-pivot setups\n")
        md.append(
            md_table(
                ["Symbol", "Status", "Pivot", "vs pivot", "Vol×", "Base"],
                [
                    [
                        r["symbol"],
                        r["breakout_status"],
                        r.get("pivot"),
                        pct(r.get("pct_vs_pivot")),
                        r.get("breakout_volume_ratio"),
                        f"{r.get('base_length_days')}d/{r.get('base_depth_pct', 0):.0f}%",
                    ]
                    for r in bo[:15]
                ],
            )
        )
    rsnh = [r["symbol"] for r in rows if r.get("rs_leads_price")]
    if rsnh:
        md.append("\n**RS line at new high before price (blue-dot):** " + ", ".join(rsnh[:20]))
    decel = [
        r["symbol"]
        for r in universe_rows
        if (r.get("rs_rating") or 0) >= 80
        and r.get("momentum_state") in ("DECELERATING", "REVERSING")
    ]
    if decel:
        md.append("\n**High-RS names losing momentum (watch for exits):** " + ", ".join(decel[:20]))
    md.append("\n## Sector leadership\n")
    md.append(
        md_table(
            ["Sector", "Stocks", "Median RS", "% in Stage 2"],
            [
                [s["sector"], s["count"], s["median_rs_rating"], f"{s['pct_stage2']:.0f}%"]
                for s in sector_summary
            ],
        )
    )
    if len(universe_rows) < 50:
        md.append(
            f"\n> Note: RS Ratings are ranked within only {len(universe_rows)} stocks. "
            "IBD ranks against ~6,000; treat these as relative ranks within your list."
        )
    if warnings:
        md.append("\n## Warnings\n" + "\n".join(f"- {w}" for w in warnings[:30]))
    md.append(f"\n_{usage}_")
    return md


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--symbols", help="Comma-separated tickers")
    ap.add_argument("--universe-file", help="Ticker list file (.txt or .json)")
    ap.add_argument(
        "--sector", help="FMP sector name for company-screener, e.g. Technology, Healthcare"
    )
    ap.add_argument(
        "--min-market-cap", type=float, default=1e9, help="Screener min market cap (default 1e9)"
    )
    ap.add_argument(
        "--min-volume", type=float, default=300_000, help="Screener min daily volume (default 300k)"
    )
    ap.add_argument("--limit", type=int, default=60, help="Max stocks from screener (default 60)")
    ap.add_argument(
        "--reference-universe", action="store_true", help="Use assets/reference_universe.json"
    )
    ap.add_argument("--sector-etfs", action="store_true", help="Rank the 11 SPDR sector ETFs")
    ap.add_argument("--benchmark", default="SPY")
    ap.add_argument("--min-rs", type=int, default=0, help="Only show RS Rating >= this (e.g. 80)")
    ap.add_argument("--stage", type=int, choices=[1, 2, 3, 4], help="Only show this stage")
    ap.add_argument("--min-dollar-volume", type=float, default=0, help="Min 50d avg dollar volume")
    ap.add_argument("--top", type=int, default=25, help="Rows in the report table (default 25)")
    add_common_args(ap)
    args = ap.parse_args()

    if not any(
        [args.symbols, args.universe_file, args.sector, args.reference_universe, args.sector_etfs]
    ):
        ap.error(
            "choose a universe: --symbols, --universe-file, --sector, --reference-universe or --sector-etfs"
        )

    client = client_from_args(args)
    warnings: list[str] = []
    universe = build_universe(args, client, warnings)
    if not universe:
        sys.exit("Universe is empty.")
    est = len(universe) + 1
    sys.stderr.write(f"Universe: {len(universe)} symbols (≈{est} API calls before cache)\n")

    try:
        bench = client.historical_prices(args.benchmark, days=420)
    except FMPError as e:
        sys.exit(f"Could not load benchmark: {e}")

    rows = analyze_universe(universe, bench, client, warnings)
    sector_summary = rank_rows(rows)
    universe_rows = list(rows)
    rows = apply_filters(rows, args)
    md = build_markdown(rows, universe_rows, sector_summary, warnings, args, client.usage())

    data = envelope(
        SKILL,
        "screen_momentum_stocks.py",
        vars(args) | {"api_key": None},
        rows,
        summary={
            "universe_size": len(universe_rows),
            "passed_filters": len(rows),
            "sector_leadership": sector_summary,
        },
        warnings=warnings,
    )
    jp, mp = save_report(data, "\n".join(md), args.output_dir, "momentum_screen")
    print("\n".join(md))
    print(f"\nSaved: {jp}\n       {mp}")


if __name__ == "__main__":
    main()
