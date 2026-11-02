"""The Asia Sweep, exactly as ASIA_SWEEP_RULES.md says. Rule numbers in the comments refer to that file.

Written once, for the short side. The long side runs the same code on prices turned upside down
(detect.mirror_view), so the two sides cannot drift apart.

Time flows one way here: the walk goes candle by candle, a decision at candle i reads nothing after i, and
an entry fills at the open of i + 1. Stops and targets are checked from the entry candle on.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .costs import cost_in_price
from .data import adr_on, adr_table, daily_candles, dst_state, ist_time, pair_info, server_dates, uk_summer
from .detect import latest_swing, mirror_view, mss_playbook, swing_highs, swing_lows
from .sr_zones import SRMap

EXIT_SL, EXIT_TP, EXIT_BE, EXIT_TIME = "sl", "tp", "breakeven", "time"


@dataclass
class View:
    """One side's candles. For longs, prices are negated and high and low swap."""
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    sign: float  # +1 short view, -1 long view: real price = sign * view price
    swings: np.ndarray = field(default=None)  # the "swing low" pivots of this view (rule 4.1)


@dataclass
class Outcome:
    exit_index: int
    exit_price: float
    reason: str
    gross_r: float
    partial_taken: bool = False
    partial_index: int | None = None
    partial_price: float | None = None
    partial_gross_r: float = 0.0


def view_zones(zones, sign: float) -> list[tuple[float, float]]:
    """(bottom, top) in the view's prices: a real resistance is a support for the mirrored long."""
    if sign > 0:
        return [(z.bottom, z.top) for z in zones]
    return [(-z.top, -z.bottom) for z in zones]


def manage(v: View, entry_i: int, entry: float, stop: float, target: float, exit_i: int, zones: list, cfg: dict) -> Outcome:
    """Walk a short trade from its entry candle to its exit. Rule of thumb: when one candle leaves the order
    of events unknown, the worse order is assumed (playbook 2.11 rule 3).

    zones: (bottom, top) supports between entry and target, nearest first. Empty for variant a."""
    risk = stop - entry
    fraction = cfg["partial_fraction"]
    variant = cfg["partial_variant"]
    zones = list(zones) if variant != "a" else []
    sl = stop
    done = None  # (index, price) of the partial
    pending = False  # stall confirmed at the last close: partial at this candle's open
    against = sideways = 0
    touched = False

    def result(i: int, price: float, reason: str) -> Outcome:
        final = (entry - price) / risk
        if done is None:
            return Outcome(i, price, reason, final)
        banked = (entry - done[1]) / risk
        return Outcome(i, price, reason, fraction * banked + (1 - fraction) * final, True, done[0], done[1], banked)

    for i in range(entry_i, exit_i):
        o, h, l, c = v.o[i], v.h[i], v.l[i], v.c[i]
        # A gap through the stop fills at the open, worse than the stop.
        if i > entry_i and o >= sl:
            return result(i, o, EXIT_BE if done else EXIT_SL)
        if pending:  # 7.3: the stall was seen at the close, so the market order fills at this open
            done, pending = (i, o), False
            sl = entry  # 7.1: half closed, stop to breakeven
        if h >= sl:  # the stop comes first, even if the target is in the same candle (2.11 rule 3)
            return result(i, sl, EXIT_BE if done else EXIT_SL)
        if done is None and zones:
            bottom, top = zones[0]
            if variant == "b" and l <= top:  # first touch: taken at the zone's near edge
                done = (i, top)
                sl = entry
                if h >= sl and (i > entry_i or h > entry):  # the same candle reached breakeven: order unknown, assume the worse one
                    return result(i, sl, EXIT_BE)
        if l <= target:
            return result(i, target, EXIT_TP)
        if done is None and zones and variant == "c":
            bottom, top = zones[0]
            if c < bottom:  # closed through the zone: it did not hold, the next one is the candidate
                zones.pop(0)
                touched, against, sideways = False, 0, 0
            elif l <= top or touched:
                if l > top:  # left the zone upward: no stall here
                    touched, against, sideways = False, 0, 0
                else:
                    touched = True
                    sideways += 1
                    if c > o:
                        against += 1
                    if against >= cfg["partial_stall_candles"] or sideways >= cfg["partial_sideways_candles"]:
                        pending = True
    # 9.1: still open: closed at the open of the time-exit candle
    if exit_i < len(v.o):
        return result(exit_i, v.o[exit_i], EXIT_TIME)
    last = len(v.o) - 1
    return result(last, v.c[last], EXIT_TIME)


