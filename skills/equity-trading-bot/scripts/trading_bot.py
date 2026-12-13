#!/usr/bin/env python3
"""Equity Trading Bot: scan US stocks, buy breakouts, protect every entry with a stop loss.

One run = one pass:
  1. Read the Alpaca account, clock, open positions and open orders.
  2. Fetch daily bars for the universe (Alpaca market data, or an offline --bars-json file).
  3. Score each symbol with a long-only trend + breakout rule set.
  4. Size each candidate by fixed-fractional risk (entry - stop) with position caps.
  5. Build bracket orders (market entry + stop-loss leg + optional take-profit leg).
  6. Write a JSON + Markdown report; submit orders ONLY with --execute.

Safety defaults:
  * Dry run unless --execute is passed.
  * Paper trading unless ALPACA_PAPER=false AND --live AND --confirm-live "I UNDERSTAND".
  * Every order carries a stop-loss leg held at the broker (GTC), so the stop
    survives if this script stops running.
  * Daily-loss kill switch, max open positions, max new positions per run,
    max position size and buying-power checks.

Environment:
  ALPACA_API_KEY, ALPACA_SECRET_KEY, ALPACA_PAPER (default "true")

Run one pass, or pass --loop to keep it running: it then trades once per trading
day, --minutes-before-close (default 20) minutes before the close.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

REQUEST_TIMEOUT_SECONDS = 30
PAPER_TRADING_URL = "https://paper-api.alpaca.markets"
LIVE_TRADING_URL = "https://api.alpaca.markets"
DATA_URL = "https://data.alpaca.markets"
LIVE_CONFIRMATION_PHRASE = "I UNDERSTAND"
CLIENT_ORDER_PREFIX = "etb-"

# Liquid large caps across sectors. Override with --symbols or --universe-file.
DEFAULT_UNIVERSE = [
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "AVGO", "TSLA", "AMD", "ORCL",
    "CRM", "ADBE", "NFLX", "INTC", "QCOM", "TXN", "AMAT", "MU", "NOW", "PANW",
    "JPM", "BAC", "WFC", "GS", "MS", "V", "MA", "AXP", "BLK", "SCHW",
    "UNH", "LLY", "JNJ", "ABBV", "MRK", "PFE", "TMO", "ABT", "ISRG", "VRTX",
    "XOM", "CVX", "COP", "SLB", "CAT", "DE", "GE", "HON", "UNP", "RTX",
    "COST", "WMT", "HD", "LOW", "MCD", "NKE", "SBUX", "PG", "KO", "PEP",
]  # fmt: skip


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------


@dataclass
class BotConfig:
    # Strategy
    breakout_lookback: int = 20
    fast_sma: int = 50
    slow_sma: int = 200
    atr_period: int = 14
    volume_avg_period: int = 50
    min_volume_ratio: float = 1.5
    max_extension_pct: float = 20.0  # max % above fast SMA (avoid chasing)
    min_price: float = 10.0
    min_avg_dollar_volume: float = 20_000_000.0
    momentum_period: int = 63  # ranking: ~3-month rate of change
    # Stop / target
    atr_stop_multiple: float = 2.0
    max_stop_pct: float = 8.0  # stop never further than this % below entry
    min_stop_pct: float = 2.0  # stop never closer than this % below entry
    reward_risk: float = 3.0  # take-profit at N x risk; 0 disables take-profit
    trailing_stop: bool = True  # ratchet bot-placed stops up as price rises
    trail_atr_multiple: float = 3.0  # trail distance below the highest close since entry
    # Risk / portfolio
    risk_per_trade_pct: float = 1.0
    max_position_pct: float = 10.0
    max_open_positions: int = 8
    max_new_positions: int = 3
    daily_loss_limit_pct: float = 3.0

    @property
    def min_bars(self) -> int:
        return (
            max(self.slow_sma, self.volume_avg_period, self.momentum_period, self.breakout_lookback)
            + 1
        )


class BotError(Exception):
    """Raised for configuration or broker errors that should stop the run."""


# ---------------------------------------------------------------------------
# Indicators (pure functions over oldest->newest lists)
# ---------------------------------------------------------------------------


def sma(values: list[float], period: int) -> float | None:
    if period <= 0 or len(values) < period:
        return None
    return sum(values[-period:]) / period


def atr(bars: list[dict], period: int) -> float | None:
    """Wilder's Average True Range."""
    if len(bars) < period + 1:
        return None
    trs = []
    for prev, cur in zip(bars[:-1], bars[1:]):
        trs.append(max(cur["h"] - cur["l"], abs(cur["h"] - prev["c"]), abs(cur["l"] - prev["c"])))
    value = sum(trs[:period]) / period
    for tr in trs[period:]:
        value = (value * (period - 1) + tr) / period
    return value


