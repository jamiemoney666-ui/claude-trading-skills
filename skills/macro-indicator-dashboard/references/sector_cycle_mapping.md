# Sector Performance by Cycle Phase

The mapping follows the business-cycle approach popularised by Fidelity's asset allocation
research and broadly consistent with Sam Stovall's sector rotation model. Relative
performance tendencies — not guarantees.

## Summary table

| Sector | Early | Mid | Late | Recession | Why |
|---|---|---|---|---|---|
| Consumer Discretionary | ++ | 0 | − | − | Rate-sensitive spending recovers first |
| Financials | ++ | 0 | − | − | Steep curve, falling credit losses |
| Real Estate | ++ | 0 | 0 | − | Falling rates, recovering demand |
| Industrials | + | + | 0 | −− | Capex and inventory rebuild |
| Materials | + | − | + | −− | Early restock, late commodity inflation |
| Information Technology | + | ++ | − | − | Earnings growth; long-duration valuation |
| Communication Services | 0 | + | 0 | 0 | Mixed growth/defensive profile |
| Energy | − | 0 | ++ | − | Commodity prices peak late in expansions |
| Health Care | − | 0 | + | ++ | Inelastic demand |
| Consumer Staples | −− | − | + | ++ | Defensive earnings |
| Utilities | −− | − | + | ++ | Bond proxies; benefit from falling rates |

`++` strong tendency to outperform, `+` outperform, `0` neutral, `−` underperform, `−−` strong underperformance.

## Other asset tendencies

| Phase | Equities | Small vs large | Treasuries | Credit | Commodities | Dollar |
|---|---|---|---|---|---|---|
| Early | Strong | Small caps lead | Neutral/weak | HY outperforms | Recovering | Weakening |
| Mid | Positive, lower than early | Neutral | Neutral | Carry | Neutral | Mixed |
| Late | Volatile, flattening | Large/quality lead | Start to rally late | Underperforms | Strong | Mixed |
| Recession | Weak, then bottom before economy | Large/quality | Strong (long duration) | Weak | Weak | Often strong (safe haven) |

## Factor tendencies

- Early: value, small size, high beta, low quality rebound hardest
- Mid: growth and momentum, quality
- Late: quality, low volatility, dividend
- Recession: low volatility, quality, minimum beta

## Failure modes — when the map misleads

1. **Themes override cycles.** Secular stories (AI infrastructure, GLP-1 drugs, energy transition) can drive sector leadership regardless of phase.
2. **Markets lead.** Equity sectors often rotate 3-6 months before the data confirms the phase. If the dashboard says Late but early-cycle sectors are already leading (check the momentum scanner's `--sector-etfs`), the market may be pricing a recovery.
3. **Inflationary vs disinflationary slowdowns differ.** Energy/Materials can do well in a stagflationary late cycle and badly in a disinflationary one.
4. **Policy shocks.** Tariffs, sanctions or fiscal packages can reverse sector outcomes.
5. **Sector composition changes.** GICS reclassifications (e.g. 2018 Communication Services, 2023 payments companies moving to Financials) change sector behaviour versus history.

## Practical use

- Use the phase to set a **tilt**, not a concentrated bet (e.g. ±5% vs benchmark weights).
- Confirm with price: sectors should show improving relative strength before overweighting.
- Re-check monthly; act on phase changes that persist across two dashboard runs.
