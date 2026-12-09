---
name: short-interest-analyzer
description: Track short interest and assess short-squeeze potential using FINRA consolidated short interest (free) plus FMP float and price data - SI % of float, days to cover, SI trend across reports, price/volume confirmation and a 0-100 squeeze score. Use when the user asks about short interest, heavily shorted stocks, short squeezes, days to cover, or whether shorts are covering.
---

# Short Interest Analyzer

## Overview

FMP does not publish short interest, so this skill pulls FINRA's twice-monthly consolidated
short interest (Rule 4560) directly from the FINRA Query API (public dataset, no key) and
combines it with FMP float and price/volume data.

| Script | Purpose |
|---|---|
| `scripts/analyze_short_interest.py` | Main analysis + squeeze score for one or many symbols |
| `scripts/finra_short_interest.py` | Raw FINRA history; optional daily Reg SHO short-volume ratio |

## When to Use
- "How heavily shorted is X?" / "What's the days to cover on X?"
- "Find short squeeze candidates on my watchlist"
- "Are shorts covering in X?"
- Risk check before buying a stock with heavy short interest

## Prerequisites
- FMP API key (`FMP_API_KEY`) for float + prices: 2 calls per symbol
- Internet access to `api.finra.org` (no key) and optionally `cdn.finra.org`

## Workflow

1. **Run the analysis**
   ```bash
   python3 skills/short-interest-analyzer/scripts/analyze_short_interest.py GME CVNA BYND
   python3 skills/short-interest-analyzer/scripts/analyze_short_interest.py --universe-file watchlist.txt --min-score 50
   ```
   If the FINRA API is unreachable, download the file from FINRA's Equity Short Interest page
   and pass `--csv file.csv`.
2. **Optional daily context** — `python3 skills/short-interest-analyzer/scripts/finra_short_interest.py GME --daily-volume-days 10`
   (short *volume* ratio; read the caveats in the guide before using it).
3. **Interpret** with `references/short_interest_guide.md` (metrics, data timing, pitfalls) and
   `references/squeeze_checklist.md` (what turns high SI into an actual squeeze).
4. **Report**: table of scores, the situation label, 1-2 sentences per name on drivers, and the
   key caveat that high short interest is more often a bearish signal than a bullish one.

## Score (0-100)
| Component | Max |
|---|---|
| SI % of float (≥40% → 30, ≥30 → 25, ≥20 → 20, ≥15 → 14, ≥10 → 8, ≥5 → 3) | 30 |
| Days to cover (≥10 → 20, ≥7 → 15, ≥5 → 10, ≥3 → 5) | 20 |
| Shorts added ≥ 10% over the last 3 reports | 10 |
| Price up ≥ 10% in 1M and above 20-day MA (20), or just above 50-day MA (5) | 20 |
| 5-day volume ≥ 1.5× 50-day average | 10 |
| Float < 50M (10) / < 100M (5) | 10 |

Tiers: HIGH ≥ 70, ELEVATED 50-69, MODERATE 30-49, LOW < 30.

Situation labels: SQUEEZE_IN_PROGRESS (price up > 10%, SI down ≥ 20%), SHORTS_FIGHTING_RALLY,
SHORTS_WINNING, SHORT_COVERING, SHORTS_BUILDING, STABLE.

## Integration
- **Relative Strength Momentum Scanner** — squeezes need price strength; a high score with RS < 50 is usually just a falling stock
- **Insider Trading Monitor** — insider cluster buying in a heavily shorted name is a classic catalyst setup
- **Technical Analyst** — confirm a breakout level that would force covering

## Limitations
- Short interest is a snapshot twice a month, published about 7 business days after settlement.
- Float figures from FMP can lag corporate actions; SI % float > 100% usually signals stale float or synthetic longs.
- Not investment advice. Squeeze trading is extremely volatile.
