"""Tests for the equity trading bot (no network)."""

import argparse
import json
from datetime import datetime, timezone

import pytest
import trading_bot as tb


def make_bars(n=260, start=50.0, drift=0.2, breakout=True, last_volume=3_000_000):
    """Steady uptrend with a sideways base, then a high-volume breakout bar."""
    bars = []
    price = start
    for i in range(n - 1):
        if i < n - 25:
            price += drift
        # last ~24 bars: flat base so the breakout is clean
        bars.append(
            {
                "t": f"d{i}",
                "o": price,
                "h": price + 0.5,
                "l": price - 0.5,
                "c": price,
                "v": 1_000_000,
            }
        )
    base_high = max(b["h"] for b in bars[-20:])
    last_close = base_high + 1.0 if breakout else base_high - 1.0
    bars.append(
        {
            "t": "last",
            "o": price,
            "h": last_close + 0.2,
            "l": price - 0.2,
            "c": last_close,
            "v": last_volume,
        }
    )
    return bars


class FakeClient:
    paper = True

    def __init__(
        self,
        equity=100_000.0,
        last_equity=100_000.0,
        positions=(),
        orders=(),
        is_open=True,
        fail=False,
    ):
        self.account = {
            "equity": str(equity),
            "last_equity": str(last_equity),
            "buying_power": str(equity * 2),
        }
        self.positions = [{"symbol": s} for s in positions]
        self.orders = [{"symbol": s, "side": "buy"} for s in orders]
        self.is_open = is_open
        self.fail = fail
        self.submitted = []
        self.bot_orders = []

    def get_account(self):
        return self.account

    def get_clock(self):
        return {"is_open": self.is_open}

    def get_positions(self):
        return self.positions

    def get_open_orders(self):
        return self.orders

    def get_daily_bars(self, symbols, days):
        raise AssertionError("tests pass bars explicitly")

    def get_bot_orders(self):
        return self.bot_orders

    def submit_order(self, order):
        if self.fail:
            raise tb.BotError("HTTP 422: rejected")
        self.submitted.append(order)
        return {"id": f"id-{order['symbol']}"}


CFG = tb.BotConfig()


# --- indicators ----------------------------------------------------------------


def test_sma_and_short_history():
    assert tb.sma([1, 2, 3, 4], 2) == 3.5
    assert tb.sma([1], 2) is None


def test_atr_constant_range():
    bars = [{"h": 11, "l": 9, "c": 10} for _ in range(20)]
    assert tb.atr(bars, 14) == pytest.approx(2.0)


# --- signals and stops ------------------------------------------------------------


def test_breakout_passes_with_stop_below_entry():
    sig = tb.evaluate_symbol("AAA", make_bars(), CFG)
    assert sig.passed, sig.reasons
    assert sig.stop < sig.close
    assert sig.close * (1 - CFG.max_stop_pct / 100) <= sig.stop + 0.01
    assert sig.take_profit == pytest.approx(sig.close + 3 * (sig.close - sig.stop), abs=0.02)


def test_no_breakout_rejected():
    sig = tb.evaluate_symbol("AAA", make_bars(breakout=False), CFG)
    assert not sig.passed
    assert any("no breakout" in r for r in sig.reasons)


def test_low_volume_rejected():
    sig = tb.evaluate_symbol("AAA", make_bars(last_volume=1_000_000), CFG)
    assert not sig.passed
    assert any("volume ratio" in r for r in sig.reasons)


def test_downtrend_rejected():
    sig = tb.evaluate_symbol("AAA", make_bars(start=150, drift=-0.2), CFG)
    assert not sig.passed
    assert any("trend filter" in r for r in sig.reasons)


def test_insufficient_history():
    sig = tb.evaluate_symbol("AAA", make_bars()[-50:], CFG)
    assert not sig.passed
    assert "insufficient history" in sig.reasons[0]


@pytest.mark.parametrize(
    "atr_value,expected",
    [(1.0, 98.0), (20.0, 92.0), (0.1, 98.0), (3.0, 94.0)],
)
def test_stop_clamped_between_min_and_max(atr_value, expected):
    assert tb.compute_stop(100.0, atr_value, CFG) == expected


# --- sizing and orders ------------------------------------------------------------


