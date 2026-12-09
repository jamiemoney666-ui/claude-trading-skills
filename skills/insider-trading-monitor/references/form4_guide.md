# Form 4 Guide

## Who files
Officers, directors and beneficial owners of more than 10% of a class of registered equity
("Section 16 insiders"). Form 4 reports a change in ownership and is due within **two
business days** of the transaction (since 2002, Sarbanes-Oxley). Form 3 = initial
statement; Form 5 = annual catch-up for exempt/deferred items.

## Transaction codes (Form 4, Table I/II)

| Code | Meaning | Informative? |
|---|---|---|
| **P** | Open-market or private purchase | **Yes — strongest signal** |
| **S** | Open-market or private sale | Somewhat; mostly routine |
| A | Grant/award from the company | No (compensation) |
| M | Exercise/conversion of derivative (exempt) | Rarely — watch whether shares are kept or sold |
| X | Exercise of in-the-money/at-the-money derivative | Rarely |
| C | Conversion of derivative | No |
| F | Shares withheld to pay exercise price or tax | No |
| G | Gift | No |
| D | Disposition to the issuer | No (buybacks from insiders, forfeitures) |
| J | Other (explained in footnote) | Read the footnote |
| I | Discretionary transaction (benefit plan) | No |
| W | Acquired/disposed by will or laws of descent | No |
| K | Equity swap or similar | Occasionally (hedging) |

FMP's `transactionType` looks like `P-Purchase`, `S-Sale`, `M-Exempt`, `A-Award`, `F-InKind`, `G-Gift`;
the skill uses the first letter.

## Rule 10b5-1 plans
Pre-arranged trading plans give insiders an affirmative defense against insider-trading
claims. Since the SEC's 2023 amendments, Form 4 includes a checkbox indicating that a
transaction was made under a 10b5-1 plan, and plans adopted by officers/directors have a
cooling-off period (generally 90-120 days). **Planned sales carry little information.**
FMP rows do not expose the checkbox — open the filing (`url`) to check.

## Reading a filing quickly
1. Table I (non-derivative) shows common-stock trades; Table II shows options/RSUs.
2. Column 5 "Amount Owned Following" → compare with shares traded for conviction.
3. Column 6 D/I → Direct or Indirect (trusts, family, funds) ownership.
4. Footnotes → price ranges for multiple fills, plan disclosure, relationships.

## What to ignore
- Option exercises followed by same-day sales (cashless exercise) — compensation monetisation
- Tax-withholding (F) and grants (A)
- Small sales by directors around the same date each year
- Sales by 10% owners that are funds managing their own liquidity

## Late filings
Filings more than two business days after the transaction date are late; repeated late
filings are a governance flag (and FMP rows show both `transactionDate` and `filingDate`).
