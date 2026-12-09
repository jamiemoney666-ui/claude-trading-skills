# Swing Trading Risk Management

## Position sizing (fixed-fractional)
```
shares = floor( account × risk% ÷ (entry − stop) )
```
- Risk 0.5-1% of the account per trade (2% is an upper bound for experienced traders).
- Cap any single position (default 25% of the account) so a gap through the stop can't be ruinous.
- Example: $50,000 account, 1% risk = $500. Entry $100, stop $95 → 100 shares ($10,000 position).

## Stop placement
- Place stops where the **setup is wrong** (below the pullback low, flag low, base low), not at an arbitrary %.
- Minimum 0.5 ATR from entry to avoid noise; plans wider than 3.5 ATR are rejected — find a tighter setup or pass.
- Use stop-market orders for liquid names; accept that gaps can fill below the stop.
- Never widen a stop after entry.

## Exits
| Situation | Action |
|---|---|
| Price reaches 2R or first resistance | Sell ⅓-½; move stop to breakeven |
| Strong trend continues | Trail the remainder under the 10-day (fast) or 20-day MA, or prior day's low |
| No progress after ~5-7 bars | Time stop: exit or reduce — capital is better used elsewhere |
| Climax move (gap up + huge range + volume) | Sell into strength |
| Earnings approaching | Exit or reduce before the report unless the plan includes it |

## Expectancy
```
expectancy (R) = win% × avg_win_R − loss% × avg_loss_R
```
A 40% win rate with average winners of 2.5R and losers of 1R gives +0.6R per trade. Track your
own statistics per setup type; drop setups with negative expectancy after 30+ trades.

## Portfolio heat
- **Open risk** = sum of (entry − current stop) × shares across positions. Keep total ≤ 5-6% of the account.
- Correlated positions (same sector/theme) behave like one bigger position — check with the Correlation Matrix Analyzer.
- After 3 consecutive losses or a 5-8% account drawdown, halve position sizes until the next winner.

## Market regime
- Swing longs work best when the index is above a rising 50-day MA.
- In corrections, reduce size, demand higher quality (≥ 70) and favour quick 2R exits.
- Oversold-bounce setups are the exception and tend to work in pullbacks within bull markets.
