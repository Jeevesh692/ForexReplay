"""Command line entry point.

    python -m forex_replay replay   [--journal impulse_candle] [--start "2025-03-03 07:00"]
    python -m forex_replay backtest [--strategy asian_breakout] [--spread 0.2]
    python -m forex_replay report   strategies/impulse_candle/trades.csv [--plot equity.png]
    python -m forex_replay app      (v2 browser app)
    python -m forex_replay data     (rebuild the app's market data from MT5 exports)
    python -m forex_replay site     (build the app as a static website, for free hosting)
    python -m forex_replay nbb nbb  (rebuild a strategy's NBB log from every saved session)
    python -m forex_replay sweep liquidity_sweep  (the same for the sweep log)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import DEFAULT_DATA_FILE, EURUSD_M5, JOURNALS_DIR, RESULTS_DIR, Instrument


def _instrument(args) -> Instrument:
    return Instrument(symbol=args.symbol, timeframe=args.timeframe, pip_size=args.pip_size,
                      digits=EURUSD_M5.digits)


def cmd_replay(args) -> None:
    from .data import load_candles
    from .gui import ReplayApp

    candles = load_candles(args.data)
    app = ReplayApp(
        candles, _instrument(args), JOURNALS_DIR / args.journal, start=args.start,
        spread_pips=args.spread, window=args.window, speed_ms=args.speed, risk_pct=args.risk,
    )
    app.run()


def cmd_backtest(args) -> None:
    import matplotlib
    matplotlib.use("Agg")

    from .backtest import run_backtest
    from .data import load_candles
    from .plotting import plot_equity, save
    from .stats import format_report
    from .strategies import STRATEGIES

    instrument = _instrument(args)
    candles = load_candles(args.data)
    if args.date_from:
        candles = candles.loc[args.date_from:]
    if args.date_to:
        candles = candles.loc[:args.date_to]

    strategy = STRATEGIES[args.strategy](instrument)
    result = run_backtest(candles, strategy, instrument, spread_pips=args.spread)

    out_dir = Path(args.out) if args.out else RESULTS_DIR / args.strategy
    out_dir.mkdir(parents=True, exist_ok=True)
    result.journal.to_csv(out_dir / "trades.csv", index=False)
    print(f"{args.strategy}: {candles.index[0]:%Y-%m-%d} to {candles.index[-1]:%Y-%m-%d}, "
          f"spread {args.spread} pips")
    print(format_report(result.journal, args.risk))
    if len(result.journal):
        chart = save(plot_equity(result.journal, f"{args.strategy} - equity curve (R)"),
                     out_dir / "equity_curve.png")
        print(f"Saved {out_dir / 'trades.csv'} and {chart}")


def cmd_report(args) -> None:
    import matplotlib
    matplotlib.use("Agg")

    from .journal import load_journal
    from .plotting import plot_equity, save
    from .stats import format_report

    journal = load_journal(args.journal_csv)
    print(format_report(journal, args.risk))
    if args.plot and len(journal):
        print(f"Saved {save(plot_equity(journal, 'Equity curve (R)'), args.plot)}")


def cmd_app(args) -> None:
    from .server import run

    run(port=args.port, open_browser=not args.no_browser, rebuild=args.rebuild)


def cmd_data(args) -> None:
    from .datapipe import build_all, summary

    for manifest, report in build_all(start=args.start):
        print(summary(manifest, report))


def cmd_site(args) -> None:
    from .site import build_site

    result = build_site(Path(args.out))
    print(f"Website written to {result['out']}: {result['files']} files, {result['bytes'] / 1e6:.1f} MB")


def cmd_log(args) -> None:
    """Rebuild a strategy's automatic log (nbb or sweep) from every saved session."""
    from . import loglib, nbb, oflog, sweep
    from .backtests import check_name

    module = {"nbb": nbb, "sweep": sweep, "orderflow": oflog}[args.command]
    folder = JOURNALS_DIR / check_name(args.strategy, "A strategy name")
    if not folder.is_dir():
        raise SystemExit(f"No strategy folder {folder}")
    if module is oflog:  # each session on its own pair's candles
        totals = oflog.rebuild(folder)
        print(f"{folder / oflog.LOG_FILE} and {oflog.WORKBOOK}: {totals['trades']} trades from {totals['sessions']} saved sessions")
        return
    totals = module.rebuild(folder, loglib.load_base())
    print(f"{folder / module.LOG_FILE}: {totals['trades']} trades; {folder / module.DAYS_FILE}: {totals['days']} days; "
          f"from {totals['sessions']} saved sessions")