def test_size_capped_by_max_position():
    # $1,000 risk / $5 per share = 200 shares, but the 10% cap allows only 100
    assert tb.size_position(100_000, 100, 95, 1_000_000, CFG) == (100, "max_position_pct")


def test_size_by_risk_when_tight_cap():
    cfg = tb.BotConfig(max_position_pct=50)
    assert tb.size_position(100_000, 100, 95, 1_000_000, cfg) == (200, "risk")


def test_size_limited_by_cash():
    assert tb.size_position(100_000, 100, 95, 1_000, CFG) == (10, "buying_power")


def test_size_invalid_stop():
    assert tb.size_position(100_000, 100, 101, 1_000_000, CFG)[0] == 0


def test_bracket_and_oto_orders():
    bracket = tb.build_order("AAA", 10, 95.0, 115.0)
    assert bracket["order_class"] == "bracket"
    assert bracket["stop_loss"] == {"stop_price": "95.00"}
    assert bracket["take_profit"] == {"limit_price": "115.00"}
    assert bracket["time_in_force"] == "gtc"
    oto = tb.build_order("AAA", 10, 95.0, None)
    assert oto["order_class"] == "oto"
    assert "take_profit" not in oto
    assert oto["stop_loss"] == {"stop_price": "95.00"}


# --- full pass ------------------------------------------------------------------


def bars_for(*symbols, breakout=True):
    return {s: make_bars(breakout=breakout) for s in symbols}


def test_dry_run_plans_but_never_submits():
    client = FakeClient()
    report = tb.run_bot(
        client, ["AAA", "BBB"], CFG, execute=False, bars_by_symbol=bars_for("AAA", "BBB")
    )
    assert len(report["orders"]) == 2
    assert all(o["status"] == "planned" for o in report["orders"])
    assert client.submitted == []


def test_execute_submits_orders_with_stop():
    client = FakeClient()
    report = tb.run_bot(client, ["AAA"], CFG, execute=True, bars_by_symbol=bars_for("AAA"))
    assert report["orders"][0]["status"] == "submitted"
    assert client.submitted[0]["stop_loss"]["stop_price"]


def test_execute_refused_when_market_closed():
    client = FakeClient(is_open=False)
    report = tb.run_bot(client, ["AAA"], CFG, execute=True, bars_by_symbol=bars_for("AAA"))
    assert "market is closed" in report["halted"]
    assert client.submitted == []


def test_kill_switch_halts_on_daily_loss():
    client = FakeClient(equity=96_000, last_equity=100_000)
    report = tb.run_bot(client, ["AAA"], CFG, execute=True, bars_by_symbol=bars_for("AAA"))
    assert "kill switch" in report["halted"]
    assert client.submitted == []


def test_skips_held_and_pending_symbols_and_respects_slots():
    cfg = tb.BotConfig(max_open_positions=3)
    client = FakeClient(positions=["AAA"], orders=["BBB"])
    report = tb.run_bot(
        client,
        ["AAA", "BBB", "CCC", "DDD"],
        cfg,
        bars_by_symbol=bars_for("AAA", "BBB", "CCC", "DDD"),
    )
    symbols = [o["symbol"] for o in report["orders"]]
    assert symbols in (["CCC"], ["DDD"])  # only 1 slot left


def test_max_positions_halts():
    cfg = tb.BotConfig(max_open_positions=1)
    report = tb.run_bot(FakeClient(positions=["AAA"]), ["BBB"], cfg, bars_by_symbol=bars_for("BBB"))
    assert "max open positions" in report["halted"]


def test_failed_submission_recorded():
    client = FakeClient(fail=True)
    report = tb.run_bot(client, ["AAA"], CFG, execute=True, bars_by_symbol=bars_for("AAA"))
    assert report["orders"][0]["status"] == "failed"
    assert "422" in report["orders"][0]["error"]


def test_blocked_account_raises():
    client = FakeClient()
    client.account["trading_blocked"] = True
    with pytest.raises(tb.BotError):
        tb.run_bot(client, ["AAA"], CFG, bars_by_symbol=bars_for("AAA"))


# --- live-trading gate --------------------------------------------------------------


