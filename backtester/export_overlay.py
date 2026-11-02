"""Write what the code detected, as JSON the replay chart can draw.

    python -m backtester.export_overlay                      # every pair the app has
    python -m backtester.export_overlay --pairs EURUSD --set partial_variant=b

Runs on the app's own candles (source forexreplay), so the marks sit on the chart you replay. Files go to
web/data/overlays/<PAIR>_<strategy>.json. web/data is generated and gitignored; no candle file is touched.

Every item carries `r`: the moment (UTC seconds) it became knowable. The chart shows an item only once the
replay clock has passed that moment, so a mark can never give away a candle still hidden.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

import pandas as pd

from .asia_sweep import Run
from .data import HERE, adr_on, adr_table, ist_time, load_candles, load_yaml, pair_info
from .detect import find_fvgs, swing_highs, swing_lows
from .run import ALL_PAIRS, parse_value

OUT = HERE.parent / "web" / "data" / "overlays"
M5 = 300


def seconds(text: str) -> int:
    return int(pd.Timestamp(text).timestamp())


def export_pair(pair: str, cfg: dict, reference_adr) -> dict:
    candles = load_candles(pair, "forexreplay")
    info = pair_info(pair)
    d = info.digits
    run = Run(pair, candles, cfg, reference_adr)
    trades = run.run()
    times = run.times
    price = lambda v: round(float(v), d)
    left, right = cfg["swing_left_bars"], cfg["swing_right_bars"]
    high, low = candles["high"].values, candles["low"].values
    swings = [{"t": int(times[i]), "p": price(low[i]), "k": "low", "r": int(times[i + right]) + M5} for i in swing_lows(low, left, right)]
    swings += [{"t": int(times[i]), "p": price(high[i]), "k": "high", "r": int(times[i + right]) + M5} for i in swing_highs(high, left, right)]
    swings.sort(key=lambda s: s["t"])

    # FVGs are only drawn, not used by the Asia Sweep (rule 4.5): the playbook's minimum size, from each day's ADR10.
    adr = adr_table(candles)
    minimum = cfg["fvg_min_adr"] * float(adr.median())
    fvgs = [{"t": int(times[f.index - 2]), "t3": int(times[f.index]), "d": f.direction, "b": price(f.bottom), "h": price(f.top), "r": int(times[f.index]) + M5}
            for f in find_fvgs(high, low, minimum)]

    items = {"asia": [], "sweeps": [], "mss": []}
    for x in run.detections:
        if x["kind"] == "asia":
            items["asia"].append({"t0": x["t0"], "t1": x["t1"], "h": price(x["high"]), "l": price(x["low"]), "r": x["t1"]})
        elif x["kind"] == "sweep":
            items["sweeps"].append({"t": x["t"], "p": price(x["price"]), "s": x["side"], "r": x["t"] + M5})
        else:
            items["mss"].append({"t": x["t"], "p": price(x["price"]), "s": x["side"], "pt": x["pivot_t"], "r": x["t"] + M5})

    # S/R zones as they stood when each day's entry window opened.
    zones = []
    for date in sorted({pd.Timestamp(t).normalize() for t in (candles.index + pd.Timedelta(hours=5, minutes=30))}):
        t0 = ist_time(date, cfg["entry_start_ist"])
        t1 = ist_time(date, cfg["time_exit_ist"])
        if t0 < candles.index[0] or t0 > candles.index[-1]:
            continue
        value = adr_on(adr, t0)
        if value != value:
            continue
        for z in run.sr.zones_at(int(t0.timestamp()), value):
            zones.append({"t0": int(t0.timestamp()), "t1": int(t1.timestamp()), "b": price(z.bottom), "h": price(z.top),
                          "st": round(z.strength, 2), "n": z.bounces, "r": int(t0.timestamp())})

    # Next setup: loose conditions only, the moment a side of the Asia range is first swept. A setup "starting to
    # form", not a trade. Sorted, so the replay's button walks forward through them.
    setups = sorted(({"t": s["t"], "s": s["s"]} for s in items["sweeps"]), key=lambda s: s["t"])

    out_trades = []
    for t in trades:
        out_trades.append({
            "s": t["direction"], "e_t": seconds(t["entry_utc"]), "e": price(t["entry"]), "sl": price(t["sl"]), "tp": price(t["tp"]),
            "p_t": seconds(t["partial_utc"]) if t["partial_utc"] else None, "p": price(t["partial_price"]) if t["partial_taken"] else None,
            "x_t": seconds(t["exit_utc"]), "x": price(t["exit_price"]), "why": t["exit_reason"],
            "rn": round(t["r_net"], 2), "rg": round(t["r_gross"], 2), "r": seconds(t["entry_utc"]),
        })
    return {
        "pair": pair, "strategy": cfg["strategy"], "parameter_set": cfg["parameter_set"], "partial_variant": cfg["partial_variant"],
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "note": "Unverified: what the code detected, for checking by eye.",
        "setups": setups, "swings": swings, "fvgs": fvgs, "zones": zones, "trades": out_trades, **items,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", default=str(HERE / "configs" / "asia_sweep.yaml"))
    parser.add_argument("--pairs", nargs="*", default=[p for p in ALL_PAIRS])
    parser.add_argument("--set", nargs="*", default=[], metavar="key=value")
    args = parser.parse_args()
    cfg = load_yaml(args.config)
    for item in args.set:
        key, value = item.split("=", 1)
        cfg[key] = parse_value(value)
    OUT.mkdir(parents=True, exist_ok=True)
    reference = adr_table(load_candles("EURUSD", "forexreplay"))
    for pair in args.pairs:
        try:
            data = export_pair(pair, cfg, reference)
        except FileNotFoundError:
            continue
        path = OUT / f"{pair}_{cfg['strategy']}.json"
        path.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
        print(f"{path.name}: {len(data['trades'])} trades, {len(data['swings'])} swings, {len(data['zones'])} zones, {path.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
