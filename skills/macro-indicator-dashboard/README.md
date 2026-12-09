# Macro Indicator Dashboard

Automated US macro tracking from FRED: 24 indicators across rates, inflation, labor,
growth and financial conditions, with sparkline trends, threshold alerts, economic-cycle
phase detection, a recession-risk gauge and sector/risk-posture implications.

## Setup

```bash
export FRED_API_KEY=your_key    # free: https://fred.stlouisfed.org/docs/api/api_key.html
pip install matplotlib           # optional, only for --charts
```

## Quick start

```bash
python3 skills/macro-indicator-dashboard/scripts/generate_dashboard.py                         # full dashboard
python3 skills/macro-indicator-dashboard/scripts/generate_dashboard.py --refresh --charts      # force re-fetch + PNG chart grid
python3 skills/macro-indicator-dashboard/scripts/generate_dashboard.py --ism-pmi 48.7 --ism-pmi-prev 47.9
python3 skills/macro-indicator-dashboard/scripts/analyze_economic_cycle.py                     # cycle only
python3 skills/macro-indicator-dashboard/scripts/fetch_macro_data.py --list                    # indicator catalog
python3 skills/macro-indicator-dashboard/scripts/fetch_macro_data.py --series DGS30,MORTGAGE30US   # any FRED series
```

Outputs: `reports/macro_dashboard_<timestamp>.md/.json`, `reports/economic_cycle_<timestamp>.md/.json`,
`reports/macro_charts_<date>.png` (with `--charts`), and raw data in `data/macro_data_latest.json`.

## Indicator catalog

| Category | Series |
|---|---|
| Policy & Rates | FEDFUNDS, DGS2, DGS10, T10Y2Y, T10Y3M |
| Inflation | CPIAUCSL, CPILFESL, PCEPILFE, PPIFIS (YoY), T5YIE |
| Labor | PAYEMS (monthly change), UNRATE, ICSA, SAHMREALTIME |
| Growth | A191RL1Q225SBEA (real GDP), INDPRO, RSAFS, PERMIT (YoY), CFNAIMA3 |
| Sentiment & Financial | UMCSENT, BAMLH0A0HYM2, NFCI, VIXCLS, USREC |

ISM PMI is not distributed on FRED; supply it with `--ism-pmi` if you have it.

## Options

| Option | Default | Meaning |
|---|---|---|
| `--core` | off | Fetch the 14 core series only |
| `--series`, `--category` | — | Custom subset |
| `--start` | 6 years ago | Observation start |
| `--refresh` | off | Ignore saved data (otherwise reused for 24h) |
| `--thresholds` | `assets/alert_thresholds.json` | Alert rules |
| `--charts` | off | PNG chart grid (matplotlib) |
| `--data-dir`, `--output-dir`, `--cache-dir`, `--no-cache` | data/, reports/, .fred_cache/ | Paths |

## Files

```
macro-indicator-dashboard/
├── SKILL.md
├── README.md
├── references/
│   ├── fred_api_guide.md
│   ├── economic_cycle_indicators.md
│   ├── sector_cycle_mapping.md
│   └── interpretation_guide.md
├── scripts/
│   ├── fetch_macro_data.py
│   ├── analyze_economic_cycle.py
│   ├── generate_dashboard.py
│   ├── macro_core.py           # catalog, transforms, cycle scoring (testable offline)
│   ├── fred_client.py          # retry/backoff, pacing, cache
│   └── report_utils.py
├── assets/alert_thresholds.json
└── scripts/tests/            (offline unit + fake-transport CLI tests; not packaged)
```

## Example prompts

- "Run my weekly macro review"
- "Where are we in the economic cycle and what does it mean for sectors?"
- "How worried should I be about a recession right now?"
- "Is inflation still trending down?"

*Research tool, not investment advice.*
