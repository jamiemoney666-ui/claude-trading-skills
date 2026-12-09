# Correlation Guide

## Reading the correlation coefficient (ρ)
| ρ | Interpretation for daily stock returns |
|---|---|
| > 0.8 | Near-duplicate exposure (same industry/theme, or ETF vs its top holding) |
| 0.6-0.8 | Strongly related (same sector) |
| 0.3-0.6 | Typical for two US large caps in different sectors |
| 0-0.3 | Good diversifier (defensives vs tech, gold, some commodities) |
| < 0 | Hedge (long Treasuries vs equities in many — not all — regimes) |

Typical single-stock correlation with the S&P 500 is roughly 0.4-0.7. Two random US large
caps often correlate around 0.3-0.4, which is why stock-only portfolios diversify less than
their holding count suggests.

## Pearson vs Spearman
- **Pearson** measures linear co-movement; sensitive to outliers (earnings gaps, crash days).
- **Spearman** correlates ranks; robust to outliers. If Spearman ≪ Pearson, a few extreme days drive the relationship.

## Lookback choice
| Lookback | Use |
|---|---|
| 63 days | Current regime; noisy |
| 126 days | Recent regime, reasonable stability |
| 252 days (default) | Standard for portfolio analysis |
| 500+ days | Structural relationships; may miss regime change |

The report compares the last 63 days with the full period and warns when average correlation
has risen by ≥ 0.15.

## Correlation regimes
- **Correlations rise in sell-offs.** In broad market stress, equity correlations jump toward 1 —
  diversification across stocks fails when most needed. Diversification across asset classes
  (bonds, gold, cash, trend strategies) holds up better.
- **Stock-bond correlation changes sign.** It was mostly negative from ~2000-2020 and turned
  positive during the 2022 inflation shock. Don't assume bonds always hedge equities; inflation
  regimes tend to make the correlation positive.
- **Thematic convergence.** Different sectors can become one bet when a theme dominates
  (e.g. utilities and industrials trading as AI-power plays alongside semiconductors).

## Clusters
Average-linkage clustering on the correlation matrix groups positions whose average pairwise
correlation is ≥ 0.70 (`--cluster-threshold`). Treat each cluster as one position for
risk-budgeting purposes. A cluster holding ≥ 30% of capital (or ≥ 40% of risk) triggers a
hidden-concentration warning.

## Pitfalls
1. **Spurious correlation from asynchronous trading** — ADRs and foreign listings close at different times; correlations look lower than they are.
2. **Short samples** — with 60 days, a ρ of 0.3 is barely distinguishable from 0.
3. **Correlation ≠ dependence in the tails** — two assets can be weakly correlated on normal days and crash together.
4. **Leverage/volatility differences** — low correlation with a very volatile asset can still dominate portfolio risk; always read risk contributions alongside correlations.
5. **ETFs overlapping holdings** — QQQ and XLK, or SPY and a mega-cap stock, overlap heavily.