def ns(**kw):
    base = {"live": False, "confirm_live": ""}
    base.update(kw)
    return argparse.Namespace(**base)


def test_default_is_paper():
    assert tb.resolve_paper_mode(ns(), {}) is True


def test_live_env_without_flag_refused():
    with pytest.raises(tb.BotError):
        tb.resolve_paper_mode(ns(), {"ALPACA_PAPER": "false"})


def test_live_requires_confirmation_phrase():
    with pytest.raises(tb.BotError):
        tb.resolve_paper_mode(ns(live=True), {"ALPACA_PAPER": "false"})
    with pytest.raises(tb.BotError):
        tb.resolve_paper_mode(
            ns(live=True, confirm_live=tb.LIVE_CONFIRMATION_PHRASE), {"ALPACA_PAPER": "true"}
        )
    assert (
        tb.resolve_paper_mode(
            ns(live=True, confirm_live=tb.LIVE_CONFIRMATION_PHRASE), {"ALPACA_PAPER": "false"}
        )
        is False
    )


# --- CLI ------------------------------------------------------------------------------


def test_cli_missing_keys_errors_to_stderr(monkeypatch, capsys):
    monkeypatch.delenv("ALPACA_API_KEY", raising=False)
    monkeypatch.delenv("ALPACA_SECRET_KEY", raising=False)
    assert tb.main([]) == 1
    assert "ALPACA_API_KEY" in capsys.readouterr().err


def test_cli_rejects_excessive_risk(monkeypatch, capsys):
    assert tb.main(["--risk-pct", "10"]) == 1
    assert "--risk-pct" in capsys.readouterr().err


def test_cli_offline_dry_run_writes_reports(monkeypatch, tmp_path):
    monkeypatch.setenv("ALPACA_API_KEY", "x")
    monkeypatch.setenv("ALPACA_SECRET_KEY", "y")
    monkeypatch.delenv("ALPACA_PAPER", raising=False)
    bars_file = tmp_path / "bars.json"
    bars_file.write_text(json.dumps(bars_for("AAA")))
    monkeypatch.setattr(tb, "AlpacaClient", lambda *a, **k: FakeClient())
    rc = tb.main(
        ["--symbols", "AAA", "--bars-json", str(bars_file), "--output-dir", str(tmp_path / "out")]
    )
    assert rc == 0
    files = sorted(p.suffix for p in (tmp_path / "out").iterdir())
    assert files == [".json", ".md"]
    report = json.loads(next((tmp_path / "out").glob("*.json")).read_text())
    assert report["mode"] == "dry_run"
    assert report["orders"][0]["symbol"] == "AAA"


# --- always-on loop mode --------------------------------------------------------------


def clock(now, close, is_open=True, next_open="2026-12-15T09:30:00-05:00"):
    return {"timestamp": now, "is_open": is_open, "next_open": next_open, "next_close": close}


def test_parse_alpaca_time_handles_nanoseconds_and_z():
    t = tb.parse_alpaca_time("2026-12-14T15:41:05.123456789-05:00")
    assert (t.hour, t.minute, t.microsecond) == (15, 41, 123456)
    assert tb.parse_alpaca_time("2026-12-14T20:00:00Z").utcoffset().total_seconds() == 0


def test_should_run_only_in_window_before_close():
    early = clock("2026-12-14T10:00:00-05:00", "2026-12-14T16:00:00-05:00")
    assert tb.should_run_now(early, None, 20) == (False, "2026-12-14")
    late = clock("2026-12-14T15:45:00-05:00", "2026-12-14T16:00:00-05:00")
    assert tb.should_run_now(late, None, 20) == (True, "2026-12-14")
    assert tb.should_run_now(late, "2026-12-14", 20) == (False, "2026-12-14")


def test_should_run_handles_half_day():
    half = clock("2026-11-27T12:45:00-05:00", "2026-11-27T13:00:00-05:00")
    assert tb.should_run_now(half, "2026-11-26", 20)[0] is True


def test_should_not_run_when_closed():
    closed = clock("2026-12-13T12:00:00-05:00", "2026-12-14T16:00:00-05:00", is_open=False)
    assert tb.should_run_now(closed, None, 20)[0] is False


