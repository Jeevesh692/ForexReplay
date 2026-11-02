"""Detection on small made-up price series, each small enough to check by hand."""

import lzma
import struct
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from backtester import detect as d
from backtester.download_data import decode_bi5_candles, to_m5, utc_to_server
from backtester.data import adr_on, adr_table, dst_state, ist_time
from backtester.sr_zones import SRMap, cluster, count_bounces


def a(*values):
    return np.array(values, dtype=float)


def test_my_swing_low_needs_only_the_two_candles_before_it():
    low = a(5, 4, 3, 3.5, 2.9, 3.0, 2.95)
    assert list(d.swing_lows(low, 2, 0)) == [2, 4]  # 2: below 5, 4. 4: below 3, 3.5. 6 is not below 2.9
    assert 3 not in d.swing_lows(low, 2, 0)


def test_ties_are_not_swing_lows_on_the_left():
    assert list(d.swing_lows(a(3, 3, 3, 2, 2), 2, 0)) == [3]  # the second 2 ties the first


def test_fractal_needs_right_side_and_is_confirmed_only_later():
    low = a(5, 4, 3, 4, 5, 6)
    assert list(d.swing_lows(low, 2, 2)) == [2]
    assert list(d.swing_lows(a(5, 4, 3, 4), 2, 2)) == []  # only one candle after it: never confirmed in this data
    pivots = d.swing_lows(low, 2, 2)
    assert d.latest_swing(pivots, before=5, at=3, right=2) is None  # at candle 3 the swing is not yet usable
    assert d.latest_swing(pivots, before=5, at=4, right=2) == 2


def test_latest_swing_is_strictly_before_the_candle():
    pivots = np.array([2, 7])
    assert d.latest_swing(pivots, before=7, at=9) == 2
    assert d.latest_swing(pivots, before=8, at=9) == 7


def test_session_range_uses_wicks():
    assert d.session_range(a(1, 3, 2), a(0.5, 1, 0.2), 0, 3) == (3.0, 0.2)
    assert d.session_range(a(1), a(1), 1, 1) is None


def test_sweep_any_distance_by_default_and_the_extreme_updates():
    s = d.find_sweep(a(9, 10.1, 12, 11), 10, 0, 4)
    assert (s.start, s.extreme_at, s.extreme, s.dead) == (1, 2, 12.0, False)
    assert d.find_sweep(a(9, 10), 10, 0, 2) is None  # equal is not above


def test_sweep_with_playbook_limits():
    assert d.find_sweep(a(10.1), 10, 0, 1, p=0.2) is None
    assert d.find_sweep(a(10.2), 10, 0, 1, p=0.2).start == 0
    assert d.find_sweep(a(10.2, 11), 10, 0, 2, p=0.2, pmax=0.5).dead


def test_displacement_body_and_range():
    o, h, l, c = a(1, 1, 1), a(2, 2, 1.2), a(1, 1, 1), a(1.7, 1.2, 1.2)
    assert list(d.is_displacement(o, h, l, c, min_range=0.5)) == [True, False, False]


def test_fvg_both_ways_and_minimum():
    high, low = a(1, 2, 3, 3.5), a(0.5, 1.5, 1.2, 3)
    found = d.find_fvgs(high, low)
    assert [(f.index, f.direction, f.bottom, f.top) for f in found] == [(2, "bull", 1.0, 1.2), (3, "bull", 2.0, 3.0)]
    assert found[1].ce == 2.5
    assert [f.index for f in d.find_fvgs(high, low, min_size=0.5)] == [3]
    bear = d.find_fvgs(a(5, 4, 3), a(4.5, 3.5, 2))
    assert (bear[0].direction, bear[0].bottom, bear[0].top) == ("bear", 3.0, 4.5)
    assert d.latest_fvg(found, "bull", 2).index == 2


def test_order_block_is_the_last_opposite_candle():
    o, c = a(2, 1, 1.5, 1.6), a(1, 1.5, 1.2, 3)
    assert d.order_block(o, c, 3, "bull") == 2
    assert d.order_block(a(1, 1, 1, 1, 1), a(2, 2, 2, 2, 2), 4, "bull") is None


