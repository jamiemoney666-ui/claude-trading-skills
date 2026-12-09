---
name: insider-trading-monitor
description: Analyze SEC Form 4 insider transactions via FMP - open-market purchases and sales, cluster detection (several insiders buying or selling within weeks), role weighting (CEO/CFO vs directors vs 10% owners), size relative to holdings, and a -100..+100 insider signal score. Use when the user asks about insider buying/selling, Form 4 filings, insider clusters, or whether management is buying its own stock.
---

# Insider Trading Monitor

## Overview
Insiders buy for one main reason — they expect the price to rise — but sell for many
(taxes, diversification, planned 10b5-1 sales). This skill filters Form 4 filings down to
the informative transactions and highlights **cluster buying**, the most widely cited
insider signal. Complements the Institutional Flow Tracker (13F, quarterly, delayed) with
faster data: Form 4 is due within two business days of the trade.

| Script | Purpose |
|---|---|
| `scripts/monitor_insiders.py` | Per-symbol / watchlist analysis, or `--latest` market-wide scan |
| `scripts/insider_core.py` | Transaction classification, clusters, scoring (pure, tested) |

## When to Use
- "Are insiders buying X?" / "Any insider selling at Y?"
- "Find cluster insider buying in the market this month" (`--latest`)
- Confirming a value or turnaround thesis; checking a squeeze or breakout candidate

## Prerequisites
- FMP API key (`FMP_API_KEY`). Insider endpoints may need a paid FMP plan — on HTTP 402/403,
  tell the user; SEC EDGAR (https://www.sec.gov/cgi-bin/browse-edgar?type=4) is the free fallback.
- 1-2 calls per symbol (`--pages`).

## Workflow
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

## Signals
| Signal | Meaning |
|---|---|
| STRONG_BUY_CLUSTER | ≥ 3 insiders bought within 30 days and score ≥ 50 |
| BULLISH | Open-market buying, score ≥ 25 |
| NEUTRAL | Mixed or minor activity |
| ROUTINE_SELLING | Sales by fewer than 3 insiders, no buys — usually uninformative |
| BROAD_SELLING / SELL_CLUSTER | Many insiders selling together — worth a look, weaker evidence than buys |

## Integration
- **Institutional Flow Tracker** — insiders + institutions accumulating = strongest ownership confirmation
- **Value Dividend Screener** — insider buying in a cheap stock supports the value case
- **Short Interest Analyzer** — insider cluster buying in a heavily shorted name is a potential squeeze catalyst
- **Relative Strength Momentum Scanner** — insider buys in stage 1 bases often precede stage 2 breakouts

## Limitations
- FMP data does not flag 10b5-1 plans; awards, exercises and tax withholdings are counted but not scored.
- Ownership data can mix direct and indirect holdings; % of holdings is approximate.
- Not investment advice.
