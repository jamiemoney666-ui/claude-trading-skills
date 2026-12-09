# Insider Trading Monitor

Form 4 insider-transaction analysis with cluster detection and a role-weighted signal score.

## Setup
```bash
export FMP_API_KEY=your_key     # insider endpoints may require a paid FMP plan
```

## Usage
```bash
python3 skills/insider-trading-monitor/scripts/monitor_insiders.py NVDA PYPL                     # last 180 days
python3 skills/insider-trading-monitor/scripts/monitor_insiders.py --universe-file watchlist.txt --min-score 25
python3 skills/insider-trading-monitor/scripts/monitor_insiders.py --latest --pages 5 --days 30   # market-wide new clusters
python3 skills/insider-trading-monitor/scripts/monitor_insiders.py XYZ --cluster-window 14 --cluster-min 2
```
Outputs `reports/insider_monitor_<timestamp>.json/.md`.

## Files
```
insider-trading-monitor/
├── SKILL.md · README.md
├── references/form4_guide.md · insider_signal_framework.md
├── scripts/monitor_insiders.py · insider_core.py · fmp_client.py · report_utils.py
└── scripts/tests/            (offline unit + fake-transport CLI tests; not packaged)
```

## Example prompts
- "Are any insiders buying Intel?"
- "Show me cluster insider buying from the last two weeks"
- "Is the CEO selling her shares in X — is that a red flag?"

*Research tool, not investment advice.*
