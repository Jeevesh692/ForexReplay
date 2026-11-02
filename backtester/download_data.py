"""Download free historical candles and convert them to 5-minute candles in ForexReplay's format.

    python -m backtester.download_data                     # every pair, 2012 to now
    python -m backtester.download_data --pairs GBPUSD --from-year 2021

Sources
  fxcm       (default) FXCM's public candle files: 1-minute bid AND ask, one gzip per week,
             2012 onward. No key needed. No gold.
  dukascopy  the public feed answers every request with HTTP 429 and points to a paid S3 bucket that
             needs your own AWS account (see DECISIONS.md). The decoder is here, and the run stops
             at the first 429; it never tries to get round the limit.

Everything lands in data_external/, never in data/. Files already downloaded are skipped, so a stopped
run carries on where it left off.

Output: data_external/<PAIR>_M5_fxcm.csv.gz in MT5 "Export Bars" format, the format
forex_replay.datapipe.read_mt5_csv reads: bid prices, server time (New York + 7 hours), <SPREAD> in
points (the mean of ask - bid over the candle), <TICKVOL> holding the number of 1-minute candles.
"""

from __future__ import annotations

import argparse
import gzip
import io
import lzma
import struct
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data_external"
RAW = OUT / "raw"
FXCM_URL = "https://candledata.fxcorporate.com/m1/{pair}/{year}/{week}.csv.gz"
DUKASCOPY_URL = "https://datafeed.dukascopy.com/datafeed/{pair}/{y}/{m:02d}/{d:02d}/BID_candles_min_1.bi5"
PAIRS = ["GBPUSD", "EURUSD", "USDJPY", "USDCAD", "AUDUSD", "NZDUSD", "USDCHF"]
DIGITS = {"USDJPY": 3}  # everything else 5
POLITE_DELAY = 0.15  # seconds between requests


def download_fxcm(pair: str, first_year: int, last_year: int, session: requests.Session) -> tuple[int, list[str]]:
    """Fetch the weekly files not yet on disk. Returns (files fetched, weeks the server does not have)."""
    folder = RAW / pair
    folder.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    fetched, missing = 0, []
    for year in range(first_year, last_year + 1):
        for week in range(1, 54):
            target = folder / f"{year}_{week:02d}.csv.gz"
            marker = folder / f"{year}_{week:02d}.missing"
            if target.exists() or marker.exists():
                continue
            response = session.get(FXCM_URL.format(pair=pair, year=year, week=week), timeout=60)
            time.sleep(POLITE_DELAY)
            if response.status_code == 404:
                missing.append(f"{year}-w{week:02d}")
                if year < now.year or week < now.isocalendar()[1] - 1:
                    marker.touch()  # a past week the server does not have: do not ask again
                continue
            response.raise_for_status()
            target.write_bytes(response.content)
            fetched += 1
        print(f"{pair} {year}: done", flush=True)
    return fetched, missing


def read_fxcm_week(path: Path) -> pd.DataFrame:
    """One weekly file -> UTC-indexed frame with bid OHLC and the spread in price."""
    data = gzip.decompress(path.read_bytes())
    encoding = "utf-16" if data[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"  # some years are UTF-16
    raw = pd.read_csv(io.BytesIO(data), encoding=encoding)
    stamp = pd.to_datetime(raw["DateTime"], format="%m/%d/%Y %H:%M:%S.%f")
    return pd.DataFrame({
        "open": raw["BidOpen"].values, "high": raw["BidHigh"].values, "low": raw["BidLow"].values, "close": raw["BidClose"].values,
        "spread": (raw["AskClose"] - raw["BidClose"]).values,
    }, index=pd.DatetimeIndex(stamp, name="utc"))


def to_m5(minutes: pd.DataFrame) -> pd.DataFrame:
    """1-minute bid candles -> 5-minute candles (a candle is named by its open time)."""
    grouped = minutes.groupby(minutes.index.floor("5min"))
    out = grouped.agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"),
                      spread=("spread", "mean"), minutes=("open", "size"))
    out.index.name = "utc"
    return out


