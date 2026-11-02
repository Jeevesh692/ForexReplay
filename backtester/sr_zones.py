"""Support/resistance zones, ASIA_SWEEP_RULES.md section 11.

A zone is a price range where pivots cluster and price has turned several times, not a single line.
Built from three sources: pivot clustering (highs and lows together, so a zone that flipped still counts),
bounce counting with decay over time, and Osler's hit-then-bounce test plus the round-number bonus.

`SRMap` holds one pair's candles; `zones_at(t)` uses only what had closed by moment t.
Note Osler's finding: strength ratings did not predict bounces. This score is unproven until calibrated.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .detect import round_levels, swing_highs, swing_lows


@dataclass
class Zone:
    bottom: float
    top: float
    pivots: int
    bounces: int
    strength: float


def m15_from_m5(m5: pd.DataFrame) -> pd.DataFrame:
    grouped = m5.groupby(m5.index.floor("15min"))
    return grouped.agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"))


def cluster(prices: list[float], width: float) -> list[tuple[float, float, int]]:
    """Group sorted prices lying within `width`: the fullest group first, no overlaps. (bottom, top, count)."""
    prices = sorted(prices)
    groups = []
    used = [False] * len(prices)
    while True:
        best, best_count, best_end = None, 0, None
        for i in range(len(prices)):
            if used[i]:
                continue
            j = i
            while j + 1 < len(prices) and not used[j + 1] and prices[j + 1] - prices[i] <= width:
                j += 1
            if j - i + 1 > best_count:
                best, best_count, best_end = i, j - i + 1, j
        if best is None:
            return groups
        groups.append((prices[best], prices[best_end], best_count))
        for k in range(best, best_end + 1):
            used[k] = True


def count_bounces(high: np.ndarray, low: np.ndarray, close: np.ndarray, times: np.ndarray,
                  bottom: float, top: float, bounce_min: float) -> list[int]:
    """Walk the candles over one zone. Returns the time of each bounce.

    A hit is a candle's range entering the zone. After a hit from above, a bounce is price reaching
    top + bounce_min before any candle closes below the bottom. A close through the zone swaps the side, and
    a bounce from the other side then counts too (a flip). Each hit gives at most one bounce."""
    side = None  # the side price is on: +1 above the zone, -1 below
    armed = False  # a hit is waiting for its bounce
    bounces = []
    for i in range(len(close)):
        inside = low[i] <= top and high[i] >= bottom
        if side is None:
            if close[i] > top:
                side = 1
            elif close[i] < bottom:
                side = -1
            continue
        if armed and ((side == 1 and high[i] >= top + bounce_min) or (side == -1 and low[i] <= bottom - bounce_min)):
            bounces.append(int(times[i]))
            armed = False
        if inside:  # after the bounce check: the bounce must come after the hit, not inside the same candle
            armed = True
        if side == 1 and close[i] < bottom:
            side = -1
        elif side == -1 and close[i] > top:
            side = 1
    return bounces


class SRMap:
    def __init__(self, m5: pd.DataFrame, settings: dict, grid: float):
        self.settings = settings
        self.grid = grid
        self.m5_time = (m5.index.values.astype("datetime64[s]").astype(np.int64))
        self.m5_high, self.m5_low, self.m5_close = m5["high"].values, m5["low"].values, m5["close"].values
        minutes = 15 if settings["sr_pivot_timeframe"] == "M15" else 5
        pivots = m15_from_m5(m5) if minutes == 15 else m5
        self.bar = minutes * 60
        self.right = settings["sr_pivot_bars"]
        self.p_time = pivots.index.values.astype("datetime64[s]").astype(np.int64)
        p_high, p_low = pivots["high"].values, pivots["low"].values
        hi = swing_highs(p_high, self.right, self.right)
        lo = swing_lows(p_low, self.right, self.right)
        order = np.argsort(np.concatenate([self.p_time[hi], self.p_time[lo]]), kind="stable")
        self.pivot_time = np.concatenate([self.p_time[hi], self.p_time[lo]])[order]
        self.pivot_price = np.concatenate([p_high[hi], p_low[lo]])[order]
        self.cache: dict = {}

    def zones_at(self, t: int, adr10: float) -> list[Zone]:
        """Qualifying zones as of moment t (UTC seconds), strongest first. No look-ahead: pivots count only
        after their right-side candles closed, and only M5 candles closed by t are walked."""
        key = (t, round(adr10, 8))
        if key in self.cache:
            return self.cache[key]
        s = self.settings
        since = t - s["sr_lookback_days"] * 86400
        # usable when pivot time + (right + 1) bars has passed
        usable = self.pivot_time + (self.right + 1) * self.bar <= t
        chosen = (self.pivot_time >= since) & usable
        groups = cluster(list(self.pivot_price[chosen]), s["sr_zone_max_width"] * adr10)
        a, b = np.searchsorted(self.m5_time, since), np.searchsorted(self.m5_time, t - 300, side="right")
        high, low, close, times = self.m5_high[a:b], self.m5_low[a:b], self.m5_close[a:b], self.m5_time[a:b]
        zones = []
        for bottom, top, count in groups:
            hits = count_bounces(high, low, close, times, bottom, top, s["sr_bounce_min"] * adr10)
            strength = sum(0.5 ** (((t - when) / 3600) / s["sr_half_life_hours"]) for when in hits)
            if round_levels(bottom, top, self.grid):
                strength += s["sr_round_bonus"]
            if strength >= s["sr_min_strength"] and len(hits) >= s["sr_min_bounces"]:
                zones.append(Zone(float(bottom), float(top), count, len(hits), float(strength)))
        zones.sort(key=lambda z: -z.strength)
        self.cache[key] = zones
        return zones
