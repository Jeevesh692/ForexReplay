"""Play with the Asia Sweep's rules, in-sample, then check the survivors once out of sample.

    python -m backtester.tune

Data: the FundedNext candles you replay, with FXCM before them (source "combined"), about 2 years.
  in-sample      1 Nov 2024 to 31 May 2026  (about 80%): every experiment runs here
  out-of-sample  1 Jun 2026 to 14 Oct 2026  (about 20%): run once, at the end, for the final choices only

Each experiment changes ONE setting from the baseline (your rules) and is scored on EURUSD + GBPUSD together.
USDJPY, USDCAD and AUDUSD together are a second opinion: a real improvement should help there too.
A choice is adopted only if it beats the baseline on both, and comes from a plateau (its neighbours are good
too), not a single value. Everything is in R after costs.

Writes backtester/reports/tuning.md and backtester/output/tuning.xlsx.
"""

from __future__ import annotations

import copy

import numpy as np
import pandas as pd

from .asia_sweep import Run
from .data import HERE, adr_table, load_candles, load_yaml, pair_info
from .report import UNVERIFIED, breakdown, markdown_table, stats, with_time_order
from .run import OUTPUT, REPORTS
from .sr_zones import SRMap

IS_START, IS_END = "2024-11-01", "2026-05-31"
OOS_START, OOS_END = "2026-06-01", "2026-10-14"
HISTORY_FROM = "2024-09-01"
FOCUS = ["EURUSD", "GBPUSD"]
CHECK = ["USDJPY", "USDCAD", "AUDUSD"]
COLUMNS = ["trades", "win_rate", "expectancy_r", "ci95_low", "ci95_high", "total_r", "max_drawdown_r", "longest_losing_streak", "partial_rate"]


class Lab:
    def __init__(self):
        self.base = load_yaml(HERE / "configs" / "asia_sweep.yaml")
        self.base["parameter_set"] = "baseline"
        # From two months before the in-sample start: enough for ADR10, swings and 4 days of zones.
        self.candles = {p: load_candles(p, "combined").loc[HISTORY_FROM:] for p in FOCUS + CHECK}
        self.reference = adr_table(self.candles["EURUSD"])
        self.zones: dict = {}
        self.trials = 0

    def zone_map(self, pair: str, cfg: dict) -> SRMap:
        key = (pair, tuple(sorted((k, str(v)) for k, v in cfg.items() if k.startswith("sr_"))))
        if key not in self.zones:
            info = pair_info(pair)
            self.zones[key] = SRMap(self.candles[pair], cfg, info.round_grid_pips * info.pip)
        return self.zones[key]

    def trades(self, cfg: dict, pairs: list[str], since: str, until: str) -> pd.DataFrame:
        out = []
        for pair in pairs:
            run = Run(pair, self.candles[pair], cfg, self.reference, self.zone_map(pair, cfg))
            out += run.run(since, until)
        return with_time_order(pd.DataFrame(out)) if out else pd.DataFrame()

    def score(self, changes: dict, since: str = IS_START, until: str = IS_END, keep: bool = False):
        cfg = copy.deepcopy(self.base)
        cfg.update(changes)
        self.trials += 1
        focus = self.trades(cfg, FOCUS, since, until)
        check = self.trades(cfg, CHECK, since, until)
        row = {k: stats(focus).get(k, float("nan")) for k in COLUMNS}
        other = stats(check)
        row["other_pairs_trades"] = other.get("trades", 0)
        row["other_pairs_expectancy_r"] = other.get("expectancy_r", float("nan"))
        return (row, focus) if keep else row


