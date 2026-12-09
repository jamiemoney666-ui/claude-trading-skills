# Short Interest Analyzer

Short interest tracking and squeeze-potential scoring from FINRA's free consolidated short
interest data plus FMP float and price data.

## Setup
```bash
export FMP_API_KEY=your_key     # float + prices (2 calls/symbol)
# FINRA data needs no key
```

## Usage
```bash
python3 skills/short-interest-analyzer/scripts/analyze_short_interest.py GME CVNA BYND
python3 skills/short-interest-analyzer/scripts/analyze_short_interest.py --universe-file watchlist.txt --min-score 50 --cycles 24
python3 skills/short-interest-analyzer/scripts/finra_short_interest.py GME --cycles 12 --daily-volume-days 10
python3 skills/short-interest-analyzer/scripts/analyze_short_interest.py XYZ --csv finra_download.csv     # if api.finra.org is blocked
```

Outputs `reports/short_interest_<timestamp>.json/.md`.

## Files
```
short-interest-analyzer/
├── SKILL.md · README.md
├── references/short_interest_guide.md · squeeze_checklist.md
├── scripts/analyze_short_interest.py · finra_short_interest.py · fmp_client.py · report_utils.py
└── scripts/tests/            (offline unit + fake-transport CLI tests; not packaged)
```

## Example prompts
- "Which of my watchlist stocks are most heavily shorted?"
- "Is a short squeeze building in X?"
- "Have shorts been covering Y over the past three months?"

*Research tool, not investment advice.*
