---
layout: default
title: "Swing Trade Setup Scanner"
grand_parent: English
parent: Skill Guides
nav_order: 74
lang_peer: /ja/skills/swing-trade-setup-scanner/
permalink: /en/skills/swing-trade-setup-scanner/
generated: true
---

# Swing Trade Setup Scanner
{: .no_toc }

Scan stocks for swing-trade setups (pullbacks to the 20 EMA/50 SMA, bull flags, inside day/NR7, tight-base breakouts, RSI(2) oversold bounces) with volume-profile levels (POC, value area, high/low-volume nodes) and full trade plans - entry, stop, 2R/3R targets, next resistance, reward-to-risk and position size. Use when the user wants swing trade ideas, entry/stop/target levels, a trade plan, or position sizing for a short-term trade.
{: .fs-6 .fw-300 }

<span class="badge badge-api">FMP Required</span>

[Download Skill Package (.skill)](https://github.com/tradermonty/claude-trading-skills/raw/main/skill-packages/swing-trade-setup-scanner.skill){: .btn .btn-primary .fs-5 .mb-4 .mb-md-0 .mr-2 }
[View Source on GitHub](https://github.com/tradermonty/claude-trading-skills/tree/main/skills/swing-trade-setup-scanner){: .btn .fs-5 .mb-4 .mb-md-0 }

<details open markdown="block">
  <summary>Table of Contents</summary>
  {: .text-delta }
- TOC
{:toc}
</details>

---

## 1. Overview

Turns a list of candidate stocks into concrete, risk-defined trade plans for holding
periods of a few days to a few weeks. Works best on a pre-filtered list of strong stocks
(e.g. RS ≥ 80 from the Relative Strength Momentum Scanner).

| Script | Purpose |
|---|---|
| `scripts/scan_swing_setups.py` | Detect setups, build volume profile, plan trades, size positions |
| `scripts/swing_core.py` | Indicators, pattern rules, volume profile, planning (pure, tested) |

---

## 2. When to Use

- "Give me swing trade setups on my watchlist"
- "Where would I enter / put my stop / take profit on X?"
- "How many shares should I buy with $50k risking 1%?"
- "Is X pulling back to support?"

---

## 3. Prerequisites

FMP API key (`FMP_API_KEY`); 1 call per symbol (cached 12h). Python 3.9+, standard library only.

---

## 4. Quick Start

```bash
python3 skills/swing-trade-setup-scanner/scripts/scan_swing_setups.py --universe-file leaders.txt --account 50000 --risk-pct 1
   python3 skills/swing-trade-setup-scanner/scripts/scan_swing_setups.py NVDA AMD --setups flag,pullback --min-quality 60
```

---

## 5. Workflow

1. **Build the candidate list** — ideally momentum leaders:
   `python3 skills/relative-strength-momentum-scanner/scripts/screen_momentum_stocks.py --reference-universe --min-rs 80 --stage 2`,
   save the symbols to `leaders.txt`.
2. **Scan**
   ```bash
   python3 skills/swing-trade-setup-scanner/scripts/scan_swing_setups.py --universe-file leaders.txt --account 50000 --risk-pct 1
   python3 skills/swing-trade-setup-scanner/scripts/scan_swing_setups.py NVDA AMD --setups flag,pullback --min-quality 60
   ```
3. **Interpret** with `references/setup_patterns.md` (rules and what invalidates each setup),
   `references/volume_profile_guide.md` (POC/VA/HVN/LVN as support/resistance) and
   `references/risk_management.md` (sizing, stops, exits, portfolio heat).
4. **Report**: best 3-5 plans in a table (entry, stop, risk %, targets, R:R to resistance, shares),
   one line on why each qualifies, and the market-condition caveat. Prefer quality ≥ 60 and
   R:R to resistance ≥ 2 (or "blue sky" above all-time/52-week highs).

---

## 6. Resources

**References:**

- `skills/swing-trade-setup-scanner/references/risk_management.md`
- `skills/swing-trade-setup-scanner/references/setup_patterns.md`
- `skills/swing-trade-setup-scanner/references/volume_profile_guide.md`

**Scripts:**

- `skills/swing-trade-setup-scanner/scripts/_price_bars.py`
- `skills/swing-trade-setup-scanner/scripts/fmp_client.py`
- `skills/swing-trade-setup-scanner/scripts/report_utils.py`
- `skills/swing-trade-setup-scanner/scripts/scan_swing_setups.py`
- `skills/swing-trade-setup-scanner/scripts/swing_core.py`
