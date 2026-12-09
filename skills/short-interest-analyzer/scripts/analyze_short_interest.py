#!/usr/bin/env python3
"""
Analyse short interest and short-squeeze potential.

Combines FINRA consolidated short interest (free, no key) with FMP float and
price/volume data to compute SI % of float, days to cover, SI trend, price/volume
momentum and a 0-100 squeeze-potential score.

Examples
  python analyze_short_interest.py GME AMC CVNA
  python analyze_short_interest.py --universe-file watchlist.txt --min-score 50
  python analyze_short_interest.py BYND --cycles 24
  python analyze_short_interest.py XYZ --csv finra_file.csv      # offline FINRA data
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from finra_short_interest import FinraError, fetch_short_interest, load_csv  # noqa: E402
from fmp_client import FMPError, add_common_args, client_from_args  # noqa: E402
from report_utils import envelope, md_table, pct, save_report, sparkline  # noqa: E402

SKILL = "short-interest-analyzer"


def score_squeeze(m: dict) -> tuple[int, list[str]]:
    """0-100 squeeze-potential score with the reasons that contributed."""
    s, why = 0, []
    sif = m.get("si_pct_float")
    if sif is not None:
        for thr, pts in ((40, 30), (30, 25), (20, 20), (15, 14), (10, 8), (5, 3)):
            if sif >= thr:
                s += pts
                why.append(f"SI {sif:.1f}% of float (+{pts})")
                break
    dtc = m.get("days_to_cover")
    if dtc is not None:
        for thr, pts in ((10, 20), (7, 15), (5, 10), (3, 5)):
            if dtc >= thr:
                s += pts
                why.append(f"{dtc:.1f} days to cover (+{pts})")
                break
    tr = m.get("si_change_3cycles_pct")
    if tr is not None and tr >= 10:
        s += 10
        why.append(f"shorts added {tr:+.0f}% over 3 reports (+10)")
    r1m = m.get("return_1m")
    if r1m is not None and m.get("above_ma20") and r1m >= 10:
        s += 20
        why.append(f"price up {r1m:.0f}% in 1M and above 20-day MA (+20)")
    elif m.get("above_ma50"):
        s += 5
        why.append("price above 50-day MA (+5)")
    vs = m.get("volume_surge_5d_vs_50d")
    if vs is not None and vs >= 1.5:
        s += 10
        why.append(f"5-day volume {vs:.1f}× 50-day avg (+10)")
    fl = m.get("float_shares")
    if fl:
        if fl < 50e6:
            s += 10
            why.append(f"small float {fl / 1e6:.0f}M (+10)")
        elif fl < 100e6:
            s += 5
            why.append(f"float {fl / 1e6:.0f}M (+5)")
    return min(100, s), why


def tier(score: int) -> str:
    return (
        "HIGH"
        if score >= 70
        else "ELEVATED"
        if score >= 50
        else "MODERATE"
        if score >= 30
        else "LOW"
    )


def analyze(sym: str, si_rows: list[dict], bars: list[dict], flt: dict) -> dict:
    m: dict = {"symbol": sym}
    if not si_rows:
        m["error"] = "no FINRA short interest data"
        return m
    last = si_rows[-1]
    m.update(
        {
            "settlement_date": last["settlement_date"],
            "short_interest": last["short_interest"],
            "days_to_cover": last["days_to_cover"],
            "finra_avg_daily_volume": last["avg_daily_volume"],
            "si_history": [r["short_interest"] for r in si_rows],
            "si_change_last_pct": last["change_pct"],
        }
    )
    if len(si_rows) >= 4 and si_rows[-4]["short_interest"]:
        m["si_change_3cycles_pct"] = (
            last["short_interest"] / si_rows[-4]["short_interest"] - 1
        ) * 100
    peak = max(r["short_interest"] for r in si_rows)
    m["si_vs_period_peak_pct"] = (last["short_interest"] / peak - 1) * 100 if peak else None
    fs = flt.get("floatShares")
    if fs:
        m["float_shares"] = float(fs)
        m["si_pct_float"] = last["short_interest"] / float(fs) * 100
    if flt.get("outstandingShares"):
        m["si_pct_outstanding"] = last["short_interest"] / float(flt["outstandingShares"]) * 100
    if len(bars) >= 55:
        closes = [b["close"] for b in bars]
        vols = [b["volume"] for b in bars]
        price = closes[-1]
        ma20, ma50 = sum(closes[-20:]) / 20, sum(closes[-50:]) / 50
        avg50 = sum(vols[-55:-5]) / 50
        m.update(
            {
                "price": price,
                "above_ma20": price > ma20,
                "above_ma50": price > ma50,
                "return_1m": (price / closes[-22] - 1) * 100,
                "return_3m": (price / closes[-64] - 1) * 100 if len(closes) > 64 else None,
                "volume_surge_5d_vs_50d": (sum(vols[-5:]) / 5) / avg50 if avg50 else None,
                "short_value_usd": last["short_interest"] * price,
            }
        )
        # days to cover on recent volume (FINRA DTC uses the cycle's ADV)
        recent_adv = sum(vols[-20:]) / 20
        m["days_to_cover_20d_vol"] = last["short_interest"] / recent_adv if recent_adv else None
    # situation label
    rising_px = (m.get("return_1m") or 0) > 10
    covering = (m.get("si_change_3cycles_pct") or 0) <= -20
    adding = (m.get("si_change_3cycles_pct") or 0) >= 10
    falling_px = (m.get("return_1m") or 0) < -10
    if rising_px and covering:
        m["situation"] = "SQUEEZE_IN_PROGRESS"
    elif rising_px and adding:
        m["situation"] = "SHORTS_FIGHTING_RALLY"
    elif falling_px and adding:
        m["situation"] = "SHORTS_WINNING"
    elif covering:
        m["situation"] = "SHORT_COVERING"
    elif adding:
        m["situation"] = "SHORTS_BUILDING"
    else:
        m["situation"] = "STABLE"
    m["squeeze_score"], m["score_reasons"] = score_squeeze(m)
    m["squeeze_tier"] = tier(m["squeeze_score"])
    return m


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("symbols", nargs="*")
    ap.add_argument("--universe-file")
    ap.add_argument("--cycles", type=int, default=12, help="FINRA reports (default 12 ≈ 6 months)")
    ap.add_argument("--csv", help="Use a downloaded FINRA short-interest file instead of the API")
    ap.add_argument("--min-score", type=int, default=0)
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

    client = client_from_args(args)
    results, warnings = [], []
    for sym in syms:
        try:
            si = load_csv(args.csv, sym) if args.csv else fetch_short_interest(sym, args.cycles)
        except FinraError as e:
            warnings.append(f"{sym}: {e}")
            si = []
        try:
            bars = client.historical_prices(sym, days=150)
            flt = client.shares_float(sym)
        except FMPError as e:
            warnings.append(f"{sym}: FMP {e}")
            bars, flt = [], {}
        if not flt:
            warnings.append(f"{sym}: no float data — SI % float unavailable")
        r = analyze(sym, si, bars, flt)
        if "error" in r:
            warnings.append(f"{sym}: {r['error']}")
            continue
        results.append(r)

    results = [r for r in results if r["squeeze_score"] >= args.min_score]
    results.sort(key=lambda r: r["squeeze_score"], reverse=True)

    md = [
        "# Short Interest Analysis\n",
        md_table(
            [
                "Symbol",
                "Score",
                "Tier",
                "SI % float",
                "DTC",
                "SI Δ 3 rpts",
                "1M",
                "Vol surge",
                "Situation",
                "As of",
            ],
            [
                [
                    r["symbol"],
                    r["squeeze_score"],
                    r["squeeze_tier"],
                    f"{r['si_pct_float']:.1f}%" if r.get("si_pct_float") is not None else "–",
                    r.get("days_to_cover"),
                    pct(r.get("si_change_3cycles_pct"), 0),
                    pct(r.get("return_1m"), 0),
                    r.get("volume_surge_5d_vs_50d"),
                    r["situation"],
                    r["settlement_date"],
                ]
                for r in results
            ],
        ),
    ]
    for r in results:
        md.append(f"\n### {r['symbol']} — {r['squeeze_tier']} ({r['squeeze_score']}/100)\n")
        md.append(
            f"- Short interest {r['short_interest']:,.0f} shares"
            + (f" (${r['short_value_usd'] / 1e6:,.0f}M)" if r.get("short_value_usd") else "")
            + f", trend `{sparkline(r['si_history'])}` ({pct(r.get('si_vs_period_peak_pct'), 0)} vs period peak)"
        )
        if r.get("days_to_cover_20d_vol"):
            md.append(
                f"- Days to cover: {r.get('days_to_cover') or 0:.1f} (FINRA) / {r['days_to_cover_20d_vol']:.1f} (recent 20d volume)"
            )
        md.append("- Score drivers: " + ("; ".join(r["score_reasons"]) or "none"))
    md.append(
        "\n**Reading the score:** high SI alone is not a buy signal — heavily shorted stocks usually "
        "underperform. Squeezes need a catalyst plus price/volume confirmation. See references/squeeze_checklist.md."
    )
    md.append("\nShort interest is reported twice a month with ~1-2 week publication lag.")
    if warnings:
        md.append("\n## Warnings\n" + "\n".join(f"- {w}" for w in warnings))
    md.append(f"\n_{client.usage()}_")
    for r in results:
        r.pop("si_history", None)
    data = envelope(
        SKILL,
        "analyze_short_interest.py",
        {"symbols": syms, "cycles": args.cycles},
        results,
        summary={
            t: sum(1 for r in results if r["squeeze_tier"] == t)
            for t in ("HIGH", "ELEVATED", "MODERATE", "LOW")
        },
        warnings=warnings,
    )
    jp, mp = save_report(data, "\n".join(md), args.output_dir, "short_interest")
    print("\n".join(md))
    print(f"\nSaved: {jp}\n       {mp}")


if __name__ == "__main__":
    main()
