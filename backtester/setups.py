"""Where each strategy's setup starts to form: the moments the replay's Next setup jumps to.

    python -m backtester.setups                # every pair the app has -> web/data/setups/<PAIR>.json

Loose conditions on purpose: the first visible piece of each setup (a sweep, a break, a range that qualifies),
not the full entry rules. You judge the rest on the chart. Each setup has `t` (the candle where it shows) and
`r`, the moment it is known (that candle's close); the replay stops at `r`, never later, so nothing after it
is revealed. Definitions follow PLAYBOOK_8_STRATEGIES.md section 4 (strategies 1 to 8) and ASIA_SWEEP_RULES.md.
Runs on the app's own candles (the ones you replay), read only.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from .data import HERE, adr_on, adr_table, daily_candles, ist_time, load_candles, pair_info, server_dates
from .detect import is_displacement, swing_highs, swing_lows

OUT = HERE.parent / "web" / "data" / "setups"
LONDON, NEW_YORK = ZoneInfo("Europe/London"), ZoneInfo("America/New_York")
M5, M15 = 300, 900

# id -> (name for the app, pairs it is for). From the playbook's "Pairs and window" for each strategy.
STRATEGIES = {
    "asia_sweep": ("Asia Sweep (your rules)", None),  # None: every pair
    "judas": ("1. London Judas Sweep", ["GBPUSD", "EURUSD", "XAUUSD"]),
    "turtle_soup": ("2. PDH/PDL Turtle Soup (H1)", ["EURUSD", "GBPUSD", "XAUUSD"]),
    "fib_pullback": ("3. Fibonacci 62-79% pullback", ["EURUSD", "GBPUSD", "XAUUSD"]),
    "ny_orb": ("4. NY opening range breakout", ["XAUUSD", "EURUSD", "GBPUSD"]),
    "post_news": ("5. Post-news pullback", ["EURUSD", "GBPUSD", "XAUUSD"]),
    "post_fix": ("6. Post-fix dollar reversal", ["EURUSD", "GBPUSD"]),
    "round_number": ("7. Round-number cascade", ["EURUSD", "GBPUSD", "XAUUSD"]),
    "smt": ("8. EUR/GBP SMT divergence", ["EURUSD", "GBPUSD"]),
}


class Candles:
    """One pair's candles on one timeframe, as arrays, with UTC seconds."""

    def __init__(self, frame: pd.DataFrame):
        self.frame = frame
        self.t = frame.index.values.astype("datetime64[s]").astype(np.int64)
        self.o, self.h, self.l, self.c = (frame[k].values for k in ("open", "high", "low", "close"))

    def at(self, moment: pd.Timestamp) -> int:
        return int(np.searchsorted(self.t, int(moment.timestamp())))


def resample(m5: pd.DataFrame, minutes: int) -> pd.DataFrame:
    g = m5.groupby(m5.index.floor(f"{minutes}min"))
    return g.agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"))


def local(date, clock: str, zone: ZoneInfo) -> pd.Timestamp:
    """A wall-clock time in London or New York on `date` -> naive UTC. Each rule keeps its home clock (playbook 1)."""
    return pd.Timestamp(f"{pd.Timestamp(date).date()} {clock}").tz_localize(zone).tz_convert("UTC").tz_localize(None)


def weekdays(frame: pd.DataFrame, zone: ZoneInfo) -> list:
    days = frame.index.tz_localize("UTC").tz_convert(zone).normalize().tz_localize(None).unique()
    return [d for d in days if d.weekday() < 5]


def setup(t: int, known: int, side: str, why: str) -> dict:
    return {"t": int(t), "r": int(known), "s": side, "why": why}


def asia_sweep(c: Candles, adr: pd.Series, cfg: dict) -> list[dict]:
    """The first trade beyond the Asia range (05:30-11:30 IST) inside 11:30-17:30 IST, each side (rules 2, 3)."""
    out = []
    for day in sorted({d for d in (c.frame.index + pd.Timedelta(hours=5, minutes=30)).normalize()}):
        a0, a1 = c.at(ist_time(day, cfg["asia_start_ist"])), c.at(ist_time(day, cfg["asia_end_ist"]))
        w0, w1 = a1, c.at(ist_time(day, cfg["entry_end_ist"]))
        if a1 - a0 < cfg["min_asia_candles"]:
            continue
        high, low = c.h[a0:a1].max(), c.l[a0:a1].min()
        for side, hits in (("short", np.flatnonzero(c.h[w0:w1] > high)), ("long", np.flatnonzero(c.l[w0:w1] < low))):
            if len(hits):
                i = w0 + int(hits[0])
                out.append(setup(c.t[i], c.t[i] + M5, side, f"Asia {'high' if side == 'short' else 'low'} swept"))
    return out


