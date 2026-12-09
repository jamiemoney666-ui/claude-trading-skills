---
layout: default
title: "Macro Indicator Dashboard"
grand_parent: English
parent: Skill Guides
nav_order: 44
lang_peer: /ja/skills/macro-indicator-dashboard/
permalink: /en/skills/macro-indicator-dashboard/
generated: true
---

# Macro Indicator Dashboard
{: .no_toc }

Automated US macro dashboard from FRED - Fed funds, yield curve, CPI/PCE/PPI, payrolls, unemployment, claims, GDP, industrial production, credit spreads, sentiment - with trend sparklines, threshold alerts, economic-cycle phase detection (Early/Mid/Late/Recession), recession-risk gauge and sector/risk-posture implications. Use when the user asks about the macro environment, economic cycle, recession risk, Fed/inflation/jobs data, or wants a weekly/monthly macro review.
{: .fs-6 .fw-300 }

<span class="badge badge-free">No API</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/macro-indicator-dashboard.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/macro-indicator-dashboard){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

Replaces manual macro data entry with automated pulls from FRED (St. Louis Fed — free,
120 requests/minute). Produces a dashboard grouped by Policy & Rates, Inflation, Labor,
Growth and Sentiment & Financial conditions, then classifies the business-cycle phase
with transparent, vote-based evidence and maps it to sector tendencies and risk posture.

| Script | Purpose |
|---|---|
| `scripts/fetch_macro_data.py` | Pull series from FRED → `data/macro_data_latest.json` (`--list` shows the catalog) |
| `scripts/analyze_economic_cycle.py` | Cycle phase, confidence, evidence table, recession-risk gauge |
| `scripts/generate_dashboard.py` | Everything: indicators + sparklines + alerts + cycle + implications (+ `--charts` PNG) |

---

## 2. When to Use

- "What's the macro picture?" / "Weekly macro review"
- "Where are we in the economic cycle?" / "How likely is a recession?"
- "Is inflation coming down?" / "How's the labor market?"
- Input for sector rotation, risk management, or a portfolio rebalance

---

## 3. Prerequisites

- FRED API key (free, instant): `export FRED_API_KEY=...` or `--fred-api-key`
- Python 3.9+, standard library only. `matplotlib` optional for `--charts`.
- No FMP key needed.

---

## 4. Quick Start

```bash
python3 skills/macro-indicator-dashboard/scripts/generate_dashboard.py            # ~24 FRED calls, cached 6h; data reused for 24h
python3 skills/macro-indicator-dashboard/scripts/generate_dashboard.py --refresh --charts
```

---

## 5. Workflow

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

---

## 6. Resources

**References:**

- `skills/macro-indicator-dashboard/references/economic_cycle_indicators.md`
- `skills/macro-indicator-dashboard/references/fred_api_guide.md`
- `skills/macro-indicator-dashboard/references/interpretation_guide.md`
- `skills/macro-indicator-dashboard/references/sector_cycle_mapping.md`

**Scripts:**

- `skills/macro-indicator-dashboard/scripts/analyze_economic_cycle.py`
- `skills/macro-indicator-dashboard/scripts/fetch_macro_data.py`
- `skills/macro-indicator-dashboard/scripts/fred_client.py`
- `skills/macro-indicator-dashboard/scripts/generate_dashboard.py`
- `skills/macro-indicator-dashboard/scripts/macro_core.py`
- `skills/macro-indicator-dashboard/scripts/report_utils.py`
