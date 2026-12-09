---
layout: default
title: "Correlation Matrix Analyzer"
grand_parent: English
parent: Skill Guides
nav_order: 14
lang_peer: /ja/skills/correlation-matrix-analyzer/
permalink: /en/skills/correlation-matrix-analyzer/
generated: true
---

# Correlation Matrix Analyzer
{: .no_toc }

Analyze portfolio correlations and true diversification - correlation matrix (Pearson/Spearman), clusters of positions that move together, hidden concentration (capital vs risk contribution), effective number of bets, diversification ratio, betas, rising-correlation warnings, a 0-100 diversification score, and what-if analysis for adding a new holding. Use when the user asks how diversified their portfolio is, about correlation between holdings, concentration risk, or whether a new stock would add diversification.
{: .fs-6 .fw-300 }

<span class="badge badge-api">FMP Required</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/correlation-matrix-analyzer.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/correlation-matrix-analyzer){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

Holding 15 stocks is not diversification if 10 of them are semiconductor or AI-infrastructure
names. This skill measures how a portfolio actually behaves: which positions move together,
where the risk really sits, and how many independent bets it holds.

| Script | Purpose |
|---|---|
| `scripts/analyze_correlations.py` | Fetch prices, compute everything, write report (+ heatmap) |
| `scripts/correlation_core.py` | Correlation, risk decomposition, clustering, scoring (numpy, tested) |

---

## 2. When to Use

- "How diversified is my portfolio?" / "Am I too concentrated?"
- "Which of my holdings are basically the same bet?"
- "Would adding X diversify me?" (`--candidate X`)
- Before adding a swing/momentum trade that may duplicate existing exposure

---

## 3. Prerequisites

- FMP API key (`FMP_API_KEY`); 1 call per symbol (+ benchmark/candidate)
- `numpy` required; `matplotlib` optional (`--heatmap`)

---

## 4. Quick Start

```bash
python3 skills/correlation-matrix-analyzer/scripts/analyze_correlations.py --portfolio holdings.csv --benchmark SPY --heatmap
   python3 skills/correlation-matrix-analyzer/scripts/analyze_correlations.py --symbols NVDA,AMD,MSFT,XOM,JNJ --weights 30,20,20,15,15
   python3 skills/correlation-matrix-analyzer/scripts/analyze_correlations.py --portfolio holdings.csv --candidate GLD
```

---

## 5. Workflow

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

---

## 6. Resources

**References:**

- `skills/correlation-matrix-analyzer/references/correlation_guide.md`
- `skills/correlation-matrix-analyzer/references/diversification_metrics.md`

**Scripts:**

- `skills/correlation-matrix-analyzer/scripts/_price_bars.py`
- `skills/correlation-matrix-analyzer/scripts/analyze_correlations.py`
- `skills/correlation-matrix-analyzer/scripts/correlation_core.py`
- `skills/correlation-matrix-analyzer/scripts/fmp_client.py`
- `skills/correlation-matrix-analyzer/scripts/report_utils.py`