# ---------------------------------------------------------------------------
# Signal evaluation
# ---------------------------------------------------------------------------


@dataclass
class Signal:
    symbol: str
    passed: bool
    reasons: list[str] = field(default_factory=list)
    close: float | None = None
    stop: float | None = None
    take_profit: float | None = None
    atr: float | None = None
    momentum_pct: float | None = None
    volume_ratio: float | None = None


def compute_stop(entry: float, atr_value: float, cfg: BotConfig) -> float:
    """ATR stop clamped between min_stop_pct and max_stop_pct below entry."""
    atr_stop = entry - cfg.atr_stop_multiple * atr_value
    widest = entry * (1 - cfg.max_stop_pct / 100)
    tightest = entry * (1 - cfg.min_stop_pct / 100)
    return round(min(max(atr_stop, widest), tightest), 2)


def compute_trailing_stop(
    bars: list[dict], entry_date: str, current_stop: float, cfg: BotConfig
) -> float | None:
    """Return a raised stop, or None if the stop should stay where it is.

    New stop = highest close since entry - trail_atr_multiple x ATR, kept at least
    min_stop_pct below the last close. The stop only ever moves up.
    """
    since_entry = [b for b in bars if str(b.get("t", ""))[:10] >= entry_date]
    atr_value = atr(bars, cfg.atr_period)
    if not since_entry or not atr_value:
        return None
    highest = max(b["c"] for b in since_entry)
    candidate = highest - cfg.trail_atr_multiple * atr_value
    candidate = round(min(candidate, bars[-1]["c"] * (1 - cfg.min_stop_pct / 100)), 2)
    return candidate if candidate >= current_stop + 0.01 else None


def evaluate_symbol(symbol: str, bars: list[dict], cfg: BotConfig) -> Signal:
    sig = Signal(symbol=symbol, passed=False)
    if len(bars) < cfg.min_bars:
        sig.reasons.append(f"insufficient history ({len(bars)} < {cfg.min_bars} bars)")
        return sig

    closes = [b["c"] for b in bars]
    volumes = [b["v"] for b in bars]
    last = bars[-1]
    close = last["c"]
    sig.close = close

    fast = sma(closes, cfg.fast_sma)
    slow = sma(closes, cfg.slow_sma)
    avg_vol = sma(volumes[:-1], cfg.volume_avg_period)
    atr_value = atr(bars, cfg.atr_period)
    prior_high = max(b["h"] for b in bars[-cfg.breakout_lookback - 1 : -1])
    past_close = closes[-cfg.momentum_period - 1]

    sig.atr = round(atr_value, 4) if atr_value else None
    sig.momentum_pct = round((close / past_close - 1) * 100, 2) if past_close else None
    sig.volume_ratio = round(last["v"] / avg_vol, 2) if avg_vol else None

    checks = [
        (close >= cfg.min_price, f"price {close:.2f} < min {cfg.min_price}"),
        (
            avg_vol is not None and avg_vol * close >= cfg.min_avg_dollar_volume,
            "average dollar volume below minimum",
        ),
        (
            fast is not None and slow is not None and close > fast > slow,
            "trend filter failed (need close > SMA50 > SMA200)",
        ),
        (
            close > prior_high,
            f"no breakout (close {close:.2f} <= {cfg.breakout_lookback}-day high {prior_high:.2f})",
        ),
        (
            sig.volume_ratio is not None and sig.volume_ratio >= cfg.min_volume_ratio,
            f"volume ratio {sig.volume_ratio} < {cfg.min_volume_ratio}",
        ),
        (
            fast is not None and (close / fast - 1) * 100 <= cfg.max_extension_pct,
            f"over-extended (> {cfg.max_extension_pct}% above SMA{cfg.fast_sma})",
        ),
        (atr_value is not None and atr_value > 0, "ATR unavailable"),
    ]
    for ok, reason in checks:
        if not ok:
            sig.reasons.append(reason)
    if sig.reasons:
        return sig

    sig.passed = True
    sig.stop = compute_stop(close, atr_value, cfg)
    if cfg.reward_risk > 0:
        sig.take_profit = round(close + cfg.reward_risk * (close - sig.stop), 2)
    sig.reasons.append("trend + breakout + volume confirmed")
    return sig


# ---------------------------------------------------------------------------
# Sizing and orders
# ---------------------------------------------------------------------------


