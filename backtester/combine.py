"""Hand-built combinations of the tuning results, scored per pair, in-sample and then out of sample.

    python -m backtester.combine

Built after reading reports/tuning.md. Each combination joins changes that looked good there on their own;
the in-sample column shows whether they still help together, the out-of-sample column whether it lasted.
The out-of-sample period was already looked at once by tune.py, so this is a second look: see the report.
"""

from __future__ import annotations

import pandas as pd

from .report import UNVERIFIED, markdown_table, stats
from .run import OUTPUT, REPORTS
from .tune import FOCUS, IS_END, IS_START, OOS_END, OOS_START, Lab

PAIRS = FOCUS + ["USDJPY", "USDCAD", "AUDUSD"]
NO_PARTIAL = {"partial_variant": "a"}
NOT_AGAINST_H1 = {"htf_filter": "no_counter", "htf_timeframe": "H1"}
NOT_AGAINST_H4 = {"htf_filter": "no_counter", "htf_timeframe": "H4"}
COMBINATIONS = {
    "baseline (your rules)": {},
    "A: no partial, 2R": {**NO_PARTIAL},
    "B: A + never against H1": {**NO_PARTIAL, **NOT_AGAINST_H1},
    "C: A + never against H4": {**NO_PARTIAL, **NOT_AGAINST_H4},
    "D: B + stop 0.5 pip above H": {**NO_PARTIAL, **NOT_AGAINST_H1, "sl_buffer_pips": 0.5},
    "E: D + max stop 11 pips": {**NO_PARTIAL, **NOT_AGAINST_H1, "sl_buffer_pips": 0.5, "max_sl_pips": 11.0},
    "F: D with 2.5R": {**NO_PARTIAL, **NOT_AGAINST_H1, "sl_buffer_pips": 0.5, "rr": 2.5},
    "G: D with 1.5R": {**NO_PARTIAL, **NOT_AGAINST_H1, "sl_buffer_pips": 0.5, "rr": 1.5},
    "H: your zone partials + never against H1": {**NOT_AGAINST_H1},
    "I: D + 50% at 1R, stop stays": {**NOT_AGAINST_H1, "sl_buffer_pips": 0.5, "partial_variant": "r", "partial_at_r": 1.0, "partial_move_to_be": False},
}


def per_pair(trades: pd.DataFrame) -> dict:
    row = {}
    for pair in PAIRS:
        part = trades[trades["pair"] == pair] if len(trades) else trades
        s = stats(part)
        row[f"{pair} n"] = s.get("trades", 0)
        row[f"{pair} R"] = s.get("expectancy_r", float("nan"))
    focus = trades[trades["pair"].isin(FOCUS)] if len(trades) else trades
    s = stats(focus)
    row.update({"EUR+GBP n": s.get("trades", 0), "EUR+GBP R": s.get("expectancy_r", float("nan")),
                "EUR+GBP low": s.get("ci95_low", float("nan")), "EUR+GBP high": s.get("ci95_high", float("nan")),
                "EUR+GBP total R": s.get("total_r", float("nan")), "EUR+GBP drawdown R": s.get("max_drawdown_r", float("nan"))})
    return row


def main() -> None:
    lab = Lab()
    rows_is, rows_oos = {}, {}
    for name, changes in COMBINATIONS.items():
        cfg = {**lab.base, **changes, "parameter_set": name}
        rows_is[name] = per_pair(lab.trades(cfg, PAIRS, IS_START, IS_END))
        rows_oos[name] = per_pair(lab.trades(cfg, PAIRS, OOS_START, OOS_END))
        print(name, round(rows_is[name]["EUR+GBP R"], 3), round(rows_oos[name]["EUR+GBP R"], 3), flush=True)
    table_is = pd.DataFrame.from_dict(rows_is, orient="index")
    table_oos = pd.DataFrame.from_dict(rows_oos, orient="index")
    focus_cols = ["EUR+GBP n", "EUR+GBP R", "EUR+GBP low", "EUR+GBP high", "EUR+GBP total R", "EUR+GBP drawdown R"]
    pair_cols = [f"{p} {k}" for p in PAIRS for k in ("n", "R")]
    md = ["# Combinations", "", f"**{UNVERIFIED}**", "",
          f"In-sample {IS_START} to {IS_END}; out of sample {OOS_START} to {OOS_END}. R is net of costs per trade.",
          "The out-of-sample period was already used once (tune.py), so these numbers are a second look and a little less clean.", "",
          "## EURUSD + GBPUSD, in-sample", "", markdown_table(table_is[focus_cols], "combination"), "",
          "## EURUSD + GBPUSD, out of sample", "", markdown_table(table_oos[focus_cols], "combination"), "",
          "## Each pair, in-sample", "", markdown_table(table_is[pair_cols], "combination"), "",
          "## Each pair, out of sample", "", markdown_table(table_oos[pair_cols], "combination"), ""]
    (REPORTS / "combinations.md").write_text("\n".join(md), encoding="utf-8")
    with pd.ExcelWriter(OUTPUT / "combinations.xlsx", engine="openpyxl") as out:
        pd.DataFrame({"note": [UNVERIFIED]}).to_excel(out, sheet_name="Read me", index=False)
        table_is.to_excel(out, sheet_name="In-sample")
        table_oos.to_excel(out, sheet_name="Out of sample")


if __name__ == "__main__":
    main()
