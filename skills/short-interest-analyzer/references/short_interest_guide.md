# Short Interest Guide

## Key metrics

| Metric | Formula | Notes |
|---|---|---|
| Short interest (SI) | Shares sold short and not yet covered, at settlement date | FINRA Rule 4560 report |
| SI % of float | SI ÷ float shares | The headline number. > 20% is high; > 40% is extreme |
| SI % of shares outstanding | SI ÷ shares outstanding | Lower than % float; some vendors quote this |
| Days to cover (short ratio) | SI ÷ average daily volume | FINRA computes it with the cycle's ADV; the script also uses recent 20-day volume |
| SI change | Versus previous report(s) | Trend across 3+ reports matters more than one change |
| Short value | SI × price | Size of the short position in dollars |

## Data source and timing

- **FINRA consolidated short interest** covers exchange-listed and OTC equities. Member firms
  report positions as of two settlement dates per month (mid-month and month-end); FINRA
  publishes roughly 7 business days later. Data is therefore 1-3 weeks old when you see it.
- Query API dataset: `otcMarket / consolidatedShortInterest`. Fields used: `symbolCode`,
  `settlementDate`, `currentShortPositionQuantity`, `previousShortPositionQuantity`,
  `averageDailyVolumeQuantity`, `daysToCoverQuantity`, `changePercent`, `stockSplitFlag`, `revisionFlag`.
- `revisionFlag = R` means the prior cycle was revised; `stockSplitFlag = S` means a split
  occurred — SI changes across a split are not comparable.

## Short volume is NOT short interest

FINRA's daily Reg SHO files (`CNMSshvolYYYYMMDD.txt`) report the share of each day's
off-exchange (TRF) volume executed as short sales. Ratios of 40-50% are normal because market
makers short routinely to fill customer buy orders and cover the same day. Use it only for
*changes* relative to the stock's own history, never as "X% of shares are short".

## Interpreting levels

| SI % float | Reading |
|---|---|
| < 5% | Normal |
| 5-10% | Notable; some skepticism |
| 10-20% | High; strong bearish conviction or hedging (e.g. convertible arbitrage) |
| 20-40% | Very high; crowded short, squeeze-prone with a catalyst |
| > 40% | Extreme; check float data quality |

Context matters:
- **Convertible bonds** create hedge shorting (arbitrageurs long the convert, short the stock) that is not a directional bet.
- **Merger arbitrage** shorts acquirer stock in stock-for-stock deals.
- **Hard-to-borrow** names (high borrow fees) indicate scarce supply of shares to short — FINRA data does not show borrow fees; check your broker.

## What the research says (directionally)

- Stocks with high short interest have, on average, **underperformed** subsequently — short
  sellers are often informed (e.g. Asquith, Pathak & Ritter, 2005; Boehmer, Jones & Zhang, 2008).
- Squeezes are the exception that gets the attention. A high squeeze score marks *fragility*,
  not expected return.

## Pitfalls
1. Stale float → impossible SI % (> 100%). Cross-check float with the company's latest 10-Q.
2. Thin ADV inflates days to cover; check dollar volume.
3. One-cycle changes are noisy; look for 3+ report trends.
4. SI falling while price falls = shorts taking profit, not a squeeze.