def size_position(
    equity: float, entry: float, stop: float, cash_available: float, cfg: BotConfig
) -> tuple[int, str]:
    """Return (shares, limiting_factor). Whole shares only (bracket orders need them)."""
    risk_per_share = entry - stop
    if risk_per_share <= 0 or entry <= 0:
        return 0, "invalid stop"
    by_risk = math.floor(equity * cfg.risk_per_trade_pct / 100 / risk_per_share)
    by_position = math.floor(equity * cfg.max_position_pct / 100 / entry)
    by_cash = math.floor(max(cash_available, 0) / entry)
    limits = [("risk", by_risk), ("max_position_pct", by_position), ("buying_power", by_cash)]
    factor, shares = min(limits, key=lambda item: item[1])
    return max(shares, 0), factor


def build_order(symbol: str, shares: int, stop: float, take_profit: float | None) -> dict:
    order = {
        "symbol": symbol,
        "qty": str(shares),
        "side": "buy",
        "type": "market",
        "time_in_force": "gtc",
        "stop_loss": {"stop_price": f"{stop:.2f}"},
        "client_order_id": f"{CLIENT_ORDER_PREFIX}{symbol}-{datetime.now(timezone.utc):%Y%m%d%H%M%S}",
    }
    if take_profit:
        order["order_class"] = "bracket"
        order["take_profit"] = {"limit_price": f"{take_profit:.2f}"}
    else:
        order["order_class"] = "oto"
    return order


# ---------------------------------------------------------------------------
# Alpaca client (stdlib only)
# ---------------------------------------------------------------------------


class AlpacaClient:
    def __init__(self, api_key: str, secret_key: str, paper: bool = True):
        self.trading_url = PAPER_TRADING_URL if paper else LIVE_TRADING_URL
        self.paper = paper
        self._headers = {
            "APCA-API-KEY-ID": api_key,
            "APCA-API-SECRET-KEY": secret_key,
            "Accept": "application/json",
        }

    def _request(self, method: str, url: str, body: dict | None = None):
        data = json.dumps(body).encode() if body is not None else None
        headers = dict(self._headers)
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
                return json.loads(resp.read().decode() or "null")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")[:300]
            raise BotError(
                f"Alpaca {method} {urllib.parse.urlparse(url).path} -> HTTP {exc.code}: {detail}"
            ) from exc
        except urllib.error.URLError as exc:
            raise BotError(f"Alpaca request failed: {exc.reason}") from exc

    def get_account(self) -> dict:
        return self._request("GET", f"{self.trading_url}/v2/account")

    def get_clock(self) -> dict:
        return self._request("GET", f"{self.trading_url}/v2/clock")

    def get_positions(self) -> list[dict]:
        return self._request("GET", f"{self.trading_url}/v2/positions")

    def get_open_orders(self) -> list[dict]:
        return self._request("GET", f"{self.trading_url}/v2/orders?status=open&limit=500")

    def submit_order(self, order: dict) -> dict:
        return self._request("POST", f"{self.trading_url}/v2/orders", order)

    def get_bot_orders(self, days: int = 400) -> list[dict]:
        """Recent entry orders this bot placed (newest first, up to 500), with nested legs."""
        params = {
            "status": "all",
            "nested": "true",
            "limit": "500",
            "direction": "desc",
            "after": (datetime.now(timezone.utc) - timedelta(days=days)).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            ),
        }
        orders = self._request(
            "GET", f"{self.trading_url}/v2/orders?{urllib.parse.urlencode(params)}"
        )
        return [
            o
            for o in orders or []
            if str(o.get("client_order_id", "")).startswith(CLIENT_ORDER_PREFIX)
        ]

    def get_order(self, order_id: str, nested: bool = False) -> dict:
        query = "?nested=true" if nested else ""
        return self._request(
            "GET", f"{self.trading_url}/v2/orders/{urllib.parse.quote(order_id)}{query}"
        )

    def replace_order(self, order_id: str, changes: dict) -> dict:
        return self._request(
            "PATCH", f"{self.trading_url}/v2/orders/{urllib.parse.quote(order_id)}", changes
        )

    def get_daily_bars(
        self, symbols: list[str], days: int, feed: str = "iex"
    ) -> dict[str, list[dict]]:
        start = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
        out: dict[str, list[dict]] = {s: [] for s in symbols}
        for i in range(0, len(symbols), 100):
            chunk = symbols[i : i + 100]
            token = None
            while True:
                params = {
                    "symbols": ",".join(chunk),
                    "timeframe": "1Day",
                    "start": start,
                    "limit": "10000",
                    "adjustment": "split",
                    "feed": feed,
                }
                if token:
                    params["page_token"] = token
                payload = self._request(
                    "GET", f"{DATA_URL}/v2/stocks/bars?{urllib.parse.urlencode(params)}"
                )
                for sym, bars in (payload.get("bars") or {}).items():
                    out.setdefault(sym, []).extend(bars)
                token = payload.get("next_page_token")
                if not token:
                    break
        return out