def test_sleep_is_bounded():
    early = clock("2026-12-14T10:00:00-05:00", "2026-12-14T16:00:00-05:00")
    assert tb.seconds_until_next_check(early, 20) == 900
    near = clock("2026-12-14T15:39:00-05:00", "2026-12-14T16:00:00-05:00")
    assert tb.seconds_until_next_check(near, 20) == 60
    inside = clock("2026-12-14T15:50:00-05:00", "2026-12-14T16:00:00-05:00")
    assert tb.seconds_until_next_check(inside, 20) == 900


class ClockSequence:
    def __init__(self, clocks):
        self.clocks = list(clocks)

    def get_clock(self):
        item = self.clocks.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def test_loop_runs_once_per_session_and_persists(tmp_path):
    close = "2026-12-14T16:00:00-05:00"
    client = ClockSequence(
        [
            clock("2026-12-14T10:00:00-05:00", close),
            tb.BotError("network blip"),
            clock("2026-12-14T15:45:00-05:00", close),
            clock("2026-12-14T15:50:00-05:00", close),
        ]
    )
    runs, sleeps = [], []
    state = tmp_path / "state.json"
    tb.run_loop(client, lambda: runs.append(1), state, 20, sleep=sleeps.append, max_cycles=4)
    assert runs == [1]
    assert json.loads(state.read_text()) == {"last_run_session": "2026-12-14"}
    assert sleeps[1] == 60  # error backoff
    # A restart on the same day does not trade again.
    again = ClockSequence([clock("2026-12-14T15:55:00-05:00", close)])
    tb.run_loop(again, lambda: runs.append(2), state, 20, sleep=lambda s: None, max_cycles=1)
    assert runs == [1]


def test_loop_retries_when_run_fails(tmp_path):
    close = "2026-12-14T16:00:00-05:00"
    client = ClockSequence(
        [clock("2026-12-14T15:45:00-05:00", close), clock("2026-12-14T15:47:00-05:00", close)]
    )
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) == 1:
            raise tb.BotError("data fetch failed")

    tb.run_loop(client, flaky, tmp_path / "s.json", 20, sleep=lambda s: None, max_cycles=2)
    assert len(calls) == 2


def test_cli_rejects_bad_minutes_before_close(capsys):
    assert tb.main(["--loop", "--minutes-before-close", "0"]) == 1
    assert "--minutes-before-close" in capsys.readouterr().err


# --- trailing stop -------------------------------------------------------------------


def dated_bars(closes, start_day=1):
    return [
        {
            "t": f"2026-11-{start_day + i:02d}T05:00:00Z",
            "o": c,
            "h": c + 1,
            "l": c - 1,
            "c": c,
            "v": 1_000_000,
        }
        for i, c in enumerate(closes)
    ]


RISING = dated_bars([100 + i for i in range(30)])  # closes 100..129, ATR(14) = 2


def test_trailing_stop_follows_highest_close():
    # highest close 129 - 3 x ATR 2 = 123
    assert tb.compute_trailing_stop(RISING, "2026-11-01", 90.0, CFG) == 123.0


def test_trailing_stop_never_lowers():
    assert tb.compute_trailing_stop(RISING, "2026-11-01", 124.0, CFG) is None


def test_trailing_stop_ignores_highs_before_entry():
    bars = dated_bars([150.0] + [100 + i for i in range(29)])
    # The 150 close is before entry; the trail is anchored to 128, the highest close since entry.
    expected = round(128 - 3 * tb.atr(bars, 14), 2)
    assert tb.compute_trailing_stop(bars, "2026-11-02", 90.0, CFG) == expected
    assert expected < 150 - 3 * tb.atr(bars, 14)


def test_trailing_stop_keeps_room_below_last_close():
    cfg = tb.BotConfig(trail_atr_multiple=0.5)
    # 129 - 1 = 128 would be too tight; capped at 2% under the last close (126.42)
    assert tb.compute_trailing_stop(RISING, "2026-11-01", 90.0, cfg) == 126.42


def test_trailing_stop_needs_bars_since_entry():
    assert tb.compute_trailing_stop(RISING, "2026-12-30", 90.0, CFG) is None


