---
layout: default
title: "Short Interest Analyzer"
grand_parent: English
parent: Skill Guides
nav_order: 61
lang_peer: /ja/skills/short-interest-analyzer/
permalink: /en/skills/short-interest-analyzer/
generated: true
---

# Short Interest Analyzer
{: .no_toc }

Track short interest and assess short-squeeze potential using FINRA consolidated short interest (free) plus FMP float and price data - SI % of float, days to cover, SI trend across reports, price/volume confirmation and a 0-100 squeeze score. Use when the user asks about short interest, heavily shorted stocks, short squeezes, days to cover, or whether shorts are covering.
{: .fs-6 .fw-300 }

<span class="badge badge-api">FMP Required</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/short-interest-analyzer.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/short-interest-analyzer){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

FMP does not publish short interest, so this skill pulls FINRA's twice-monthly consolidated
short interest (Rule 4560) directly from the FINRA Query API (public dataset, no key) and
combines it with FMP float and price/volume data.

| Script | Purpose |
|---|---|
| `scripts/analyze_short_interest.py` | Main analysis + squeeze score for one or many symbols |
| `scripts/finra_short_interest.py` | Raw FINRA history; optional daily Reg SHO short-volume ratio |

---

## 2. When to Use

- "How heavily shorted is X?" / "What's the days to cover on X?"
- "Find short squeeze candidates on my watchlist"
- "Are shorts covering in X?"
- Risk check before buying a stock with heavy short interest

---

## 3. Prerequisites

- FMP API key (`FMP_API_KEY`) for float + prices: 2 calls per symbol
- Internet access to `api.finra.org` (no key) and optionally `cdn.finra.org`

---

## 4. Quick Start

```bash
python3 skills/short-interest-analyzer/scripts/analyze_short_interest.py GME CVNA BYND
   python3 skills/short-interest-analyzer/scripts/analyze_short_interest.py --universe-file watchlist.txt --min-score 50
```

---

## 5. Workflow

1. **Run the analysis**
   ```bash
   python3 skills/short-interest-analyzer/scripts/analyze_short_interest.py GME CVNA BYND
   python3 skills/short-interest-analyzer/scripts/analyze_short_interest.py --universe-file watchlist.txt --min-score 50
   ```
   If the FINRA API is unreachable, download the file from FINRA's Equity Short Interest page
   and pass `--csv file.csv`.
2. **Optional daily context** — `python3 skills/short-interest-analyzer/scripts/finra_short_interest.py GME --daily-volume-days 10`
   (short *volume* ratio; read the caveats in the guide before using it).
3. **Interpret** with `references/short_interest_guide.md` (metrics, data timing, pitfalls) and
   `references/squeeze_checklist.md` (what turns high SI into an actual squeeze).
4. **Report**: table of scores, the situation label, 1-2 sentences per name on drivers, and the
   key caveat that high short interest is more often a bearish signal than a bullish one.

---

## 6. Resources

**References:**

- `skills/short-interest-analyzer/references/short_interest_guide.md`
- `skills/short-interest-analyzer/references/squeeze_checklist.md`

**Scripts:**

- `skills/short-interest-analyzer/scripts/_price_bars.py`
- `skills/short-interest-analyzer/scripts/analyze_short_interest.py`
- `skills/short-interest-analyzer/scripts/finra_short_interest.py`
- `skills/short-interest-analyzer/scripts/fmp_client.py`
- `skills/short-interest-analyzer/scripts/report_utils.py`
