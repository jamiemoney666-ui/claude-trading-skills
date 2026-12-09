#!/usr/bin/env python3
"""
Monitor Form 4 insider trading: open-market buys/sells, cluster detection
(multiple insiders buying or selling within a window), role weighting and a
-100..+100 insider signal score.

Modes
  Symbols:  python monitor_insiders.py AAPL NVDA --days 180
  Watchlist: python monitor_insiders.py --universe-file watchlist.txt --min-score 25
  Market scan: python monitor_insiders.py --latest --pages 5     # latest filings, all companies

API: 1-3 calls per symbol (--pages), or --pages calls for --latest.
Note: FMP's insider endpoints may require a paid plan; on HTTP 402/403 check your plan.
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fmp_client import FMPError, add_common_args, client_from_args  # noqa: E402
from insider_core import analyze  # noqa: E402
from report_utils import envelope, md_table, save_report  # noqa: E402

SKILL = "insider-trading-monitor"


def money(v: float) -> str:
    a = abs(v)
    s = f"${a / 1e9:.2f}B" if a >= 1e9 else f"${a / 1e6:.2f}M" if a >= 1e6 else f"${a / 1e3:.0f}K"
    return ("-" if v < 0 else "") + s


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("symbols", nargs="*")
    ap.add_argument("--universe-file")
    ap.add_argument(
        "--latest", action="store_true", help="Scan the latest filings across all companies"
    )
    ap.add_argument("--days", type=int, default=180, help="Lookback window (default 180)")
    ap.add_argument(
        "--cluster-window", type=int, default=30, help="Days for a cluster (default 30)"
    )
    ap.add_argument(
        "--cluster-min", type=int, default=3, help="Distinct insiders for a cluster (default 3)"
    )
    ap.add_argument(
        "--pages",
        type=int,
        default=2,
        help="Pages of 100 rows per symbol / for --latest (default 2)",
    )
    ap.add_argument("--min-score", type=int, default=-100, help="Only report signal score >= this")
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
    if not syms and not args.latest:
        ap.error("give symbols, --universe-file or --latest")

    client = client_from_args(args)
    warnings: list[str] = []
    rows_by_sym: dict[str, list] = defaultdict(list)

    if args.latest:
        for page in range(args.pages):
            try:
                rows = client.get("insider-trading/latest", page=page, limit=100)
            except FMPError as e:
                warnings.append(f"latest page {page}: {e}")
                break
            if not rows:
                break
            for r in rows if isinstance(rows, list) else []:
                if r.get("symbol"):
                    rows_by_sym[r["symbol"].upper()].append(r)
    for sym in syms:
        for page in range(args.pages):
            try:
                rows = client.insider_trades(sym, limit=100, page=page)
            except FMPError as e:
                warnings.append(f"{sym}: {e}")
                break
            rows_by_sym[sym].extend(rows)
            if len(rows) < 100:
                break

    results = []
    for sym, rows in rows_by_sym.items():
        if not rows:
            warnings.append(f"{sym}: no Form 4 filings returned")
            continue
        r = analyze(rows, args.days, args.cluster_window, args.cluster_min)
        r["symbol"] = sym
        if r["signal_score"] >= args.min_score and (
            r["n_open_market_buys"] or r["n_open_market_sells"] or not args.latest
        ):
            results.append(r)
    results.sort(key=lambda r: r["signal_score"], reverse=True)

    md = [
        f"# Insider Trading Monitor — last {args.days} days\n",
        f"Cluster = ≥ {args.cluster_min} distinct insiders within {args.cluster_window} days. "
        "Only open-market purchases (P) and sales (S) count toward signals.\n",
        md_table(
            [
                "Symbol",
                "Signal",
                "Score",
                "Buys (insiders)",
                "Sells (insiders)",
                "Buy $",
                "Sell $",
                "Buy clusters",
                "C-suite buys",
            ],
            [
                [
                    r["symbol"],
                    r["signal"],
                    r["signal_score"],
                    f"{r['n_open_market_buys']} ({r['distinct_buyers']})",
                    f"{r['n_open_market_sells']} ({r['distinct_sellers']})",
                    money(r["buy_value"]),
                    money(r["sell_value"]),
                    len(r["buy_clusters"]),
                    r["csuite_buys"],
                ]
                for r in results[:40]
            ],
        ),
    ]
    for r in results[:15]:
        if not (r["buy_clusters"] or r["sell_clusters"] or r["n_open_market_buys"]):
            continue
        md.append(f"\n## {r['symbol']} — {r['signal']} ({r['signal_score']:+d})\n")
        for c in r["buy_clusters"] + r["sell_clusters"]:
            md.append(
                f"- **{c['type']} cluster** {c['start']} → {c['end']}: {c['n_insiders']} insiders "
                f"({', '.join(c['roles'])}), {money(c['total_value'])} — {', '.join(c['insiders'][:6])}"
            )
        md.append("")
        md.append(
            md_table(
                ["Date", "Insider", "Role", "Type", "Shares", "Price", "Value", "% of holdings"],
                [
                    [
                        t["date"],
                        t["insider"][:28],
                        t["role"],
                        t["code"],
                        f"{t['shares']:,.0f}",
                        t["price"],
                        money(t["value"]),
                        f"{t['pct_of_holdings']:.0f}%" if t["pct_of_holdings"] is not None else "–",
                    ]
                    for t in r["notable_trades"][:10]
                ],
            )
        )
    md.append(
        "\nCaveats: sales are often planned (Rule 10b5-1) or for taxes/diversification and carry little "
        "information; FMP data does not flag 10b5-1 plans — check the Form 4 footnotes via the filing URL."
    )
    if warnings:
        md.append("\n## Warnings\n" + "\n".join(f"- {w}" for w in warnings[:30]))
    md.append(f"\n_{client.usage()}_")

    data = envelope(
        SKILL,
        "monitor_insiders.py",
        {
            "symbols": syms,
            "latest": args.latest,
            "days": args.days,
            "cluster_window": args.cluster_window,
            "cluster_min": args.cluster_min,
        },
        results,
        summary={
            "symbols_analyzed": len(results),
            "strong_buy_clusters": sum(1 for r in results if r["signal"] == "STRONG_BUY_CLUSTER"),
        },
        warnings=warnings,
    )
    jp, mp = save_report(data, "\n".join(md), args.output_dir, "insider_monitor")
    print("\n".join(md))
    print(f"\nSaved: {jp}\n       {mp}")


if __name__ == "__main__":
    main()