def judas(c: Candles, adr: pd.Series) -> list[dict]:
    """Strategy 1: the Asian range (00:00-06:00 London) swept by >= p inside 07:30-10:30 London, on a side not
    already raided 06:00-07:30, on a day whose range is at most 0.40 x ADR10."""
    out = []
    for day in weekdays(c.frame, LONDON):
        a0, a1 = c.at(local(day, "00:00", LONDON)), c.at(local(day, "06:00", LONDON))
        e1, w1 = c.at(local(day, "07:30", LONDON)), c.at(local(day, "10:30", LONDON))
        if a1 - a0 < 24:
            continue
        value = adr_on(adr, c.frame.index[a0])
        if np.isnan(value):
            continue
        high, low, p = c.h[a0:a1].max(), c.l[a0:a1].min(), 0.02 * value
        if high - low > 0.40 * value:
            continue
        for side, beyond, early in (("short", c.h[e1:w1] >= high + p, (c.h[a1:e1] >= high + p).any()),
                                    ("long", c.l[e1:w1] <= low - p, (c.l[a1:e1] <= low - p).any())):
            hits = np.flatnonzero(beyond)
            if not early and len(hits):
                i = e1 + int(hits[0])
                out.append(setup(c.t[i], c.t[i] + M5, side, f"Asian {'high' if side == 'short' else 'low'} swept at the London open"))
    return out


def turtle_soup(c: Candles, adr: pd.Series) -> list[dict]:
    """Strategy 2: yesterday's high (low) traded through by >= p in the hours whose H1 candles open 08:00-15:00
    London, if it was not already taken earlier today."""
    out = []
    daily = daily_candles(c.frame)
    trading_day = server_dates(c.frame.index)
    for day in weekdays(c.frame, LONDON):
        w0, w1 = c.at(local(day, "08:00", LONDON)), c.at(local(day, "16:00", LONDON))
        if w1 - w0 < 12:
            continue
        today = pd.Timestamp(trading_day[w0])
        k = daily.index.searchsorted(today)
        if k < 1:
            continue
        pdh, pdl = daily["high"].iloc[k - 1], daily["low"].iloc[k - 1]
        start = int(np.searchsorted(trading_day, np.datetime64(today)))  # first candle of today's trading day
        value = adr_on(adr, c.frame.index[w0])
        if np.isnan(value):
            continue
        p = 0.02 * value
        for side, beyond, early in (("short", c.h[w0:w1] >= pdh + p, (c.h[start:w0] > pdh).any()),
                                    ("long", c.l[w0:w1] <= pdl - p, (c.l[start:w0] < pdl).any())):
            hits = np.flatnonzero(beyond)
            if not early and len(hits):
                i = w0 + int(hits[0])
                out.append(setup(c.t[i], c.t[i] + M5, side, f"previous day's {'high' if side == 'short' else 'low'} swept"))
    return out


def fib_pullback(c15: Candles, adr: pd.Series) -> list[dict]:
    """Strategy 3: a 15m break of structure with displacement (the candle or the one before it), opening
    07:30-14:45 London. Long: a close above the latest confirmed 15m swing high. Short mirrors."""
    out = []
    times = pd.DatetimeIndex(c15.frame.index)
    london = times.tz_localize("UTC").tz_convert(LONDON)
    minutes = london.hour * 60 + london.minute
    in_window = (minutes >= 7 * 60 + 30) & (minutes <= 14 * 60 + 45) & (london.weekday < 5)
    adr_now = np.array([adr_on(adr, t) for t in times])
    displaced = is_displacement(c15.o, c15.h, c15.l, c15.c, np.nan_to_num(0.15 * adr_now, nan=np.inf))
    for side, pivots, prices, crosses in (
        ("long", swing_highs(c15.h, 2, 2), c15.h, lambda j, level: c15.c[j] > level),
        ("short", swing_lows(c15.l, 2, 2), c15.l, lambda j, level: c15.c[j] < level),
    ):
        k, current, broken = 0, None, True
        for j in range(len(c15.c)):
            while k < len(pivots) and pivots[k] + 2 <= j:  # confirmed once its two right-side candles closed
                current, broken = float(prices[pivots[k]]), False
                k += 1
            if current is None or broken or not crosses(j, current):
                continue
            broken = True  # one break per swing
            if in_window[j] and (displaced[j] or (j > 0 and displaced[j - 1])):
                out.append(setup(c15.t[j], c15.t[j] + M15, side, "15m break of structure with displacement"))
    return out


