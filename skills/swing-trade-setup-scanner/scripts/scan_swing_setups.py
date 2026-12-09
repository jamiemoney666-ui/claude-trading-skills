#!/usr/bin/env python3
"""
Scan stocks for swing-trade setups and produce trade plans with entry,
stop, targets (2R/3R + next structural resistance) and position size.

Setups: PULLBACK_20EMA / PULLBACK_50SMA, BULL_FLAG, INSIDE_DAY / NR7,
BASE_BREAKOUT, OVERSOLD_BOUNCE (RSI(2) < 10 above the 200-day MA).
Volume profile (60 bars): POC, value area, high/low-volume nodes.

Examples
  python scan_swing_setups.py NVDA AMD META
  python scan_swing_setups.py --universe-file leaders.txt --account 50000 --risk-pct 1
  python scan_swing_setups.py --universe-file watchlist.txt --setups flag,pullback --min-quality 60
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fmp_client import FMPError, add_common_args, client_from_args  # noqa: E402
from report_utils import envelope, md_table, save_report  # noqa: E402
from swing_core import detect_setups, plan_trade, volume_profile  # noqa: E402

SKILL = "swing-trade-setup-scanner"
SETUP_ALIASES = {
    "pullback": "PULLBACK",
    "flag": "BULL_FLAG",
    "inside": "INSIDE_DAY",
    "nr7": "NR7",
    "base": "BASE_BREAKOUT",
    "oversold": "OVERSOLD_BOUNCE",
}


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("symbols", nargs="*")
    ap.add_argument("--universe-file")
    ap.add_argument("--setups", help="Filter: " + ",".join(SETUP_ALIASES))
    ap.add_argument("--account", type=float, help="Account size for position sizing")
    ap.add_argument(
        "--risk-pct", type=float, default=1.0, help="Account %% risked per trade (default 1)"
    )
    ap.add_argument(
        "--max-position-pct",
        type=float,
        default=25.0,
        help="Max position as %% of account (default 25)",
    )
    ap.add_argument("--min-quality", type=int, default=0)
    ap.add_argument("--min-price", type=float, default=5.0)
    ap.add_argument(
        "--min-dollar-volume",
        type=float,
        default=5e6,
        help="Min 50d avg dollar volume (default 5M)",
    )
    ap.add_argument("--profile-lookback", type=int, default=60)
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
        ap.error("give symbols or --universe-file")
    wanted = None
    if args.setups:
        wanted = [SETUP_ALIASES.get(s.strip(), s.strip().upper()) for s in args.setups.split(",")]

    client = client_from_args(args)
    plans, warnings, profiles = [], [], {}
    for sym in syms:
        try:
            bars = client.historical_prices(sym, days=420)
        except FMPError as e:
            warnings.append(f"{sym}: {e}")
            continue
        if len(bars) < 60:
            warnings.append(f"{sym}: insufficient history")
            continue
        price = bars[-1]["close"]
        dv = sum(b["volume"] for b in bars[-50:]) / 50 * price
        if price < args.min_price or dv < args.min_dollar_volume:
            warnings.append(
                f"{sym}: skipped (price ${price:.2f}, $vol {dv / 1e6:.1f}M below filters)"
            )
            continue
        prof = volume_profile(bars, args.profile_lookback)
        profiles[sym] = {k: v for k, v in prof.items() if k not in ("hvn", "lvn")} | {
            "hvn": [round(x, 2) for x in prof.get("hvn", [])][:6],
            "lvn": [round(x, 2) for x in prof.get("lvn", [])][:6],
        }
        for s in detect_setups(bars):
            if wanted and not any(s["setup"].startswith(w) for w in wanted):
                continue
            p = plan_trade(bars, s, prof, args.account, args.risk_pct, args.max_position_pct)
            p.update(
                {
                    "symbol": sym,
                    "date": bars[-1]["date"],
                    "price": price,
                    "poc": prof.get("poc"),
                    "vah": prof.get("vah"),
                    "val": prof.get("val"),
                }
            )
            plans.append(p)

    plans = [p for p in plans if p["quality"] >= args.min_quality]
    plans.sort(key=lambda p: (p["valid"], p["quality"]), reverse=True)

    md = [f"# Swing Trade Setups — {len(plans)} found in {len(syms)} symbols\n"]
    cols = [
        "Symbol",
        "Setup",
        "Q",
        "Price",
        "Entry",
        "Stop",
        "Risk",
        "2R",
        "3R",
        "Resistance",
        "R:R→res",
    ]
    if args.account:
        cols += ["Shares", "$ Risk"]
    rows = []
    for p in plans:
        row = [
            p["symbol"],
            p["setup"],
            p["quality"],
            p["price"],
            p["entry"],
            p["stop"],
            f"{p['risk_pct']:.1f}% / {p['risk_atr']:.1f}ATR"
            if p.get("risk_atr")
            else f"{p.get('risk_pct') or 0:.1f}%",
            p.get("target_2r"),
            p.get("target_3r"),
            "blue sky" if p.get("blue_sky") else p.get("next_resistance"),
            f"{p['rr_to_resistance']:.1f}" if p.get("rr_to_resistance") else "–",
        ]
        if args.account:
            row += [p.get("shares"), p.get("dollar_risk")]
        rows.append(row)
    md.append(md_table(cols, rows))
    md.append("\n## Setup notes\n")
    for p in plans[:20]:
        flag = "" if p["valid"] else f" ⚠️ {p.get('invalid_reason')}"
        md.append(
            f"- **{p['symbol']} {p['setup']}** — {p['notes']}. Volume POC ${p['poc']:.2f}, "
            f"value area ${p['val']:.2f}–${p['vah']:.2f}.{flag}"
        )
    md.append(
        "\n**Execution:** entries are buy-stops just above the trigger — no fill, no trade. "
        "Cancel if the stock gaps more than ~1 ATR above entry. Take partial profits at 2R or the "
        "first resistance, trail the rest (e.g. under the 10/20-day MA). See references/risk_management.md."
    )
    if warnings:
        md.append("\n## Warnings\n" + "\n".join(f"- {w}" for w in warnings[:30]))
    md.append(f"\n_{client.usage()}_")

    data = envelope(
        SKILL,
        "scan_swing_setups.py",
        {"symbols": syms, "account": args.account, "risk_pct": args.risk_pct, "setups": wanted},
        plans,
        summary={"setups_found": len(plans), "volume_profiles": profiles},
        warnings=warnings,
    )
    jp, mp = save_report(data, "\n".join(md), args.output_dir, "swing_setups")
    print("\n".join(md))
    print(f"\nSaved: {jp}\n       {mp}")


if __name__ == "__main__":
    main()
