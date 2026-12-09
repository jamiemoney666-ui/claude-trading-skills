# Relative Strength Momentum Scanner

IBD-style RS Rating, sector-relative strength, momentum acceleration, Weinstein stage
analysis, Minervini trend template and volume-confirmed breakout detection — on the
FMP free tier.

## Setup

```bash
export FMP_API_KEY=your_key      # or pass --api-key to any script
python3 --version                # 3.9+; no pip installs needed
```

## Quick start

```bash

# 1. Profile one stock, ranked against ~100 large caps
python3 skills/relative-strength-momentum-scanner/scripts/calculate_rs_rating.py NVDA --reference-universe

# 2. Screen for leaders
python3 skills/relative-strength-momentum-scanner/scripts/screen_momentum_stocks.py --reference-universe --min-rs 80 --stage 2
python3 skills/relative-strength-momentum-scanner/scripts/screen_momentum_stocks.py --sector Technology --min-market-cap 2e9 --limit 80
python3 skills/relative-strength-momentum-scanner/scripts/screen_momentum_stocks.py --sector-etfs          # sector rotation

# 3. Breakouts on a watchlist
printf "NVDA\nAVGO\nANET\nPLTR\n" > watchlist.txt
python3 skills/relative-strength-momentum-scanner/scripts/detect_breakouts.py --universe-file watchlist.txt --only confirmed,near
```

Every script writes `reports/<name>_<timestamp>.json` and `.md`, and prints the Markdown.

## Common options

| Option | Scripts | Default |
|---|---|---|
| `--benchmark` | all | SPY |
| `--api-key` | all | `$FMP_API_KEY` |
| `--output-dir` | all | `reports/` |
| `--cache-dir` / `--no-cache` | all | `.fmp_cache/`, 12h TTL |
| `--verbose` | all | off (logs calls/retries) |
| `--min-rs`, `--stage`, `--top`, `--min-dollar-volume` | screen | 0, any, 25, 0 |
| `--vol-mult`, `--max-extension`, `--max-depth`, `--base-min/max` | breakouts | 1.4, 5, 35, 20/65 |

## API budget (free tier: 250 calls/day)

| Run | Calls (first run) |
|---|---|
| `calculate_rs_rating.py NVDA` | 2 |
| `... --reference-universe` | ~102 |
| `screen_momentum_stocks.py --reference-universe` | ~101 |
| `--sector X --limit 60` | ~62 |
| `--sector-etfs` | 12 |

Re-runs within 12 hours are served from the cache. Retries with exponential backoff
handle HTTP 429 rate-limit responses automatically.

## Files

```
relative-strength-momentum-scanner/
├── SKILL.md
├── README.md
├── references/
│   ├── rs_rating_methodology.md
│   ├── momentum_patterns.md
│   └── breakout_checklist.md
├── scripts/
│   ├── calculate_rs_rating.py
│   ├── screen_momentum_stocks.py
│   ├── detect_breakouts.py
│   ├── momentum_core.py        # pure calculations (testable offline)
│   ├── fmp_client.py           # shared client: retry/backoff, cache
│   └── report_utils.py         # shared output format
├── assets/reference_universe.json
└── scripts/tests/            (offline unit + fake-transport CLI tests; not packaged)
```

## Example prompts

- "Find Stage 2 tech stocks with RS Rating above 90"
- "What's the relative strength of AMD vs the Nasdaq?" (`--benchmark QQQ`)
- "Which sectors are leading right now?"
- "Is anything on my watchlist breaking out on volume?"
- "Are any of my holdings losing momentum?"

## Integration

Momentum + smart money: run the screen, then check the top names with the
Institutional Flow Tracker. Momentum + chart: confirm bases with the Technical Analyst.
Leading sectors: compare `--sector-etfs` with the Sector Analyst and the Macro Indicator
Dashboard's cycle phase.

## Tests

```bash
python3 -m pytest skills/relative-strength-momentum-scanner/scripts/tests -q
```

*Research tool, not investment advice.*
