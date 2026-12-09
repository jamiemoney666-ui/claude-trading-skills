---
name: correlation-matrix-analyzer
description: Analyze portfolio correlations and true diversification - correlation matrix (Pearson/Spearman), clusters of positions that move together, hidden concentration (capital vs risk contribution), effective number of bets, diversification ratio, betas, rising-correlation warnings, a 0-100 diversification score, and what-if analysis for adding a new holding. Use when the user asks how diversified their portfolio is, about correlation between holdings, concentration risk, or whether a new stock would add diversification.
---

# Correlation Matrix Analyzer

## Overview
Holding 15 stocks is not diversification if 10 of them are semiconductor or AI-infrastructure
names. This skill measures how a portfolio actually behaves: which positions move together,
where the risk really sits, and how many independent bets it holds.

| Script | Purpose |
|---|---|
| `scripts/analyze_correlations.py` | Fetch prices, compute everything, write report (+ heatmap) |
| `scripts/correlation_core.py` | Correlation, risk decomposition, clustering, scoring (numpy, tested) |

## When to Use
- "How diversified is my portfolio?" / "Am I too concentrated?"
- "Which of my holdings are basically the same bet?"
- "Would adding X diversify me?" (`--candidate X`)
- Before adding a swing/momentum trade that may duplicate existing exposure

## Prerequisites
- FMP API key (`FMP_API_KEY`); 1 call per symbol (+ benchmark/candidate)
- `numpy` required; `matplotlib` optional (`--heatmap`)

## Workflow
1. **Get holdings.** Ask for a CSV (`symbol,weight` / `symbol,shares` / `symbol,value`) or a list with weights.
   Write it to `holdings.csv` if the user pastes it.
2. **Run**
   ```bash
   python3 skills/correlation-matrix-analyzer/scripts/analyze_correlations.py --portfolio holdings.csv --benchmark SPY --heatmap
   python3 skills/correlation-matrix-analyzer/scripts/analyze_correlations.py --symbols NVDA,AMD,MSFT,XOM,JNJ --weights 30,20,20,15,15
   python3 skills/correlation-matrix-analyzer/scripts/analyze_correlations.py --portfolio holdings.csv --candidate GLD
   ```
   Use `--lookback 126` for the recent regime and `--method spearman` when returns have outliers.
3. **Interpret** with `references/correlation_guide.md` (reading correlations, regimes, pitfalls) and
   `references/diversification_metrics.md` (formulas and thresholds for every metric).
4. **Report**: score/grade, effective bets vs number of holdings, concentration warnings in plain
   language ("NVDA, AMD and AVGO are one bet: 45% of capital, 62% of risk"), the top risk
   contributors, and 1-3 concrete suggestions (trim a cluster, add low-correlation assets, re-weight
   by risk). With `--candidate`, state the before/after score and volatility.

## Key outputs
| Metric | Healthy | Concern |
|---|---|---|
| Weighted avg pairwise ρ | < 0.3 | > 0.5 |
| Effective bets (of N) | > 50% of N | < 30% of N |
| Diversification ratio | > 1.4 | < 1.2 |
| Largest risk/weight ratio | < 1.3 | ≥ 1.5 |
| First principal component share | < 40% | ≥ 60% |

## Integration
- **Portfolio Manager** — feed risk contributions into rebalancing (risk budgeting)
- **Swing Trade Setup Scanner / Momentum Scanner** — check new ideas with `--candidate` before buying
- **Macro Indicator Dashboard** — in late cycle/recession, correlations among equities rise; plan for it
- **Sector Analyst** — clusters usually map to sectors/themes; confirm the thematic overlap

## Limitations
- Historical correlations are unstable and rise in crises; the past year may understate stress co-movement.
- Daily close-to-close returns; non-US listings with different trading hours show artificially low correlations.
- Not investment advice.
