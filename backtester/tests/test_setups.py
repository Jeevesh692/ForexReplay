"""The setup finder on made-up days: each strategy's first visible piece, and known no earlier than its close."""

import pandas as pd

from backtester.setups import Candles, LONDON, NEW_YORK, judas, local, post_fix, smt

ADR = pd.Series([0.0060], index=[pd.Timestamp("2025-01-01")])  # ADR10 of 60 pips throughout
DAY = "2026-01-14"  # winter: London = UTC, New York = UTC - 5


def flat(price=1.1000, wiggle=0.0002, start=f"{DAY} 00:00", end=f"{DAY} 23:55"):
    index = pd.date_range(start, end, freq="5min")
    return pd.DataFrame({"open": price, "high": price + wiggle, "low": price - wiggle, "close": price}, index=index)


def put(frame, when, o, h, l, c):
    frame.loc[pd.Timestamp(when), ["open", "high", "low", "close"]] = [o, h, l, c]


def test_judas_finds_the_london_raid_and_ignores_an_early_one():
    f = flat()
    put(f, f"{DAY} 08:00", 1.1000, 1.1010, 1.0999, 1.1005)  # 8 pips over the Asian high (p is 1.2 pips)
    found = judas(Candles(f), ADR)
    assert [(s["s"], s["t"], s["r"]) for s in found] == [("short", int(pd.Timestamp(f"{DAY} 08:00").timestamp()), int(pd.Timestamp(f"{DAY} 08:05").timestamp()))]
    put(f, f"{DAY} 06:30", 1.1000, 1.1010, 1.0999, 1.1000)  # the same side raided before 07:30: dead today
    assert not [s for s in judas(Candles(f), ADR) if s["s"] == "short"]


def test_post_fix_needs_dollar_strength_into_the_fix():
    f = flat()
    f.loc[pd.Timestamp(f"{DAY} 13:00"):pd.Timestamp(f"{DAY} 15:55"), ["open", "high", "low", "close"]] = [1.0990, 1.0992, 1.0988, 1.0990]
    put(f, f"{DAY} 13:00", 1.1000, 1.1001, 1.0990, 1.0990)
    found = post_fix(Candles(f), ADR)  # 10 pips down, 0.15 x 60 = 9: enough
    assert [s["s"] for s in found] == ["long"] and found[0]["r"] == int(local(DAY, "16:00", LONDON).timestamp())


def test_smt_puts_the_setup_on_the_pair_that_failed():
    eur, gbp = flat(), flat(price=1.3000)
    put(eur, f"{DAY} 13:30", 1.1000, 1.1010, 1.0999, 1.1004)  # 08:30 New York: EURUSD takes its pre-NY high
    found = smt(Candles(eur), Candles(gbp), ADR, ADR)
    assert found["EURUSD"] == [] and [s["s"] for s in found["GBPUSD"]] == ["short"]
    assert found["GBPUSD"][0]["r"] >= int(local(DAY, "08:40", NEW_YORK).timestamp())  # after the two candles that confirm it