def ny_orb(c: Candles, adr: pd.Series) -> list[dict]:
    """Strategy 4: days whose 09:30-10:00 New York range is 0.08-0.25 x ADR10 and whose 03:00-09:30 range is at
    most 0.70 x ADR10. The setup is ready at 10:00 New York, when the breakout window opens."""
    out = []
    for day in weekdays(c.frame, NEW_YORK):
        o0, o1 = c.at(local(day, "09:30", NEW_YORK)), c.at(local(day, "10:00", NEW_YORK))
        r0 = c.at(local(day, "03:00", NEW_YORK))
        if o1 - o0 != 6:
            continue
        value = adr_on(adr, c.frame.index[o0])
        width = c.h[o0:o1].max() - c.l[o0:o1].min()
        room = c.h[r0:o0].max() - c.l[r0:o0].min() if o0 > r0 else np.inf
        if 0.08 * value <= width <= 0.25 * value and room <= 0.70 * value:
            out.append(setup(c.t[o1 - 1], c.t[o1 - 1] + M5, "either", "compact opening range: breakout window open"))
    return out


def post_news(c: Candles, adr: pd.Series) -> list[dict]:
    """Strategy 5, without a news calendar: a 08:30-08:45 New York impulse of at least 0.25 x ADR10 (the size a
    tier-1 US release makes). Ready at 08:45. Days with a big move but no release are included: check the calendar."""
    out = []
    for day in weekdays(c.frame, NEW_YORK):
        i0, i1 = c.at(local(day, "08:30", NEW_YORK)), c.at(local(day, "08:45", NEW_YORK))
        if i1 - i0 != 3:
            continue
        value = adr_on(adr, c.frame.index[i0])
        if c.h[i0:i1].max() - c.l[i0:i1].min() >= 0.25 * value:
            side = "long" if c.c[i1 - 1] > c.o[i0] else "short"
            out.append(setup(c.t[i1 - 1], c.t[i1 - 1] + M5, side, "08:30 New York impulse (check it was tier-1 news)"))
    return out


def post_fix(c: Candles, adr: pd.Series) -> list[dict]:
    """Strategy 6: the dollar strengthened into the London 4pm fix: the 15:55 candle closes at least 0.15 x ADR10
    below the 13:00 candle's open. Long only (the research's direction). Ready at 16:00 London."""
    out = []
    for day in weekdays(c.frame, LONDON):
        a, b = c.at(local(day, "13:00", LONDON)), c.at(local(day, "15:55", LONDON))
        if b >= len(c.t) or c.t[b] != int(local(day, "15:55", LONDON).timestamp()) or c.t[a] != int(local(day, "13:00", LONDON).timestamp()):
            continue
        value = adr_on(adr, c.frame.index[a])
        if c.o[a] - c.c[b] >= 0.15 * value:
            out.append(setup(c.t[b], c.t[b] + M5, "long", "dollar strength into the 4pm fix"))
    return out


def gold_grid(daily: pd.DataFrame, year: int) -> float | None:
    """Gold's grid for a year (strategy 7): from {10, 25, 50, 100} dollars, the one nearest 0.6 x the average daily
    range. The playbook uses the previous calendar year; with under 60 days of it, the first 60 days on record
    are used and those days get no grid (they would need their own future)."""
    before = daily[daily.index < pd.Timestamp(f"{year}-01-01")]
    ranges = (before["high"] - before["low"]) if len(before) >= 60 else None
    if ranges is None:
        return None
    target = 0.6 * float(ranges.tail(250).mean())
    return min((10.0, 25.0, 50.0, 100.0), key=lambda g: abs(g - target))


def round_number(c15: Candles, adr: pd.Series, pair: str) -> list[dict]:
    """Strategy 7: a 15m displacement candle that opened below a round number L and closed above L + 0.05 x ADR10
    (but under L + half the grid), opening 07:30-15:15 London. Shorts mirror."""
    info = pair_info(pair)
    daily = daily_candles(c15.frame)
    out = []
    times = pd.DatetimeIndex(c15.frame.index)
    london = times.tz_localize("UTC").tz_convert(LONDON)
    minutes = london.hour * 60 + london.minute
    first_year = int(times[0].year)
    first_grid_from = daily.index[min(60, len(daily) - 1)] if len(daily) else None
    for j in range(len(c15.c)):
        if not (7 * 60 + 30 <= minutes[j] <= 15 * 60 + 15) or london[j].weekday() >= 5:
            continue
        if pair == "XAUUSD":
            grid = gold_grid(daily, int(times[j].year))
            if grid is None:
                if times[j] < first_grid_from:
                    continue
                grid = gold_grid(daily[daily.index <= first_grid_from], first_year + 1)  # see the docstring
            if grid is None:
                continue
        else:
            grid = 50 * info.pip
        value = adr_on(adr, times[j])
        span = c15.h[j] - c15.l[j]
        if np.isnan(value) or span < 0.15 * value or abs(c15.c[j] - c15.o[j]) < 0.6 * span:
            continue
        up = np.ceil(c15.o[j] / grid) * grid  # the first level above the open
        down = np.floor(c15.o[j] / grid) * grid
        if c15.o[j] < up and up + 0.05 * value < c15.c[j] < up + 0.5 * grid:
            out.append(setup(c15.t[j], c15.t[j] + M15, "long", f"15m close through {up:.{info.digits}f}"))
        elif c15.o[j] > down and down - 0.5 * grid < c15.c[j] < down - 0.05 * value:
            out.append(setup(c15.t[j], c15.t[j] + M15, "short", f"15m close through {down:.{info.digits}f}"))
    return out


