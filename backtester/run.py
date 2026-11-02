"""Run a strategy config over the pairs and write the Excel log and the report.

    python -m backtester.run --source forexreplay --variants  # the main run: the candles you replay, about 15 months
    python -m backtester.run --since 2024-11-01               # about 2 years of FXCM data (it has gaps: DATA_INVENTORY.md)
    python -m backtester.run --pairs EURUSD GBPUSD --set rr=2.5 partial_variant=a
    python -m backtester.run --variants                       # the rulebook's comparison table
"""

from __future__ import annotations

import argparse
import copy
from pathlib import Path

import pandas as pd
import yaml

from .asia_sweep import Run
from .data import HERE, adr_table, load_candles, load_yaml
from .report import UNVERIFIED, breakdown, markdown_table, pairs_first, stats, with_time_order, write_excel
from .sr_zones import SRMap

OUTPUT = HERE / "output"
REPORTS = HERE / "reports"
ALL_PAIRS = ["EURUSD", "GBPUSD", "USDJPY", "USDCAD", "AUDUSD", "NZDUSD", "USDCHF", "XAUUSD"]
FXCM_HAS_NO = {"XAUUSD"}  # gold comes from the app's own candles whichever source is asked for


class Market:
    """Candles and zone maps, loaded once and shared by every variant of a run."""

    def __init__(self, source: str, pairs: list[str], cfg: dict):
        self.source = source
        self.candles, self.sr = {}, {}
        self.cfg = cfg
        for pair in pairs:
            use = "forexreplay" if pair in FXCM_HAS_NO else source
            try:
                self.candles[pair] = load_candles(pair, use)
            except FileNotFoundError as missing:
                print(f"{pair}: skipped, {missing}")
        eurusd = self.candles.get("EURUSD")
        if eurusd is None:
            try:
                eurusd = load_candles("EURUSD", source)
            except FileNotFoundError:
                eurusd = None
        self.reference_adr = adr_table(eurusd) if eurusd is not None else None

    def zone_map(self, pair: str, cfg: dict, grid: float) -> SRMap:
        sr_keys = tuple(sorted((k, str(v)) for k, v in cfg.items() if k.startswith("sr_")))
        key = (pair, sr_keys)
        if key not in self.sr:
            self.sr[key] = SRMap(self.candles[pair], cfg, grid)
        return self.sr[key]


def run_all(market: Market, cfg: dict, since: str | None = None, until: str | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    trades, skipped = [], []
    from .data import pair_info
    for pair, candles in market.candles.items():
        info = pair_info(pair)
        part = candles
        if since or until:
            part = candles.loc[since:until]
        run = Run(pair, part, cfg, market.reference_adr, market.zone_map(pair, cfg, info.round_grid_pips * info.pip) if part is candles else None)
        trades += run.run()
        skipped += run.skipped
    return pd.DataFrame(trades), pd.DataFrame(skipped)


def summary_line(trades: pd.DataFrame) -> dict:
    s = stats(with_time_order(trades)) if len(trades) else {"trades": 0}
    return s


def variants_table(market: Market, base: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Sections 7, 8, 9: the three partial variants, both sides or first side only, exits at 19:00 and 19:30.
    Returns (all instruments, EURUSD and GBPUSD)."""
    every, focus = {}, {}
    for variant in "abc":
        for first_only in (False, True):
            for exit_at in ("19:00", "19:30"):
                cfg = copy.deepcopy(base)
                cfg.update(partial_variant=variant, first_side_only=first_only, time_exit_ist=exit_at,
                           parameter_set=f"partial-{variant}/{'first-side' if first_only else 'both-sides'}/exit-{exit_at}")
                trades, _ = run_all(market, cfg)
                every[cfg["parameter_set"]] = summary_line(trades)
                focus[cfg["parameter_set"]] = summary_line(trades[trades["pair"].isin(["EURUSD", "GBPUSD"])])
                print(cfg["parameter_set"], every[cfg["parameter_set"]].get("trades"), flush=True)
    return pd.DataFrame.from_dict(every, orient="index"), pd.DataFrame.from_dict(focus, orient="index")


def write_report(trades: pd.DataFrame, source: str, cfg: dict, path: Path, extra: str = "") -> None:
    ordered = with_time_order(trades)
    lines = [f"# {cfg['strategy']} report ({source} data, parameter set {cfg['parameter_set']})", "", f"**{UNVERIFIED}**", ""]
    lines += ["Costs: spread per pair from `configs/pairs.yaml` plus $4 a lot. R is net of costs unless it says gross.", ""]
    focus = ordered[ordered["pair"].isin(["EURUSD", "GBPUSD"])]
    if len(focus):
        lines += ["## EURUSD and GBPUSD", "", markdown_table(pairs_first(breakdown(focus, "pair")), "pair"), ""]
    lines += ["## All instruments", "", markdown_table(pairs_first(breakdown(ordered, "pair")), "pair"), "",
              "## Overall", "", markdown_table(pd.DataFrame([stats(ordered)], index=["all"])), "",
              "## By year (EURUSD and GBPUSD)", "", markdown_table(breakdown(focus, focus["entry_utc"].str[:4]) if len(focus) else pd.DataFrame(), "year"), "",
              "## By DST state", "", markdown_table(breakdown(ordered, "dst_state"), "state"), ""]
    lines += ["By-month figures are in the Excel workbook, sheet \"By month\".", "", extra]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def parse_value(text: str):
    return yaml.safe_load(text)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", default=str(HERE / "configs" / "asia_sweep.yaml"))
    parser.add_argument("--source", choices=["fxcm", "forexreplay"], default="fxcm")
    parser.add_argument("--pairs", nargs="*", default=ALL_PAIRS)
    parser.add_argument("--set", nargs="*", default=[], metavar="key=value")
    parser.add_argument("--variants", action="store_true")
    parser.add_argument("--since", help="use candles from this date on, for example 2024-11-01")
    args = parser.parse_args()
    cfg = load_yaml(args.config)
    for item in args.set:
        key, value = item.split("=", 1)
        if key not in cfg:
            raise SystemExit(f"{key}: not a setting in {args.config}")
        cfg[key] = parse_value(value)
    market = Market(args.source, args.pairs, cfg)
    if args.since:
        market.candles = {pair: frame.loc[args.since:] for pair, frame in market.candles.items()}
    OUTPUT.mkdir(exist_ok=True)
    name = f"{cfg['strategy']}_{args.source}"
    trades, skipped = run_all(market, cfg)
    if trades.empty:
        raise SystemExit("no trades")
    write_excel(trades, OUTPUT / f"{name}.xlsx", skipped)
    extra = ""
    if args.variants:
        table, focus = variants_table(market, cfg)
        columns = ["trades", "win_rate", "expectancy_r", "ci95_low", "ci95_high", "max_drawdown_r", "longest_losing_streak", "partial_rate"]
        extra = ("## Variants, EURUSD and GBPUSD (sections 7, 8, 9)\n\n" + markdown_table(focus[columns], "variant") +
                 "\n\n## Variants, all instruments\n\n" + markdown_table(table[columns], "variant") +
                 "\n\nEach row is one trial; 12 variants were run. None was chosen by results: the default (partial c, both sides, 19:00) was fixed by the rulebook.\n")
    write_report(trades, args.source, cfg, REPORTS / f"{name}.md", extra)
    print(pairs_first(breakdown(with_time_order(trades), "pair")).round(3).to_string())
    print(f"Wrote {OUTPUT / (name + '.xlsx')} and {REPORTS / (name + '.md')}")


if __name__ == "__main__":
    main()
