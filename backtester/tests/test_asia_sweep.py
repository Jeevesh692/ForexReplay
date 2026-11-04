"""The strategy and the fill and cost rules, on made-up days. Prices are EURUSD-like; a pip is 0.0001."""

import copy

import numpy as np
import pandas as pd
import pytest

from backtester.asia_sweep import EXIT_BE, EXIT_SL, EXIT_TIME, EXIT_TP, Run, View, manage
from backtester.costs import commission_in_price, cost_in_price, net_r
from backtester.data import HERE, Pair, ist_time, load_yaml, pair_info
from backtester.report import longest_losing_streak, max_drawdown, stats

CFG = load_yaml(HERE / "configs" / "asia_sweep.yaml")
P = 0.0001
DAY = "2026-01-14"  # a winter Wednesday


def cfg(**changes):
    out = copy.deepcopy(CFG)
    out.update(partial_variant="a", max_sl_pips=40.0)  # these made-up stops are wide; the 13-pip test sets its own
    out.update(changes)
    return out


def history(end="2026-01-14 00:00", days=14):
    """Calm candles before the test day, so ADR10 exists: a 60-pip daily range, always away from the test prices."""
    index = pd.date_range(pd.Timestamp(end) - pd.Timedelta(days=days), pd.Timestamp(end) - pd.Timedelta(minutes=5), freq="5min")
    index = index[index.dayofweek < 5]
    wave = 1.2000 + 0.0030 * np.sin(np.arange(len(index)) * 2 * np.pi / 288)
    return pd.DataFrame({"open": wave, "high": wave + 0.0001, "low": wave - 0.0001, "close": wave}, index=index)


def day_frame(session):
    """Candles for the test day. `session`: {IST 'HH:MM': (open, high, low, close)}; all else is the flat Asia price
    1.1000 with highs and lows of 1.1010 / 1.0990 at the edges of Asia."""
    rows = {}
    for clock in pd.date_range(f"{DAY} 05:30", f"{DAY} 20:00", freq="5min"):
        rows[clock] = (1.1000, 1.1002, 1.0998, 1.1000)
    rows[pd.Timestamp(f"{DAY} 06:00")] = (1.1000, 1.1010, 1.0999, 1.1000)  # AH = 1.1010
    rows[pd.Timestamp(f"{DAY} 07:00")] = (1.1000, 1.1001, 1.0990, 1.1000)  # AL = 1.0990
    for clock, candle in session.items():
        rows[pd.Timestamp(f"{DAY} {clock}")] = candle
    frame = pd.DataFrame.from_dict(rows, orient="index", columns=["open", "high", "low", "close"]).sort_index()
    frame.index = frame.index - pd.Timedelta(hours=5, minutes=30)
    return pd.concat([history(), frame])


def run(session, config=None, pair="EURUSD"):
    r = Run(pair, day_frame(session), config or cfg())
    return r, r.run()


# Swing low before the sweep: 10:00 (low 1.0996 under the two before it); 10:05 and 10:10 sit higher.
SWING = {"10:00": (1.1000, 1.1001, 1.0996, 1.1000)}
SWEEP = {"11:30": (1.1001, 1.1016, 1.1000, 1.1012)}  # above AH; H = 1.1016


def short_setup(**later):
    return {**SWING, **SWEEP, "11:35": (1.1012, 1.1014, 1.1000, 1.1002), "11:40": (1.1002, 1.1003, 1.0994, 1.0995), **later}


def test_short_entry_stop_target():
    # 11:40 closes under 1.0996 (the swing): MSS. Entry 11:45 open. Stop at H, no buffer. Target 2R.
    r, trades = run(short_setup(**{"11:45": (1.0996, 1.0997, 1.0990, 1.0992)}))
    t = next(x for x in trades if x["direction"] == "short")
    assert t["entry"] == pytest.approx(1.0996)
    assert t["sl"] == pytest.approx(1.1016)
    assert t["tp"] == pytest.approx(1.0996 - 2 * 0.0020)
    assert t["entry_utc"] == str(ist_time(DAY, "11:45"))


