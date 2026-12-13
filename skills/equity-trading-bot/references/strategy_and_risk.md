# Strategy and Risk Reference

## Entry Rules (all required)

| Rule | Default | Rationale |
|------|---------|-----------|
| Trend | close > SMA50 > SMA200 | Trade only stocks already in an intermediate and long-term uptrend |
| Breakout | close > highest high of the prior 20 sessions | Price is leaving a base, not drifting inside it |
| Volume | last volume ≥ 1.5 × 50-day average | Demand confirms the breakout; low-volume breakouts fail more often |
| Extension | close ≤ 20% above SMA50 | Avoids chasing stocks far from support, where stops are wide |
| Price | ≥ $10 | Avoids low-priced, erratic names |
| Liquidity | 50-day average dollar volume ≥ $20M | Keeps fills and stop execution realistic |

Candidates are ranked by 63-day rate of change, so the strongest relative performers
take the limited slots first.

## Stop Loss

- Initial stop = entry − 2 × ATR(14), using Wilder's smoothing.
- Clamped to between 2% and 8% below entry. The 2% floor keeps normal noise from
  triggering the stop; the 8% cap keeps a single loss bounded on volatile names.
- The stop is a GTC stop leg of a bracket (or OTO) order held by Alpaca. It becomes a
  market order when triggered, so a gap through the stop fills below the stop price.

## Take Profit

- Default 3R (entry + 3 × (entry − stop)). With `--reward-risk 0` the order is OTO
  (stop only), and exits are left to the user or to another skill such as exit-manager.

## Position Sizing

shares = min(
  floor(equity × risk% / (entry − stop)),
  floor(equity × max_position% / entry),
  floor(remaining buying power / entry)
)

With $100,000 equity, 1% risk, entry $100 and stop $94: risk sizing gives 166 shares,
the 10% cap gives 100 shares, so the order is 100 shares risking $600.

## Portfolio Controls

- Max open positions: 8. Max new positions per run: 3.
- Daily-loss kill switch: no new entries when equity is down ≥ 3% from the last close.
- Total open risk is roughly bounded by max positions × risk per trade (8% at defaults).

## Tuning Guidance

- Conservative: `--risk-pct 0.5 --max-open-positions 5 --max-stop-pct 6`.
- More candidates: widen the universe (`--universe-file`) rather than loosening the rules.
- Do not raise `--risk-pct` above 2% without a long paper track record.

## Known Limitations

- The estimated entry is the last daily close; a market fill can differ, so realized
  risk can differ from the planned risk.
- During market hours, the latest daily bar is the current partial session, so its volume
  is incomplete. Running 15–30 minutes after the open means a large volume ratio is needed
  early in the day; running near the close gives a more complete bar.
- The free IEX feed covers part of consolidated volume. Volume ratios are internally
  consistent, but absolute dollar-volume figures are understated. `--feed sip` needs a
  paid Alpaca data plan.
- No backtest is included. Validate the rules with backtest-expert or manifoldbt-backtester
  before trusting them with real money.
- Long-only; no short selling, options or crypto.
