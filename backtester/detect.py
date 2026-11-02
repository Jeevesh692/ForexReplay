"""The shared detection library: one function per term, every threshold an argument.

All functions work on plain numpy arrays of one timeframe, indexed by candle number. None of them reads
past the index it is given: anything that needs later candles says when it becomes usable.
Default definitions are PLAYBOOK_8_STRATEGIES.md section 2; the Asia Sweep's own versions are
ASIA_SWEEP_RULES.md section 4. Directions: "bull" and "bear".
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


# ---------------------------------------------------------------- swings
def swing_lows(low: np.ndarray, left: int = 2, right: int = 0) -> np.ndarray:
    """Candle numbers of swing lows: low strictly below the `left` candles before it, and at or below the
    `right` candles after it. Mine is left 2, right 0; the playbook's fractal is left 2, right 2.
    A swing is usable only once its right-side candles have closed: at candle number + right."""
    n = len(low)
    keep = np.ones(n, dtype=bool)
    keep[:left] = False
    for k in range(1, left + 1):
        keep[k:] &= low[k:] < low[:-k]
    for k in range(1, right + 1):
        keep[:-k] &= low[:-k] <= low[k:]
        keep[n - k:] = False  # no candle after it yet: it can never be confirmed in this data
    return np.flatnonzero(keep)


def swing_highs(high: np.ndarray, left: int = 2, right: int = 0) -> np.ndarray:
    """The mirror of swing_lows."""
    return swing_lows(-high, left, right)


def latest_swing(pivots: np.ndarray, before: int, at: int, right: int = 0) -> int | None:
    """The most recent pivot printed before candle `before`, among those confirmed by candle `at`."""
    k = int(np.searchsorted(pivots, before)) - 1
    while k >= 0 and pivots[k] + right > at:
        k -= 1
    return int(pivots[k]) if k >= 0 else None


# ---------------------------------------------------------------- sessions
def session_range(high: np.ndarray, low: np.ndarray, start: int, end: int) -> tuple[float, float] | None:
    """Highest high and lowest low of candles start..end-1, wicks included. None when there are none."""
    if end <= start:
        return None
    return float(high[start:end].max()), float(low[start:end].min())


# ---------------------------------------------------------------- sweeps
@dataclass
class Sweep:
    start: int  # the candle that first traded beyond the level
    extreme_at: int  # the candle that printed the extreme
    extreme: float
    dead: bool = False  # went past level + Pmax: a breakout, not a sweep


def find_sweep(high: np.ndarray, level: float, start: int, end: int, p: float = 0.0, pmax: float | None = None) -> Sweep | None:
    """Sweep of a high: the first candle in start..end-1 trading above level + p, then the extreme
    while it keeps making new highs. Sweep of a low: pass -low and -level. `p`=0 means any trade above it
    (strictly above); `pmax`=None means no maximum (rule 3.2). With the playbook's Pmax (2.6), a trade
    past level + Pmax kills it."""
    sweep = None
    for i in range(start, end):
        if sweep is None:
            if high[i] > level and high[i] >= level + p:
                sweep = Sweep(i, i, float(high[i]))
        elif high[i] > sweep.extreme:
            sweep.extreme, sweep.extreme_at = float(high[i]), i
        if sweep is not None and pmax is not None and sweep.extreme > level + pmax:
            sweep.dead = True
            return sweep
    return sweep


def accepted(close: np.ndarray, level: float, threshold: float, start: int, end: int) -> int | None:
    """Acceptance (playbook 2.6): the first candle closing above level + threshold. Mirror with negatives."""
    hits = np.flatnonzero(close[start:end] > level + threshold)
    return start + int(hits[0]) if len(hits) else None


# ---------------------------------------------------------------- displacement, FVG, order block
def is_displacement(open_: np.ndarray, high: np.ndarray, low: np.ndarray, close: np.ndarray,
                    min_range: float, body_ratio: float = 0.6) -> np.ndarray:
    """Body at least 60% of the range, and a range of at least min_range (playbook 2.7)."""
    span = high - low
    return (span >= min_range) & (np.abs(close - open_) >= body_ratio * span) & (span > 0)


@dataclass
class FVG:
    index: int  # candle 3, the one whose close creates it
    direction: str
    bottom: float
    top: float

    @property
    def ce(self) -> float:
        return (self.bottom + self.top) / 2


def find_fvgs(high: np.ndarray, low: np.ndarray, min_size: float = 0.0, start: int = 2, end: int | None = None) -> list[FVG]:
    """Three candles 1, 2, 3. Bullish: low of 3 above high of 1. Bearish: high of 3 below low of 1."""
    out = []
    for i in range(max(start, 2), len(high) if end is None else end):
        if low[i] > high[i - 2] and low[i] - high[i - 2] >= min_size:
            out.append(FVG(i, "bull", float(high[i - 2]), float(low[i])))
        elif high[i] < low[i - 2] and low[i - 2] - high[i] >= min_size:
            out.append(FVG(i, "bear", float(high[i]), float(low[i - 2])))
    return out


def latest_fvg(fvgs: list[FVG], direction: str, at: int) -> FVG | None:
    """The qualifying FVG whose candle 3 closed latest, not later than candle `at` (playbook 2.8)."""
    found = [f for f in fvgs if f.direction == direction and f.index <= at]
    return found[-1] if found else None


def order_block(open_: np.ndarray, close: np.ndarray, displacement_at: int, direction: str, lookback: int = 3) -> int | None:
    """Last down-close candle before a bullish displacement (up-close before a bearish), within `lookback`."""
    for i in range(displacement_at - 1, max(displacement_at - 1 - lookback, -1), -1):
        if (direction == "bull" and close[i] < open_[i]) or (direction == "bear" and close[i] > open_[i]):
            return i
    return None


# ---------------------------------------------------------------- MSS
def mss_mine(close: np.ndarray, reference: float, start: int, end: int) -> int | None:
    """Short side: the first candle in start..end-1 CLOSING below the reference swing low. A wick does not
    count, and no FVG or displacement is needed (rules 4.2, 4.4, 4.5). Long side: pass -close, -reference."""
    hits = np.flatnonzero(close[start:end] < reference)
    return start + int(hits[0]) if len(hits) else None


def mss_playbook(open_: np.ndarray, high: np.ndarray, low: np.ndarray, close: np.ndarray, sweep_at: int, reference: float,
                 max_candles: int, displacement_range: float, fvg_min: float, body_ratio: float = 0.6) -> int | None:
    """Short side of playbook 2.4: a close below the reference low within `max_candles` of the extreme's
    candle, AND a bearish displacement candle between the two (inclusive) that created a bearish FVG.
    The FVG must exist by the MSS candle. Long side: pass negated, swapped arrays (mirror_view)."""
    end = min(sweep_at + max_candles + 1, len(close))
    displaced = is_displacement(open_, high, low, close, displacement_range, body_ratio)
    for i in range(sweep_at + 1, end):
        if close[i] < reference:
            for k in range(sweep_at, i + 1):
                if displaced[k] and close[k] < open_[k]:
                    # the candle is the middle of the three, or the last: its gap must show by candle i
                    for f in find_fvgs(high, low, fvg_min, max(k, 2), min(k + 2, i + 1)):
                        if f.direction == "bear":
                            return i
    return None  # a close with no qualifying gap yet is not the MSS; a later close may be


def mirror_view(open_: np.ndarray, high: np.ndarray, low: np.ndarray, close: np.ndarray) -> tuple:
    """Prices upside down: a long setup becomes the same shape as a short one, so one code path does both."""
    return -open_, -low, -high, -close


# ---------------------------------------------------------------- levels
def previous_day(daily_high: np.ndarray, daily_low: np.ndarray, day: int) -> tuple[float, float, float]:
    """PDH, PDL, PDmid for day number `day` (from the day before it)."""
    pdh, pdl = float(daily_high[day - 1]), float(daily_low[day - 1])
    return pdh, pdl, (pdh + pdl) / 2


def round_levels(low: float, high: float, grid: float) -> list[float]:
    """Round numbers inside low..high on a grid (0.0050 for 00 and 50 levels on EURUSD)."""
    first = np.ceil(round(low / grid, 9))
    last = np.floor(round(high / grid, 9))
    return [round(float(k) * grid, 8) for k in np.arange(first, last + 1)]