def test_a_wick_through_the_swing_is_not_an_mss():
    session = {**SWING, **SWEEP, "11:35": (1.1012, 1.1013, 1.0990, 1.1000)}  # wick to 1.0990, closes above the swing
    _, trades = run(session)
    assert not [t for t in trades if t["direction"] == "short"]


def test_swing_low_from_asia_counts_but_the_h_candle_itself_is_never_the_reference():
    # the sweep candle has the day's lowest low of the recent run, but the reference must form BEFORE H
    session = {**SWING, "11:30": (1.1001, 1.1016, 1.0997, 1.1012), "11:35": (1.1012, 1.1014, 1.1000, 1.09965)}
    _, trades = run(session)  # closes under 1.0997 (the H candle's low) but not under the swing, 1.0996
    assert not [t for t in trades if t["direction"] == "short"]


def test_h_updates_and_the_reference_moves():
    session = {**SWING, "11:30": (1.1008, 1.1016, 1.1006, 1.1012),
               "11:35": (1.1012, 1.1013, 1.1004, 1.1005),   # first pullback
               "11:40": (1.1005, 1.1006, 1.1003, 1.1004),   # low below the two before: a new swing low, 1.1003
               "11:45": (1.1004, 1.1020, 1.1004, 1.1018),   # new high, H = 1.1020
               "11:50": (1.1018, 1.1019, 1.1006, 1.1008),
               "11:55": (1.1008, 1.1009, 1.1001, 1.1002)}   # closes under 1.1003: the MSS, long before 1.0996 is reached
    _, trades = run(session)
    t = next(x for x in trades if x["direction"] == "short")
    assert t["sl"] == pytest.approx(1.1020)
    assert t["signal_utc"] == str(ist_time(DAY, "11:55"))


def test_stop_over_13_pips_is_skipped_and_exactly_13_is_taken():
    long_stop = {**SWING, "11:30": (1.1001, 1.1016, 1.1000, 1.1012), "11:35": (1.1012, 1.1014, 1.1000, 1.1002),
                 "11:40": (1.1002, 1.1003, 1.0994, 1.0995), "11:45": (1.1002, 1.1003, 1.0995, 1.0996)}
    thirteen = cfg(max_sl_pips=13.0)
    r, trades = run(long_stop, thirteen)  # entry 1.1002, stop 1.1016: 14 pips
    assert not [t for t in trades if t["direction"] == "short"]
    assert "over the limit" in r.skipped[0]["reason"]
    at_limit = dict(long_stop)
    at_limit["11:45"] = (1.1003, 1.1004, 1.0995, 1.0996)
    _, trades = run(at_limit, thirteen)
    assert [t for t in trades if t["direction"] == "short"]


def test_long_side_mirrors_the_short_side():
    session = {"10:00": (1.1000, 1.1004, 1.0999, 1.1000),
               "11:30": (1.0999, 1.1000, 1.0984, 1.0988),
               "11:35": (1.0988, 1.1000, 1.0986, 1.0998),
               "11:40": (1.0998, 1.1006, 1.0997, 1.1005),
               "11:45": (1.1004, 1.1010, 1.1003, 1.1008)}
    _, trades = run(session)
    t = next(x for x in trades if x["direction"] == "long")
    assert t["entry"] == pytest.approx(1.1004)
    assert t["sl"] == pytest.approx(1.0984)
    assert t["tp"] == pytest.approx(1.1004 + 2 * 0.0020)


def test_no_trade_after_the_entry_window_for_a_first_trade():
    session = {**SWING, "17:30": (1.1001, 1.1016, 1.1000, 1.1012), "17:35": (1.1012, 1.1014, 1.1000, 1.1002),
               "17:40": (1.1002, 1.1003, 1.0994, 1.0995)}
    _, trades = run(session)
    assert not [t for t in trades if t["direction"] == "short"]


