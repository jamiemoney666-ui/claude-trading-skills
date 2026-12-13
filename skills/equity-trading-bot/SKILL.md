---
name: equity-trading-bot
description: Run an automated long-only US equity trading bot on Alpaca that scans a stock universe for trend-plus-breakout setups, sizes each trade by account risk, and buys with bracket orders that carry a broker-held stop loss (and optional take-profit), then trails each stop up as the stock rises. Use when the user asks for a trading bot, auto-trading, automated stock buying with a stop loss, or a scan-and-buy routine. Defaults to a dry run on a paper account.
---

# Equity Trading Bot

## Overview

Run one pass of an automated scan-and-buy loop against an Alpaca account:

1. Read account equity, clock, open positions and open orders.
2. Fetch daily bars for the universe from Alpaca market data (free IEX feed by default).
3. Keep symbols that pass every rule: close > SMA50 > SMA200, close above the prior
   20-day high, volume ≥ 1.5× the 50-day average, price ≥ $10, average dollar volume
   ≥ $20M, and close no more than 20% above SMA50.
4. Rank passing symbols by 63-day momentum.
5. Set the stop at entry − 2×ATR(14), clamped to 2–8% below entry, and the
   take-profit at 3R (0 disables it).
6. Size by fixed-fractional risk (default 1% of equity per trade), capped by max
   position size (10%) and available buying power.
7. Build bracket orders (market entry + GTC stop-loss leg + optional take-profit leg),
   write JSON and Markdown reports, and submit only with `--execute`.

8. On every pass, trail the stop of each bot-placed position up to the highest close
   since entry − 3×ATR(14) (kept at least 2% below the last close). The stop only moves
   up, never down; `--no-trailing-stop` turns this off.

The stop loss lives at the broker, so it stays in force when the script is not running.

## When to Use

- The user wants a bot that scans the market and buys stocks automatically.
- The user wants every automated entry protected by a stop loss.
- The user wants a repeatable daily scan-and-buy routine on a paper account.

Do not use it for shorting, options, crypto or intraday scalping.

## Prerequisites

- Alpaca account (free paper account at https://alpaca.markets/).
- `ALPACA_API_KEY`, `ALPACA_SECRET_KEY`; `ALPACA_PAPER` defaults to `true`.
- Python 3.9+ standard library only (no installs).

## Workflow

### Step 1: Dry run on paper

```bash
python3 skills/equity-trading-bot/scripts/trading_bot.py --output-dir reports/
```

Show the user the orders table: symbol, shares, estimated entry, stop, take-profit
and risk in dollars. Explain why each candidate qualified.

### Step 2: Tune parameters with the user

Useful flags: `--symbols AAPL,MSFT,...` or `--universe-file`, `--risk-pct`,
`--max-position-pct`, `--max-open-positions`, `--max-new-positions`,
`--atr-stop-multiple`, `--max-stop-pct`, `--reward-risk`, `--daily-loss-limit-pct`,
`--trail-atr-multiple`, `--no-trailing-stop`. Suggest `--reward-risk 0` to users who
want the trailing stop alone to decide exits (no fixed profit target).
Read `references/strategy_and_risk.md` before recommending changes.

### Step 3: Execute on paper

One pass:

```bash
python3 skills/equity-trading-bot/scripts/trading_bot.py --execute --output-dir reports/
```

Execution requires the market to be open (override with `--allow-closed`; the market
order then fills at the next open, with gap risk).

### Step 3b: Keep it running (always-on mode)

```bash
python3 skills/equity-trading-bot/scripts/trading_bot.py --loop --execute --output-dir reports/
```

`--loop` polls the Alpaca market clock and runs one pass per trading day,
`--minutes-before-close` (default 20) minutes before the close, so the daily bar's
volume is nearly complete. It handles weekends, holidays and early closes, records the
last session in `reports/.equity_trading_bot_state.json` so a restart the same day does
not trade twice, and retries after network errors. Ctrl+C stops it; open orders and
their stop losses stay active at Alpaca. Keep the process running with `nohup`, `tmux`,
a launchd agent or a systemd service on a machine that stays on.

### Step 3c: Run on GitHub Actions (computer can be off)

Use `assets/github-actions-trading-bot.yml` to trade from GitHub's servers on a schedule.
Set it up only in a **private** repository: Actions logs and artifacts of a public repo
are visible to others, and a fork of a public repo cannot be made private.

1. Create a private repository with `trading_bot.py` at its root and the template saved
   as `.github/workflows/trading-bot.yml`.
2. Have the user add `ALPACA_API_KEY` and `ALPACA_SECRET_KEY` under Settings → Secrets and
   variables → Actions. Never ask for key values in chat.
3. Optionally set the repository variable `TRADING_MODE` (`paper` by default, `live` for
   real money with live keys).
4. Trigger "Run workflow" once to confirm it connects.

The workflow runs three times each weekday. `--only-near-close 150` makes each run a no-op
unless the market is open and closes within 150 minutes, which covers standard time,
daylight saving time and early closes. The bot places buys at most once per trading day;
later runs only raise trailing stops. Positions are rediscovered from Alpaca orders
(client order IDs starting `etb-`), so no state is kept between runs. `--summary-only`
keeps balances and symbols out of the logs; full reports are saved as run artifacts.
GitHub can delay or occasionally skip scheduled runs, so a day's buying pass may be missed;
broker-held stops and targets are unaffected.

: Live trading (only on explicit user request)

Live trading needs all three: live keys with `ALPACA_PAPER=false`, `--live`, and
`--confirm-live "I UNDERSTAND"`. Never add these flags on the user's behalf.
Recommend at least several weeks of paper results first.

## Safety Rails

- Dry run by default; paper by default.
- Daily-loss kill switch (default −3% versus the previous close's equity) blocks new entries.
- Max open positions (8) and max new positions per run (3).
- Skips symbols already held or with an open buy order.
- Refuses blocked accounts and invalid risk settings (`--risk-pct` must be in (0, 5]).
- Trailing stops still run when new buys are halted, because raising a stop only lowers risk.
- Trailing touches only bracket orders this bot placed (tracked in
  `reports/.equity_trading_bot_positions.json`), never the user's own orders. If a stop
  update is refused, the previous stop stays in place.
- Exit code 1 if any order submission fails.

## Output Format

`reports/equity_trading_bot_run_<YYYY-MM-DD_HHMMSS>.json` and `.md`, with account
state, halt reason (if any), placed or planned orders with the full order payloads,
stop changes made by the trailing stop, ranked candidates, and rejected symbols with
reasons.

## Offline Testing

Pass `--bars-json file.json` (`{"SYM": [{"t","o","h","l","c","v"}, ...]}`) to use local
bars instead of Alpaca market data. Account calls still need Alpaca keys.

## Resources

- `scripts/trading_bot.py`: the bot (scan, size, order, report).
- `assets/github-actions-trading-bot.yml`: scheduled workflow for a private repository.
- `references/strategy_and_risk.md`: rule rationale, stop logic, tuning guidance, known limitations.