def experiments() -> dict[str, list[tuple[str, dict]]]:
    """Group name -> [(label, changes)]. Labels in order, so neighbours sit next to each other."""
    late = lambda end: {"entry_end_ist": end, "reentry_end_ist": max(end, "18:30"), "time_exit_ist": "22:00"}
    return {
        "Max stop (EURUSD/GBPUSD pips; other pairs scale with ADR)": [
            (f"{p} pips", {"max_sl_pips": float(p)}) for p in (10, 11, 12, 13, 14, 15, 16, 18, 20)] + [("no limit", {"max_sl_pips": 999.0})],
        "Last time for a first setup (positions closed 22:00)": [(f"until {e}", late(e)) for e in ("17:30", "18:00", "18:30", "19:00", "19:30", "20:00", "21:00")],
        "Time exit": [(f"close at {t}", {"time_exit_ist": t}) for t in ("19:00", "19:30", "20:00", "20:30", "21:00", "22:00", "23:00")],
        "Target, no partials": [(f"{r}R", {"rr": r, "partial_variant": "a"}) for r in (0.5, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0)],
        "Partials (target 2R)": [
            ("none", {"partial_variant": "a"}),
            ("zone: first touch", {"partial_variant": "b"}),
            ("zone: touch + stall (baseline)", {"partial_variant": "c"}),
            ("50% at 0.5R, stop to BE", {"partial_variant": "r", "partial_at_r": 0.5}),
            ("50% at 0.75R, stop to BE", {"partial_variant": "r", "partial_at_r": 0.75}),
            ("50% at 1R, stop to BE", {"partial_variant": "r", "partial_at_r": 1.0}),
            ("50% at 1.5R, stop to BE", {"partial_variant": "r", "partial_at_r": 1.5}),
            ("33% at 1R, stop to BE", {"partial_variant": "r", "partial_at_r": 1.0, "partial_fraction": 1 / 3}),
            ("50% at 1R, stop stays", {"partial_variant": "r", "partial_at_r": 1.0, "partial_move_to_be": False}),
            ("no partial, BE at 1R", {"partial_variant": "a", "breakeven_at_r": 1.0}),
        ],
        "MSS definition": [
            ("sweep candle may be the MSS (your answer, baseline)", {}),
            ("MSS must be a later candle", {"mss_on_extreme_candle": False}),
            ("swing low: 3 candles before", {"swing_left_bars": 3}),
            ("swing low: fractal 2 + 2", {"swing_right_bars": 2}),
            ("playbook MSS (displacement + FVG)", {"mss_mode": "playbook"}),
        ],
        "Higher-timeframe structure": [
            ("off (baseline)", {}),
            ("H1: only with the trend", {"htf_filter": "with_trend", "htf_timeframe": "H1"}),
            ("H1: never against it", {"htf_filter": "no_counter", "htf_timeframe": "H1"}),
            ("H4: only with the trend", {"htf_filter": "with_trend", "htf_timeframe": "H4"}),
            ("H4: never against it", {"htf_filter": "no_counter", "htf_timeframe": "H4"}),
            ("previous-day midpoint", {"htf_bias_filter": True}),
        ],
        "Yesterday's type (known before the session)": [
            ("any (baseline)", {}), ("after a trend day", {"prev_day_filter": "trend"}),
            ("after a mixed day", {"prev_day_filter": "mixed"}), ("after a range day", {"prev_day_filter": "range"}),
        ],
        "Other filters and rules (Claude's options)": [
            ("baseline", {}),
            ("Asia range at most 0.4 x ADR10", {"asia_width_max_adr": 0.4}),
            ("sweep at least 0.02 x ADR10", {"sweep_min_adr": 0.02}),
            ("stop at least 0.08 x ADR10", {"min_sl_adr": 0.08}),
            ("stop 0.5 pip above H", {"sl_buffer_pips": 0.5}),
            ("stop 1 pip above H", {"sl_buffer_pips": 1.0}),
            ("one trade per side", {"max_trades_per_side": 1}),
            ("first side only", {"first_side_only": True}),
            ("after a skipped wide stop, side is dead", {"after_skip": "dead"}),
            ("windows follow London summer time", {"time_anchor": "london"}),
        ],
    }


def plateau(table: pd.DataFrame, ordered: bool) -> str:
    """The best label by the average of itself and its neighbours (ordered grids), or by itself (lists)."""
    e = table["expectancy_r"].fillna(-9).values
    if ordered:
        e = np.array([e[max(0, i - 1):i + 2].mean() for i in range(len(e))])
    return table.index[int(np.argmax(e))]


ORDERED = {"Max stop (EURUSD/GBPUSD pips; other pairs scale with ADR)", "Last time for a first setup (positions closed 22:00)", "Time exit", "Target, no partials"}


