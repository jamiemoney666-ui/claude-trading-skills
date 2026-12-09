# Swing Trade Setup Scanner

Detects pullback, bull-flag, inside-day/NR7, tight-base and oversold-bounce setups, builds a
volume profile, and produces trade plans with entry, stop, 2R/3R targets, next resistance,
reward-to-risk and position size.

## Setup
```bash
export FMP_API_KEY=your_key
```

## Usage
```bash
python3 skills/swing-trade-setup-scanner/scripts/scan_swing_setups.py NVDA AMD META
python3 skills/swing-trade-setup-scanner/scripts/scan_swing_setups.py --universe-file leaders.txt --account 50000 --risk-pct 1
python3 skills/swing-trade-setup-scanner/scripts/scan_swing_setups.py --universe-file watchlist.txt --setups flag,pullback,base --min-quality 60
```
Setup filters: `pullback, flag, inside, nr7, base, oversold`.
Liquidity filters: `--min-price` (5), `--min-dollar-volume` (5M).
Outputs `reports/swing_setups_<timestamp>.json/.md`.

## Files
```
swing-trade-setup-scanner/
├── SKILL.md · README.md
├── references/setup_patterns.md · volume_profile_guide.md · risk_management.md
├── scripts/scan_swing_setups.py · swing_core.py · fmp_client.py · report_utils.py
└── scripts/tests/            (offline unit + fake-transport CLI tests; not packaged)
```

## Example prompts
- "Find swing setups among this week's momentum leaders, $30k account, 0.75% risk"
- "Is AMD at a good pullback entry? Where's the stop?"
- "Give me entry, stop and targets for a bull flag in X"

*Research tool, not investment advice.*
