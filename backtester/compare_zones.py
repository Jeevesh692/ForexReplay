"""Compare the zones you marked on the chart with the algorithm's (ASIA_SWEEP_RULES.md 11.3).

    python -m backtester.compare_zones                       # default settings
    python -m backtester.compare_zones --grid                # a small table, one row per setting change

Marked zones live in backtester/marked_zones.json, written by the Mark zone tool. For each one the
algorithm's zones are worked out for the same moment, on the same candles, with no later data.

  recall     of your zones, the share the algorithm also found
  precision  of the algorithm's zones on the days you marked, the share that overlap one of yours

Two zones agree when their price ranges overlap. Precision is measured only on moments you marked, and only
inside the price range you were looking at (your lowest bottom to highest top, plus one ADR10 either side
would flatter it, so no margin is added).
"""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

import pandas as pd

from .data import HERE, adr_on, adr_table, load_candles, load_yaml, pair_info
from .report import markdown_table
from .sr_zones import SRMap

MARKED = HERE / "marked_zones.json"
GRID = {
    "sr_zone_max_width": [0.03, 0.05, 0.08],
    "sr_bounce_min": [0.05, 0.10, 0.15],
    "sr_min_strength": [1.0, 1.5, 2.0],
    "sr_pivot_bars": [2, 3, 4],
    "sr_lookback_days": [3, 4, 5],
}


def overlap(a_bottom: float, a_top: float, b_bottom: float, b_top: float) -> bool:
    return a_bottom <= b_top and b_bottom <= a_top


def score(marked: list[dict], found: list[tuple[float, float]]) -> tuple[int, int, int, int]:
    """(your zones matched, your zones, its zones matched, its zones) for one moment."""
    hit_mine = sum(any(overlap(m["bottom"], m["top"], b, t) for b, t in found) for m in marked)
    hit_its = sum(any(overlap(m["bottom"], m["top"], b, t) for m in marked) for b, t in found)
    return hit_mine, len(marked), hit_its, len(found)


def group_moments(zones: list[dict]) -> dict:
    """Zones marked on the same pair at the same moment are compared together."""
    groups: dict = {}
    for z in zones:
        groups.setdefault((z["pair"], z["time"]), []).append(z)
    return groups


def evaluate(zones: list[dict], cfg: dict, candles: dict) -> dict:
    groups = group_moments(zones)
    maps: dict = {}
    totals = [0, 0, 0, 0]
    for (pair, moment), marked in groups.items():
        if pair not in candles:
            candles[pair] = load_candles(pair, "forexreplay")
        frame = candles[pair]
        info = pair_info(pair)
        if pair not in maps:
            maps[pair] = (SRMap(frame, cfg, info.round_grid_pips * info.pip), adr_table(frame))
        sr, adr = maps[pair]
        value = adr_on(adr, pd.Timestamp(moment, unit="s"))
        low, high = min(m["bottom"] for m in marked), max(m["top"] for m in marked)
        found = [(z.bottom, z.top) for z in sr.zones_at(int(moment), value) if overlap(z.bottom, z.top, low, high)]
        for k, v in enumerate(score(marked, found)):
            totals[k] += v
    return {
        "recall": totals[0] / totals[1] if totals[1] else float("nan"), "your_zones": totals[1],
        "precision": totals[2] / totals[3] if totals[3] else float("nan"), "its_zones": totals[3], "moments": len(groups),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", default=str(HERE / "configs" / "asia_sweep.yaml"))
    parser.add_argument("--marked", default=str(MARKED))
    parser.add_argument("--grid", action="store_true")
    args = parser.parse_args()
    path = Path(args.marked)
    if not path.exists():
        raise SystemExit(f"{path}: no marked zones yet. Use the Mark zone tool in the replay first.")
    zones = json.loads(path.read_text(encoding="utf-8"))["zones"]
    cfg = load_yaml(args.config)
    candles: dict = {}
    rows = {"defaults": evaluate(zones, cfg, candles)}
    if args.grid:
        for key, values in GRID.items():
            for value in values:
                if value != cfg[key]:
                    trial = copy.deepcopy(cfg)
                    trial[key] = value
                    rows[f"{key}={value}"] = evaluate(zones, trial, candles)
    print(markdown_table(pd.DataFrame.from_dict(rows, orient="index"), "settings"))


if __name__ == "__main__":
    main()
