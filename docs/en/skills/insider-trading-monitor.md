---
layout: default
title: "Insider Trading Monitor"
grand_parent: English
parent: Skill Guides
nav_order: 40
lang_peer: /ja/skills/insider-trading-monitor/
permalink: /en/skills/insider-trading-monitor/
generated: true
---

# Insider Trading Monitor
{: .no_toc }

Analyze SEC Form 4 insider transactions via FMP - open-market purchases and sales, cluster detection (several insiders buying or selling within weeks), role weighting (CEO/CFO vs directors vs 10% owners), size relative to holdings, and a -100..+100 insider signal score. Use when the user asks about insider buying/selling, Form 4 filings, insider clusters, or whether management is buying its own stock.
{: .fs-6 .fw-300 }

<span class="badge badge-api">FMP Required</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/insider-trading-monitor.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/insider-trading-monitor){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

Insiders buy for one main reason — they expect the price to rise — but sell for many
(taxes, diversification, planned 10b5-1 sales). This skill filters Form 4 filings down to
the informative transactions and highlights **cluster buying**, the most widely cited
insider signal. Complements the Institutional Flow Tracker (13F, quarterly, delayed) with
faster data: Form 4 is due within two business days of the trade.

| Script | Purpose |
|---|---|
| `scripts/monitor_insiders.py` | Per-symbol / watchlist analysis, or `--latest` market-wide scan |
| `scripts/insider_core.py` | Transaction classification, clusters, scoring (pure, tested) |

---

## 2. When to Use

- "Are insiders buying X?" / "Any insider selling at Y?"
- "Find cluster insider buying in the market this month" (`--latest`)
- Confirming a value or turnaround thesis; checking a squeeze or breakout candidate

---

## 3. Prerequisites

- FMP API key (`FMP_API_KEY`). Insider endpoints may need a paid FMP plan — on HTTP 402/403,
  tell the user; SEC EDGAR (https://www.sec.gov/cgi-bin/browse-edgar?type=4) is the free fallback.
- 1-2 calls per symbol (`--pages`).

---

## 4. Quick Start

```bash
python3 skills/insider-trading-monitor/scripts/monitor_insiders.py NVDA PYPL --days 180
   python3 skills/insider-trading-monitor/scripts/monitor_insiders.py --universe-file watchlist.txt --min-score 25
   python3 skills/insider-trading-monitor/scripts/monitor_insiders.py --latest --pages 5 --days 30 --min-score 40
```

---

## 5. Workflow

1. Run:
   ```bash
   python3 skills/insider-trading-monitor/scripts/monitor_insiders.py NVDA PYPL --days 180
   python3 skills/insider-trading-monitor/scripts/monitor_insiders.py --universe-file watchlist.txt --min-score 25
   python3 skills/insider-trading-monitor/scripts/monitor_insiders.py --latest --pages 5 --days 30 --min-score 40
   ```
2. Interpret with `references/form4_guide.md` (transaction codes, what to ignore) and
   `references/insider_signal_framework.md` (what makes a buy meaningful, scoring, research context).
3. Report: signal and score, the clusters (who, roles, dates, dollar size), the largest
   open-market purchases with % increase in holdings, and caveats on sales. Open the Form 4
   (`url` field) for any trade you highlight to check footnotes (10b5-1 plans, indirect ownership).

---

## 6. Resources

**References:**

- `skills/insider-trading-monitor/references/form4_guide.md`
- `skills/insider-trading-monitor/references/insider_signal_framework.md`

**Scripts:**

- `skills/insider-trading-monitor/scripts/_price_bars.py`
- `skills/insider-trading-monitor/scripts/fmp_client.py`
- `skills/insider-trading-monitor/scripts/insider_core.py`
- `skills/insider-trading-monitor/scripts/monitor_insiders.py`
- `skills/insider-trading-monitor/scripts/report_utils.py`
