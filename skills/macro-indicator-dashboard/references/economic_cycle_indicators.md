# Economic Cycle Indicators and Phase Scoring

## The four phases

| Phase | Growth | Labor | Inflation | Policy | Credit |
|---|---|---|---|---|---|
| **Early** | Rebounding from contraction, above-trend acceleration | Unemployment high but falling | Low/falling | Easy, rate cuts done or finishing | Spreads tightening from wide |
| **Mid** | Positive, moderate, stable | Steady job gains, low unemployment | Contained, near target | Neutral; on hold or gradual moves | Spreads tight, stable |
| **Late** | Slowing, below trend | Tight labor market, then claims start rising | Firm/rising | Restrictive, hiking or holding high | Spreads tight then widening; curve flat/inverted |
| **Recession** | Contracting | Job losses, unemployment rising fast | Falling | Easing aggressively | Spreads wide (stress) |

Mid cycle is historically the longest phase; recessions are the shortest.

## Leading, coincident, lagging

| Type | Indicators here | Use |
|---|---|---|
| Leading | Yield curve (T10Y3M, T10Y2Y), building permits, claims, credit spreads, NFCI, sentiment | Anticipate turns (months ahead) |
| Coincident | Payrolls, industrial production, CFNAI, retail sales, real GDP | Confirm the current state |
| Lagging | Unemployment rate level, core inflation, fed funds rate | Confirm a turn after the fact |

## Scoring rules in `macro_core.score_cycle`

Each available indicator adds points to one or more phases. The phase with the most points
wins. All readings and votes are listed in the report's evidence table.

| Indicator | Condition → votes |
|---|---|
| Yield curve (10Y-3M, fallback 10Y-2Y) | Inverted → Late 2, Recession 0.5 · Re-steepened after inversion in last 24m → Recession 1.5, Late 1, Early 0.5 · > 1.5pp → Early 2 · Otherwise → Mid 1.5, Early 0.5 |
| Sahm rule | ≥ 0.50 → Recession 3 · 0.30-0.50 → Late 1.5, Recession 0.5 · else → Mid 1, Early 0.5 |
| Unemployment | ≥ 0.5pp below 24m peak and falling → Early 2 · ≥ 0.5pp above 12m low → Recession 1.5, Late 1 · 0.3-0.5pp above → Late 1.5 · near low → Mid 1.5, Late 0.5 |
| Payrolls (3m avg) | < 0 → Recession 2.5 · 0-75k → Late 1.5, Recession 0.5 · 75-200k → Mid 1.5, Late 0.5 · > 200k → Early 1, Mid 1 |
| ISM PMI (if supplied) | < 45 → Recession 2.5 · 45-50 rising → Early 1.5 · 45-50 not rising → Late 1, Recession 1 · 50-55 → Mid · > 55 falling → Late 1.5 |
| CFNAI-MA3 (if no ISM) | < −0.70 → Recession 2.5 · < 0 improving → Early 1.5 · < 0 → Late 1.5, Recession 0.5 · ≥ 0 → Mid 1 (+ Early 1 if improving) |
| Core PCE (fallback core CPI) YoY | > 3% rising → Late 2 · > 3% easing → Late 1, Recession 0.5 · falling → Early 1, Recession 0.5 · contained → Mid 1, Early 0.5 |
| Fed funds 6m change | > +0.5pp → Late 1.5, Mid 0.5 · < −0.5pp → Recession 1, Early 1 · else → Mid 1 |
| HY spread | > 6% → Recession 2.5 · widened > 1pp in 6m → Late 1, Recession 1 · tightening from > 4% → Early 2 · < 3.5% → Mid 1, Late 0.5 · else Mid 1 |
| Claims 4wk avg vs 12m low | > +20% → Recession 2 · +10-20% → Late 1.5 · else Mid 1 |
| Real GDP | Two negative quarters → Recession 2 · one negative → Recession 1, Late 0.5 · > 3% after < 1.5% → Early 1.5 · > 1.5% → Mid 1 · else Late 1 |
| Building permits YoY | < −15% → Late 1, Recession 1 · > +10% → Early 1 |
| Consumer sentiment | < 60 and +5 in 6m → Early 1 · < 60 → Recession 0.5, Late 0.5 |

**Confidence:** High = winning share ≥ 45% and margin ≥ 3 pts; Medium = share ≥ 33% and margin ≥ 1.5; else Low.

**Recession-risk gauge (0-100):** weighted average of per-indicator risk readings from the curve (w2),
Sahm (w3), payrolls (w2), activity (w2), credit (w3), claims (w2). Above ~60 = elevated; above ~75 = high.

## Notes on specific signals

**Yield curve.** The 10Y-3M spread inverted before each US recession since the late 1960s,
with lead times of roughly 6-24 months, and is the measure favoured by New York Fed research.
The 2022-2024 inversion was the longest on record and was not followed by an NBER recession
within the usual window — a reminder that no single indicator is decisive. Historically the
recession often began *after* the curve re-steepened, which is why re-steepening still scores
toward Recession/Late.

**Sahm rule.** Triggers when the 3-month average unemployment rate rises 0.50pp above its
low of the prior 12 months. Claudia Sahm herself noted in 2024 that immigration-driven labor
supply growth could produce a false positive; it triggered in mid-2024 without a recession.

**CFNAI-MA3.** Below −0.70 has historically marked an increased likelihood that a recession
has begun; above +0.20 after a recession, an increased likelihood that one has ended.

**Credit spreads.** HY OAS above ~6% has coincided with stress episodes (2008, 2011, 2015-16,
2020). Rapid widening matters more than the level.

## Why the heuristic can be wrong

- Structural shifts (pandemic distortions, immigration swings, AI capex) break historical thresholds.
- Data revisions can flip a reading after the fact.
- Policy responses (fast cuts, fiscal support) can abort a late-cycle slide.
- Treat Low confidence as "transition" and combine both phases' playbooks.
