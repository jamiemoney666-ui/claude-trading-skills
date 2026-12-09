---
name: swing-trade-setup-scanner
description: Scan stocks for swing-trade setups (pullbacks to the 20 EMA/50 SMA, bull flags, inside day/NR7, tight-base breakouts, RSI(2) oversold bounces) with volume-profile levels (POC, value area, high/low-volume nodes) and full trade plans - entry, stop, 2R/3R targets, next resistance, reward-to-risk and position size. Use when the user wants swing trade ideas, entry/stop/target levels, a trade plan, or position sizing for a short-term trade.
---

# Swing Trade Setup Scanner

## Overview
Turns a list of candidate stocks into concrete, risk-defined trade plans for holding
periods of a few days to a few weeks. Works best on a pre-filtered list of strong stocks
(e.g. RS ≥ 80 from the Relative Strength Momentum Scanner).

| Script | Purpose |
|---|---|
| `scripts/scan_swing_setups.py` | Detect setups, build volume profile, plan trades, size positions |
| `scripts/swing_core.py` | Indicators, pattern rules, volume profile, planning (pure, tested) |

## When to Use
- "Give me swing trade setups on my watchlist"
- "Where would I enter / put my stop / take profit on X?"
- "How many shares should I buy with $50k risking 1%?"
- "Is X pulling back to support?"

## Prerequisites
FMP API key (`FMP_API_KEY`); 1 call per symbol (cached 12h). Python 3.9+, standard library only.

## Workflow
1. **Build the candidate list** — ideally momentum leaders:
   `python3 skills/relative-strength-momentum-scanner/scripts/screen_momentum_stocks.py --reference-universe --min-rs 80 --stage 2`,
   save the symbols to `leaders.txt`.
2. **Scan**
   ```bash
   python3 skills/swing-trade-setup-scanner/scripts/scan_swing_setups.py --universe-file leaders.txt --account 50000 --risk-pct 1
   python3 skills/swing-trade-setup-scanner/scripts/scan_swing_setups.py NVDA AMD --setups flag,pullback --min-quality 60
   ```
3. **Interpret** with `references/setup_patterns.md` (rules and what invalidates each setup),
   `references/volume_profile_guide.md` (POC/VA/HVN/LVN as support/resistance) and
   `references/risk_management.md` (sizing, stops, exits, portfolio heat).
4. **Report**: best 3-5 plans in a table (entry, stop, risk %, targets, R:R to resistance, shares),
   one line on why each qualifies, and the market-condition caveat. Prefer quality ≥ 60 and
   R:R to resistance ≥ 2 (or "blue sky" above all-time/52-week highs).

## Plan logic
- **Entry**: buy-stop just above the trigger (trigger × 1.001 + $0.01)
- **Stop**: setup-specific structure (pullback low, flag low, inside-bar low, base low or 2 ATR); widened to ≥ 0.5 ATR; plans with stops > 3.5 ATR are flagged invalid
- **Targets**: 2R, 3R, and the nearest resistance above entry from swing highs, volume-profile HVNs/VAH, the 52-week high, flag measured move or 5-day MA (oversold bounce)
- **Size**: floor(account × risk% ÷ (entry − stop)), capped at `--max-position-pct` of the account
- **Quality (0-100)**: uptrend, volume dry-up, R:R to resistance, tight stop in ATR, above 200-day, setup type

## Integration
- **Relative Strength Momentum Scanner** — supplies candidates; RS leaders make better swing longs
- **Technical Analyst** — visual confirmation of the pattern before placing orders
- **Macro Indicator Dashboard / Market Environment** — cut size or pause in risk-off regimes
- **Correlation Matrix Analyzer** — avoid stacking several highly correlated swing positions

## Limitations
- End-of-day data; intraday structure is not visible.
- Pattern rules are mechanical approximations; false positives happen — check the chart.
- Earnings dates are not checked: avoid holding swing trades through earnings unless intended.
- Not investment advice.
