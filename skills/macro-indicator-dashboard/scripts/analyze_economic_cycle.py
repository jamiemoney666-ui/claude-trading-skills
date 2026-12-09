#!/usr/bin/env python3
"""
Determine the current economic-cycle phase (Early / Mid / Late / Recession)
from FRED indicators, with evidence, confidence and a recession-risk gauge.

Uses data/macro_data_latest.json if present and fresh (< --max-age-hours),
otherwise fetches the core series from FRED.

ISM Manufacturing PMI is not available on FRED (removed in 2016 at ISM's request);
pass it manually if you have it: --ism-pmi 48.7 --ism-pmi-prev 47.9
Without it, the Chicago Fed National Activity Index (CFNAIMA3) is used.

Examples
  python analyze_economic_cycle.py
  python analyze_economic_cycle.py --ism-pmi 48.7 --ism-pmi-prev 47.9
  python analyze_economic_cycle.py --refresh
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_macro_data import add_fetch_args, fetch  # noqa: E402
from macro_core import score_cycle  # noqa: E402
from report_utils import envelope, md_table, save_report  # noqa: E402

SKILL = "macro-indicator-dashboard"


def load_data(args) -> tuple[dict, list[str]]:
    p = Path(args.data_dir) / "macro_data_latest.json"
    if (
        p.exists()
        and not args.refresh
        and time.time() - p.stat().st_mtime < args.max_age_hours * 3600
    ):
        payload = json.loads(p.read_text())
        return payload, payload.get("warnings", [])
    if not args.series and not args.category:
        args.core = not args.full
    return fetch(args)


def to_tuples(series: dict) -> dict:
    return {k: [tuple(x) for x in v] for k, v in series.items()}


def cycle_markdown(res: dict) -> str:
    md = [
        f"## Economic Cycle: **{res['phase']}** (confidence: {res['confidence']})\n",
        f"Runner-up: {res['runner_up']} (margin {res['margin']} pts) · "
        f"Recession-risk gauge: **{res['recession_risk_score']}/100**\n",
        md_table(
            ["Phase", "Score", "Share"],
            [[p, res["scores"][p], f"{res['score_share'][p]}%"] for p in res["scores"]],
        ),
        "\n### Evidence\n",
        md_table(
            ["Indicator", "Reading", "Votes"],
            [
                [
                    e["indicator"],
                    e["reading"],
                    ", ".join(f"{k} +{v:g}" for k, v in e["votes"].items()),
                ]
                for e in res["evidence"]
            ],
        ),
    ]
    si = res["sector_implications"]
    md += [
        "\n### Market implications (historical tendencies)\n",
        f"- **Posture:** {si['posture']}",
        f"- **Favoured:** {', '.join(si['overweight'])}",
        f"- **Less favoured:** {', '.join(si['underweight'])}",
    ]
    if res["confidence"] == "Low":
        md.append(
            f"\n> Mixed signals — the economy may be transitioning between {res['phase']} and "
            f"{res['runner_up']}. Blend the two playbooks and favour balanced positioning."
        )
    return "\n".join(md)


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    add_fetch_args(ap)
    ap.add_argument(
        "--full", action="store_true", help="Fetch the full catalog instead of the core set"
    )
    ap.add_argument("--refresh", action="store_true", help="Ignore saved data and re-fetch")
    ap.add_argument("--max-age-hours", type=float, default=24)
    ap.add_argument("--ism-pmi", type=float, help="Latest ISM Manufacturing PMI (manual input)")
    ap.add_argument("--ism-pmi-prev", type=float, help="Previous month's ISM PMI")
    ap.add_argument("--output-dir", default="reports")
    args = ap.parse_args()

    payload, warnings = load_data(args)
    data = to_tuples(payload["series"])
    res = score_cycle(data, args.ism_pmi, args.ism_pmi_prev)
    if res["indicators_used"] < 6:
        warnings.append(
            f"Only {res['indicators_used']} indicators available; classification is unreliable."
        )
    md = "# Economic Cycle Analysis\n\n" + cycle_markdown(res)
    if warnings:
        md += "\n\n## Warnings\n" + "\n".join(f"- {w}" for w in warnings)
    out = envelope(
        SKILL,
        "analyze_economic_cycle.py",
        {"ism_pmi": args.ism_pmi, "data_fetched_at": payload.get("fetched_at")},
        res,
        summary={
            "phase": res["phase"],
            "confidence": res["confidence"],
            "recession_risk_score": res["recession_risk_score"],
        },
        warnings=warnings,
    )
    jp, mp = save_report(out, md, args.output_dir, "economic_cycle")
    print(md)
    print(f"\nSaved: {jp}\n       {mp}")


if __name__ == "__main__":
    main()
