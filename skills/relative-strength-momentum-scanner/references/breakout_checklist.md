# Volume-Confirmed Breakout Checklist

## How the script finds the base and pivot

1. Looks back over windows of 65, 60, … 20 bars (excluding today) and picks the
   **longest** window whose depth (high-to-low) is ≤ `--max-depth` (35% default).
2. **Pivot** = highest high in that window. **Base low** = lowest low.
3. Classifies today's bar:

| Status | Condition |
|---|---|
| CONFIRMED_BREAKOUT | Close > pivot, volume ≥ 1.4× 50-day average, close in upper half of the day's range, ≤ 5% above pivot |
| LOW_VOLUME_BREAKOUT | Close > pivot but volume or close position fails |
| EXTENDED | Close > 5% above pivot — the proper buy zone has passed |
| NEAR_PIVOT | Within 3% below the pivot — set an alert |
| FAILED_BREAKOUT | Closed above pivot in the last 10 bars, now > 1% below it |
| NO_SETUP | Anything else |

`setup_quality` (0-100) adds points for stage 2, trend-template score, RS line near or
at highs, volatility contraction (ATR10/ATR50 < 0.8) and a shallow base (≤ 20%).

## Pre-breakout checklist

**Trend & strength**
- [ ] Stage 2 (or a clean stage 1 → 2 transition)
- [ ] RS Rating ≥ 80; RS line at or near new high
- [ ] Trend template ≥ 6/7

**Base quality**
- [ ] Base length ≥ 5 weeks (25 bars) for cup/flat bases; flags can be 1-3 weeks
- [ ] Depth: ≤ 15% flat base, ≤ 33% cup in a normal market (deeper in bear-market bottoms)
- [ ] Volatility contraction: successively tighter pullbacks; `atr_contraction_10_50` < 0.8
- [ ] Volume dries up in the right side / last week of the base
- [ ] Up/down volume ratio ≥ 1.0 during the base (accumulation, not distribution)

**Breakout day**
- [ ] Volume ≥ 40-50% above the 50-day average (`--vol-mult 1.4`/`1.5`); stronger is better
- [ ] Close in the upper half of the day's range (no big reversal)
- [ ] Entry within 5% of the pivot (`buy_zone_upper`)
- [ ] Market in confirmed uptrend

**Intraday note:** the script uses end-of-day data. During the session, project volume
(e.g. volume so far ÷ fraction of the session elapsed) — early-session projections
overstate because volume is U-shaped through the day.

## Stops and risk

- Initial stop: 7-8% below entry is the classic O'Neil maximum; the script's
  `suggested_stop` = max(base low, pivot × 0.92). Tighter is fine if the base is tight.
- Position size from the stop: shares = (account × risk%) ÷ (entry − stop).
- Never average down on a failed breakout.

## Failure signals (exit or reduce)

- Close back below the pivot within the first few days on above-average volume (FAILED_BREAKOUT)
- Breaks below the base low or the 50-day MA on heavy volume soon after entry
- Market enters a correction (distribution days pile up on the index)

## Follow-through behaviour of good breakouts

- Strong ones often run 20%+ within weeks; O'Neil's rule takes most profits at 20-25%,
  except holding stocks that gain 20% within three weeks of breakout for at least eight weeks.
- A normal pullback to the pivot in the first weeks is acceptable if volume is light.

## Common false positives

- Breakouts from bases that are too deep or too short (V-shapes without consolidation)
- Late-stage bases (third/fourth in the same advance)
- Breakouts on news gaps in thin stocks
- Breakouts while the RS line is lagging (price keeping pace with the market only)
- Pivot defined by one spike bar — check the chart (Technical Analyst skill)