# ---------------------------------------------------------------------------
# Bot pass
# ---------------------------------------------------------------------------


DEAD_ORDER_STATUSES = {"canceled", "expired", "rejected", "done_for_day"}
CLOSED_STOP_STATUSES = DEAD_ORDER_STATUSES | {"filled"}


def load_managed(path: Path | None) -> dict:
    if path is None:
        return {}
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_managed(path: Path | None, managed: dict) -> None:
    if path is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(managed, indent=2, sort_keys=True))
    os.replace(tmp, path)


def _current_stop_order(client, order_id: str) -> dict:
    """Follow Alpaca's replaced_by chain to the live version of a stop order."""
    order = client.get_order(order_id)
    for _ in range(20):
        if order.get("status") != "replaced" or not order.get("replaced_by"):
            break
        order = client.get_order(order["replaced_by"])
    return order


def trail_stops(client, managed: dict, bars_by_symbol: dict, cfg: BotConfig, execute: bool):
    """Raise the stop-loss leg of each bot-placed bracket. Mutates managed; returns actions."""
    actions = []
    for symbol in sorted(managed):
        rec = managed[symbol]
        try:
            if not rec.get("stop_order_id"):
                parent = client.get_order(rec["order_id"], nested=True)
                if parent.get("status") in DEAD_ORDER_STATUSES:
                    del managed[symbol]
                    actions.append({"symbol": symbol, "status": "entry_not_filled"})
                    continue
                if parent.get("status") != "filled":
                    continue  # entry still working; check again next pass
                leg = next(
                    (
                        leg
                        for leg in parent.get("legs") or []
                        if leg.get("side") == "sell" and leg.get("type") in ("stop", "stop_limit")
                    ),
                    None,
                )
                if leg is None:
                    actions.append(
                        {"symbol": symbol, "status": "warning", "note": "no stop-loss leg found"}
                    )
                    continue
                rec["stop_order_id"] = leg["id"]
                rec["entry_date"] = str(parent.get("filled_at") or "")[:10]
                rec["entry_price"] = float(parent.get("filled_avg_price") or 0)

            stop_order = _current_stop_order(client, rec["stop_order_id"])
            rec["stop_order_id"] = stop_order["id"]
            if stop_order.get("status") in CLOSED_STOP_STATUSES:
                del managed[symbol]
                actions.append({"symbol": symbol, "status": "closed"})
                continue

            old_stop = float(stop_order["stop_price"])
            new_stop = compute_trailing_stop(
                bars_by_symbol.get(symbol, []), rec.get("entry_date", ""), old_stop, cfg
            )
            if new_stop is None:
                continue
            action = {"symbol": symbol, "old_stop": old_stop, "new_stop": new_stop}
            if not execute:
                action["status"] = "planned"
            else:
                try:
                    resp = client.replace_order(stop_order["id"], {"stop_price": f"{new_stop:.2f}"})
                    rec["stop_order_id"] = resp.get("id") or stop_order["id"]
                    action["status"] = "updated"
                except BotError as exc:
                    action["status"] = "failed"
                    action["error"] = str(exc)
            actions.append(action)
        except (BotError, KeyError, ValueError, TypeError) as exc:
            actions.append({"symbol": symbol, "status": "warning", "note": str(exc)})
    return actions


