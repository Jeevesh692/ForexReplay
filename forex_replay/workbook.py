"""Each strategy's Excel workbook: strategies/<name>/<name>_log.xlsx, rewritten after every save.

Two sheets, made from the strategy's journal (trades.csv), so it always agrees with the app:
  Trades   one row per closed trade: when, pair, side, prices, SL pips, the outcome (target, stop, breakeven,
           closed by hand), R, pips and dollars, note and tags
  Summary  trades, wins, losses, breakevens, win rate, total and average R, profit factor, drawdown,
           streaks, total dollars, largest win and loss

The numbers are forex_replay/stats.py's, the same as the Analytics tab. Excel holding the file open blocks the
write; the save still succeeds and says so.
"""

from __future__ import annotations

import os
from pathlib import Path

import pandas as pd

from .datapipe import server_to_utc
from .journal import load_journal
from .stats import classify, compute_stats, money_stats

OUTCOME = {"TAKE_PROFIT": "Target hit", "STOP_LOSS": "Stop hit", "MANUAL": "Closed by hand", "TIME": "Time exit"}


def outcome(row) -> str:
    """Target, stop, breakeven (a stop that had been moved to entry, or any exit near 0R) or closed by hand."""
    r = row.get("result_r")
    if pd.notna(r) and classify(float(r)) == "breakeven":
        return "Breakeven"
    return OUTCOME.get(str(row.get("exit_reason") or ""), str(row.get("exit_reason") or ""))


def to_ist(server_times: pd.Series) -> pd.Series:
    """The journal keeps the broker's server clock (New York + 7 hours); the workbook shows India time."""
    valid = server_times.notna()
    out = pd.Series(pd.NaT, index=server_times.index, dtype="datetime64[ns]")
    if valid.any():
        utc = server_to_utc(pd.DatetimeIndex(server_times[valid])).tz_localize(None)
        out[valid] = utc + pd.Timedelta(hours=5, minutes=30)
    return out


def trades_sheet(journal: pd.DataFrame) -> pd.DataFrame:
    df = journal.dropna(subset=["result_r"]).copy()
    df["entry_time"], df["exit_time"] = to_ist(df["entry_time"]), to_ist(df["exit_time"])
    return pd.DataFrame({
        "Date (IST)": df["entry_time"].dt.strftime("%Y-%m-%d"),
        "Weekday": df.get("weekday", ""),
        "Pair": df["symbol"],
        "Side": df["side"],
        "Entry time (IST)": df["entry_time"].dt.strftime("%H:%M"),
        "Exit time (IST)": df["exit_time"].dt.strftime("%Y-%m-%d %H:%M"),
        "Entry": df["entry_price"],
        "Stop loss": df["stop_loss"],
        "Take profit": df["take_profit"],
        "SL pips": df["risk_pips"],
        "Outcome": [outcome(row) for _, row in df.iterrows()],
        "Result R": df["result_r"].astype(float).round(2),
        "Result pips": df["pnl_pips"],
        "Lots": df.get("lots", ""),
        "Result $": pd.to_numeric(df.get("pnl_usd", ""), errors="coerce").round(2),
        "Minutes in trade": df.get("duration_min", ""),
        "Session": df.get("session", ""),
        "Note": df.get("note", ""),
        "Tags": df.get("tags", ""),
    })


def summary_sheet(journal: pd.DataFrame) -> pd.DataFrame:
    s = compute_stats(journal)
    if s is None:
        return pd.DataFrame({"Value": []})
    money = money_stats(journal)
    rows = {
        "Trades": s.trades, "Wins": s.wins, "Losses": s.losses, "Breakevens": s.breakevens,
        "Win rate %": round(100 * s.win_rate, 1), "Total R": round(s.total_r, 2), "Average R per trade": round(s.expectancy_r, 3),
        "Average win R": round(s.avg_win_r, 2), "Average loss R": round(s.avg_loss_r, 2),
        "Profit factor": round(s.profit_factor, 2) if s.profit_factor != float("inf") else "no losses",
        "Max drawdown R": round(s.max_drawdown_r, 2), "Longest winning streak": s.longest_win_streak,
        "Longest losing streak": s.longest_loss_streak, "Worst day R": round(s.worst_day_r, 2),
    }
    for key, label in (("net_usd", "Total P&L $"), ("gross_profit_usd", "Gross profit $"), ("gross_loss_usd", "Gross loss $"),
                       ("largest_win_usd", "Largest win $"), ("largest_loss_usd", "Largest loss $"), ("max_drawdown_usd", "Max drawdown $")):
        if key in money and money[key] is not None and money[key] == money[key]:
            rows[label] = round(float(money[key]), 2)
    return pd.DataFrame({"Value": rows})


def write_workbook(folder: Path, label: str) -> dict:
    """Rewrite the workbook from the journal. Returns {"workbook": file name, "trades": n}."""
    journal_path = folder / "trades.csv"
    if not journal_path.exists():
        return {"workbook": None, "trades": 0}
    journal = load_journal(journal_path)
    target = folder / f"{folder.name}_log.xlsx"
    tmp = folder / f".{folder.name}_log.tmp.xlsx"
    trades = trades_sheet(journal)
    with pd.ExcelWriter(tmp, engine="openpyxl") as out:
        summary_sheet(journal).to_excel(out, sheet_name="Summary")
        trades.to_excel(out, sheet_name="Trades", index=False)
        for sheet in out.sheets.values():
            for column in sheet.columns:
                sheet.column_dimensions[column[0].column_letter].width = min(40, max(10, *(len(str(c.value or "")) + 2 for c in column[:50])))
    try:
        os.replace(tmp, target)
    except PermissionError as err:
        tmp.unlink(missing_ok=True)
        raise PermissionError(f"{target.name} is open in Excel: close it and the next save will update it") from err
    return {"workbook": target.name, "trades": len(trades), "label": label}