def test_mss_mine_is_a_close_never_a_wick():
    assert d.mss_mine(a(5, 4.1, 3.9), 4.0, 0, 3) == 2
    assert d.mss_mine(a(5, 4.1), 4.0, 0, 2) is None


def test_mss_playbook_needs_displacement_and_fvg():
    #            0    1    2    3    4
    o = a(10.0, 10.5, 10.4, 9.6, 9.3)
    h = a(10.6, 10.6, 10.45, 9.65, 9.35)
    l = a(9.9, 10.3, 9.6, 9.3, 8.9)
    c = a(10.5, 10.4, 9.6, 9.3, 9.0)
    # candle 2 closes under the reference, but its gap only exists once candle 3 has closed: the MSS is 3
    assert d.mss_playbook(o, h, l, c, sweep_at=1, reference=9.8, max_candles=12, displacement_range=0.5, fvg_min=0.01) == 3
    assert d.mss_playbook(o, h, l, c, 1, 9.8, 12, 5.0, 0.01) is None  # no candle is big enough
    assert d.mss_playbook(o, h, l, c, 1, 8.0, 12, 0.5, 0.01) is None  # never closes below


def test_mirror_view_turns_a_long_into_a_short():
    o, h, l, c = d.mirror_view(a(1), a(2), a(0.5), a(1.5))
    assert (o[0], h[0], l[0], c[0]) == (-1, -0.5, -2, -1.5)


def test_levels():
    assert d.previous_day(a(2, 3), a(1, 1.5), 1) == (2.0, 1.0, 1.5)
    assert d.round_levels(1.1695, 1.1755, 0.005) == [1.17, 1.175]
    assert d.round_levels(1.171, 1.174, 0.005) == []


# ---------------------------------------------------------------- clocks
def test_ist_windows_and_dst_state():
    assert ist_time("2026-01-15", "05:30") == pd.Timestamp("2026-01-15 00:00")
    assert ist_time("2026-07-15", "11:30") == pd.Timestamp("2026-07-15 06:00")  # IST has no daylight saving
    assert dst_state(pd.Timestamp("2026-01-15 12:00")) == "winter"
    assert dst_state(pd.Timestamp("2026-07-15 12:00")) == "summer"
    assert dst_state(pd.Timestamp("2026-03-20 12:00")) == "mismatch"  # US moved on 8 Mar, UK on 29 Mar
    assert dst_state(pd.Timestamp("2026-10-28 12:00")) == "mismatch"  # UK moved back on 25 Oct, US on 1 Nov


def daily_frame(ranges, start="2026-01-05"):
    """One flat M5 day per entry, 21:00 to 21:00 UTC (17:00 New York in winter is 22:00 UTC)."""
    rows = []
    for k, span in enumerate(ranges):
        day = pd.Timestamp(start) + pd.Timedelta(days=k)
        for m in range(0, 24 * 60, 5):
            t = day + pd.Timedelta(hours=-2, minutes=m)  # 22:00 UTC the evening before = 00:00 server
            rows.append((t, 1.0, 1.0 + span, 1.0, 1.0))
    return pd.DataFrame(rows, columns=["utc", "open", "high", "low", "close"]).set_index("utc")


def test_adr_is_the_last_ten_completed_days_never_today():
    ranges = [0.01] * 10 + [0.1, 0.5]
    frame = daily_frame(ranges)
    table = adr_table(frame)
    tenth = pd.Timestamp("2026-01-15 12:00")  # the 11th day: its own 0.1 must not count
    assert adr_on(table, tenth) == pytest.approx(0.01)
    twelfth = pd.Timestamp("2026-01-16 12:00")
    assert adr_on(table, twelfth) == pytest.approx((9 * 0.01 + 0.1) / 10)


# ---------------------------------------------------------------- data conversion
def test_m5_built_from_minutes_and_server_clock():
    idx = pd.date_range("2026-01-05 10:00", periods=7, freq="1min")
    m = pd.DataFrame({"open": range(1, 8), "high": range(2, 9), "low": range(0, 7), "close": range(1, 8), "spread": 1.0}, index=idx, dtype=float)
    m5 = to_m5(m)
    assert list(m5.index) == [pd.Timestamp("2026-01-05 10:00"), pd.Timestamp("2026-01-05 10:05")]
    assert tuple(m5.iloc[0][["open", "high", "low", "close", "minutes"]]) == (1, 6, 0, 5, 5)
    assert utc_to_server(pd.DatetimeIndex(["2026-01-05 22:00"]))[0] == pd.Timestamp("2026-01-06 00:00")  # winter: UTC + 2
    assert utc_to_server(pd.DatetimeIndex(["2026-07-06 21:00"]))[0] == pd.Timestamp("2026-07-07 00:00")  # summer: UTC + 3