class TrailClient(FakeClient):
    def __init__(self, orders_by_id, replace_fails=False, **kw):
        super().__init__(**kw)
        self.orders_by_id = orders_by_id
        self.replace_fails = replace_fails
        self.replaced = []

    def get_order(self, order_id, nested=False):
        return self.orders_by_id[order_id]

    def replace_order(self, order_id, changes):
        if self.replace_fails:
            raise tb.BotError("HTTP 422: cannot replace")
        self.replaced.append((order_id, changes))
        return {"id": f"{order_id}-r", "stop_price": changes["stop_price"], "status": "held"}


def filled_parent(stop_status="held"):
    return {
        "parent1": {
            "id": "parent1",
            "status": "filled",
            "filled_at": "2026-11-01T20:41:00Z",
            "filled_avg_price": "100.00",
            "legs": [
                {
                    "id": "tp1",
                    "type": "limit",
                    "side": "sell",
                    "status": "new",
                    "limit_price": "130",
                },
                {
                    "id": "stop1",
                    "type": "stop",
                    "side": "sell",
                    "status": stop_status,
                    "stop_price": "92.00",
                },
            ],
        },
        "stop1": {
            "id": "stop1",
            "type": "stop",
            "side": "sell",
            "status": stop_status,
            "stop_price": "92.00",
        },
    }


def write_state(path, managed):
    path.write_text(json.dumps(managed))
    return path


def test_trail_raises_stop_and_records_new_order_id(tmp_path):
    state = write_state(tmp_path / "m.json", {"ZZZ": {"order_id": "parent1"}})
    client = TrailClient(filled_parent(), positions=["ZZZ"])
    report = tb.run_bot(
        client, [], CFG, execute=True, bars_by_symbol={"ZZZ": RISING}, managed_path=state
    )
    assert client.replaced == [("stop1", {"stop_price": "123.00"})]
    assert report["trailing"][0] == {
        "symbol": "ZZZ",
        "old_stop": 92.0,
        "new_stop": 123.0,
        "status": "updated",
    }
    saved = json.loads(state.read_text())["ZZZ"]
    assert saved["stop_order_id"] == "stop1-r"
    assert saved["entry_date"] == "2026-11-01"


def test_trail_dry_run_does_not_touch_orders(tmp_path):
    state = write_state(tmp_path / "m.json", {"ZZZ": {"order_id": "parent1"}})
    client = TrailClient(filled_parent(), positions=["ZZZ"])
    report = tb.run_bot(
        client, [], CFG, execute=False, bars_by_symbol={"ZZZ": RISING}, managed_path=state
    )
    assert client.replaced == []
    assert report["trailing"][0]["status"] == "planned"


def test_trail_follows_replaced_chain(tmp_path):
    orders = filled_parent()
    orders["stop1"] = {
        "id": "stop1",
        "status": "replaced",
        "replaced_by": "stop2",
        "stop_price": "92.00",
    }
    orders["stop2"] = {"id": "stop2", "status": "held", "stop_price": "110.00"}
    state = write_state(
        tmp_path / "m.json",
        {"ZZZ": {"order_id": "parent1", "stop_order_id": "stop1", "entry_date": "2026-11-01"}},
    )
    client = TrailClient(orders, positions=["ZZZ"])
    tb.run_bot(client, [], CFG, execute=True, bars_by_symbol={"ZZZ": RISING}, managed_path=state)
    assert client.replaced == [("stop2", {"stop_price": "123.00"})]


@pytest.mark.parametrize("stop_status", ["filled", "canceled"])
def test_closed_position_is_forgotten(tmp_path, stop_status):
    state = write_state(tmp_path / "m.json", {"ZZZ": {"order_id": "parent1"}})
    client = TrailClient(filled_parent(stop_status))
    report = tb.run_bot(
        client, [], CFG, execute=True, bars_by_symbol={"ZZZ": RISING}, managed_path=state
    )
    assert json.loads(state.read_text()) == {}
    assert report["trailing"][0]["status"] == "closed"


def test_unfilled_entry_is_kept_and_skipped(tmp_path):
    orders = {"parent1": {"id": "parent1", "status": "accepted", "legs": []}}
    state = write_state(tmp_path / "m.json", {"ZZZ": {"order_id": "parent1"}})
    client = TrailClient(orders)
    tb.run_bot(client, [], CFG, execute=True, bars_by_symbol={"ZZZ": RISING}, managed_path=state)
    assert client.replaced == []
    assert "ZZZ" in json.loads(state.read_text())