def main() -> None:
    lab = Lab()
    baseline, base_trades = lab.score({}, keep=True)
    print("baseline", round(baseline["expectancy_r"], 3), baseline["trades"], flush=True)
    results, chosen, lines_md = {}, {}, []
    for group, items in experiments().items():
        rows = {}
        for label, changes in items:
            rows[label] = lab.score(changes)
            print(group[:20], label, round(rows[label]["expectancy_r"], 3), flush=True)
        table = pd.DataFrame.from_dict(rows, orient="index")
        results[group] = table
        best = plateau(table, group in ORDERED)
        better = table.loc[best, "expectancy_r"] > baseline["expectancy_r"] and table.loc[best, "other_pairs_expectancy_r"] > baseline["other_pairs_expectancy_r"]
        chosen[group] = (best, dict(items)[best] if better else None)

    # Breakdowns of the baseline: what kind of days and weekdays it does well on (no tuning in these).
    b = base_trades.copy()
    views = {
        "weekday": breakdown(b, "weekday").reindex(["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]),
        "day type, same day (HINDSIGHT: not knowable at entry)": breakdown(b, "day_type"),
        "yesterday's type": breakdown(b, "prev_day_type"),
        "H1 structure vs the trade (+1 with, -1 against)": breakdown(b, "htf_h1"),
        "H4 structure vs the trade": breakdown(b, "htf_h4"),
    }

    # Combine the adopted changes, check in-sample, then look at the unseen 20% once.
    combined = {}
    for group, (_, changes) in chosen.items():
        if changes:
            combined.update(changes)
    if "Target, no partials" in chosen and chosen["Target, no partials"][1] and "Partials (target 2R)" in chosen and chosen["Partials (target 2R)"][1]:
        combined["partial_variant"] = chosen["Partials (target 2R)"][1].get("partial_variant", combined.get("partial_variant"))
    tuned_is = lab.score(combined)

    # Your "1.7R on Mondays" idea: the best target per weekday, in-sample, then out of sample.
    by_day = {}
    for day, number in zip(["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"], range(5)):
        skip = [d for d in range(5) if d != number]
        scores = {r: lab.score({"rr": r, "partial_variant": "a", "skip_weekdays": skip})["expectancy_r"] for r in (1.0, 1.5, 2.0, 2.5, 3.0)}
        by_day[day] = max(scores, key=lambda r: scores[r] if scores[r] == scores[r] else -9)

    oos_rows = {"baseline (your rules)": lab.score({}, OOS_START, OOS_END), "tuned (adopted changes)": lab.score(combined, OOS_START, OOS_END)}
    weekday_oos = []
    for number, day in enumerate(["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]):
        skip = [d for d in range(5) if d != number]
        weekday_oos.append(lab.trades({**copy.deepcopy(lab.base), "rr": by_day[day], "partial_variant": "a", "skip_weekdays": skip, "parameter_set": "weekday"}, FOCUS, OOS_START, OOS_END))
    weekday_oos = pd.concat([t for t in weekday_oos if len(t)]) if any(len(t) for t in weekday_oos) else pd.DataFrame()
    row = {k: stats(with_time_order(weekday_oos)).get(k, float("nan")) for k in COLUMNS} if len(weekday_oos) else {"trades": 0}
    oos_rows["best target per weekday"] = row
    lab.trials += 2

    # ---------------------------------------------------------------- report
    md = ["# Asia Sweep tuning", "", f"**{UNVERIFIED}**", "",
          f"In-sample {IS_START} to {IS_END} (about 80%), out-of-sample {OOS_START} to {OOS_END} (about 20%). "
          "FXCM candles until 31 Jul 2025, FundedNext after. Scored on EURUSD + GBPUSD; `other_pairs` is USDJPY + USDCAD + AUDUSD.",
          "", f"Trials: {lab.trials}.", "",
          "## Baseline (your rules), in-sample", "", markdown_table(pd.DataFrame([baseline], index=["baseline"])[COLUMNS + ["other_pairs_expectancy_r"]]), ""]
    for group, table in results.items():
        best, adopted = chosen[group]
        md += [f"## {group}", "", markdown_table(table[["trades", "win_rate", "expectancy_r", "ci95_low", "ci95_high", "max_drawdown_r", "partial_rate", "other_pairs_expectancy_r"]], "setting"), "",
               f"Plateau pick: **{best}**. " + ("Adopted: it beats the baseline on both groups of pairs." if adopted else "Not adopted: it does not beat the baseline on both groups of pairs."), ""]
    md += ["## What kind of days (baseline trades, in-sample, no tuning)", ""]
    for name, table in views.items():
        md += [f"### By {name}", "", markdown_table(table[["trades", "win_rate", "expectancy_r", "ci95_low", "ci95_high", "total_r"]], ""), ""]
    md += ["## The combination", "", "Changes adopted: " + (", ".join(f"`{k}={v}`" for k, v in combined.items()) or "none") + ".", "",
           markdown_table(pd.DataFrame([baseline, tuned_is], index=["baseline", "tuned"])[COLUMNS + ["other_pairs_expectancy_r"]], "in-sample"), "",
           "Best target per weekday, chosen in-sample: " + ", ".join(f"{d} {r}R" for d, r in by_day.items()) + ".", "",
           "## Out of sample (looked at once)", "", markdown_table(pd.DataFrame.from_dict(oos_rows, orient="index")[[c for c in COLUMNS + ["other_pairs_expectancy_r"] if c in pd.DataFrame.from_dict(oos_rows, orient="index").columns]], "unseen 20%"), "",
           "About 4.5 months is a small sample: "
           "a difference inside the 95% ranges proves nothing either way."]
    (REPORTS / "tuning.md").write_text("\n".join(md), encoding="utf-8")
    OUTPUT.mkdir(exist_ok=True)
    with pd.ExcelWriter(OUTPUT / "tuning.xlsx", engine="openpyxl") as out:
        pd.DataFrame({"note": [UNVERIFIED, f"Trials: {lab.trials}."]}).to_excel(out, sheet_name="Read me", index=False)
        for k, (group, table) in enumerate(results.items()):
            table.to_excel(out, sheet_name=f"{k + 1} {group[:26]}".replace("/", "-").replace(":", ""))
        for name, table in views.items():
            table.to_excel(out, sheet_name=("By " + name)[:31].replace(":", "").replace("/", "-").replace("(", "").replace(")", ""))
        pd.DataFrame.from_dict(oos_rows, orient="index").to_excel(out, sheet_name="Out of sample")
        base_trades.to_excel(out, sheet_name="Baseline trades", index=False)
    print("done", lab.trials, "trials")


if __name__ == "__main__":
    main()