def run_bot(
    client,
    universe: list[str],
    cfg: BotConfig,
    execute: bool = False,
    bars_by_symbol: dict[str, list[dict]] | None = None,
    require_market_open: bool = True,
    managed_path: Path | None = None,
) -> dict:
    account = client.get_account()
    if account.get("trading_blocked") or account.get("account_blocked"):
        raise BotError("Alpaca account is blocked from trading")
    equity = float(account["equity"])
    last_equity = float(account.get("last_equity") or equity)
    buying_power = float(account.get("buying_power") or account.get("cash") or 0)

    # Stocks only: crypto positions and orders (24/7 coins) are managed elsewhere.
    positions = [p for p in client.get_positions() if p.get("asset_class") != "crypto"]
    open_orders = [o for o in client.get_open_orders() if o.get("asset_class") != "crypto"]
    held = {p["symbol"] for p in positions}
    pending = {o["symbol"] for o in open_orders if o.get("side") == "buy"}
    clock = client.get_clock()

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "mode": "execute" if execute else "dry_run",
        "paper": getattr(client, "paper", True),
        "account": {"equity": equity, "last_equity": last_equity, "buying_power": buying_power},
        "market_open": bool(clock.get("is_open")),
        "open_positions": sorted(held),
        "config": asdict(cfg),
        "halted": None,
        "trailing": [],
        "candidates": [],
        "orders": [],
        "rejected": [],
    }

    # Trail stops first: raising a stop only reduces risk, so it runs even when new buys are halted.
    managed = load_managed(managed_path)
    # Rebuild bot positions from the broker too, so a server with no saved state still trails them.
    bot_orders = client.get_bot_orders() if hasattr(client, "get_bot_orders") else []
    for parent in bot_orders:
        sym = parent.get("symbol")
        if parent.get("status") == "filled" and sym in held and sym not in managed:
            managed[sym] = {"order_id": parent["id"]}
    today = datetime.now(timezone.utc).date().isoformat()
    bought_today = any(
        str(o.get("submitted_at", ""))[:10] == today and o.get("status") != "rejected"
        for o in bot_orders
    )
    if cfg.trailing_stop and managed:
        if bars_by_symbol is not None:
            trail_bars = bars_by_symbol
        else:
            trail_bars = client.get_daily_bars(sorted(managed), days=120)
        report["trailing"] = trail_stops(client, managed, trail_bars, cfg, execute)
        if execute:
            save_managed(managed_path, managed)

    daily_pnl_pct = (equity / last_equity - 1) * 100 if last_equity else 0.0
    report["account"]["daily_pnl_pct"] = round(daily_pnl_pct, 2)
    if daily_pnl_pct <= -cfg.daily_loss_limit_pct:
        report["halted"] = (
            f"daily loss {daily_pnl_pct:.2f}% hit kill switch (-{cfg.daily_loss_limit_pct}%)"
        )
        return report
    slots = min(cfg.max_new_positions, cfg.max_open_positions - len(held | pending))
    if slots <= 0:
        report["halted"] = (
            f"max open positions reached ({len(held | pending)}/{cfg.max_open_positions})"
        )
        return report
    if execute and require_market_open and not clock.get("is_open"):
        report["halted"] = "market is closed; rerun during regular hours or pass --allow-closed"
        return report
    if execute and bought_today:
        report["halted"] = "already placed buy orders today; next buying pass is tomorrow"
        return report

    scan = [s for s in universe if s not in held and s not in pending]
    if bars_by_symbol is None:
        bars_by_symbol = client.get_daily_bars(scan, days=int(cfg.min_bars * 1.6) + 30)

    signals = [evaluate_symbol(s, bars_by_symbol.get(s, []), cfg) for s in scan]
    passed = sorted(
        (s for s in signals if s.passed), key=lambda s: s.momentum_pct or 0, reverse=True
    )
    report["candidates"] = [asdict(s) for s in passed]
    report["rejected"] = [
        {"symbol": s.symbol, "reasons": s.reasons} for s in signals if not s.passed
    ]

    cash_left = buying_power
    for sig in passed:
        if len(report["orders"]) >= slots:
            break
        shares, factor = size_position(equity, sig.close, sig.stop, cash_left, cfg)
        if shares < 1:
            report["rejected"].append(
                {"symbol": sig.symbol, "reasons": [f"0 shares after sizing ({factor})"]}
            )
            continue
        order = build_order(sig.symbol, shares, sig.stop, sig.take_profit)
        entry = {
            "symbol": sig.symbol,
            "shares": shares,
            "est_entry": sig.close,
            "stop": sig.stop,
            "take_profit": sig.take_profit,
            "risk_dollars": round(shares * (sig.close - sig.stop), 2),
            "position_value": round(shares * sig.close, 2),
            "sizing_limited_by": factor,
            "order": order,
            "status": "planned",
        }
        if execute:
            try:
                resp = client.submit_order(order)
                entry["status"] = "submitted"
                entry["broker_order_id"] = resp.get("id")
                if managed_path is not None and resp.get("id"):
                    managed[sig.symbol] = {"order_id": resp["id"]}
                    save_managed(managed_path, managed)
            except BotError as exc:
                entry["status"] = "failed"
                entry["error"] = str(exc)
        report["orders"].append(entry)
        cash_left -= shares * sig.close
    return report


# ---------------------------------------------------------------------------
# Always-on loop: one pass per trading session, shortly before the close
# ---------------------------------------------------------------------------

MIN_SLEEP_SECONDS = 60
MAX_SLEEP_SECONDS = 900
ERROR_SLEEP_SECONDS = 60


def parse_alpaca_time(value: str) -> datetime:
    """Parse Alpaca RFC 3339 timestamps (nanosecond fractions, 'Z' suffix)."""
    value = value.strip().replace("Z", "+00:00")
    value = re.sub(r"(\.\d{6})\d+", r"\1", value)
    return datetime.fromisoformat(value)