def smt(eur: Candles, gbp: Candles, adr_e: pd.Series, adr_g: pd.Series) -> dict[str, list[dict]]:
    """Strategy 8: between 08:00 and 10:30 New York one pair takes its pre-New York high (00:00-08:00) by >= p and
    the other never trades above its own (a touch is not a trade through) until two candles after. The setup is on the pair that failed (the weak one).
    Lows mirror. Returns setups per pair."""
    out = {"EURUSD": [], "GBPUSD": []}
    pairs = {"EURUSD": (eur, adr_e), "GBPUSD": (gbp, adr_g)}
    for day in weekdays(eur.frame, NEW_YORK):
        t0, t8, t10 = (int(local(day, x, NEW_YORK).timestamp()) for x in ("00:00", "08:00", "10:30"))
        levels = {}
        for name, (c, adr) in pairs.items():
            a, b, e = (int(np.searchsorted(c.t, x)) for x in (t0, t8, t10))
            if b - a < 48 or e - b < 12:
                break
            value = adr_on(adr, c.frame.index[b])
            levels[name] = (c, a, b, e, c.h[a:b].max(), c.l[a:b].min(), 0.02 * value)
        if len(levels) < 2:
            continue
        for strong, weak in (("EURUSD", "GBPUSD"), ("GBPUSD", "EURUSD")):
            cs, _, bs, es, hs, ls, ps = levels[strong]
            cw, _, bw, ew, hw, lw, _ = levels[weak]
            for side, swept, failed in (("short", lambda i: cs.h[i] >= hs + ps, lambda until: (cw.h[bw:until] <= hw).all()),
                                        ("long", lambda i: cs.l[i] <= ls - ps, lambda until: (cw.l[bw:until] >= lw).all())):
                hit = next((i for i in range(bs, es) if swept(i)), None)
                if hit is None:
                    continue
                confirm_t = cs.t[hit] + 2 * M5  # the second 5m candle after the sweep candle
                k = int(np.searchsorted(cw.t, confirm_t))
                if k < len(cw.t) and failed(k + 1):
                    out[weak].append(setup(cw.t[k], cw.t[k] + M5, side, f"{strong} took its pre-New York {'high' if side == 'short' else 'low'}, {weak} did not"))
    return out


def scan(pairs: list[str]) -> dict[str, dict]:
    from .data import load_yaml
    cfg = load_yaml(HERE / "configs" / "asia_sweep.yaml")
    frames = {}
    for pair in pairs:
        try:
            frames[pair] = load_candles(pair, "forexreplay")
        except FileNotFoundError:
            pass
    result = {}
    for pair, frame in frames.items():
        c, c15 = Candles(frame), Candles(resample(frame, 15))
        adr = adr_table(frame)
        wanted = lambda key: STRATEGIES[key][1] is None or pair in STRATEGIES[key][1]
        found = {"asia_sweep": asia_sweep(c, adr, cfg)}
        if wanted("judas"): found["judas"] = judas(c, adr)
        if wanted("turtle_soup"): found["turtle_soup"] = turtle_soup(c, adr)
        if wanted("fib_pullback"): found["fib_pullback"] = fib_pullback(c15, adr)
        if wanted("ny_orb"): found["ny_orb"] = ny_orb(c, adr)
        if wanted("post_news"): found["post_news"] = post_news(c, adr)
        if wanted("post_fix"): found["post_fix"] = post_fix(c, adr)
        if wanted("round_number"): found["round_number"] = round_number(c15, adr, pair)
        result[pair] = found
    if "EURUSD" in frames and "GBPUSD" in frames:
        for pair, items in smt(Candles(frames["EURUSD"]), Candles(frames["GBPUSD"]), adr_table(frames["EURUSD"]), adr_table(frames["GBPUSD"])).items():
            result[pair]["smt"] = items
    for found in result.values():
        for key in found:
            found[key].sort(key=lambda s: s["r"])
    return result


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    pairs = ["EURUSD", "GBPUSD", "USDJPY", "USDCAD", "AUDUSD", "XAUUSD"]
    generated = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for pair, found in scan(pairs).items():
        data = {"pair": pair, "generated": generated, "names": {k: STRATEGIES[k][0] for k in found}, "setups": found}
        (OUT / f"{pair}.json").write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
        print(pair, ", ".join(f"{k} {len(v)}" for k, v in found.items()))


if __name__ == "__main__":
    main()
