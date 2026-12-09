# Correlation Matrix Analyzer

Portfolio correlation matrix, cluster detection, hidden-concentration warnings, risk
contributions, effective number of bets, diversification ratio and a 0-100 diversification score.

## Setup
```bash
export FMP_API_KEY=your_key
pip install numpy matplotlib     # matplotlib optional (--heatmap)
```

## Usage
```bash
# holdings.csv: symbol,shares  (or symbol,weight / symbol,value)
python3 skills/correlation-matrix-analyzer/scripts/analyze_correlations.py --portfolio holdings.csv --benchmark SPY --heatmap
python3 skills/correlation-matrix-analyzer/scripts/analyze_correlations.py --symbols NVDA,AMD,MSFT,XOM,JNJ --weights 30,20,20,15,15
python3 skills/correlation-matrix-analyzer/scripts/analyze_correlations.py --portfolio holdings.csv --candidate GLD      # what-if
python3 skills/correlation-matrix-analyzer/scripts/analyze_correlations.py --portfolio holdings.csv --lookback 126 --method spearman
```
Outputs `reports/correlation_<timestamp>.json/.md` and `reports/correlation_heatmap.png`.

## Files
```
correlation-matrix-analyzer/
├── SKILL.md · README.md
├── references/correlation_guide.md · diversification_metrics.md
├── scripts/analyze_correlations.py · correlation_core.py · fmp_client.py · report_utils.py
└── scripts/tests/            (offline unit + fake-transport CLI tests; not packaged)
```

## Example prompts
- "How diversified is my portfolio really?" (attach holdings)
- "Which of my stocks are basically the same bet?"
- "Would adding GLD or TLT reduce my risk more?"

*Research tool, not investment advice.*
