"""Export candles for the 28 major currency pairs from the MT5 terminal (decision 0045).

    python -m forex_replay bars                      # every pair: 1-minute candles from 31 Jul 2025, H1/H4/D1 for 4 years
    python -m forex_replay bars EURGBP GBPJPY        # just these
    python -m forex_replay bars --from 2025-07-31 --years 4

Needs MetaTrader 5 open and logged in (the FundedNext account), and the MetaTrader5 Python package
(`pip install MetaTrader5`, Windows only), as for the tick download.

Writes, for each pair, into data/ in MT5's own "Export Bars" format (tab separated, server clock), compressed:
    <PAIR>_M1_mt5_<first month>_<last month>.csv.gz
    <PAIR>_H1_mt5_..., <PAIR>_H4_mt5_..., <PAIR>_D1_mt5_...
which is what `python -m forex_replay data` (and the app's start) already reads: the pair then appears in the
pair picker. A newer export of a pair wins where it overlaps an older one, so running this again extends the data.

MT5 gives the candles on its SERVER clock (New York + 7 hours) whatever it calls them; they are written as given,
and datapipe.server_to_utc converts them, as for every other export.

If the 1-minute candles start much later than asked, MT5's "Max bars in chart" limit cut them (decision 0021:
it stopped at 99,999 candles). Set Tools > Options > Charts > Max bars in chart to Unlimited, restart MT5, run again.
"""

from __future__ import annotations

import gzip
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .config import PROJECT_ROOT

DATA_DIR = PROJECT_ROOT / "data"
CURRENCIES = ["EUR", "GBP", "AUD", "NZD", "USD", "CAD", "CHF", "JPY"]  # the order pairs are named in
PAIRS = [CURRENCIES[a] + CURRENCIES[b] for a in range(8) for b in range(a + 1, 8)]  # the 28 majors and crosses
HEADER = "<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t<CLOSE>\t<TICKVOL>\t<VOL>\t<SPREAD>"
HISTORY = {"H1": "TIMEFRAME_H1", "H4": "TIMEFRAME_H4", "D1": "TIMEFRAME_D1"}
LATE_START_DAYS = 7  # 1-minute candles starting this much later than asked: probably MT5's bar limit


def broker_name(pair: str, available: list[str]) -> str | None:
    """The broker's name for a pair: the same, or with a suffix some brokers add (EURGBP.r, EURGBPm)."""
    if pair in available:
        return pair
    matches = sorted(name for name in available if name.upper().startswith(pair) and len(name) <= len(pair) + 4)
    return matches[0] if matches else None


def export_text(rates, digits: int) -> str:
    """MT5 rates (a structured array or a list of dicts with time, open, high, low, close, tick_volume, spread,
    real_volume) -> the text of an "Export Bars" file. Times are written as MT5 gives them (server clock)."""
    lines = [HEADER]
    p = f"{{:.{digits}f}}"
    for r in rates:
        t = datetime.fromtimestamp(int(r["time"]), tz=timezone.utc)  # MT5's seconds: the server clock, read as given
        lines.append("\t".join([
            t.strftime("%Y.%m.%d"), t.strftime("%H:%M:%S"),
            p.format(float(r["open"])), p.format(float(r["high"])), p.format(float(r["low"])), p.format(float(r["close"])),
            str(int(r["tick_volume"])), str(int(r["real_volume"])), str(int(r["spread"])),
        ]))
    return "\n".join(lines) + "\n"


def file_name(pair: str, timeframe: str, rates) -> str:
    first = datetime.fromtimestamp(int(rates[0]["time"]), tz=timezone.utc)
    last = datetime.fromtimestamp(int(rates[-1]["time"]), tz=timezone.utc)
    return f"{pair}_{timeframe}_mt5_{first:%Y-%m}_{last:%Y-%m}.csv.gz"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8", newline="") as f:
        f.write(text)


def export(pairs: list[str] | None = None, start: str = "2025-07-31", years: int = 4, out_dir: Path = DATA_DIR,
           terminal: str | None = None) -> dict:
    """Export each pair. Returns {pair: {"M1": candles, "first": "...", "warning": ...} or {"error": ...}}."""
    import MetaTrader5 as mt5  # only here: the rest of the project does not need MT5 installed

    # terminal: the full path of the terminal64.exe to use, when more than one MetaTrader 5 is installed
    if not (mt5.initialize(path=terminal) if terminal else mt5.initialize()):
        code, text = mt5.last_error()
        hint = ("MT5 answered but is not logged in to an account it can use. If more than one MetaTrader 5 is installed, "
                "Python may have opened the wrong one: run again with --terminal \"<path to the FundedNext terminal64.exe>\". "
                "Otherwise check the bottom-right corner of MT5 shows a connection, not 'Invalid account' or 'No connection'.") \
            if code == -6 else "Open MetaTrader 5 and log in, then run this again."
        raise RuntimeError(f"MT5 did not start: ({code}, {text!r}). {hint}")
    pairs = pairs or PAIRS
    begin = datetime.fromisoformat(start).replace(tzinfo=timezone.utc)
    end = datetime.now(timezone.utc) + timedelta(hours=12)  # past "now" on the server clock: everything there is
    report: dict = {}
    try:
        available = [s.name for s in (mt5.symbols_get() or [])]
        for pair in pairs:
            name = broker_name(pair, available)
            if name is None or not mt5.symbol_select(name, True):
                report[pair] = {"error": "not offered by this account"}
                print(f"{pair}: not offered by this account, skipped", flush=True)
                continue
            digits = mt5.symbol_info(name).digits
            row: dict = {"broker_name": name, "digits": digits}
            minutes = mt5.copy_rates_range(name, mt5.TIMEFRAME_M1, begin, end)
            if minutes is None or len(minutes) == 0:
                report[pair] = {"error": f"no 1-minute candles ({mt5.last_error()})"}
                print(f"{pair}: no 1-minute candles, skipped", flush=True)
                continue
            write(out_dir / file_name(pair, "M1", minutes), export_text(minutes, digits))
            first = datetime.fromtimestamp(int(minutes[0]["time"]), tz=timezone.utc)
            row.update({"M1": len(minutes), "first": first.strftime("%Y-%m-%d %H:%M")})
            if first - begin > timedelta(days=LATE_START_DAYS):
                row["warning"] = ("1-minute candles start late: MT5's 'Max bars in chart' probably cut them "
                                  "(Tools > Options > Charts: Unlimited, restart MT5, run again)")
            history_begin = end - timedelta(days=365 * years)
            for tf, constant in HISTORY.items():
                rates = mt5.copy_rates_range(name, getattr(mt5, constant), history_begin, end)
                if rates is not None and len(rates):
                    write(out_dir / file_name(pair, tf, rates), export_text(rates, digits))
                    row[tf] = len(rates)
            report[pair] = row
            print(f"{pair}: {row['M1']:,} minutes from {row['first']} (server clock)" + (f"  WARNING: {row['warning']}" if "warning" in row else ""), flush=True)
    finally:
        mt5.shutdown()
    return report
