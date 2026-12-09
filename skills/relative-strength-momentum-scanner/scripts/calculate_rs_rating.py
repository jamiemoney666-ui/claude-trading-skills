#!/usr/bin/env python3
"""
Calculate an IBD-style Relative Strength profile for one or more stocks.

Without a ranking universe the script reports the raw weighted RS score, excess
returns vs the benchmark, the RS line, momentum state, stage and breakout status.
A true 1-99 RS Rating needs a universe to rank against: pass --universe-file,
--universe, or --reference-universe (the ~100-stock list in assets/).

Examples
  python calculate_rs_rating.py NVDA
  python calculate_rs_rating.py NVDA AAPL --benchmark QQQ
  python calculate_rs_rating.py NVDA --reference-universe        # ~100 extra API calls, cached
  python calculate_rs_rating.py NVDA --universe AAPL,MSFT,AMZN,META,GOOGL,AVGO
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fmp_client import FMPError, add_common_args, client_from_args  # noqa: E402
from momentum_core import (  # noqa: E402
    analyze_symbol,
    percentile_rank,
    weighted_rs_score,
    weighted_rs_score_partial,
)
from report_utils import envelope, md_table, pct, save_report, sparkline  # noqa: E402

SKILL = "relative-strength-momentum-scanner"
ASSETS = Path(__file__).resolve().parent.parent / "assets"


def load_universe(args) -> list[str]:
    syms: list[str] = []
    if args.universe:
        syms += [s.strip().upper() for s in args.universe.split(",") if s.strip()]
    if args.universe_file:
        p = Path(args.universe_file)
        if p.suffix == ".json":
            data = json.loads(p.read_text())
            syms += [s.upper() for s in (data["symbols"] if isinstance(data, dict) else data)]
        else:
            syms += [
                ln.strip().upper()
                for ln in p.read_text().splitlines()
                if ln.strip() and not ln.startswith("#")
            ]
    if args.reference_universe:
        data = json.loads((ASSETS / "reference_universe.json").read_text())
        syms += [s for group in data["sectors"].values() for s in group]
    return sorted(set(syms))


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("symbols", nargs="+", help="Ticker(s) to analyse")
    ap.add_argument("--benchmark", default="SPY", help="Benchmark ticker (default SPY)")
    ap.add_argument("--universe", help="Comma-separated tickers to rank against")
    ap.add_argument(
        "--universe-file", help="Text (one ticker per line) or JSON list of tickers to rank against"
    )
    ap.add_argument(
        "--reference-universe",
        action="store_true",
        help="Rank against assets/reference_universe.json (~100 large caps)",
    )
    add_common_args(ap)
    args = ap.parse_args()

    client = client_from_args(args)
    targets = [s.upper() for s in args.symbols]
    warnings: list[str] = []

    try:
        bench = client.historical_prices(args.benchmark, days=420)
    except FMPError as e:
        sys.exit(f"Could not load benchmark {args.benchmark}: {e}")

    results = []
    for sym in targets:
        try:
            bars = client.historical_prices(sym, days=420)
        except FMPError as e:
            warnings.append(f"{sym}: {e}")
            continue
        if not bars:
            warnings.append(f"{sym}: no price data returned")
            continue
        r = analyze_symbol(bars, bench)
        r["symbol"] = sym
        results.append(r)

    universe = load_universe(args)
    if universe:
        pool_scores = {}
        for sym in universe:
            try:
                closes = [b["close"] for b in client.historical_prices(sym, days=420)]
            except FMPError as e:
                warnings.append(f"universe {sym}: {e}")
                continue
            sc = (
                weighted_rs_score(closes)
                if len(closes) > 252
                else weighted_rs_score_partial(closes)
            )
            if sc is not None:
                pool_scores[sym] = sc
        for r in results:
            if r.get("rs_score") is None:
                continue
            pool = dict(pool_scores)
            pool[r["symbol"]] = r["rs_score"]
            r["rs_rating"] = percentile_rank(r["rs_score"], list(pool.values()))
            r["rs_rating_universe_size"] = len(pool)
        if len(pool_scores) < 50:
            warnings.append(
                f"Ranking universe has only {len(pool_scores)} stocks; RS Rating is coarse."
            )

    # ---- markdown
    md = [f"# Relative Strength Profile ({args.benchmark} benchmark)\n"]
    for r in results:
        if "error" in r:
            md.append(f"## {r['symbol']}\n\n{r['error']}\n")
            continue
        rating = (
            f"**RS Rating {r['rs_rating']}** (vs {r['rs_rating_universe_size']} stocks)"
            if "rs_rating" in r
            else "RS Rating: not ranked (pass --reference-universe or --universe)"
        )
        md.append(f"## {r['symbol']} — ${r['price']:.2f} ({r['last_date']})\n")
        md.append(
            f"{rating}  \nWeighted RS score: {pct(r.get('rs_score'))} · vs {args.benchmark}: {pct(r.get('rs_vs_benchmark'))}"
            + (" · *partial history*" if r.get("rs_score_partial_history") else "")
            + "\n"
        )
        md.append(
            md_table(
                ["Period", "Return", f"Excess vs {args.benchmark}"],
                [
                    ["1M", pct(r.get("return_1m")), pct(r.get("excess_return_1m"))],
                    ["3M", pct(r.get("return_3m")), pct(r.get("excess_return_3m"))],
                    ["6M", pct(r.get("return_6m")), pct(r.get("excess_return_6m"))],
                    ["12M", pct(r.get("return_12m")), pct(r.get("excess_return_12m"))],
                ],
            )
        )
        md.append("")
        rs_line = r.get("rs_line_series") or []
        md.append(
            f"- **RS line (6M):** `{sparkline(rs_line)}` {pct(r.get('rs_line_pct_from_high'))} from 52w high"
            + (" — **RS line at new high**" if r.get("rs_line_new_high") else "")
            + (" — *leads price (blue-dot)*" if r.get("rs_leads_price") else "")
        )
        md.append(
            f"- **Momentum:** {r.get('momentum_state')} (3M ROC {pct(r.get('roc_3m'))}, a month ago {pct(r.get('roc_3m_prev'))})"
        )
        md.append(f"- **Stage:** {r.get('stage_name')}")
        tt = r.get("trend_template_score")
        md.append(
            f"- **Trend template:** {tt}/7 checks"
            + (" ✅" if r.get("trend_template_passed") else "")
            + f" · {pct(r.get('pct_from_52w_high'))} from 52w high"
        )
        md.append(
            f"- **Breakout:** {r.get('breakout_status')} (pivot ${r.get('pivot', 0):.2f}, "
            f"{pct(r.get('pct_vs_pivot'))} vs pivot, volume {r.get('breakout_volume_ratio', 0):.2f}× avg, "
            f"base {r.get('base_length_days')}d / {r.get('base_depth_pct', 0):.1f}% deep)"
        )
        md.append(f"- **Up/down volume (50d):** {r.get('up_down_volume_ratio_50d') or 0:.2f}\n")
    if warnings:
        md.append("## Warnings\n" + "\n".join(f"- {w}" for w in warnings))
    md.append(f"\n_{client.usage()}_")

    for r in results:
        r.pop("rs_line_series", None)
    data = envelope(
        SKILL,
        "calculate_rs_rating.py",
        {"symbols": targets, "benchmark": args.benchmark, "universe_size": len(universe)},
        results,
        warnings=warnings,
    )
    jp, mp = save_report(data, "\n".join(md), args.output_dir, "rs_rating_" + "_".join(targets[:3]))
    print("\n".join(md))
    print(f"\nSaved: {jp}\n       {mp}")


if __name__ == "__main__":
    main()