def test_second_trade_needs_a_genuine_loss_and_a_fresh_sweep():
    session = short_setup(**{
        "11:45": (1.0996, 1.0997, 1.0992, 1.0993),
        "12:00": (1.1000, 1.1018, 1.1000, 1.1012),   # through H: stopped out at 1.1016; the new high is 1.1018
        "12:30": (1.1000, 1.1002, 1.0995, 1.0999),   # a swing low (1.0995) under the flat candles
        "13:00": (1.1001, 1.1021, 1.1000, 1.1012),   # sweeps 1.1018; H = 1.1021
        "13:05": (1.1012, 1.1013, 1.1000, 1.1002),
        "13:10": (1.1002, 1.1003, 1.0993, 1.0994),   # MSS under 1.0995
        "13:15": (1.1008, 1.1009, 1.1000, 1.1002),   # entry 1.1008, stop 1.1021: 13 pips
    })
    _, trades = run(session)
    shorts = [t for t in trades if t["direction"] == "short"]
    assert len(shorts) == 2
    assert shorts[0]["exit_reason"] == EXIT_SL
    assert shorts[1]["entry_utc"] == str(ist_time(DAY, "13:15"))
    assert shorts[1]["sl"] == pytest.approx(1.1021)


def test_no_second_trade_after_a_time_exit_or_a_win():
    session = short_setup(**{"11:45": (1.0996, 1.0997, 1.0992, 1.0993), "12:00": (1.0993, 1.0994, 1.0950, 1.0955),
                             "13:00": (1.1001, 1.1030, 1.1000, 1.1012), "13:05": (1.1012, 1.1013, 1.0950, 1.0960)})
    _, trades = run(session)
    shorts = [t for t in trades if t["direction"] == "short"]
    assert [t["exit_reason"] for t in shorts] == [EXIT_TP]


def test_first_side_only_keeps_the_side_that_completed_first():
    session = short_setup(**{"11:45": (1.0996, 1.0997, 1.0994, 1.0995),
                             "12:30": (1.0995, 1.0996, 1.0984, 1.0988),
                             "12:35": (1.0988, 1.1000, 1.0986, 1.1000),
                             "12:40": (1.1000, 1.1003, 1.0998, 1.1002),
                             "12:45": (1.1001, 1.1002, 1.1000, 1.1001)})
    _, both = run(session)
    _, one = run(session, cfg(first_side_only=True))
    assert {t["direction"] for t in one} == {"short"}
    assert len(both) >= len(one)


def view(*candles):
    o, h, l, c = (np.array(x) for x in zip(*candles))
    return View(o, h, l, c, 1.0)


M = dict(partial_variant="a", partial_fraction=0.5, partial_stall_candles=2, partial_sideways_candles=4)


def test_both_stop_and_target_in_one_candle_is_a_stop():
    out = manage(view((100, 111, 79, 100), (100, 100, 100, 100)), 0, 100, 110, 80, 2, [], M)
    assert (out.reason, out.gross_r) == (EXIT_SL, -1)


def test_target_and_time_exit():
    out = manage(view((100, 101, 79, 90)), 0, 100, 110, 80, 1, [], M)
    assert (out.reason, out.gross_r) == (EXIT_TP, 2)
    out = manage(view((100, 101, 99, 100), (97, 98, 96, 97), (95, 96, 94, 95)), 0, 100, 110, 80, 2, [], M)
    assert (out.reason, out.exit_price) == (EXIT_TIME, 95)  # the open of the exit candle


def test_a_gap_through_the_stop_fills_at_the_open():
    out = manage(view((100, 101, 99, 100), (115, 116, 114, 115)), 0, 100, 110, 80, 2, [], M)
    assert (out.exit_price, out.gross_r) == (115, -1.5)


def test_partial_variant_b_at_first_touch_then_breakeven():
    candles = view((100, 101, 94, 95), (95, 100.5, 94, 99))
    out = manage(candles, 0, 100, 110, 80, 2, [(90, 95)], {**M, "partial_variant": "b"})
    assert out.partial_taken and out.partial_price == 95
    assert (out.reason, out.exit_price) == (EXIT_BE, 100)
    assert out.gross_r == pytest.approx(0.5 * 0.5)  # half banked +0.5R, half at 0


def test_partial_variant_b_runs_on_to_the_target():
    out = manage(view((100, 100, 94, 95), (95, 96, 79, 80)), 0, 100, 110, 80, 2, [(90, 95)], {**M, "partial_variant": "b"})
    assert out.reason == EXIT_TP
    assert out.gross_r == pytest.approx(0.5 * 0.5 + 0.5 * 2)