def test_canceled_entry_is_forgotten(tmp_path):
    orders = {"parent1": {"id": "parent1", "status": "canceled", "legs": []}}
    state = write_state(tmp_path / "m.json", {"ZZZ": {"order_id": "parent1"}})
    tb.run_bot(TrailClient(orders), [], CFG, execute=True, bars_by_symbol={}, managed_path=state)
    assert json.loads(state.read_text()) == {}


def test_failed_replace_keeps_old_stop(tmp_path):
    state = write_state(tmp_path / "m.json", {"ZZZ": {"order_id": "parent1"}})
    client = TrailClient(filled_parent(), replace_fails=True, positions=["ZZZ"])
    report = tb.run_bot(
        client, [], CFG, execute=True, bars_by_symbol={"ZZZ": RISING}, managed_path=state
    )
    assert report["trailing"][0]["status"] == "failed"
    assert json.loads(state.read_text())["ZZZ"]["stop_order_id"] == "stop1"


def test_trailing_runs_even_when_kill_switch_halts(tmp_path):
    state = write_state(tmp_path / "m.json", {"ZZZ": {"order_id": "parent1"}})
    client = TrailClient(filled_parent(), positions=["ZZZ"], equity=90_000, last_equity=100_000)
    report = tb.run_bot(
        client, [], CFG, execute=True, bars_by_symbol={"ZZZ": RISING}, managed_path=state
    )
    assert "kill switch" in report["halted"]
    assert report["trailing"][0]["status"] == "updated"


def test_trailing_disabled(tmp_path):
    state = write_state(tmp_path / "m.json", {"ZZZ": {"order_id": "parent1"}})
    client = TrailClient(filled_parent(), positions=["ZZZ"])
    cfg = tb.BotConfig(trailing_stop=False)
    report = tb.run_bot(
        client, [], cfg, execute=True, bars_by_symbol={"ZZZ": RISING}, managed_path=state
    )
    assert client.replaced == [] and report["trailing"] == []


def test_new_entries_are_recorded_for_trailing(tmp_path):
    state = tmp_path / "m.json"
    client = FakeClient()
    tb.run_bot(
        client, ["AAA"], CFG, execute=True, bars_by_symbol=bars_for("AAA"), managed_path=state
    )
    assert json.loads(state.read_text()) == {"AAA": {"order_id": "id-AAA"}}


def test_dry_run_records_nothing(tmp_path):
    state = tmp_path / "m.json"
    tb.run_bot(
        FakeClient(),
        ["AAA"],
        CFG,
        execute=False,
        bars_by_symbol=bars_for("AAA"),
        managed_path=state,
    )
    assert not state.exists()


def test_cli_rejects_bad_trail_multiple(capsys):
    assert tb.main(["--trail-atr-multiple", "0"]) == 1
    assert "--trail-atr-multiple" in capsys.readouterr().err


# --- running on a server (no local state) ----------------------------------------------


def bot_parent(
    symbol="ZZZ", order_id="parent1", submitted_at="2026-11-01T20:40:00Z", status="filled"
):
    return {
        "id": order_id,
        "symbol": symbol,
        "client_order_id": f"etb-{symbol}-20261101204000",
        "status": status,
        "submitted_at": submitted_at,
    }


def test_positions_discovered_from_broker_without_state_file():
    client = TrailClient(filled_parent(), positions=["ZZZ"])
    client.bot_orders = [bot_parent()]
    report = tb.run_bot(client, [], CFG, execute=True, bars_by_symbol={"ZZZ": RISING})
    assert client.replaced == [("stop1", {"stop_price": "123.00"})]
    assert report["trailing"][0]["status"] == "updated"


def test_discovery_skips_positions_no_longer_held():
    client = TrailClient(filled_parent(), positions=[])
    client.bot_orders = [bot_parent()]
    report = tb.run_bot(client, [], CFG, execute=True, bars_by_symbol={"ZZZ": RISING})
    assert client.replaced == [] and report["trailing"] == []


