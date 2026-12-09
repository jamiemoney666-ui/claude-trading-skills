# Insider Signal Framework

## What the research says (directional, not guarantees)
- Insider **purchases** have historically been followed by positive abnormal returns; insider
  **sales** carry much weaker information (Lakonishok & Lee, *Review of Financial Studies*, 2001).
- Separating **routine** insiders (who trade in the same calendar month each year) from
  **opportunistic** ones isolates most of the signal: opportunistic trades predict returns,
  routine ones do not (Cohen, Malloy & Pomorski, *Journal of Finance*, 2012).
- Signals tend to be stronger in smaller, less-covered companies, and for purchases by top
  executives versus directors or large holders.
- Multiple insiders buying around the same time ("clusters") are widely followed by
  practitioners as a higher-conviction signal than single purchases.

## What makes a purchase meaningful
| Factor | Stronger | Weaker |
|---|---|---|
| Who | CEO, CFO, Chair | 10% owner fund, new director buying a token stake |
| How many | 3+ insiders within weeks (cluster) | Single insider |
| Size | ≥ $100K and ≥ 20% increase in holdings | Small vs salary/holdings |
| Timing | After a price decline, before earnings season is closed | Right after a big rally |
| Pattern | First purchase in a year+ (opportunistic) | Same month every year (routine) |
| Type | Open-market at market price | Participation in a company offering/IPO at a fixed price |

## Meaningful selling (less common)
- Several insiders selling large fractions of their holdings at the same time, outside 10b5-1 plans
- CEO/CFO selling heavily shortly before a deterioration that only later appears in results
- Selling that stops abruptly (sometimes followed by good news) — weak evidence

## Score used by the skill (−100 … +100)
| Component | Points |
|---|---|
| Buy clusters (12 each) + distinct buyers (4 each) | up to +40 |
| C-suite purchases (10 each) | up to +20 |
| High-conviction buys (≥ 20% holdings increase and ≥ $100K, 5 each) | up to +15 |
| Any purchase in the last 30 days | +10 |
| Total buy value ($1M = 3 pts) | up to +15 |
| Sell clusters (10 each) | down to −30 |
| Broad selling (≥ 3 sellers; $10M = 3 pts) | down to −15 |
| Net selling > 2× buying with ≥ 2 sellers | −10 |

Purchases dominate the score by design, reflecting the research above.

## Practical playbook
1. Use insider buying as **confirmation**, not a trigger: pair with valuation (Value Dividend
   Screener), price action (stage 1→2, RS improving) or institutional accumulation.
2. Expect the effect to play out over months, not days.
3. Re-run weekly for watchlists; use `--latest --days 14` to spot new clusters market-wide.
4. Always open the filing before presenting a trade as significant.