def should_run_now(
    clock: dict, last_run_session: str | None, minutes_before_close: int
) -> tuple[bool, str]:
    """Run once per session, inside the last N minutes before the (possibly early) close."""
    now = parse_alpaca_time(clock["timestamp"])
    session = now.date().isoformat()  # Alpaca timestamps are in exchange time (ET)
    if not clock.get("is_open") or last_run_session == session:
        return False, session
    close = parse_alpaca_time(clock["next_close"])
    return close - now <= timedelta(minutes=minutes_before_close), session


def seconds_until_next_check(clock: dict, minutes_before_close: int) -> int:
    now = parse_alpaca_time(clock["timestamp"])
    target = parse_alpaca_time(clock["next_close"]) - timedelta(minutes=minutes_before_close)
    wait = (target - now).total_seconds()
    if wait <= 0:
        return MAX_SLEEP_SECONDS
    return int(min(max(wait, MIN_SLEEP_SECONDS), MAX_SLEEP_SECONDS))


def _read_last_session(state_path: Path) -> str | None:
    try:
        return json.loads(state_path.read_text()).get("last_run_session")
    except (OSError, ValueError, AttributeError):
        return None


def run_loop(
    client, run_once, state_path: Path, minutes_before_close: int, sleep=time.sleep, max_cycles=None
):
    """Poll the market clock and call run_once() once per trading session.

    The last session run is saved to state_path, so a restart the same day does not trade twice.
    A session is marked done only when run_once() returns without raising.
    """
    last_session = _read_last_session(state_path)
    cycles = 0
    while max_cycles is None or cycles < max_cycles:
        cycles += 1
        try:
            clock = client.get_clock()
            go, session = should_run_now(clock, last_session, minutes_before_close)
            if go:
                print(f"[{clock['timestamp']}] running bot pass for session {session}", flush=True)
                run_once()
                last_session = session
                state_path.parent.mkdir(parents=True, exist_ok=True)
                state_path.write_text(json.dumps({"last_run_session": session}))
            wait = seconds_until_next_check(clock, minutes_before_close)
        except (BotError, OSError, ValueError, KeyError) as exc:
            print(f"ERROR: {exc}; retrying in {ERROR_SLEEP_SECONDS}s", file=sys.stderr, flush=True)
            wait = ERROR_SLEEP_SECONDS
        sleep(wait)


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------


def render_markdown(report: dict) -> str:
    acct = report["account"]
    lines = [
        f"# Equity Trading Bot Run — {report['generated_at']}",
        "",
        f"- **Mode:** {report['mode']} ({'paper' if report['paper'] else 'LIVE'})",
        f"- **Equity:** ${acct['equity']:,.2f} (today {acct.get('daily_pnl_pct', 0):+.2f}%)",
        f"- **Market open:** {report['market_open']}",
        f"- **Open positions:** {', '.join(report['open_positions']) or 'none'}",
    ]
    if report["halted"]:
        lines += ["", f"**Halted:** {report['halted']}"]
    lines += ["", "## Orders", ""]
    if report["orders"]:
        lines += [
            "| Symbol | Shares | Est. Entry | Stop | Take Profit | Risk $ | Status |",
            "|---|---|---|---|---|---|---|",
        ]
        for o in report["orders"]:
            tp = f"{o['take_profit']:.2f}" if o["take_profit"] else "-"
            lines.append(
                f"| {o['symbol']} | {o['shares']} | {o['est_entry']:.2f} | {o['stop']:.2f} | {tp} "
                f"| {o['risk_dollars']:,.2f} | {o['status']} |"
            )
    else:
        lines.append("No orders this run.")
    if report.get("trailing"):
        lines += ["", "## Trailing Stops", ""]
        for t in report["trailing"]:
            if "new_stop" in t:
                lines.append(
                    f"- **{t['symbol']}** stop {t['old_stop']:.2f} -> {t['new_stop']:.2f} ({t['status']})"
                )
            else:
                lines.append(f"- **{t['symbol']}** {t['status']} {t.get('note', '')}".rstrip())
    lines += ["", f"## Candidates ({len(report['candidates'])})", ""]
    for c in report["candidates"]:
        lines.append(
            f"- **{c['symbol']}** close {c['close']:.2f}, stop {c['stop']:.2f}, "
            f"63d momentum {c['momentum_pct']}%, volume x{c['volume_ratio']}"
        )
    lines += [
        "",
        "_Stops are held at the broker as GTC legs. Entry is a market order, so the fill can differ "
        "from the estimated entry. This is not investment advice._",
        "",
    ]
    return "\n".join(lines)


