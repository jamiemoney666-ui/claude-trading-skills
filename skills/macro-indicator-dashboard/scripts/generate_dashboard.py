#!/usr/bin/env python3
"""
Generate the full macro dashboard: indicator table with trends and sparklines,
threshold alerts, economic-cycle phase, sector implications and risk posture.

Pipeline: fetch (or reuse data/macro_data_latest.json) -> summarise -> alerts
(assets/alert_thresholds.json) -> cycle scoring -> Markdown + JSON report
(+ optional PNG charts with --charts if matplotlib is installed).

Examples
  python generate_dashboard.py                  # full catalog, ~24 FRED calls (cached 6h)
  python generate_dashboard.py --refresh --charts
  python generate_dashboard.py --ism-pmi 48.7 --ism-pmi-prev 47.9
  python generate_dashboard.py --thresholds my_alerts.json
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze_economic_cycle import cycle_markdown, to_tuples  # noqa: E402
from fetch_macro_data import add_fetch_args, fetch  # noqa: E402
from macro_core import CATALOG, check_alerts, score_cycle, summarize, transformed  # noqa: E402
from report_utils import envelope, md_table, save_report, sparkline  # noqa: E402

SKILL = "macro-indicator-dashboard"
ASSETS = Path(__file__).resolve().parent.parent / "assets"
ARROW = {"rising": "↑", "falling": "↓", "flat": "→", None: ""}
SIG = {"improving": "🟢", "deteriorating": "🔴", None: "⚪"}


def fmt(v, units=""):
    if v is None:
        return "–"
    if abs(v) >= 1000:
        return f"{v:,.0f}{units}"
    return f"{v:.2f}{units}"


def make_charts(data: dict, ids: list[str], out_dir: Path) -> list[str]:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return []
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    n = len(ids)
    cols = 3
    rows = (n + cols - 1) // cols
    fig, axes = plt.subplots(rows, cols, figsize=(15, 3.2 * rows))
    axes = axes.flatten() if n > 1 else [axes]
    for ax, sid in zip(axes, ids):
        cutoff = (date.today() - timedelta(days=3 * 365)).isoformat()
        s = [x for x in transformed(sid, data[sid]) if x[0] >= cutoff] if sid in data else []
        if not s:
            ax.set_visible(False)
            continue
        ax.plot([date.fromisoformat(x[0]) for x in s], [x[1] for x in s], lw=1.4, color="#2a6f97")
        ax.set_title(CATALOG.get(sid, {}).get("name", sid), fontsize=9)
        ax.tick_params(labelsize=7)
        ax.xaxis.set_major_locator(plt.MaxNLocator(4))
        if sid in ("T10Y2Y", "T10Y3M", "CFNAIMA3", "NFCI", "PAYEMS"):
            ax.axhline(0, color="#999", lw=0.8, ls="--")
        ax.grid(alpha=0.25)
    for ax in axes[n:]:
        ax.set_visible(False)
    fig.tight_layout()
    p = out_dir / f"macro_charts_{time.strftime('%Y-%m-%d')}.png"
    fig.savefig(p, dpi=110)
    plt.close(fig)
    paths.append(str(p))
    return paths


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    add_fetch_args(ap)
    ap.add_argument("--refresh", action="store_true", help="Re-fetch even if saved data is fresh")
    ap.add_argument("--max-age-hours", type=float, default=24)
    ap.add_argument("--thresholds", default=str(ASSETS / "alert_thresholds.json"))
    ap.add_argument("--ism-pmi", type=float)
    ap.add_argument("--ism-pmi-prev", type=float)
    ap.add_argument(
        "--charts", action="store_true", help="Also save a PNG chart grid (needs matplotlib)"
    )
    ap.add_argument("--output-dir", default="reports")
    args = ap.parse_args()

    p = Path(args.data_dir) / "macro_data_latest.json"
    if (
        p.exists()
        and not args.refresh
        and time.time() - p.stat().st_mtime < args.max_age_hours * 3600
        and not args.series
        and not args.category
    ):
        payload = json.loads(p.read_text())
        warnings = payload.get("warnings", [])
    else:
        payload, warnings = fetch(args)
    data = to_tuples(payload["series"])

    summaries = {sid: summarize(sid, obs) for sid, obs in data.items()}
    rules = json.loads(Path(args.thresholds).read_text())["rules"]
    alerts = check_alerts(summaries, data, rules)
    cycle = score_cycle(data, args.ism_pmi, args.ism_pmi_prev)

    md = [
        "# Macro Indicator Dashboard\n",
        f"Data fetched {payload.get('fetched_at')} · {len(data)} series from FRED\n",
        f"> **Cycle: {cycle['phase']}** ({cycle['confidence']} confidence) · "
        f"**Recession risk {cycle['recession_risk_score']}/100** · "
        f"{len(alerts)} alert(s)\n",
    ]

    if alerts:
        md.append("## Alerts\n")
        icon = {"critical": "🚨", "warning": "⚠️", "info": "ℹ️"}
        for a in alerts:
            md.append(
                f"- {icon.get(a['severity'], '•')} **{a['name']}** {a['metric']} = {fmt(a['current'])} "
                f"({a['threshold']}) — {a['message']}"
            )
        md.append("")

    by_cat: dict[str, list] = {}
    for s in summaries.values():
        if "error" in s:
            continue
        by_cat.setdefault(s.get("category", "Other"), []).append(s)
    for cat in ["Policy & Rates", "Inflation", "Labor", "Growth", "Sentiment & Financial", "Other"]:
        items = by_cat.get(cat)
        if not items:
            continue
        md.append(f"## {cat}\n")
        md.append(
            md_table(
                [
                    "Indicator",
                    "As of",
                    "Latest",
                    "Prev",
                    "Δ3M",
                    "Δ12M",
                    "12M range",
                    "Trend (24M)",
                    "",
                ],
                [
                    [
                        s["name"],
                        s["date"],
                        fmt(s["value"], s["units"] if s["units"] in ("%",) else ""),
                        fmt(s["previous"]),
                        fmt(s["change_3m"]),
                        fmt(s["change_12m"]),
                        f"{fmt(s['min_12m'])} – {fmt(s['max_12m'])}",
                        f"`{sparkline(s['history_24m'])}` {ARROW[s['direction_3m']]}",
                        SIG[s["signal"]],
                    ]
                    for s in items
                ],
            )
        )
        md.append("")

    md.append(cycle_markdown(cycle))
    md.append(
        "\n## How to use this\n"
        "- Phase calls are probabilistic; the cycle is only known with hindsight (NBER dates recessions months later).\n"
        "- Markets lead the economy: equities typically bottom during recessions and peak in the late cycle.\n"
        "- Re-run weekly; act on persistent changes (2+ releases), not single prints."
    )
    if warnings:
        md.append("\n## Data warnings\n" + "\n".join(f"- {w}" for w in warnings))

    charts = (
        make_charts(data, [s for s in CATALOG if s in data and s != "USREC"], Path(args.output_dir))
        if args.charts
        else []
    )
    if args.charts and not charts:
        warnings.append(
            "--charts requested but matplotlib is not installed (pip install matplotlib)"
        )
    if charts:
        md.append(f"\nCharts: {', '.join(charts)}")

    for s in summaries.values():
        s.pop("history_24m", None)
    out = envelope(
        SKILL,
        "generate_dashboard.py",
        {
            "ism_pmi": args.ism_pmi,
            "data_fetched_at": payload.get("fetched_at"),
            "thresholds": args.thresholds,
        },
        {"indicators": summaries, "alerts": alerts, "cycle": cycle, "charts": charts},
        summary={
            "phase": cycle["phase"],
            "confidence": cycle["confidence"],
            "recession_risk_score": cycle["recession_risk_score"],
            "alert_count": len(alerts),
        },
        warnings=warnings,
    )
    jp, mp = save_report(out, "\n".join(md), args.output_dir, "macro_dashboard")
    print("\n".join(md))
    print(f"\nSaved: {jp}\n       {mp}")


if __name__ == "__main__":
    main()