def test_dukascopy_decoder():
    record = struct.pack(">5if", 60, 108500, 108510, 108490, 108520, 3.5)
    frame = decode_bi5_candles(lzma.compress(record), datetime(2026, 1, 5, tzinfo=timezone.utc), 0.00001)
    assert frame.index[0] == pd.Timestamp("2026-01-05 00:01")
    assert frame["high"].iloc[0] == pytest.approx(1.0852)
    assert frame["close"].iloc[0] == pytest.approx(1.0851)


# ---------------------------------------------------------------- S/R zones
def test_cluster_takes_the_fullest_group_without_overlap():
    groups = cluster([1.0, 1.01, 1.02, 1.5, 1.505, 2.0], 0.03)
    assert groups[0] == (1.0, 1.02, 3)
    assert (1.5, 1.505, 2) in groups
    assert (2.0, 2.0, 1) in groups


def test_bounce_needs_the_move_away_before_a_close_through():
    #  starts above the zone 1.0-1.1, dips in, rises 0.2 clear: one bounce
    high = a(1.5, 1.3, 1.15, 1.35)
    low = a(1.3, 1.1, 1.05, 1.15)
    close = a(1.4, 1.2, 1.12, 1.3)
    assert count_bounces(high, low, close, np.arange(4), 1.0, 1.1, 0.2) == [3]
    # a close through the bottom first: the side swaps, so the later rise above is no bounce from above
    close2 = a(1.4, 1.2, 0.95, 1.05)
    low2 = a(1.3, 1.1, 0.92, 0.95)
    assert count_bounces(a(1.5, 1.3, 1.15, 1.35), low2, close2, np.arange(4), 1.0, 1.1, 0.2) == []


def test_flip_counts_a_bounce_from_the_other_side():
    # above, closes through to below, then falls 0.2 under the zone: the zone flipped
    high = a(1.3, 1.12, 0.98, 0.9)
    low = a(1.2, 0.95, 0.9, 0.75)
    close = a(1.25, 0.97, 0.92, 0.78)
    assert count_bounces(high, low, close, np.arange(4), 1.0, 1.1, 0.2) == [3]


def zone_frame():
    """Five days of a price bouncing between 1.1000 and 1.1100 every two hours."""
    index = pd.date_range("2026-01-05 00:00", periods=5 * 288, freq="5min")
    wave = 1.105 + 0.005 * np.sin(np.arange(len(index)) * 2 * np.pi / 48)
    return pd.DataFrame({"open": wave, "high": wave + 0.0002, "low": wave - 0.0002, "close": wave}, index=index)


SR = dict(sr_lookback_days=4, sr_pivot_timeframe="M15", sr_pivot_bars=3, sr_zone_max_width=0.05, sr_bounce_min=0.10,
          sr_half_life_hours=24, sr_round_bonus=0.5, sr_min_strength=1.5, sr_min_bounces=2)


def test_zones_appear_at_the_turning_prices_and_ignore_the_future():
    frame = zone_frame()
    t = int(pd.Timestamp("2026-01-08 00:00").timestamp())
    zones = SRMap(frame, SR, 0.005).zones_at(t, adr10=0.01)
    assert zones and all(z.bounces >= 2 for z in zones)
    assert any(z.bottom < 1.1 + 0.0005 for z in zones) and any(z.top > 1.11 - 0.0005 for z in zones)
    # the same moment with every later candle removed gives exactly the same zones
    cut = SRMap(frame[frame.index < pd.Timestamp("2026-01-08 00:00")], SR, 0.005).zones_at(t, adr10=0.01)
    assert [(z.bottom, z.top, z.bounces) for z in cut] == [(z.bottom, z.top, z.bounces) for z in zones]