def cmd_mbt(args) -> None:
    """Order flow, Phase 9: the mechanical backtester (Models A and B), or your manual trades against it."""
    from .mechanical import config as mconfig

    config = mconfig.load(args.config, args.set)
    if args.name:
        config["name"] = args.name
    if args.date_from:
        config["from"] = args.date_from
    if args.date_to:
        config["to"] = args.date_to
    if args.action == "run":
        from .mechanical.report import run

        summary = run(config, args.pairs)
        if summary["trades"]:
            print(f"{summary['trades']} trades, win rate {summary['win_rate']:.1%}, expectancy {summary['expectancy_r']:+.3f}R "
                  f"after costs, profit factor {summary['profit_factor']:.2f}, max drawdown {summary['max_drawdown_percent']:.2f}%")
        else:
            print("No trades.")
        print(f"Files in {summary['folder']}")
    else:
        from .mechanical.compare import compare

        result = compare(args.strategy, config)
        print(result["text"])


def cmd_ticks(args) -> None:
    """Order flow, Phase 1: download FundedNext's bid/ask ticks through MT5 (cached per server day)."""
    from datetime import date

    from .ticks import download

    end = date.fromisoformat(args.date_to) if args.date_to else None
    download(args.symbols, date.fromisoformat(args.date_from), end)


def cmd_bars(args) -> None:
    """The 28 currency pairs (decision 0045): export candles from the MT5 terminal into data/."""
    from .mt5bars import export

    report = export([s.upper() for s in args.symbols] or None, args.date_from, args.years, terminal=args.terminal)
    done = [p for p, r in report.items() if "error" not in r]
    late = [p for p, r in report.items() if "warning" in r]
    print(f"\n{len(done)} pair(s) exported to data/. Start the app (or run: python -m forex_replay data) to build them.")
    if late:
        print(f"Started late (MT5's bar limit?): {', '.join(late)}")