def test_only_one_buying_pass_per_day():
    today = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    client = FakeClient(positions=["YYY"])
    client.bot_orders = [bot_parent("YYY", submitted_at=today, status="new")]
    report = tb.run_bot(client, ["AAA"], CFG, execute=True, bars_by_symbol=bars_for("AAA"))
    assert "already placed buy orders today" in report["halted"]
    assert client.submitted == []


def test_buy_guard_does_not_block_dry_run():
    today = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    client = FakeClient()
    client.bot_orders = [bot_parent("YYY", submitted_at=today)]
    report = tb.run_bot(client, ["AAA"], CFG, execute=False, bars_by_symbol=bars_for("AAA"))
    assert report["halted"] is None and report["orders"]


class ClockClient(FakeClient):
    def __init__(self, clock_payload, **kw):
        super().__init__(**kw)
        self.clock_payload = clock_payload

    def get_clock(self):
        return self.clock_payload


def _cli_env(monkeypatch, client):
    monkeypatch.setenv("ALPACA_API_KEY", "x")
    monkeypatch.setenv("ALPACA_SECRET_KEY", "y")
    monkeypatch.delenv("ALPACA_PAPER", raising=False)
    monkeypatch.setattr(tb, "AlpacaClient", lambda *a, **k: client)


def test_only_near_close_skips_outside_window(monkeypatch, tmp_path, capsys):
    early = clock("2026-12-14T10:00:00-05:00", "2026-12-14T16:00:00-05:00")
    _cli_env(monkeypatch, ClockClient(early))
    out = tmp_path / "out"
    assert tb.main(["--only-near-close", "120", "--output-dir", str(out)]) == 0
    assert "outside the trading window" in capsys.readouterr().out
    assert not out.exists()


def test_only_near_close_runs_inside_window(monkeypatch, tmp_path):
    late = clock("2026-12-14T14:30:00-05:00", "2026-12-14T16:00:00-05:00")
    _cli_env(monkeypatch, ClockClient(late))
    bars_file = tmp_path / "bars.json"
    bars_file.write_text(json.dumps(bars_for("AAA")))
    out = tmp_path / "out"
    rc = tb.main(
        [
            "--only-near-close",
            "120",
            "--symbols",
            "AAA",
            "--bars-json",
            str(bars_file),
            "--output-dir",
            str(out),
        ]
    )
    assert rc == 0 and any(out.glob("*.json"))


def test_summary_only_hides_account_values(monkeypatch, tmp_path, capsys):
    _cli_env(monkeypatch, FakeClient(equity=123_456.0, last_equity=123_456.0))
    bars_file = tmp_path / "bars.json"
    bars_file.write_text(json.dumps(bars_for("AAA")))
    rc = tb.main(
        [
            "--summary-only",
            "--symbols",
            "AAA",
            "--bars-json",
            str(bars_file),
            "--output-dir",
            str(tmp_path / "o"),
        ]
    )
    out = capsys.readouterr().out
    assert rc == 0
    assert "123,456" not in out and "AAA" not in out
    assert "1 planned" in out


def test_failed_stop_update_fails_the_run(monkeypatch, tmp_path):
    client = TrailClient(filled_parent(), replace_fails=True, positions=["ZZZ"])
    client.bot_orders = [bot_parent()]
    _cli_env(monkeypatch, client)
    bars_file = tmp_path / "bars.json"
    bars_file.write_text(json.dumps({"ZZZ": RISING}))
    args = [
        "--execute",
        "--symbols",
        "AAA",
        "--bars-json",
        str(bars_file),
        "--output-dir",
        str(tmp_path / "o"),
    ]
    assert tb.main(args) == 1


def test_crypto_positions_and_orders_do_not_use_stock_slots():
    cfg = tb.BotConfig(max_open_positions=2)
    client = FakeClient(positions=["BTCUSD"], orders=["DOGE/USD"])
    client.positions[0]["asset_class"] = "crypto"
    client.orders[0]["asset_class"] = "crypto"
    report = tb.run_bot(client, ["AAA", "BBB"], cfg, bars_by_symbol=bars_for("AAA", "BBB"))
    assert len(report["orders"]) == 2
    assert report["open_positions"] == []