def utc_to_server(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """UTC -> broker server clock: New York time + 7 hours, the same as forex_replay/datapipe.py."""
    return index.tz_localize("UTC").tz_convert("America/New_York").tz_localize(None) + pd.Timedelta(hours=7)


def write_mt5_format(m5: pd.DataFrame, pair: str, path: Path) -> None:
    digits = DIGITS.get(pair, 5)
    server = utc_to_server(m5.index)
    table = pd.DataFrame({
        "<DATE>": server.strftime("%Y.%m.%d"), "<TIME>": server.strftime("%H:%M:%S"),
        "<OPEN>": m5["open"].round(digits).values, "<HIGH>": m5["high"].round(digits).values,
        "<LOW>": m5["low"].round(digits).values, "<CLOSE>": m5["close"].round(digits).values,
        "<TICKVOL>": m5["minutes"].values, "<VOL>": 0, "<SPREAD>": (m5["spread"] * 10 ** digits).round().astype(int).values,
    })
    with gzip.open(path, "wt", encoding="utf-8", newline="") as f:
        table.to_csv(f, sep="\t", index=False, float_format=f"%.{digits}f")


def build(pair: str) -> pd.DataFrame | None:
    weeks = sorted((RAW / pair).glob("*.csv.gz"))
    if not weeks:
        return None
    # One week at a time: 14 years of minutes at once ran out of memory. Weeks split at the weekend close,
    # so no 5-minute candle is cut in two; where two files overlap, the later one wins.
    parts = [to_m5(week) for week in map(read_fxcm_week, weeks) if len(week)]
    m5 = pd.concat(parts).sort_index()
    m5 = m5[~m5.index.duplicated(keep="last")]
    write_mt5_format(m5, pair, OUT / f"{pair}_M5_fxcm.csv.gz")
    return m5


# ---------------------------------------------------------------- Dukascopy (see the module docstring)
def decode_bi5_candles(blob: bytes, day_start_utc: datetime, point: float) -> pd.DataFrame:
    """Dukascopy candle file: LZMA of big-endian records (seconds, open, close, low, high as ints, volume as float)."""
    data = lzma.decompress(blob) if blob else b""
    rows = [struct.unpack(">5if", data[i:i + 24]) for i in range(0, len(data), 24)]
    frame = pd.DataFrame(rows, columns=["seconds", "open", "close", "low", "high", "volume"])
    frame.index = pd.DatetimeIndex([day_start_utc.replace(tzinfo=None) + timedelta(seconds=int(s)) for s in frame["seconds"]], name="utc")
    for column in ("open", "high", "low", "close"):
        frame[column] = frame[column] * point
    return frame[["open", "high", "low", "close", "volume"]]


def probe_dukascopy(pair: str, session: requests.Session) -> bool:
    """One request. On 429, say so and stop: that limit is theirs to set."""
    response = session.get(DUKASCOPY_URL.format(pair=pair, y=2024, m=0, d=15), timeout=30)
    if response.status_code == 429:
        print(f"Dukascopy refused the request (429): {response.text.strip()}")
        return False
    return response.ok


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pairs", nargs="*", default=PAIRS)
    parser.add_argument("--from-year", type=int, default=2012)
    parser.add_argument("--to-year", type=int, default=datetime.now(timezone.utc).year)
    parser.add_argument("--source", choices=["fxcm", "dukascopy"], default="fxcm")
    parser.add_argument("--build-only", action="store_true", help="convert what is already downloaded")
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    session = requests.Session()
    if args.source == "dukascopy":
        print("Dukascopy feed reachable." if probe_dukascopy(args.pairs[0], session) else "Use --source fxcm, or see DECISIONS.md.")
        return
    for pair in args.pairs:
        if not args.build_only:
            fetched, missing = download_fxcm(pair, args.from_year, args.to_year, session)
            print(f"{pair}: fetched {fetched} weekly files; {len(missing)} weeks not on the server", flush=True)
        m5 = build(pair)
        if m5 is None:
            print(f"{pair}: nothing to build")
        else:
            print(f"{pair}: {len(m5):,} M5 candles, {m5.index[0]} to {m5.index[-1]} UTC", flush=True)


if __name__ == "__main__":
    main()