class Run:
    """One pair under one configuration."""

    def __init__(self, pair: str, candles: pd.DataFrame, cfg: dict, reference_adr: pd.Series | None = None, sr_map: SRMap | None = None):
        self.pair = pair
        self.info = pair_info(pair)
        self.cfg = cfg
        self.candles = candles
        self.times = candles.index.values.astype("datetime64[s]").astype(np.int64)
        o, h, l, c = (candles[k].values for k in ("open", "high", "low", "close"))
        left, right = cfg["swing_left_bars"], cfg["swing_right_bars"]
        self.short = View(o, h, l, c, 1.0, swing_lows(l, left, right))
        mo, mh, ml, mc = mirror_view(o, h, l, c)
        self.long = View(mo, mh, ml, mc, -1.0, swing_lows(ml, left, right))
        self.right = right
        self.adr = adr_table(candles)
        self.reference_adr = reference_adr  # EURUSD's, for the ADR-scaled stop limit (rule 6.5)
        self.sr = sr_map or SRMap(candles, cfg, self.info.round_grid_pips * self.info.pip)
        daily = daily_candles(candles)
        self.pd_mid = ((daily["high"] + daily["low"]) / 2).shift(1)
        self.news = self.load_news()
        self.trades: list[dict] = []
        self.skipped: list[dict] = []
        self.detections: list[dict] = []

    def load_news(self) -> np.ndarray | None:
        if not self.cfg["news_filter"]:
            return None
        if not self.cfg["news_file"]:
            raise ValueError("news_filter is on but news_file is empty: there is no calendar in the repo yet")
        table = pd.read_csv(self.cfg["news_file"], parse_dates=["utc"])
        wanted = {self.pair[:3], self.pair[3:]}
        return np.sort(table[table["currency"].isin(wanted)]["utc"].values.astype("datetime64[s]").astype(np.int64))

    def index_at(self, moment: pd.Timestamp) -> int:
        return int(np.searchsorted(self.times, int(moment.timestamp())))

    def moment(self, date, clock: str, shift: bool) -> pd.Timestamp:
        t = ist_time(date, clock)
        if shift and self.cfg["time_anchor"] == "london" and uk_summer(t):
            t -= pd.Timedelta(hours=1)  # rule 2.4
        return t

    def max_stop(self, utc: pd.Timestamp) -> float:
        """Rules 6.4, 6.5: pips for EURUSD and GBPUSD; elsewhere the same share of ADR10 that 13 pips is of EURUSD's."""
        cfg = self.cfg
        adr = adr_on(self.adr, utc)
        if cfg["max_sl_fraction"] is not None:
            return cfg["max_sl_fraction"] * adr
        modes = cfg["max_sl_mode"]
        if modes.get(self.pair, modes["default"]) == "pips":
            return cfg["max_sl_pips"] * self.info.pip
        reference = adr_on(self.reference_adr, utc) if self.reference_adr is not None else float("nan")
        if np.isnan(reference):
            reference = 0.0070  # no EURUSD candles that day: about its long-run ADR10
        return cfg["max_sl_pips"] * 0.0001 / reference * adr

    def zones_for(self, v: View, utc_seconds: int, entry: float, target: float, adr10: float) -> list:
        """Supports between entry and target known at the entry moment, nearest first (rule 7.3)."""
        if self.cfg["partial_variant"] == "a":
            return []
        found = [z for z in view_zones(self.sr.zones_at(utc_seconds, adr10), v.sign) if z[1] < entry and z[0] > target]
        return sorted(found, key=lambda z: -z[1])

    def tightened_stop(self, v: View, utc_seconds: int, entry: float, extreme_at: int, mss_i: int, max_stop: float, adr10: float) -> float | None:
        """Rule 6.3 (off by default): a stop just above the highest resistance, or lower high, within the limit."""
        cands = [z[1] for z in view_zones(self.sr.zones_at(utc_seconds, adr10), v.sign) if z[0] > entry]
        highs = swing_highs(v.h[extreme_at + 1:mss_i + 1], 2, 2)
        cands += [float(v.h[extreme_at + 1 + k]) for k in highs]
        good = [p for p in cands if p > entry and p - entry <= max_stop]
        return max(good) if good else None

    def filtered(self, v: View, i: int, H_at: int, ref: float, adr10: float, cfg: dict) -> bool:
        """Playbook MSS (rule 4.6, off by default): does this close also have the displacement and FVG?"""
        if cfg["mss_mode"] != "playbook":
            return False
        found = mss_playbook(v.o, v.h, v.l, v.c, H_at, ref, cfg["mss_max_candles"], cfg["displacement_m5_adr"] * adr10,
                             cfg["fvg_min_adr"] * adr10, cfg["displacement_body"])
        return found != i

    def run_side(self, v: View, level: float, date, frame: dict, adr10: float) -> list[dict]:
        cfg = self.cfg
        side = "short" if v.sign > 0 else "long"
        first_end, re_end, exit_i, start = frame["first_end"], frame["re_end"], frame["exit"], frame["start"]
        p = cfg["sweep_min_adr"] * adr10 if cfg["sweep_min_adr"] is not None else 0.0
        pmax = cfg["sweep_max_adr"] * adr10 if cfg["sweep_max_adr"] is not None else None
        taken: list[dict] = []
        losses = 0
        swept = False
        spent = False  # the MSS under this H was skipped: it needs a new high first
        H = 0.0
        H_at = -1
        i = start
        while i < (first_end if not losses else re_end):
            if not swept:
                if v.h[i] > level and v.h[i] >= level + p:  # 3.1, 3.3
                    swept, H, H_at, spent = True, float(v.h[i]), i, False
                    self.detections.append({"kind": "sweep", "side": side, "t": int(self.times[i]), "price": float(v.sign * level), "extreme": float(v.sign * H)})
                    if pmax is not None and H > level + pmax:
                        return taken
                    if not cfg["mss_on_extreme_candle"]:
                        i += 1
                        continue
                else:
                    i += 1
                    continue
            elif v.h[i] > H:  # 3.4, 4.3: H keeps updating, and the reference moves with it
                H, H_at, spent = float(v.h[i]), i, False
                if pmax is not None and H > level + pmax:
                    return taken
                if not cfg["mss_on_extreme_candle"]:
                    i += 1
                    continue
            pivot = latest_swing(v.swings, H_at, i, self.right)
            if spent or pivot is None or v.c[i] >= v.l[pivot] or self.filtered(v, i, H_at, float(v.l[pivot]), adr10, cfg):  # 4.2, 4.4
                i += 1
                continue
            ref = float(v.l[pivot])
            self.detections.append({"kind": "mss", "side": side, "t": int(self.times[i]), "price": float(v.sign * ref),
                                    "pivot_t": int(self.times[pivot]), "H": float(v.sign * H), "H_t": int(self.times[H_at])})
            entry_i = i + 1  # 5.1: fills at the open of the next candle
            if entry_i >= exit_i:
                return taken
            entry = float(v.o[entry_i])
            moment = self.candles.index[entry_i]
            seconds = int(self.times[entry_i])
            buffer = cfg["sl_buffer_pips"] * self.info.pip
            stop = H + buffer  # 5.2
            limit = self.max_stop(moment)
            why = None
            if stop - entry <= 0:
                why = "entry at or beyond the stop"
            elif stop - entry > limit:  # 6.1
                tightened = self.tightened_stop(v, seconds, entry, H_at, i, limit, adr10) if cfg["sl_tighten_to_resistance"] else None
                if tightened is None:
                    why = f"stop {(stop - entry) / self.info.pip:.1f} pips over the limit {limit / self.info.pip:.1f}"
                else:
                    stop = tightened
            if why:
                self.skipped.append({"date": str(date), "pair": self.pair, "side": side, "time_utc": str(moment), "reason": why})
                if cfg["after_skip"] == "dead":
                    return taken
                spent = True
                i += 1
                continue
            risk = stop - entry
            target = entry - cfg["rr"] * risk  # 5.4
            zones = self.zones_for(v, seconds, entry, target, adr10)
            out = manage(v, entry_i, entry, stop, target, exit_i, zones, cfg)
            taken.append(self.record(v, date, side, i, entry_i, entry, stop, target, out, adr10, len(taken) + 1))
            if out.reason == EXIT_SL and not out.partial_taken:  # 8.1: a genuine loss
                losses += 1
                if len(taken) >= cfg["max_trades_per_side"]:
                    return taken
                # 8.5: the second trade needs a fresh sweep, of the new high the stop-out made
                level = float(v.h[entry_i:out.exit_index + 1].max())
                swept, spent = False, False
                i = out.exit_index + 1  # 8.2: nothing while the first trade is open
                continue
            return taken  # 8.6
        return taken

    def record(self, v: View, date, side: str, mss_i: int, entry_i: int, entry: float, stop: float, target: float,
               out: Outcome, adr10: float, number: int) -> dict:
        cfg = self.cfg
        s = v.sign
        risk = stop - entry
        moment = self.candles.index[entry_i]
        cost = cost_in_price(self.info, s * entry, slippage_pips=cfg["slippage_pips"], per_lot=cfg["commission_per_lot"], multiplier=cfg["cost_multiplier"])
        return {
            "date": str(date), "pair": self.pair, "session": "Asia sweep (London)", "strategy": cfg["strategy"], "direction": side,
            "trade_of_side": number, "signal_utc": str(self.candles.index[mss_i]), "entry_utc": str(moment),
            "entry_ist": str(moment + pd.Timedelta(hours=5, minutes=30)), "entry": s * entry, "sl": s * stop, "tp": s * target,
            "sl_pips": risk / self.info.pip, "partial_taken": out.partial_taken,
            "partial_utc": str(self.candles.index[out.partial_index]) if out.partial_index is not None else "",
            "partial_price": s * out.partial_price if out.partial_price is not None else None,
            "exit_utc": str(self.candles.index[out.exit_index]), "exit_price": s * out.exit_price, "exit_reason": out.reason,
            "r_gross": out.gross_r, "cost_r": cost / risk, "r_net": out.gross_r - cost / risk, "adr10": adr10,
            "dst_state": dst_state(moment), "parameter_set": cfg["parameter_set"],
        }

    def run(self) -> list[dict]:
        cfg = self.cfg
        dates = sorted({d for d in (self.candles.index + pd.Timedelta(hours=5, minutes=30)).normalize()})
        for date in dates:
            day = date.date()
            a0 = self.index_at(ist_time(date, cfg["asia_start_ist"]))  # 2.4: the Asian start never moves
            a1 = self.index_at(self.moment(date, cfg["asia_end_ist"], True))
            if a1 - a0 < cfg["min_asia_candles"]:
                continue
            AH, AL = float(self.short.h[a0:a1].max()), float(self.short.l[a0:a1].min())  # 2.2
            first_moment = self.candles.index[a0]
            adr10 = adr_on(self.adr, first_moment)
            if np.isnan(adr10):
                continue
            self.detections.append({"kind": "asia", "t0": int(self.times[a0]), "t1": int(self.times[a1 - 1]) + 300, "high": AH, "low": AL})
            if date.weekday() in cfg["skip_weekdays"]:
                continue
            if cfg["asia_width_max_adr"] is not None and AH - AL > cfg["asia_width_max_adr"] * adr10:
                continue
            frame = {
                "start": self.index_at(self.moment(date, cfg["entry_start_ist"], True)),
                "first_end": self.index_at(self.moment(date, cfg["entry_end_ist"], True)),
                "re_end": self.index_at(self.moment(date, cfg["reentry_end_ist"], True)),
                "exit": self.index_at(self.moment(date, cfg["time_exit_ist"], True)),
            }
            if self.news is not None:
                blocked = self.news_blocks(frame)
                if blocked:
                    continue
            shorts = self.run_side(self.short, AH, day, frame, adr10)
            longs = self.run_side(self.long, -AL, day, frame, adr10)
            if cfg["htf_bias_filter"]:
                mid = self.day_mid(first_moment)
                price = float(self.short.o[a1]) if a1 < len(self.times) else float("nan")
                shorts = shorts if price < mid else []
                longs = longs if price > mid else []
            if cfg["first_side_only"] and shorts and longs:  # 8.8: the side completing its MSS first
                shorts, longs = (shorts, []) if shorts[0]["signal_utc"] <= longs[0]["signal_utc"] else ([], longs)
            today = sorted(shorts + longs, key=lambda t: t["entry_utc"])
            self.trades.extend(today[:2 if cfg["first_side_only"] else cfg["max_trades_per_day"]])
        return self.trades

    def news_blocks(self, frame: dict) -> bool:
        """[OPTION] 9.3, simple form: a high-impact release inside the day's trading window skips the day."""
        low, high = self.times[frame["start"]], self.times[min(frame["exit"], len(self.times) - 1)]
        at = np.searchsorted(self.news, low - self.cfg["news_minutes_before"] * 60)
        return at < len(self.news) and self.news[at] <= high

    def day_mid(self, moment: pd.Timestamp) -> float:
        day = pd.Timestamp(server_dates(pd.DatetimeIndex([moment]))[0])
        return float(self.pd_mid.get(day, float("nan")))
