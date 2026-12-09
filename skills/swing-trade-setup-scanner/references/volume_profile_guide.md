# Volume Profile Guide

## What it is
A histogram of traded volume by **price** rather than by time. This skill builds it from daily
bars: each bar's volume is spread evenly across its high-low range, over the last 60 bars
(`--profile-lookback`), into 40 price bins. That is an approximation — exchange-grade profiles
use tick or intraday data — but it locates the important zones well enough for swing planning.

## Key levels
| Level | Definition | Use |
|---|---|---|
| **POC** (point of control) | Price bin with the most volume | Strongest magnet; acts as support from above, resistance from below |
| **Value area** (VAL-VAH) | Bins containing 70% of volume, expanded outward from the POC | Fair-value zone; price leaving it tends to trend, re-entering tends to rotate back to the POC |
| **HVN** (high-volume node) | Local peak > 1.3× average bin | Support/resistance; price slows and consolidates |
| **LVN** (low-volume node) | Local trough < 0.6× average bin | Price moves quickly through; good place for stops *beyond*, poor place for entries |

## How the scanner uses it
- **Targets:** HVNs and the VAH above entry are candidate resistance levels; the nearest one
  sets `next_resistance` and `rr_to_resistance`.
- **Context:** the setup notes report the POC and value area so you can see whether the entry is
  above value (strength) or inside it (rotation).

## Practical rules of thumb
1. Long setups entering **above the VAH** with the POC rising have the trend on their side.
2. A pullback that holds the **POC or an HVN** is higher-quality than one that slices through it.
3. Put stops **below an LVN** under the entry rather than inside an HVN, where price chops.
4. If the nearest HVN above the entry is less than 1.5R away, the trade probably isn't worth it.
5. Profiles of different lookbacks disagree; 60 bars suits swing trades, 120-250 bars suits position trades.

## Limitations
- Daily-bar distribution assumes uniform trading across the range — gaps and intraday spikes distort it.
- Volume profile is descriptive, not predictive; combine with trend and pattern.
