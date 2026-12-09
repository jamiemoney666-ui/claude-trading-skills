#!/usr/bin/env python3
"""
Portfolio correlation matrix, hidden-concentration detection and
diversification scoring.

Portfolio input (pick one):
  --portfolio holdings.csv     columns: symbol, and weight OR shares (OR value)
  --symbols AAPL,MSFT,XOM      equal weights unless --weights 0.4,0.3,0.3

Examples
  python analyze_correlations.py --symbols AAPL,MSFT,NVDA,XOM,JNJ,TLT,GLD
  python analyze_correlations.py --portfolio holdings.csv --benchmark SPY --heatmap
  python analyze_correlations.py --portfolio holdings.csv --lookback 126 --method spearman
  python analyze_correlations.py --symbols NVDA,AMD --candidate AVGO     # what adding AVGO does

Requires numpy (pip install numpy); matplotlib optional for --heatmap.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import numpy as np
except ImportError:
    sys.stderr.write(
        "ERROR: numpy not found. Install this skill's dependencies: "
        f"pip install -r {Path(__file__).resolve().parents[1] / 'requirements.txt'}\n"
    )
    sys.exit(2)
from correlation_core import align_returns, analyze, beta  # noqa: E402
from fmp_client import FMPError, add_common_args, client_from_args  # noqa: E402
from report_utils import envelope, md_table, save_report  # noqa: E402

SKILL = "correlation-matrix-analyzer"


def load_portfolio(args) -> tuple[list[str], list[float], str]:
    if args.portfolio:
        rows = list(csv.DictReader(Path(args.portfolio).read_text().splitlines()))
        keys = {k.lower().strip(): k for k in rows[0]} if rows else {}
        sym_k = keys.get("symbol") or keys.get("ticker")
        if not sym_k:
            sys.exit("portfolio CSV needs a 'symbol' column")
        for basis in ("weight", "value", "market_value", "shares", "quantity"):
            if basis in keys:
                syms = [r[sym_k].strip().upper() for r in rows if r[sym_k].strip()]
                vals = [float(r[keys[basis]] or 0) for r in rows if r[sym_k].strip()]
                return syms, vals, basis
        syms = [r[sym_k].strip().upper() for r in rows if r[sym_k].strip()]
        return syms, [1.0] * len(syms), "equal"
    syms = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    if args.weights:
        w = [float(x) for x in args.weights.split(",")]
        if len(w) != len(syms):
            sys.exit("--weights must match --symbols")
        return syms, w, "weight"
    return syms, [1.0] * len(syms), "equal"


def heatmap(res: dict, out_dir: str) -> str | None:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    C = np.array(res["correlation_matrix"])
    syms = res["symbols"]
    n = len(syms)
    fig, ax = plt.subplots(figsize=(1 + 0.6 * n, 0.8 + 0.6 * n))
    im = ax.imshow(C, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(n), syms, rotation=90, fontsize=8)
    ax.set_yticks(range(n), syms, fontsize=8)
    if n <= 20:
        for i in range(n):
            for j in range(n):
                ax.text(
                    j,
                    i,
                    f"{C[i, j]:.2f}",
                    ha="center",
                    va="center",
                    fontsize=6,
                    color="white" if abs(C[i, j]) > 0.6 else "black",
                )
    fig.colorbar(im, fraction=0.046, pad=0.04)
    ax.set_title(f"Correlation ({res['method']}, {res['observations']} days)", fontsize=9)
    fig.tight_layout()
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    p = Path(out_dir) / "correlation_heatmap.png"
    fig.savefig(p, dpi=120)
    plt.close(fig)
    return str(p)


def fetch_prices(client, syms: list[str], args, warnings: list) -> dict[str, list[dict]]:
    """Daily bars for holdings plus optional benchmark/candidate (>= 60 bars each)."""
    prices: dict[str, list[dict]] = {}
    fetch = syms + [s for s in (args.benchmark, args.candidate) if s]
    for s in dict.fromkeys(x.upper() for x in fetch):
        try:
            bars = client.historical_prices(s, days=int(args.lookback * 1.5) + 30)
        except FMPError as e:
            warnings.append(f"{s}: {e}")
            continue
        if len(bars) < 60:
            warnings.append(f"{s}: only {len(bars)} bars — excluded")
            continue
        prices[s] = bars
    return prices


def add_benchmark(res: dict, prices: dict, syms: list[str], w, args) -> None:
    """Portfolio and per-position beta/correlation versus --benchmark."""
    if not args.benchmark or args.benchmark.upper() not in prices:
        return
    b = args.benchmark.upper()
    _, _, RB = align_returns({**{s: prices[s] for s in syms}, b: prices[b]}, args.lookback)
    m = RB[:, -1]
    wn = w / w.sum()
    res["benchmark"] = b
    res["portfolio_beta"] = beta(RB[:, :-1] @ wn, m)
    res["portfolio_corr_to_benchmark"] = float(np.corrcoef(RB[:, :-1] @ wn, m)[0, 1])
    for i, p in enumerate(res["positions"]):
        p["beta"] = beta(RB[:, i], m)
        p["corr_to_benchmark"] = float(np.corrcoef(RB[:, i], m)[0, 1])


def add_candidate(res: dict, prices: dict, syms: list[str], w, args) -> None:
    """What-if: add --candidate at an equal-share weight and compare scores."""
    c = (args.candidate or "").upper()
    if not c or c not in prices or c in syms:
        return
    s2 = syms + [c]
    _, _, R2 = align_returns({s: prices[s] for s in s2}, args.lookback)
    wn = w / w.sum()
    w2 = np.append(wn * len(syms) / (len(syms) + 1), 1 / (len(syms) + 1))
    after = analyze(
        s2, R2, w2, args.method, args.recent, args.cluster_threshold, args.pair_threshold
    )
    C2 = np.array(after["correlation_matrix"])
    res["candidate"] = {
        "symbol": c,
        "weight_pct": float(w2[-1] * 100),
        "avg_corr_to_holdings": float(C2[-1, :-1].mean()),
        "max_corr_holding": s2[int(np.argmax(C2[-1, :-1]))],
        "max_corr": float(C2[-1, :-1].max()),
        "score_before": res["diversification_score"],
        "score_after": after["diversification_score"],
        "vol_before_pct": res["portfolio_vol_pct"],
        "vol_after_pct": after["portfolio_vol_pct"],
    }


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--portfolio", help="CSV with symbol + weight/value/shares")
    ap.add_argument("--symbols", help="Comma-separated symbols")
    ap.add_argument("--weights", help="Comma-separated weights for --symbols")
    ap.add_argument(
        "--lookback", type=int, default=252, help="Trading days of returns (default 252)"
    )
    ap.add_argument("--method", choices=["pearson", "spearman"], default="pearson")
    ap.add_argument(
        "--recent",
        type=int,
        default=63,
        help="Window for the recent-correlation check (default 63)",
    )
    ap.add_argument("--cluster-threshold", type=float, default=0.7)
    ap.add_argument("--pair-threshold", type=float, default=0.8)
    ap.add_argument("--benchmark", help="Optional benchmark (e.g. SPY) for betas")
    ap.add_argument("--candidate", help="Evaluate adding this symbol at an equal-share weight")
    ap.add_argument("--heatmap", action="store_true", help="Save a PNG heatmap (matplotlib)")
    add_common_args(ap)
    args = ap.parse_args()
    if not args.portfolio and not args.symbols:
        ap.error("give --portfolio or --symbols")

    syms, vals, basis = load_portfolio(args)
    client = client_from_args(args)
    warnings: list[str] = []
    prices = fetch_prices(client, syms, args, warnings)

    keep = [(s, v) for s, v in zip(syms, vals) if s in prices]
    if len(keep) < 2:
        sys.exit("Need at least 2 symbols with price data. " + "; ".join(warnings))
    syms = [s for s, _ in keep]
    if basis in ("shares", "quantity"):
        w = np.array([v * prices[s][-1]["close"] for s, v in keep])
    else:
        w = np.array([v for _, v in keep], dtype=float)

    port_syms, _, R = align_returns({s: prices[s] for s in syms}, args.lookback)
    if R.shape[0] < 60:
        warnings.append(f"Only {R.shape[0]} overlapping days — results are noisy")
    res = analyze(
        port_syms, R, w, args.method, args.recent, args.cluster_threshold, args.pair_threshold
    )

    add_benchmark(res, prices, syms, w, args)
    add_candidate(res, prices, syms, w, args)

    # ---- markdown
    md = [
        "# Portfolio Correlation & Diversification\n",
        f"{res['n']} positions · {res['observations']} daily returns · {res['method']} · weights by {basis}\n",
        f"> **Diversification score {res['diversification_score']}/100 (grade {res['grade']})** · "
        f"avg ρ {res['avg_pairwise_corr']:.2f} (weighted {res['weighted_avg_pairwise_corr']:.2f}) · "
        f"effective bets {res['effective_bets']:.1f} of {res['n']} · "
        f"diversification ratio {res['diversification_ratio']:.2f} · portfolio vol {res['portfolio_vol_pct']:.1f}%"
        + (
            f" · beta vs {res['benchmark']} {res['portfolio_beta']:.2f}"
            if res.get("benchmark")
            else ""
        )
        + "\n",
    ]
    if res["warnings"]:
        md.append(
            "## ⚠️ Concentration warnings\n" + "\n".join(f"- {x}" for x in res["warnings"]) + "\n"
        )
    md.append("## Positions\n")
    cols = ["Symbol", "Weight", "Vol", "Risk contrib", "Risk/Weight", "Avg ρ to others"]
    if res.get("benchmark"):
        cols += ["Beta", f"ρ {res['benchmark']}"]
    rows = []
    for p in sorted(res["positions"], key=lambda p: -p["risk_contrib_pct"]):
        r = [
            p["symbol"],
            f"{p['weight_pct']:.1f}%",
            f"{p['ann_vol_pct']:.0f}%",
            f"{p['risk_contrib_pct']:.1f}%",
            f"{p['risk_to_weight']:.2f}",
            f"{p['avg_corr_to_others']:.2f}",
        ]
        if res.get("benchmark"):
            r += [f"{p['beta']:.2f}", f"{p['corr_to_benchmark']:.2f}"]
        rows.append(r)
    md.append(md_table(cols, rows))
    if res["clusters"]:
        md.append(f"\n## Clusters (move together, avg ρ ≥ {args.cluster_threshold:.2f})\n")
        md.append(
            md_table(
                ["Members", "Avg ρ", "Weight", "Risk"],
                [
                    [
                        ", ".join(c["members"]),
                        f"{c['avg_internal_corr']:.2f}",
                        f"{c['weight_pct']:.0f}%",
                        f"{c['risk_contrib_pct']:.0f}%",
                    ]
                    for c in res["clusters"]
                ],
            )
        )
    if res["high_corr_pairs"]:
        md.append(f"\n## Highly correlated pairs (ρ ≥ {args.pair_threshold})\n")
        md.append(
            ", ".join(f"{p['a']}/{p['b']} {p['corr']:.2f}" for p in res["high_corr_pairs"][:20])
        )
    n = res["n"]
    if n <= 15:
        C = res["correlation_matrix"]
        md.append("\n## Correlation matrix\n")
        md.append(
            md_table(
                [""] + res["symbols"],
                [[s] + [f"{C[i][j]:.2f}" for j in range(n)] for i, s in enumerate(res["symbols"])],
            )
        )
    if res.get("candidate"):
        c = res["candidate"]
        md.append(f"\n## Adding {c['symbol']} at {c['weight_pct']:.0f}%\n")
        md.append(
            f"- Avg ρ to holdings {c['avg_corr_to_holdings']:.2f}; highest with {c['max_corr_holding']} ({c['max_corr']:.2f})"
        )
        md.append(
            f"- Diversification score {c['score_before']} → {c['score_after']}; "
            f"portfolio vol {c['vol_before_pct']:.1f}% → {c['vol_after_pct']:.1f}%"
        )
    if res.get("recent_avg_corr") is not None:
        md.append(
            f"\nRecent {args.recent}-day avg ρ: {res['recent_avg_corr']:.2f} (correlations rise in sell-offs — "
            "diversification is weakest exactly when needed)."
        )
    if args.heatmap:
        p = heatmap(res, args.output_dir)
        md.append(f"\nHeatmap: {p}" if p else "\n(heatmap skipped: matplotlib not installed)")
    if warnings:
        md.append("\n## Data warnings\n" + "\n".join(f"- {x}" for x in warnings))
    md.append(f"\n_{client.usage()}_")

    data = envelope(
        SKILL,
        "analyze_correlations.py",
        {"symbols": syms, "basis": basis, "lookback": args.lookback, "method": args.method},
        res,
        summary={
            "diversification_score": res["diversification_score"],
            "grade": res["grade"],
            "warnings": len(res["warnings"]),
        },
        warnings=warnings,
    )
    jp, mp = save_report(data, "\n".join(md), args.output_dir, "correlation")
    print("\n".join(md))
    print(f"\nSaved: {jp}\n       {mp}")


if __name__ == "__main__":
    main()
