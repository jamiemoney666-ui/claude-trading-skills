# RS Rating Methodology

## What the RS Rating measures

Investor's Business Daily's Relative Price Strength (RS) Rating ranks a stock's
price performance over the last 12 months against every other stock in its database,
on a 1-99 scale. A rating of 85 means the stock outperformed 85% of the universe.
IBD gives extra weight to the most recent quarter so that the rating reacts to
fresh leadership instead of stale gains.

IBD does not publish its exact formula. This skill implements the widely used
public approximation.

## Calculation in this skill

### Step 1 — Weighted 12-month performance (`weighted_rs_score`)

The last 252 trading days are split into four 63-day quarters (Q1 = most recent):

```
score = 0.40 × return(Q1) + 0.20 × return(Q2) + 0.20 × return(Q3) + 0.20 × return(Q4)
```

where `return(Qk) = close[end of Qk] / close[start of Qk] − 1`.

*Alternative you may see elsewhere:* `2×ROC(63) + ROC(126) + ROC(189) + ROC(252)` on
cumulative returns. It weights the latest quarter even more heavily (it appears in all
four terms). Both rank stocks similarly; the quarter-segmented version is easier to
explain and is what the scripts use.

**Short histories (126-251 bars):** the available quarters are re-weighted
proportionally (`weighted_rs_score_partial`) and the output flags
`rs_score_partial_history: true`. Under 126 bars no score is produced.

### Step 2 — Rank within a universe (`percentile_rank`)

```
rating = round(100 × (count_below + 0.5 × count_equal) / N), clipped to 1..99
```

The universe matters:

| Universe | Interpretation |
|---|---|
| `--reference-universe` (~100 large caps) | "Leader among mega/large caps" — fine for most users |
| `--sector X --limit 80` | Ranks within the sector; combine with sector ETF ranking |
| A 10-20 stock watchlist | Ordering only; ratings are coarse (warning printed) |
| 1,000+ stocks | Closest to IBD's meaning; needs a paid FMP plan or several days of free-tier calls (cache helps) |

### Step 3 — Sector-relative RS (`sector_rs_rank`)

The same percentile, computed only among stocks of the same sector (needs ≥ 3).
A stock can be RS 75 overall but the #1 name in a lagging sector — often an early
rotation tell. Conversely RS 85 that is bottom-third within a hot sector is a laggard.

### Step 4 — Benchmark comparison

- `rs_vs_benchmark`: weighted score of the stock vs the benchmark's weighted score, as a ratio
- `excess_return_{1m,3m,6m,12m}`: simple return difference vs the benchmark
- **RS line** = stock close ÷ benchmark close. Rising line = outperforming regardless of market direction.

## Interpreting ratings

| RS Rating | Meaning | Typical action (momentum style) |
|---|---|---|
| 90-99 | Elite leaders | Primary candidates; wait for a proper base/entry |
| 80-89 | Leaders | Candidates; IBD's CAN SLIM minimum is usually 80 |
| 70-79 | Above average | Watch; may be emerging (check rating trend) |
| 50-69 | Average | Not momentum names |
| 1-49 | Laggards | Avoid for longs; possible short candidates in Stage 4 |

**Rating trend matters more than level for emerging leaders.** A stock moving from
RS 60 → 85 in six weeks with the RS line making new highs is often more interesting
than a stock sitting at 95 after a 300% run.

## RS line new highs (the "blue dot")

When the RS line reaches a 52-week high **before** price does (`rs_leads_price: true`),
the stock is outperforming even while it consolidates. IBD highlights this as one of
the strongest pre-breakout tells. Especially powerful during market corrections:
stocks whose RS lines hold up best during a pullback tend to lead the next rally.

## Pitfalls

1. **Survivorship & universe bias** — a hand-picked list of winners will rate everyone high in absolute terms yet still spread them 1-99.
2. **Momentum crashes** — momentum strategies historically suffer sharp drawdowns at market turning points, especially after bear markets when beaten-down stocks rebound hardest (Daniel & Moskowitz, "Momentum Crashes", 2016). Check market direction first.
3. **One-month reversal** — academic momentum (Jegadeesh & Titman, 1993) skips the most recent month because very short-term returns tend to reverse. IBD-style ratings do not skip it; be cautious with names whose 1M return is extreme (> +30%).
4. **Low liquidity** — filter by `avg_dollar_volume_50d` (e.g. `--min-dollar-volume 2e7`) to avoid thin stocks with jumpy ratings.
5. **Earnings gaps** — a single gap can dominate Q1. Check whether the move was a gap and whether it held.

## Output field reference

| Field | Meaning |
|---|---|
| `rs_score` | Weighted 12M performance, % |
| `rs_rating` | 1-99 percentile in universe |
| `sector_rs_rank` | 1-99 percentile within sector |
| `rs_vs_benchmark` | Weighted score relative to benchmark, % |
| `excess_return_*` | Return minus benchmark return, percentage points |
| `rs_line_pct_from_high` | RS line distance from its 52-week high |
| `rs_line_new_high` / `rs_leads_price` | RS line at 52w high / and price not |
