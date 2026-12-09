# Diversification Metrics

Notation: weights *w* (sum to 1), covariance Σ (annualised from daily log returns × 252),
asset volatilities σᵢ, portfolio volatility σₚ = √(wᵀΣw).

## Risk contribution
```
RCᵢ = wᵢ · (Σw)ᵢ / σₚ²        (fractions sum to 1)
```
- Compare with the capital weight. **Risk/weight ≥ 1.5** with RC ≥ 10% is flagged: the position
  dominates risk beyond its capital share (high volatility, high correlation with the rest, or both).
- Risk-parity portfolios target equal RCᵢ.

## Diversification ratio (Choueifaty & Coignard, 2008)
```
DR = Σ wᵢσᵢ / σₚ
```
- DR = 1 when all assets are perfectly correlated; higher = more diversification benefit.
- Rough guide: < 1.2 poor, 1.2-1.4 moderate, 1.4-1.8 good, > 1.8 strong (stock + bond + real-asset mixes).

## Effective number of bets (weighted)
```
ENB = (Σλₖ)² / Σλₖ²     where λₖ are eigenvalues of D·Σ·D, D = diag(w)
```
- Equals N for N uncorrelated, equally risky, equally weighted positions; 1 when everything is one bet.
- Accounts for weights, volatilities and correlations together.
- Shown as "effective bets X of N". Below 30% of N = the portfolio is far less diversified than its holding count.

Related outputs:
- **Effective factors (eigen)**: same participation ratio on the correlation matrix — ignores weights.
- **Effective positions (naive)**: 1/Σwᵢ² — capital concentration only (Herfindahl inverse).
- **First PC share**: largest eigenvalue / N. ≥ 60% means one factor (usually "the market" or a theme) drives most co-movement.

## Weighted average pairwise correlation
```
ρ̄_w = Σᵢ<ⱼ wᵢwⱼρᵢⱼ / Σᵢ<ⱼ wᵢwⱼ
```

## Diversification score (0-100)
| Component | Max | Formula |
|---|---|---|
| Low correlation | 40 | 40 × clip(1 − ρ̄_w / 0.8) |
| Effective bets | 30 | 30 × clip((ENB − 1) / (min(N, 10) − 1)) |
| Diversification ratio | 30 | 30 × clip((DR − 1) / 0.6) |

Grades: A ≥ 80, B ≥ 65, C ≥ 50, D ≥ 35, F < 35. Note the ENB term caps at 10 effective bets:
beyond ~10 truly independent bets, extra diversification adds little.

## Beta
βᵢ = cov(rᵢ, r_m) / var(r_m) against `--benchmark`. Portfolio beta uses the weighted return series.

## Improving a weak score
1. Trim the largest cluster to ≤ 25-30% of capital.
2. Add assets with ρ < 0.3 to existing holdings (check with `--candidate`).
3. Re-weight by risk: reduce positions whose risk/weight > 1.5.
4. Add other asset classes (Treasuries, gold, cash, managed futures) if mandate allows — stock-only portfolios rarely exceed ~4-6 effective bets.
