"""Which maximum stop works on each instrument? ASIA_SWEEP_RULES.md 6.6. Exploratory.

    python -m backtester.max_stop_study

A grid of limits as a share of each pair's ADR10, plus the fixed pip limits, run per pair. Only FXCM's 2024 and
2025 are used (about 2 years, with gaps): 2026 stays unseen, so a value chosen here can still be tested honestly. Read the tables for a stable plateau, never the single best cell.
"""

from __future__ import annotations

import copy

import pandas as pd

from .data import HERE, load_yaml
from .report import markdown_table, stats, with_time_order
from .run import ALL_PAIRS, FXCM_HAS_NO, REPORTS, Market, Run

IN_SAMPLE_START, IN_SAMPLE_END = "2024-01-01", "2025-12-31"
FRACTIONS = [0.10, 0.125, 0.15, 0.175, 0.20, 0.225, 0.25, 0.275, 0.30]
PIPS = [8, 10, 13, 16, 20]


def trial(market: Market, pair: str, cfg: dict) -> dict:
    candles = market.candles[pair]
    part = candles if pair in FXCM_HAS_NO else candles.loc[IN_SAMPLE_START:IN_SAMPLE_END]
    trades = Run(pair, part, cfg, market.reference_adr).run()
    return stats(with_time_order(pd.DataFrame(trades))) if trades else {"trades": 0}


def main() -> None:
    base = load_yaml(HERE / "configs" / "asia_sweep.yaml")
    base["partial_variant"] = "a"  # the stop filter on its own: partials would mix the zones into the answer
    market = Market("fxcm", ALL_PAIRS, base)
    lines = ["# Max-stop study (rule 6.6)", "",
             "**IN-SAMPLE AND EXPLORATORY. UNVERIFIED until the trades are checked against the manual log.**", "",
             f"Data {IN_SAMPLE_START} to {IN_SAMPLE_END} (gold: all it has, about 15 months, so its table is thin and not held out). "
             "No partials, so the stop filter is measured alone. Expectancy is net R per trade.",
             f"Trials: {len(FRACTIONS) + len(PIPS)} per instrument. Pick from a stable plateau, not the best cell. "
             "With this many trials the best cell is expected to look good by chance.", ""]
    total = 0
    for pair, _ in market.candles.items():
        rows = {}
        for fraction in FRACTIONS:
            cfg = copy.deepcopy(base)
            cfg.update(max_sl_fraction=fraction, parameter_set=f"max-stop {fraction} ADR10")
            rows[f"{fraction} x ADR10"] = trial(market, pair, cfg)
        for pips in PIPS:
            cfg = copy.deepcopy(base)
            cfg.update(max_sl_pips=float(pips), max_sl_mode={"default": "pips"}, parameter_set=f"max-stop {pips} pips")
            rows[f"{pips} pips"] = trial(market, pair, cfg)
        total += len(rows)
        table = pd.DataFrame.from_dict(rows, orient="index")
        lines += [f"## {pair}", "", markdown_table(table[["trades", "win_rate", "expectancy_r", "ci95_low", "ci95_high", "max_drawdown_r"]], "max stop"), ""]
        print(pair, "done", flush=True)
    lines += [f"Total trials in this study: {total}."]
    (REPORTS / "max_stop_study.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
