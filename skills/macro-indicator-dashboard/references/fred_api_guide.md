# FRED API Guide

## Access

- Free key: https://fred.stlouisfed.org/docs/api/api_key.html (requires a free FRED account)
- Endpoint used: `https://api.stlouisfed.org/fred/series/observations?series_id=UNRATE&api_key=KEY&file_type=json&observation_start=2020-01-01`
- Limit: 120 requests per minute per key. `fred_client.py` paces at 0.6 s/request, retries 429/5xx with exponential backoff, and caches responses for 6 hours.
- Missing values are returned as `"."` and are dropped.

Other useful endpoints (not used by the scripts):
`/fred/series` (metadata: units, frequency, last updated), `/fred/series/search?search_text=...`,
`/fred/series/vintagedates` and `realtime_start/realtime_end` parameters (ALFRED vintages, for
"what was known at the time" analysis).

## Catalog used by the dashboard

| Series ID | Indicator | Freq | Transform | Notes |
|---|---|---|---|---|
| FEDFUNDS | Effective fed funds rate | M | level | Monthly average; DFF for daily |
| DGS2 / DGS10 | 2Y / 10Y Treasury yield | D | level | |
| T10Y2Y | 10Y − 2Y spread | D | level | Popular inversion signal |
| T10Y3M | 10Y − 3M spread | D | level | Fed research's preferred recession predictor |
| CPIAUCSL | CPI all items | M | YoY | Seasonally adjusted index |
| CPILFESL | Core CPI (ex food & energy) | M | YoY | |
| PCEPILFE | Core PCE price index | M | YoY | The Fed's 2% target is on headline PCE; core is its main gauge |
| PPIFIS | PPI final demand | M | YoY | |
| T5YIE | 5Y breakeven inflation | D | level | Market inflation expectations |
| PAYEMS | Nonfarm payrolls (thousands) | M | monthly change | Revised the following two months + annual benchmark |
| UNRATE | Unemployment rate | M | level | |
| ICSA | Initial jobless claims | W | level (4-wk avg for alerts) | Most timely labor data; noisy around holidays |
| SAHMREALTIME | Sahm rule (real-time) | M | level | ≥ 0.50 = triggered |
| A191RL1Q225SBEA | Real GDP growth, q/q SAAR | Q | level | Advance estimate ~1 month after quarter end |
| INDPRO | Industrial production | M | YoY | |
| RSAFS | Retail & food services sales | M | YoY | Nominal — compare with CPI |
| CFNAIMA3 | Chicago Fed National Activity Index, 3-mo avg | M | level | 0 = trend growth; < −0.70 historically signals recession onset |
| PERMIT | Building permits | M | YoY | Leading housing indicator |
| UMCSENT | UMich consumer sentiment | M | level | |
| BAMLH0A0HYM2 | ICE BofA US High Yield OAS | D | level | % points |
| NFCI | Chicago Fed financial conditions | W | level | > 0 = tighter than average |
| VIXCLS | VIX | D | level | |
| USREC | NBER recession indicator | M | level | Assigned with long delay; mostly historical context |

### Not on FRED (supply manually or from another source)
- **ISM Manufacturing / Services PMI** — removed from FRED in 2016. Use `--ism-pmi`.
- **Conference Board Leading Economic Index** — proprietary.
- **S&P Global PMIs** — proprietary.

Useful substitutes on FRED: regional Fed manufacturing surveys (e.g. Philadelphia Fed
`GACDFSA066MSFRBPHI`, Empire State `GACDINA066MSFRBNY`), CFNAI, durable goods `DGORDER`,
`NEWORDER` (core capital goods new orders).

## Transforms

- **YoY**: value ÷ value 365 days earlier − 1 (date-matched, works for any frequency).
- **Monthly change**: used for payroll levels (thousands of jobs).
- **Change_3m / change_12m**: latest transformed value minus the value ~92 / 365 days earlier.
- **Direction**: 3-month change versus a noise band of 2% of the 12-month average (min 0.05).

## Release timing (approximate)

| Data | Typical release |
|---|---|
| Jobless claims | Thursdays, previous week |
| Employment report (payrolls, unemployment) | First Friday of the month |
| CPI | ~10th-15th of the month |
| PPI | Around CPI week |
| Retail sales | ~mid-month |
| Industrial production | ~mid-month |
| PCE (Personal Income & Outlays) | Last week of the month |
| GDP | Advance ~4 weeks after quarter end, then two revisions |
| FOMC decisions | 8 scheduled meetings/year |

Government shutdowns or agency schedule changes can delay releases — check the release
calendar on FRED (`/fred/releases/dates`) if a series looks stale.

## Revisions

Payrolls, GDP, retail sales and PCE are routinely revised. The Sahm real-time series uses
data as first published. Treat month-to-month moves smaller than typical revisions
(e.g. ±50k payrolls) as noise.