def test_partial_variant_c_needs_a_stall_and_fills_at_the_next_open():
    candles = view((100, 101, 94, 94.5), (94.5, 95.5, 94, 95), (95, 95.5, 94.5, 95.2), (94, 96, 79, 80))
    out = manage(candles, 0, 100, 110, 80, 4, [(90, 95)], {**M, "partial_variant": "c"})
    assert out.partial_taken and out.partial_index == 3 and out.partial_price == 94  # two up-closes in the zone
    assert out.reason == EXIT_TP


def test_partial_variant_c_sideways_counts_four_candles():
    flat = (94, 94.5, 93.5, 94)  # down or level closes inside the zone: never "against"
    candles = view((100, 101, 94, 94), flat, flat, flat, (93, 96, 79, 80))
    out = manage(candles, 0, 100, 110, 80, 5, [(90, 95)], {**M, "partial_variant": "c"})
    assert out.partial_index == 4


def test_partial_variant_c_a_close_through_the_zone_is_no_partial():
    candles = view((100, 101, 94, 89), (89, 90, 79, 80))
    out = manage(candles, 0, 100, 110, 80, 2, [(90, 95)], {**M, "partial_variant": "c"})
    assert not out.partial_taken and out.reason == EXIT_TP


def test_no_look_ahead_future_candles_change_nothing():
    """Cut the data at the end of the day: every trade up to then is unchanged by what follows."""
    full = day_frame(short_setup(**{"11:45": (1.0996, 1.0997, 1.0992, 1.0993)}))
    extra = full.iloc[-300:].copy()
    extra.index = extra.index + pd.Timedelta(days=2)
    extra[["high"]] = 2.0
    a = Run("EURUSD", full, cfg(partial_variant="c")).run()
    b = Run("EURUSD", pd.concat([full, extra]), cfg(partial_variant="c")).run()
    keys = ["entry", "sl", "tp", "exit_price", "exit_reason"]
    assert [[t[k] for k in keys] for t in a] == [[t[k] for k in keys] for t in b[:len(a)]]


def test_results_for_a_day_do_not_depend_on_the_day_after():
    today = day_frame(short_setup(**{"11:45": (1.0996, 1.0997, 1.0992, 1.0993)}))
    cut = today[today.index < ist_time(DAY, "12:00")]
    a = Run("EURUSD", cut, cfg())
    a.run()
    assert [d for d in a.detections if d["kind"] == "mss"]  # the MSS shows with nothing after it


# ---------------------------------------------------------------- costs
def test_commission_per_pair():
    assert commission_in_price(pair_info("EURUSD"), 1.1) == pytest.approx(0.00004)  # 0.4 pip
    assert commission_in_price(pair_info("USDJPY"), 150.0) == pytest.approx(0.006)  # 0.6 of a 0.01 pip: $4 at 150
    assert commission_in_price(pair_info("USDCAD"), 1.37) == pytest.approx(4 * 1.37 / 100000)
    assert commission_in_price(pair_info("XAUUSD"), 4000.0) == pytest.approx(0.04)  # 100 oz
    with pytest.raises(ValueError):
        commission_in_price(Pair("EURGBP", 0.0001, 5, 100000, 1, 50), 0.87)


def test_net_r_and_double_cost():
    pair = Pair("EURUSD", 0.0001, 5, 100000, 0.6, 50)
    cost = cost_in_price(pair, 1.1)  # 0.6 pip + 0.4 pip
    assert cost == pytest.approx(0.0001)
    assert net_r(2.0, cost, 0.0010) == pytest.approx(1.9)  # 1 pip on a 10-pip stop is 0.1R
    assert cost_in_price(pair, 1.1, multiplier=2) == pytest.approx(0.0002)


# ---------------------------------------------------------------- statistics
def test_streak_and_drawdown():
    r = np.array([1, -1, -1, 2, -1, -1, -1, 0.5])
    assert longest_losing_streak(r) == 3
    assert max_drawdown(r) == pytest.approx(3)
    assert max_drawdown(np.array([-1, -1])) == pytest.approx(2)