def cmd_flow(args) -> None:
    """Order flow, Phase 1: build M1 bars, 15-second buckets, baselines and the quality report from the cached ticks."""
    from .flow import FLOW_DIR, biggest_file, build

    for symbol in args.symbols:
        m = build(symbol)
        d = m["datasets"]
        print(f"{symbol}: M1 {d['M1']['count']:,} bars, S15 {d['S15']['count']:,} buckets, "
              f"{len(d['M1']['months'])} months; biggest file {biggest_file(m) / 1e6:.1f} MB; "
              f"quality: {m['quality']['gaps']} gaps, {m['quality']['zero_tick_minutes']:,} zero-tick minutes, "
              f"{m['quality']['spread_spikes']} spread spikes (see {FLOW_DIR / (symbol + '_quality.md')})")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m forex_replay",
                                     description="Forex bar-replay simulator and backtester")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--data", default=str(DEFAULT_DATA_FILE), help="OHLC CSV (MT5 export)")
    common.add_argument("--symbol", default=EURUSD_M5.symbol)
    common.add_argument("--timeframe", default=EURUSD_M5.timeframe)
    common.add_argument("--pip-size", type=float, default=EURUSD_M5.pip_size)
    common.add_argument("--spread", type=float, default=0.0, help="spread in pips (default 0)")
    common.add_argument("--risk", type=float, default=1.0,
                        help="%% of account risked per trade, for the prop-firm view (default 1)")

    sub = parser.add_subparsers(dest="command", required=True)

    replay = sub.add_parser("replay", parents=[common], help="interactive bar replay")
    replay.add_argument("--journal", default="impulse_candle",
                        help="journal name; trades go to strategies/<name>/trades.csv")
    replay.add_argument("--start", help='start date/time, e.g. "2025-03-03 07:00"')
    replay.add_argument("--window", type=int, default=100, help="candles on screen")
    replay.add_argument("--speed", type=int, default=200, help="autoplay ms per candle")
    replay.set_defaults(func=cmd_replay)

    backtest = sub.add_parser("backtest", parents=[common], help="run an automated strategy")
    backtest.add_argument("--strategy", default="asian_breakout")
    backtest.add_argument("--from", dest="date_from")
    backtest.add_argument("--to", dest="date_to")
    backtest.add_argument("--out", help="output folder (default results/<strategy>)")
    backtest.set_defaults(func=cmd_backtest)

    report = sub.add_parser("report", parents=[common], help="statistics for a journal CSV")
    report.add_argument("journal_csv")
    report.add_argument("--plot", help="save an equity-curve PNG here")
    report.set_defaults(func=cmd_report)

    app = sub.add_parser("app", help="v2: open the browser replay app")
    app.add_argument("--port", type=int, default=8765)
    app.add_argument("--no-browser", action="store_true", help="don't open a browser tab")
    app.add_argument("--rebuild", action="store_true", help="rebuild market data first")
    app.set_defaults(func=cmd_app)

    data = sub.add_parser("data", help="v2: rebuild market data from the MT5 exports in data/")
    data.add_argument("--start", default="2025-08-01", help="first UTC date to keep")
    data.set_defaults(func=cmd_data)

    site = sub.add_parser("site", help="v2: build the app as a static website (backtests saved in the browser)")
    site.add_argument("--out", default="_site", help="folder to write the website into")
    site.set_defaults(func=cmd_site)

    ticks = sub.add_parser("ticks", help="order flow: download bid/ask ticks from the MT5 terminal (must be logged in)")
    ticks.add_argument("action", choices=["download"])
    ticks.add_argument("symbols", nargs="+", help="e.g. EURUSD XAUUSD")
    ticks.add_argument("--from", dest="date_from", default="2025-08-01", help="first broker-server day")
    ticks.add_argument("--to", dest="date_to", help="last broker-server day (default today)")
    ticks.set_defaults(func=cmd_ticks)

    bars = sub.add_parser("bars", help="export 1-minute and H1/H4/D1 candles of the 28 currency pairs from the MT5 terminal (must be logged in)")
    bars.add_argument("symbols", nargs="*", help="e.g. EURGBP GBPJPY (default: all 28)")
    bars.add_argument("--from", dest="date_from", default="2025-07-31", help="first day of the 1-minute candles")
    bars.add_argument("--years", type=int, default=4, help="years of H1, H4 and D1 history")
    bars.add_argument("--terminal", help="full path of the terminal64.exe to use, when more than one MetaTrader 5 is installed")
    bars.set_defaults(func=cmd_bars)

    flow = sub.add_parser("flow", help="order flow: build M1 bars, 15-second buckets and baselines from cached ticks")
    flow.add_argument("action", choices=["build"])
    flow.add_argument("symbols", nargs="+", help="e.g. EURUSD XAUUSD")
    flow.set_defaults(func=cmd_flow)

    mbt = sub.add_parser("mbt", help="order flow: the mechanical backtester (Models A and B), or your trades against it")
    mbt.add_argument("action", choices=["run", "compare"])
    mbt.add_argument("strategy", nargs="?", help="compare: the strategy folder whose saved sessions to check")
    mbt.add_argument("--config", default="configs/mechanical.yaml")
    mbt.add_argument("--set", action="append", default=[], help="override one setting, e.g. --set model_a.leg_atr=2.5")
    mbt.add_argument("--name", help="the run's name (its output folder)")
    mbt.add_argument("--pairs", nargs="+")
    mbt.add_argument("--from", dest="date_from")
    mbt.add_argument("--to", dest="date_to")
    mbt.set_defaults(func=cmd_mbt)

    for name, files in (("nbb", "nbb_log.csv, nbb_days.csv"), ("sweep", "sweep_log.csv, sweep_days.csv"),
                        ("orderflow", "orderflow_log.csv, OrderFlow_Backtest_Log.xlsx")):
        log = sub.add_parser(name, help=f"rebuild a strategy's {name} log ({files}) from its saved sessions")
        log.add_argument("strategy", help="the strategy's folder name under strategies/, e.g. liquidity_sweep")
        log.set_defaults(func=cmd_log)
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main(sys.argv[1:])
