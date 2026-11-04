"""Candles for the backtester: loading, clocks, daylight saving, ADR10.

Everything inside the backtester is UTC seconds, as in the app. IST is UTC + 5:30 all year, so it is
applied only when a window is turned into UTC (ist_time) or a time is printed (to_ist).

Two sources for one pair:
  fxcm         data_external/<PAIR>_M5_fxcm.csv.gz, 2012 onward (backtester/download_data.py)
  forexreplay  data/<PAIR>_M1_*.csv.gz, the FundedNext minutes the app replays, built into M5 here.
               Read only. Use this one to compare with manual trades and for the chart overlay.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import yaml

from forex_replay.datapipe import DATA_DIR, read_mt5_csv, server_to_utc

HERE = Path(__file__).resolve().parent
EXTERNAL = HERE.parent / "data_external"
IST_OFFSET = pd.Timedelta(hours=5, minutes=30)
LONDON, NEW_YORK = ZoneInfo("Europe/London"), ZoneInfo("America/New_York")
SERVER_OFFSET = pd.Timedelta(hours=7)  # server clock = New York + 7 hours


@dataclass(frozen=True)
class Pair:
    name: str
    pip: float
    digits: int
    contract_size: int
    spread_pips: float
    round_grid_pips: float


def load_yaml(path: str | Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


@lru_cache(maxsize=1)
def pair_table() -> dict:
    return load_yaml(HERE / "configs" / "pairs.yaml")


def pair_info(name: str) -> Pair:
    row = pair_table()[name]
    return Pair(name=name, pip=row["pip"], digits=row["digits"], contract_size=row["contract_size"],
                spread_pips=row["spread_pips"], round_grid_pips=row["round_grid_pips"])


def clean(frame: pd.DataFrame) -> pd.DataFrame:
    """Sorted, no duplicates, no candles the broken-data checks would refuse."""
    frame = frame[~frame.index.duplicated(keep="last")].sort_index()
    good = (frame["high"] >= frame[["open", "close"]].max(axis=1)) & (frame["low"] <= frame[["open", "close"]].min(axis=1))
    return frame[good]


def minutes_to_m5(minutes: pd.DataFrame) -> pd.DataFrame:
    grouped = minutes.groupby(minutes.index.floor("5min"))
    return grouped.agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"))


def load_candles(pair: str, source: str = "fxcm") -> pd.DataFrame:
    """UTC-indexed M5 bid candles: open, high, low, close. A candle is named by its open time."""
    if source == "fxcm":
        path = EXTERNAL / f"{pair}_M5_fxcm.csv.gz"
        if not path.exists():
            raise FileNotFoundError(f"{path.name}: run python -m backtester.download_data --pairs {pair}")
        raw = read_mt5_csv(path)
    elif source == "combined":
        # FXCM up to the first FundedNext candle, FundedNext from then on: about 2 years with the candles you replay last.
        mine = load_candles(pair, "forexreplay")
        try:
            older = load_candles(pair, "fxcm")
        except FileNotFoundError:
            return mine
        return pd.concat([older[older.index < mine.index[0]], mine])
    elif source == "forexreplay":
        paths = sorted(DATA_DIR.glob(f"{pair}_M1_*.csv.gz"))
        if not paths:
            raise FileNotFoundError(f"no M1 export for {pair} in data/")
        raw = pd.concat(read_mt5_csv(p) for p in paths)
    else:
        raise ValueError(f"unknown source {source}")
    frame = raw[["open", "high", "low", "close"]].copy()
    frame.index = server_to_utc(frame.index).tz_localize(None)
    frame.index.name = "utc"
    frame = clean(frame)
    return clean(minutes_to_m5(frame)) if source == "forexreplay" else frame


# ---------------------------------------------------------------- clocks
def ist_time(date, clock: str) -> pd.Timestamp:
    """IST date + 'HH:MM' -> the UTC moment."""
    return pd.Timestamp(date) + pd.Timedelta(hours=int(clock[:2]), minutes=int(clock[3:5])) - IST_OFFSET


def to_ist(utc: pd.Timestamp) -> pd.Timestamp:
    return utc + IST_OFFSET


def uk_summer(utc: pd.Timestamp) -> bool:
    return utc.tz_localize("UTC").tz_convert(LONDON).utcoffset() != pd.Timedelta(0)


def us_summer(utc: pd.Timestamp) -> bool:
    return utc.tz_localize("UTC").tz_convert(NEW_YORK).utcoffset() == pd.Timedelta(hours=-4)


def dst_state(utc: pd.Timestamp) -> str:
    """summer, winter, or mismatch: the weeks the US and UK clocks disagree (playbook section 1)."""
    uk, us = uk_summer(utc), us_summer(utc)
    return "mismatch" if uk != us else "summer" if uk else "winter"


def server_dates(index: pd.DatetimeIndex) -> np.ndarray:
    """The broker's trading day of each UTC time: the server clock's date (a day runs from 17:00 New York)."""
    server = index.tz_localize("UTC").tz_convert("America/New_York").tz_localize(None) + SERVER_OFFSET
    return server.normalize().values


# ---------------------------------------------------------------- ADR10
def daily_candles(candles: pd.DataFrame) -> pd.DataFrame:
    """Daily candles on the New York 17:00 close, as the app and the playbook define them."""
    grouped = candles.groupby(server_dates(candles.index))
    daily = grouped.agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"))
    daily["candles"] = grouped.size()
    return daily


def adr_table(candles: pd.DataFrame, days: int = 10, min_day_candles: int = 60) -> pd.Series:
    """For each trading day: mean high - low of the `days` COMPLETED days before it (never itself).
    A day with fewer than `min_day_candles` M5 candles (a holiday stub) is not counted as a day."""
    daily = daily_candles(candles)
    full = daily[daily["candles"] >= min_day_candles]
    ranges = (full["high"] - full["low"]).rolling(days).mean().shift(1)
    return ranges.reindex(daily.index).ffill()


def adr_on(table: pd.Series, utc: pd.Timestamp) -> float:
    """ADR10 in force at a moment: the one for that moment's trading day."""
    day = pd.Timestamp(server_dates(pd.DatetimeIndex([utc]))[0])
    at = table.index.searchsorted(day, side="right") - 1
    return float(table.iloc[at]) if at >= 0 else float("nan")