def test_stats_confidence_interval():
    frame = pd.DataFrame({"r_net": [1.0, -1.0, 1.0, -1.0], "r_gross": [1.1, -0.9, 1.1, -0.9], "partial_taken": [True, False, False, False]})
    s = stats(frame)
    assert s["expectancy_r"] == 0
    assert s["win_rate"] == 0.5
    half = 1.96 * np.std([1, -1, 1, -1], ddof=1) / 2
    assert s["ci95_high"] == pytest.approx(half)
    assert s["partial_rate"] == 0.25


# ---------------------------------------------------------------- tuning options (4 Nov 2026)
def test_partial_at_a_fixed_r_then_breakeven():
    out = manage(view((100, 100, 94, 95), (95, 100.5, 94, 99)), 0, 100, 110, 80, 2, [], {**M, "partial_variant": "r", "partial_at_r": 0.5})
    assert out.partial_taken and out.partial_price == 95  # 0.5R on a 10-point stop
    assert (out.reason, out.gross_r) == (EXIT_BE, pytest.approx(0.25))


def test_partial_at_r_without_breakeven_keeps_the_stop():
    cfg_r = {**M, "partial_variant": "r", "partial_at_r": 1.0, "partial_move_to_be": False}
    out = manage(view((100, 100, 89, 90), (90, 111, 89, 110)), 0, 100, 110, 80, 2, [], cfg_r)
    assert out.partial_taken and out.reason == EXIT_SL
    assert out.gross_r == pytest.approx(0.5 * 1 + 0.5 * -1)


def test_partial_at_or_past_the_target_is_just_the_target():
    out = manage(view((100, 100, 79, 80)), 0, 100, 110, 80, 1, [], {**M, "partial_variant": "r", "partial_at_r": 2.0})
    assert not out.partial_taken and out.reason == EXIT_TP


def test_breakeven_at_r_without_a_partial():
    out = manage(view((100, 100, 94, 95), (95, 101, 94, 100)), 0, 100, 110, 80, 2, [], {**M, "breakeven_at_r": 0.5})
    assert not out.partial_taken and (out.reason, out.gross_r) == (EXIT_BE, 0)


def test_the_sweep_candle_can_be_the_mss_when_allowed():
    session = {**SWING, "11:30": (1.1001, 1.1016, 1.0994, 1.0995), "11:35": (1.0996, 1.0997, 1.0990, 1.0992)}
    _, allowed = run(session, cfg(mss_on_extreme_candle=True))
    _, refused = run(session, cfg(mss_on_extreme_candle=False))
    assert [t["signal_utc"] for t in allowed if t["direction"] == "short"] == [str(ist_time(DAY, "11:30"))]
    assert not [t for t in refused if t["direction"] == "short" and t["signal_utc"] == str(ist_time(DAY, "11:30"))]


def test_higher_timeframe_structure_uses_only_confirmed_swings():
    # H1 candles: two rising swing lows and highs, then the state is "up"; it must not be known before confirmation
    hours = pd.date_range("2026-01-05 00:00", periods=14, freq="1h")
    highs = [5, 6, 9, 6, 5, 6, 7, 11, 7, 6, 7, 8, 9, 10]
    lows = [3, 2, 1, 2, 3, 4, 5, 6, 5, 3, 4, 5, 6, 7]
    rows = []
    for t, h, l in zip(hours, highs, lows):
        for m in range(0, 60, 5):
            rows.append((t + pd.Timedelta(minutes=m), (h + l) / 2, h, l, (h + l) / 2))
    frame = pd.DataFrame(rows, columns=["utc", "open", "high", "low", "close"]).set_index("utc")
    known, state = Run.structure(frame, "H1")
    # swing highs at 2 (9) and 7 (11): higher. Swing lows at 2 (1) and 9 (3): higher. The last needs hours 10, 11 closed.
    up_from = int(pd.Timestamp("2026-01-05 12:00").timestamp())
    assert state[-1] == 1 and known[-1] == up_from
    assert all(s != 1 for k, s in zip(known, state) if k < up_from)
