---
name: relative-strength-momentum-scanner
description: Identify momentum leaders with an IBD-style RS Rating (1-99), sector-relative strength, momentum acceleration/deceleration, Weinstein stage analysis and volume-confirmed breakout detection using FMP price data. Use when the user asks for momentum stocks, relative strength leaders, RS Rating, growth/swing candidates, sector leadership, stage analysis, or whether a stock is breaking out.
---

# Relative Strength Momentum Scanner

## Overview

Finds and evaluates stocks with strong price momentum relative to the market, in the
tradition of William O'Neil (IBD RS Rating, CAN SLIM breakouts), Stan Weinstein (stage
analysis) and Mark Minervini (trend template). It fills the momentum/growth gap next
to the value-oriented skills (Value Dividend Screener, Institutional Flow Tracker).

Three scripts, all using the FMP stable API (free tier is enough):

| Script | Use for | API calls |
|---|---|---|
| `scripts/calculate_rs_rating.py` | Deep RS profile for 1-5 named stocks | 1 per stock + 1 benchmark (+~100 with `--reference-universe`) |
| `scripts/screen_momentum_stocks.py` | Rank a universe / sector, find leaders | 1 per stock + 1 |
| `scripts/detect_breakouts.py` | Check a watchlist for volume-confirmed breakouts | 1 per stock + 1 |

Responses are cached in `.fmp_cache/` for 12 hours, so re-running on the same day costs nothing.

## When to Use

- "Find momentum stocks / RS leaders in tech"
- "What's NVDA's relative strength rating?" / "Is X outperforming the market?"
- "Which sectors are leading?" → `--sector-etfs` or sector summary of a screen
- "Is X breaking out?" / "Any breakouts on my watchlist?"
- "Which stage is X in?" / "Is momentum fading in my holdings?"

## Prerequisites

- FMP API key: `export FMP_API_KEY=...` or `--api-key`. Free tier = 250 calls/day.
- Python 3.9+, standard library only.

## Workflow

### 1. Clarify the request
Decide: single-stock profile, universe screen, or breakout check. Choose a benchmark
(SPY default; QQQ for Nasdaq growth names; IWM for small caps).

### 2. Run the right script

**Single stock(s)**
```bash
python3 skills/relative-strength-momentum-scanner/scripts/calculate_rs_rating.py NVDA AMD --reference-universe
```
Without `--reference-universe`/`--universe`, you get the raw weighted RS score and excess
returns but no 1-99 rating (a rating is only meaningful relative to a universe).

**Universe screen**
```bash
# Broad leaders (~100 large caps, ~101 calls first run)
python3 skills/relative-strength-momentum-scanner/scripts/screen_momentum_stocks.py --reference-universe --min-rs 80
# One sector from the FMP screener
python3 skills/relative-strength-momentum-scanner/scripts/screen_momentum_stocks.py --sector Technology --min-market-cap 2e9 --limit 80 --stage 2
# Sector rotation view
python3 skills/relative-strength-momentum-scanner/scripts/screen_momentum_stocks.py --sector-etfs
# User watchlist
python3 skills/relative-strength-momentum-scanner/scripts/screen_momentum_stocks.py --universe-file watchlist.txt
```

**Breakout check**
```bash
python3 skills/relative-strength-momentum-scanner/scripts/detect_breakouts.py --universe-file leaders.txt --only confirmed,near
```
A good chain: screen → save top RS names to a file → run breakouts on that file.

Budget check before running: universe size + 1 calls. Keep free-tier runs under ~200 symbols/day.

### 3. Interpret (read the references as needed)
- `references/rs_rating_methodology.md` — how the score and rating are built, thresholds, pitfalls
- `references/momentum_patterns.md` — acceleration/deceleration, stage analysis, RS-line signals
- `references/breakout_checklist.md` — what makes a breakout actionable, entries, stops, failure rules

Key thresholds:
- RS Rating ≥ 80 = leader; ≥ 90 = elite; < 70 = avoid for momentum longs
- Stage 2 + trend template 7/7 + RS ≥ 80 = textbook momentum candidate
- CONFIRMED_BREAKOUT needs volume ≥ 1.4× 50-day average and a close in the upper half of the day's range, ≤ 5% above the pivot
- High RS but DECELERATING/REVERSING = tighten stops, don't add

### 4. Report
Lead with the answer (e.g. "5 Stage-2 tech leaders with RS ≥ 90; AVGO is the only confirmed breakout").
Include the leaders table, sector leadership, actionable setups (pivot, buy zone, stop),
and caveats: small-universe ranking, momentum crash risk in market corrections,
and the market-direction rule (most breakouts fail in a downtrending market — check the
market's own stage/trend first, e.g. SPY stage, or the US Market Bubble Detector / Market Environment skills).

Reports are saved to `reports/` as JSON (standard envelope) and Markdown.

## Integration with other skills

- **Institutional Flow Tracker** — RS leaders with rising institutional ownership = momentum + smart-money confirmation
- **Technical Analyst** — confirm the base/pattern visually on the chart before acting on a breakout flag
- **Sector Analyst** — compare the `--sector-etfs` ranking with the sector-rotation thesis
- **Swing Trade Setup Scanner** — run on RS ≥ 80 names to get pullback entries with stop/target levels
- **Macro Indicator Dashboard** — the cycle phase explains *why* certain sectors lead

## Limitations

- RS Rating here ranks within the universe you supply, not IBD's ~6,000-stock database. A 99 in a 20-stock list is not a 99 in the market.
- End-of-day data only; intraday breakout volume must be projected by the user.
- Adjusted prices from FMP; splits handled, but corporate actions on recent IPOs may distort short histories (< 252 bars use a re-weighted partial score, flagged in output).
- Not investment advice.
