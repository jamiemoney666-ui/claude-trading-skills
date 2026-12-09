---
name: macro-indicator-dashboard
description: Automated US macro dashboard from FRED - Fed funds, yield curve, CPI/PCE/PPI, payrolls, unemployment, claims, GDP, industrial production, credit spreads, sentiment - with trend sparklines, threshold alerts, economic-cycle phase detection (Early/Mid/Late/Recession), recession-risk gauge and sector/risk-posture implications. Use when the user asks about the macro environment, economic cycle, recession risk, Fed/inflation/jobs data, or wants a weekly/monthly macro review.
---

# Macro Indicator Dashboard

## Overview

Replaces manual macro data entry with automated pulls from FRED (St. Louis Fed — free,
120 requests/minute). Produces a dashboard grouped by Policy & Rates, Inflation, Labor,
Growth and Sentiment & Financial conditions, then classifies the business-cycle phase
with transparent, vote-based evidence and maps it to sector tendencies and risk posture.

| Script | Purpose |
|---|---|
| `scripts/fetch_macro_data.py` | Pull series from FRED → `data/macro_data_latest.json` (`--list` shows the catalog) |
| `scripts/analyze_economic_cycle.py` | Cycle phase, confidence, evidence table, recession-risk gauge |
| `scripts/generate_dashboard.py` | Everything: indicators + sparklines + alerts + cycle + implications (+ `--charts` PNG) |

## When to Use

- "What's the macro picture?" / "Weekly macro review"
- "Where are we in the economic cycle?" / "How likely is a recession?"
- "Is inflation coming down?" / "How's the labor market?"
- Input for sector rotation, risk management, or a portfolio rebalance

## Prerequisites

- FRED API key (free, instant): `export FRED_API_KEY=...` or `--fred-api-key`
- Python 3.9+, standard library only. `matplotlib` optional for `--charts`.
- No FMP key needed.

## Workflow

### 1. Generate the dashboard
```bash
python3 skills/macro-indicator-dashboard/scripts/generate_dashboard.py            # ~24 FRED calls, cached 6h; data reused for 24h
python3 skills/macro-indicator-dashboard/scripts/generate_dashboard.py --refresh --charts
```
**ISM PMI is not on FRED** (removed in 2016). If the user knows the latest ISM Manufacturing
PMI, pass it: `--ism-pmi 48.7 --ism-pmi-prev 47.9`. Otherwise the Chicago Fed National
Activity Index (CFNAIMA3) stands in for broad activity. You may web-search the latest ISM
print and pass it in.

### 2. Cycle only / specific data
```bash
python3 skills/macro-indicator-dashboard/scripts/analyze_economic_cycle.py
python3 skills/macro-indicator-dashboard/scripts/fetch_macro_data.py --series UNRATE,CPILFESL,T10Y3M
python3 skills/macro-indicator-dashboard/scripts/fetch_macro_data.py --category Inflation
```
Any FRED series ID works with `--series`; catalog series get proper transforms (YoY, monthly change).

### 3. Interpret
Read the references as needed:
- `references/fred_api_guide.md` — series IDs, transforms, release timing, revisions
- `references/economic_cycle_indicators.md` — leading/coincident/lagging, the scoring rules
- `references/sector_cycle_mapping.md` — sector tendencies by phase and their failure modes
- `references/interpretation_guide.md` — reading each indicator, common traps, report template

### 4. Report to the user
Lead with: phase + confidence, recession-risk gauge, active alerts. Then the 3-5 indicators
that drove the call (from the evidence table), what changed since the last review, sector
implications and risk posture. Flag Low confidence as a likely transition. Always note
that cycle calls are probabilistic, data is revised, and markets lead the economy.

## Customising alerts

Edit `assets/alert_thresholds.json` (or pass `--thresholds my.json`). Each rule:
`{"series": "BAMLH0A0HYM2", "metric": "change_3m", "op": ">", "value": 1.0, "severity": "warning", "message": "..."}`
with metric `value | change_prev | change_3m | change_12m | avg4`.

## Integration with other skills

- **Sector Analyst** — compare cycle-implied sectors with actual sector performance
- **Relative Strength Momentum Scanner** — `--sector-etfs` shows whether the market agrees with the cycle call
- **US Market Bubble Detector** — late cycle + bubble signals = strongest de-risking case
- **Portfolio Manager** — use posture (risk-on/neutral/defensive) for rebalancing
- **Stanley Druckenmiller Investment Advisor** — liquidity (Fed, curve, credit, NFCI) is the core of his macro framework

## Limitations

- US only. Monthly data arrives with 2-6 week lags; GDP quarterly with ~1 month lag and revisions.
- Phase scoring is a transparent heuristic, not a forecast model; regimes like 2022-24 (inverted curve without recession) break historical rules.
- Sector mappings are historical tendencies with many exceptions.
- Not investment advice.
