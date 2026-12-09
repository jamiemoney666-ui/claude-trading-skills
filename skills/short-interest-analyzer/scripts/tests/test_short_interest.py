#!/usr/bin/env python3
"""Offline tests for the squeeze scoring logic and FINRA CSV parsing."""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from analyze_short_interest import analyze, score_squeeze, tier  # noqa: E402
from finra_short_interest import load_csv  # noqa: E402


def bars(closes, vol=1e6, last5=None):
    out = [
        {"date": f"d{i}", "open": c, "high": c, "low": c, "close": c, "volume": vol}
        for i, c in enumerate(closes)
    ]
    if last5:
        for b in out[-5:]:
            b["volume"] = last5
    return out


def si(vals):
    return [
        {
            "settlement_date": f"2026-0{1 + i // 2}-{15 if i % 2 == 0 else 28}",
            "short_interest": v,
            "avg_daily_volume": 1e6,
            "days_to_cover": v / 1e6,
            "change_pct": 0,
        }
        for i, v in enumerate(vals)
    ]


def test_score_extremes():
    hi, _ = score_squeeze(
        {
            "si_pct_float": 45,
            "days_to_cover": 12,
            "si_change_3cycles_pct": 25,
            "return_1m": 30,
            "above_ma20": True,
            "volume_surge_5d_vs_50d": 3,
            "float_shares": 30e6,
        }
    )
    lo, _ = score_squeeze({"si_pct_float": 2, "days_to_cover": 1, "float_shares": 5e9})
    assert hi == 100 and tier(hi) == "HIGH"
    assert lo == 0 and tier(lo) == "LOW"


def test_squeeze_in_progress_label():
    closes = [10] * 60 + [10 + i * 0.3 for i in range(1, 25)]
    r = analyze("XYZ", si([10e6, 10e6, 10e6, 9e6, 8e6, 7e6]), bars(closes), {"floatShares": 40e6})
    assert r["situation"] == "SQUEEZE_IN_PROGRESS", r["situation"]
    assert abs(r["si_pct_float"] - 17.5) < 1e-9


def test_shorts_winning_label():
    closes = [20 - i * 0.1 for i in range(90)]
    r = analyze("ABC", si([5e6, 5.5e6, 6e6, 6.5e6]), bars(closes), {"floatShares": 100e6})
    assert r["situation"] == "SHORTS_WINNING"


def test_csv_parse():
    txt = (
        "symbolCode|issueName|settlementDate|currentShortPositionQuantity|averageDailyVolumeQuantity|daysToCoverQuantity|changePercent\n"
        "XYZ|Xyz Inc|2026-11-28|1000000|250000|4.0|5.0\nABC|Abc|2026-11-28|5|1|5|0\n"
        "XYZ|Xyz Inc|2026-11-14|950000|250000|3.8|1.0\n"
    )
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.write(txt)
    rows = load_csv(f.name, "xyz")
    assert [r["settlement_date"] for r in rows] == ["2026-11-14", "2026-11-28"]
    assert rows[-1]["short_interest"] == 1_000_000


if __name__ == "__main__":
    fns = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for fn in fns:
        fn()
        print("ok", fn.__name__)
    print(f"{len(fns)} tests passed")