def render_summary(report: dict) -> str:
    """One privacy-safe line (no balances or symbols) for public logs such as GitHub Actions."""
    counts: dict[str, int] = {}
    for o in report["orders"]:
        counts[o["status"]] = counts.get(o["status"], 0) + 1
    raised = sum(1 for t in report.get("trailing", []) if t.get("status") == "updated")
    failed_trail = sum(1 for t in report.get("trailing", []) if t.get("status") == "failed")
    orders = ", ".join(f"{n} {status}" for status, n in sorted(counts.items())) or "0 orders"
    line = (
        f"{report['generated_at']} {report['mode']} ({'paper' if report['paper'] else 'LIVE'}): "
        f"buy orders: {orders}; stops raised: {raised}; stop updates failed: {failed_trail}"
    )
    if report.get("halted"):
        line += "; new buys paused"
    return line


def write_reports(report: dict, output_dir: Path) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%S")
    json_path = output_dir / f"equity_trading_bot_run_{stamp}.json"
    md_path = output_dir / f"equity_trading_bot_run_{stamp}.md"
    json_path.write_text(json.dumps(report, indent=2))
    md_path.write_text(render_markdown(report))
    return json_path, md_path


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Scan, buy breakouts with bracket stop-loss orders (Alpaca)."
    )
    p.add_argument(
        "--symbols", help="Comma-separated universe (default: built-in liquid large caps)"
    )
    p.add_argument("--universe-file", help="Text file with one symbol per line")
    p.add_argument("--execute", action="store_true", help="Submit orders (default: dry run)")
    p.add_argument(
        "--live", action="store_true", help="Trade the LIVE account (needs ALPACA_PAPER=false)"
    )
    p.add_argument(
        "--confirm-live", default="", help=f'Must equal "{LIVE_CONFIRMATION_PHRASE}" with --live'
    )
    p.add_argument(
        "--allow-closed", action="store_true", help="Allow --execute while the market is closed"
    )
    p.add_argument(
        "--no-trailing-stop",
        action="store_true",
        help="Keep each stop where it was placed (default: trail it up)",
    )
    p.add_argument(
        "--trail-atr-multiple",
        type=float,
        default=3.0,
        help="Trailing stop distance: N x ATR below the highest close since entry (default 3)",
    )
    p.add_argument(
        "--only-near-close",
        type=int,
        metavar="MINUTES",
        help="One-shot for schedulers: do nothing unless the market is open and closes within MINUTES",
    )
    p.add_argument(
        "--summary-only",
        action="store_true",
        help="Print one line without balances or symbols (for public logs); full reports still saved",
    )
    p.add_argument(
        "--loop",
        action="store_true",
        help="Keep running: one pass per trading day, shortly before the close (Ctrl+C to stop)",
    )
    p.add_argument(
        "--minutes-before-close",
        type=int,
        default=20,
        help="With --loop: run this many minutes before the close (default 20)",
    )
    p.add_argument(
        "--bars-json",
        help="Offline daily bars {symbol: [{t,o,h,l,c,v}, ...]} instead of Alpaca data",
    )
    p.add_argument(
        "--feed",
        default="iex",
        choices=["iex", "sip"],
        help="Alpaca data feed (sip needs a paid plan)",
    )
    p.add_argument("--output-dir", default="reports/", help="Report directory (default: reports/)")
    p.add_argument(
        "--risk-pct", type=float, default=1.0, help="Account %% risked per trade (default 1.0)"
    )
    p.add_argument("--max-position-pct", type=float, default=10.0)
    p.add_argument("--max-open-positions", type=int, default=8)
    p.add_argument("--max-new-positions", type=int, default=3)
    p.add_argument("--daily-loss-limit-pct", type=float, default=3.0)
    p.add_argument("--atr-stop-multiple", type=float, default=2.0)
    p.add_argument("--max-stop-pct", type=float, default=8.0)
    p.add_argument(
        "--reward-risk", type=float, default=3.0, help="Take-profit at N x risk; 0 = stop only"
    )
    return p.parse_args(argv)


