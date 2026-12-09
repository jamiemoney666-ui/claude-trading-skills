# Momentum Patterns: Acceleration, Deceleration and Stages

## 1. Momentum state (`momentum_state`)

Computed from the 3-month rate of change (ROC) today vs. one month ago, plus the
latest month's return vs. the prior month's.

| State | Rule | Reading |
|---|---|---|
| ACCELERATING | 3M ROC > 0, up ≥ 3 pts vs a month ago, latest month not weaker than the prior month (1-pt tolerance) | Trend gaining steam; best risk/reward early in a stage 2 |
| STEADY | 3M ROC > 0, change within ±3 pts | Healthy trend; hold |
| DECELERATING | 3M ROC > 0 but falling ≥ 3 pts | Trend maturing; don't add, tighten stops |
| REVERSING | 3M ROC was > 0 a month ago, now ≤ 0 | Momentum broken; exit/avoid for longs |
| IMPROVING | 3M ROC ≤ 0 but up ≥ 3 pts | Possible bottoming; watch for stage 1 → 2 |
| WEAK | 3M ROC ≤ 0 and not improving | Avoid |

### Typical lifecycle of a leader

```
IMPROVING → ACCELERATING → STEADY → DECELERATING → REVERSING
(Stage 1)    (early Stage 2)  (Stage 2)  (late 2 / 3)   (Stage 3/4)
```

### Deceleration warning signs (combine 2+)
- `momentum_state` DECELERATING while RS Rating still ≥ 85 (rating lags)
- RS line 1M change negative while price makes new highs (bearish divergence)
- Up/down volume ratio (50d) drops below 1.0
- Climax run: price > 25% above the 50-day MA after a long advance, often on the largest weekly volume of the move
- Largest daily decline of the advance on heavy volume

### Acceleration confirmation
- 3M ROC rising **and** RS line making new highs
- Up/down volume ratio ≥ 1.3 (accumulation)
- Recent breakout from a base with volume ≥ 1.4× average

## 2. Stage analysis (Weinstein)

Stan Weinstein's *Secrets for Profiting in Bull and Bear Markets* (1988) uses the
30-week moving average; this skill uses the 150-day MA (≈ 30 weeks).

| Stage | Name | Rule in this skill | What to do |
|---|---|---|---|
| 1 | Accumulation / basing | MA150 flat (±2%/month) after a decline; price oscillates around it | Watchlist; wait for breakout above range on volume |
| 2 | Markup / advancing | Price > MA150, MA150 rising ≥ 2%/month, MA50 > MA150 | The only stage for momentum longs |
| 3 | Distribution / topping | MA150 flat after an advance; price whipsaws around it | Take profits, tighten stops, no new buys |
| 4 | Decline | Price < MA150, MA150 falling | Avoid longs; short candidates |

Edge labels:
- "Stage 2 (pullback below MA150)" — MA still rising but price dipped under it; often a shakeout, sometimes the start of stage 3. Needs a quick recovery.
- "Stage 4 (bounce above MA150)" — MA still falling; bear-market rally until the MA flattens.

**Best entries:** the stage 1 → 2 transition (breakout above the basing range with
volume, MA150 turning up) and the first one or two bases within stage 2.
Late-stage bases (3rd/4th base) fail more often.

## 3. Trend template (Minervini)

From *Trade Like a Stock Market Wizard* (2013). The script checks seven price criteria;
the eighth (RS Rating ≥ 70, preferably 80-90+) comes from the screen.

1. Price above the 150-day and 200-day MAs
2. 150-day MA above 200-day MA
3. 200-day MA trending up for at least one month
4. 50-day MA above both the 150-day and 200-day MAs
5. Price above the 50-day MA
6. Price at least 30% above its 52-week low
7. Price within 25% of its 52-week high
8. RS Rating ≥ 70 (prefer ≥ 80)

7/7 + RS ≥ 80 is the "textbook" momentum candidate. 5-6/7 usually means early stage 2
or a pullback — check which checks fail.

## 4. RS-line patterns

| Pattern | Meaning |
|---|---|
| RS line new high before price ("blue dot") | Strong accumulation; frequently precedes breakouts |
| RS line new high with price | Confirms the breakout |
| Price new high, RS line lower high | Divergence; the stock is merely keeping pace with a rising market |
| RS line holds flat during market correction | Future leader candidate |
| RS line breaks its 6-month uptrend | Early warning of leadership change |

## 5. Market context overrides everything

Roughly three of four stocks follow the general market's direction (O'Neil's often-quoted
rule of thumb). Before acting on any momentum signal:

- Check the benchmark's own stage (`calculate_rs_rating.py SPY` shows SPY's stage via its own bars)
- If the market is in stage 3/4 or a confirmed correction, reduce position sizes or stand aside
- Use the sector-leadership table: rotation into defensives (Utilities, Staples, Healthcare) while growth sectors fade is a late-cycle signature

## 6. Sector rotation with `--sector-etfs`

Ranks XLK, XLC, XLY, XLP, XLE, XLF, XLV, XLI, XLB, XLRE, XLU. With only 11 items
the RS ratings are coarse, so read the ordering and the momentum states rather than
the absolute numbers. Leadership changes that persist 4+ weeks are more meaningful
than week-to-week shuffles.
