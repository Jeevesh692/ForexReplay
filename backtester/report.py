"""Statistics and the Excel trade log. R means net R unless a column says gross."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

UNVERIFIED = ("UNVERIFIED: these results mean nothing until the trades have been checked on the chart against "
              "the manual log. They are the code's reading of the rules, not evidence of an edge.")
TRADE_COLUMNS = ["date", "pair", "session", "strategy", "direction", "entry_ist", "entry", "sl", "tp", "sl_pips", "partial_taken",
                 "partial_price", "exit_utc", "exit_price", "exit_reason", "r_gross", "cost_r", "r_net", "trade_of_side",
                 "adr10", "dst_state", "parameter_set"]
PRIORITY = ["EURUSD", "GBPUSD"]


def longest_losing_streak(r: np.ndarray) -> int:
    longest = run = 0
    for value in r:
        run = run + 1 if value < 0 else 0
        longest = max(longest, run)
    return longest


def max_drawdown(r: np.ndarray) -> float:
    """Largest fall of the running total of R from its previous peak, the start counting as a peak."""
    if len(r) == 0:
        return 0.0
    curve = np.concatenate([[0.0], np.cumsum(r)])
    return float((np.maximum.accumulate(curve) - curve).max())


def stats(trades: pd.DataFrame) -> dict:
    """The brief's per-strategy numbers for a set of trades in time order."""
    n = len(trades)
    if n == 0:
        return {"trades": 0}
    r = trades["r_net"].values
    mean = float(r.mean())
    se = float(r.std(ddof=1) / np.sqrt(n)) if n > 1 else float("nan")
    return {
        "trades": n,
        "win_rate": float((r > 0).mean()),
        "avg_r_gross": float(trades["r_gross"].mean()),
        "expectancy_r": mean,
        "ci95_low": mean - 1.96 * se,
        "ci95_high": mean + 1.96 * se,
        "total_r": float(r.sum()),
        "max_drawdown_r": max_drawdown(r),
        "longest_losing_streak": longest_losing_streak(r),
        "partial_rate": float(trades["partial_taken"].mean()),
    }


def breakdown(trades: pd.DataFrame, key) -> pd.DataFrame:
    rows = {name: stats(group) for name, group in trades.groupby(key, sort=True)}
    return pd.DataFrame.from_dict(rows, orient="index")


def pairs_first(table: pd.DataFrame) -> pd.DataFrame:
    """EURUSD and GBPUSD first, as the rulebook asks."""
    order = [p for p in PRIORITY if p in table.index] + [p for p in table.index if p not in PRIORITY]
    return table.loc[order]


def with_time_order(trades: pd.DataFrame) -> pd.DataFrame:
    return trades.sort_values("entry_utc").reset_index(drop=True)


def write_excel(trades: pd.DataFrame, path: Path, skipped: pd.DataFrame | None = None) -> None:
    trades = with_time_order(trades)
    month = trades["entry_utc"].str[:7]
    with pd.ExcelWriter(path, engine="openpyxl") as out:
        pd.DataFrame({"note": [UNVERIFIED]}).to_excel(out, sheet_name="Read me", index=False)
        trades[TRADE_COLUMNS].to_excel(out, sheet_name="Trades", index=False)
        pd.DataFrame([stats(trades)]).T.rename(columns={0: "all trades"}).to_excel(out, sheet_name="Stats")
        pairs_first(breakdown(trades, "pair")).to_excel(out, sheet_name="By pair")
        breakdown(trades, month).to_excel(out, sheet_name="By month")
        breakdown(trades, "dst_state").to_excel(out, sheet_name="By DST state")
        if skipped is not None and len(skipped):
            skipped.to_excel(out, sheet_name="Skipped", index=False)


def markdown_table(table: pd.DataFrame, index_name: str = "") -> str:
    def cell(value):
        if isinstance(value, (float, np.floating)):
            return "" if np.isnan(value) else f"{value:.0f}" if float(value).is_integer() else f"{value:.3f}"
        return str(value)
    head = [index_name] + list(table.columns)
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for name, row in table.iterrows():
        lines.append("| " + " | ".join([str(name)] + [cell(v) for v in row]) + " |")
    return "\n".join(lines)