def build_config(args: argparse.Namespace) -> BotConfig:
    cfg = BotConfig(
        risk_per_trade_pct=args.risk_pct,
        max_position_pct=args.max_position_pct,
        max_open_positions=args.max_open_positions,
        max_new_positions=args.max_new_positions,
        daily_loss_limit_pct=args.daily_loss_limit_pct,
        atr_stop_multiple=args.atr_stop_multiple,
        max_stop_pct=args.max_stop_pct,
        reward_risk=args.reward_risk,
        trailing_stop=not args.no_trailing_stop,
        trail_atr_multiple=args.trail_atr_multiple,
    )
    if not 0 < cfg.risk_per_trade_pct <= 5:
        raise BotError("--risk-pct must be in (0, 5]")
    if not 0 < cfg.max_position_pct <= 100:
        raise BotError("--max-position-pct must be in (0, 100]")
    if not cfg.min_stop_pct < cfg.max_stop_pct < 50:
        raise BotError("--max-stop-pct must be above 2 and below 50")
    if cfg.reward_risk < 0:
        raise BotError("--reward-risk must be >= 0")
    if not 0.5 <= cfg.trail_atr_multiple <= 10:
        raise BotError("--trail-atr-multiple must be between 0.5 and 10")
    return cfg


def load_universe(args: argparse.Namespace) -> list[str]:
    if args.symbols:
        syms = args.symbols.split(",")
    elif args.universe_file:
        syms = Path(args.universe_file).read_text().split()
    else:
        syms = DEFAULT_UNIVERSE
    return sorted({s.strip().upper() for s in syms if s.strip()})


def resolve_paper_mode(args: argparse.Namespace, env: dict) -> bool:
    """Return True for paper. Live needs env + --live + exact confirmation phrase."""
    env_paper = env.get("ALPACA_PAPER", "true").strip().lower() != "false"
    if not args.live:
        if not env_paper:
            raise BotError(
                "ALPACA_PAPER=false but --live was not passed; refusing to guess. Use paper keys or --live."
            )
        return True
    if env_paper:
        raise BotError("--live requires ALPACA_PAPER=false and live API keys")
    if args.confirm_live != LIVE_CONFIRMATION_PHRASE:
        raise BotError(f'--live requires --confirm-live "{LIVE_CONFIRMATION_PHRASE}"')
    return False


def main(argv=None) -> int:
    args = parse_args(argv)
    try:
        cfg = build_config(args)
        if args.loop and not 1 <= args.minutes_before_close <= 380:
            raise BotError("--minutes-before-close must be between 1 and 380")
        if args.only_near_close is not None and not 1 <= args.only_near_close <= 390:
            raise BotError("--only-near-close must be between 1 and 390 minutes")
        if args.loop and args.only_near_close is not None:
            raise BotError("--loop and --only-near-close cannot be combined")
        if args.loop and args.bars_json:
            raise BotError("--loop cannot be combined with --bars-json")
        paper = resolve_paper_mode(args, os.environ)
        api_key = os.environ.get("ALPACA_API_KEY")
        secret = os.environ.get("ALPACA_SECRET_KEY")
        if not api_key or not secret:
            raise BotError(
                "ALPACA_API_KEY and ALPACA_SECRET_KEY must be set (free paper account: alpaca.markets)"
            )
        bars = json.loads(Path(args.bars_json).read_text()) if args.bars_json else None
        universe = load_universe(args)
        client = AlpacaClient(api_key, secret, paper=paper)
        if bars is None:
            feed = args.feed
            original = client.get_daily_bars
            client.get_daily_bars = lambda symbols, days: original(symbols, days, feed=feed)
    except (BotError, OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    output_dir = Path(args.output_dir)

    def run_once() -> dict:
        report = run_bot(
            client,
            universe,
            cfg,
            execute=args.execute,
            bars_by_symbol=bars,
            require_market_open=not args.allow_closed,
            managed_path=output_dir / ".equity_trading_bot_positions.json",
        )
        json_path, md_path = write_reports(report, output_dir)
        if args.summary_only:
            print(render_summary(report), flush=True)
        else:
            print(render_markdown(report))
            print(f"Reports: {json_path} , {md_path}", flush=True)
        return report

    if args.loop:
        mode = "LIVE" if not paper else "paper"
        action = "placing orders" if args.execute else "dry run, no orders"
        print(
            f"Equity Trading Bot running ({mode}, {action}). One pass per trading day, "
            f"{args.minutes_before_close} min before the close. Press Ctrl+C to stop.",
            flush=True,
        )
        try:
            run_loop(
                client,
                run_once,
                output_dir / ".equity_trading_bot_state.json",
                args.minutes_before_close,
            )
        except KeyboardInterrupt:
            print("Stopped. Open orders and their stop losses stay active at Alpaca.")
        return 0

    try:
        if args.only_near_close is not None:
            go, _ = should_run_now(client.get_clock(), None, args.only_near_close)
            if not go:
                print("Market is closed or outside the trading window; nothing to do.")
                return 0
        report = run_once()
    except (BotError, OSError, ValueError, KeyError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    failed = [
        o for o in report["orders"] + report.get("trailing", []) if o.get("status") == "failed"
    ]
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
