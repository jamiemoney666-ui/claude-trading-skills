# Swing Setup Patterns

All trend filters use: price > 50-day SMA, 50-day SMA higher than 10 bars ago, and
50-day SMA > 200-day SMA (when 200 bars exist).

## 1. Pullback to the 20 EMA / 50 SMA (`PULLBACK_20EMA`, `PULLBACK_50SMA`)
**Idea:** buy a strong trend when it rests at a moving average traders defend.
- Uptrend filter passes
- Price 3-15% below its 10-day high
- A low in the last 3 bars came within 1.5% of the MA; close still ≥ 99.5% of the MA
- Better: pullback volume below the 50-day average (`volume_dry_up`)
- **Trigger:** high of the latest bar. **Stop:** lower of the 3-bar low and MA − 0.5 ATR
- **Invalidation:** close below the MA on heavy volume; 3+ closes below the 20 EMA turns a 20 EMA pullback into a 50 SMA test
- First and second pullbacks after a breakout work best; the fourth or fifth is suspect

## 2. Bull flag (`BULL_FLAG`)
**Idea:** a sharp advance (pole) followed by a tight, orderly pause (flag) on lighter volume.
- Pole: ≥ 15% gain from the lowest low of the 15 bars before the pole top
- Flag: 3-15 bars, high ≤ pole high + 1%, retraces ≤ 50% of the pole, range ≤ 50% of pole height
- Better: flag volume lower than pole volume
- **Trigger:** flag high. **Stop:** flag low. **Measured move:** flag high + pole height (used as a resistance target)
- **Invalidation:** flag deeper than 50% or longer than ~3 weeks becomes a base, not a flag

## 3. Inside day / NR7 (`INSIDE_DAY`, `NR7`)
**Idea:** volatility contraction precedes expansion (Toby Crabel's narrow-range work).
- Inside day: high ≤ prior high and low ≥ prior low; NR7: narrowest range of the last 7 bars
- Only in an uptrend
- **Trigger:** bar high. **Stop:** bar low (widened to 0.5 ATR minimum)
- Tight stops make these high R:R but lower win-rate; good inside a larger pullback or base

## 4. Tight base breakout (`BASE_BREAKOUT`)
**Idea:** the stock coils just under resistance; a push through the 20-bar high starts the next leg.
- Uptrend; prior 20-bar range ≤ 15%; price within 2% of the 20-bar high
- **Trigger:** 20-bar high. **Stop:** max(base low, trigger − 2.5 ATR)
- Confirm with volume ≥ 1.4× average on the breakout day (see the momentum scanner's breakout checklist)

## 5. Oversold bounce (`OVERSOLD_BOUNCE`)
**Idea:** short-term mean reversion inside a long-term uptrend (Larry Connors' RSI(2) approach).
- Close > 200-day SMA and RSI(2) < 10
- **Trigger:** latest bar high (waits for the turn). **Stop:** price − 2 ATR. **Target:** 5-day SMA / first resistance
- Holding period of days, not weeks; exit on the first strong close up. Counter-trend on the short timeframe — size smaller

## Ranking setups
`quality` combines: uptrend (25), volume dry-up (15), R:R to structure (≤ 25), stop tightness in
ATR (≤ 15), above the 200-day (10), setup type (5-10). ≥ 70 = A setup, 50-69 = B, < 50 = pass
unless there is a specific reason.

## Universal invalidators
- Earnings within the expected holding period
- Market index below its 50-day MA with distribution (reduce size or skip)
- Gap above the entry of more than ~1 ATR (chasing changes the R:R)
- Thin liquidity (default filter: $5M average daily dollar volume, $5 minimum price)
