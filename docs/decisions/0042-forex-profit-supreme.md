# 0042: The Forex Profit Supreme system, rebuilt from its MT4 files

- **Date:** 6 Dec 2026
- **Status:** accepted
- **Decided by:** Jeevesh Prakash ("rebuild it and put in my forex replay", about the MT4 pack *Forex Profit Supreme System*), with Claude on how each part is drawn and on the meter's pairs (marked below)

## What it is

The pack had six MT4 files (2013, forexprofitsupreme.com). The source of each was read line by line, and each part turned out to be a standard indicator under a new name:

| Part | What the MT4 code does | Here |
|---|---|---|
| **Signal** | arrows where LWMA 5 crosses LWMA 13 of the closes | aqua and red arrows on the candles (`supreme.js`) |
| **Bars** | candles blue while RSI 21 is above 50, red below | the candles themselves change colour |
| **Filter** | the close's Jurik-smoothed value against the previous candle's smoothed high and low; a 0-1 histogram | a thin panel, blue up and red down |
| **Dline** | MACD line (EMA 12 - EMA 26) as dots, green above zero, red below, white at a cross | a panel of dots, in pips |
| **Clock** | minutes and seconds left in the current candle | in the meter's title, on the replay clock |
| **Meter** | for 28 pairs, where today's price sits in today's range; each currency's strength 0-9 | a box under the legend (`meter.js`) |

All of it is one switch in the Indicators dialog ("Forex Profit Supreme"), with a tick box per part. Off by default.

## Choices made (Claude's, unless marked)

- **The Jurik filter is ported as it is,** quirks included: MT4 starts seven of its ten state numbers at the first price, two of which are really changes, so the first few dozen candles jolt. The chart always works it out from the first candle of the data, so by the time anything is on screen it has settled. The state looks back only 30 candles, so it is kept for the last 64 candles, not every candle (about 100 MB saved on 1-minute charts).
- **The Dline's EMAs start from a simple average,** as every EMA in this app does (indicators.js). MT4's start from the first close. The two agree after the first hundred or so candles.
- **An arrow needs a real flip** from +1 to -1 or back. MT4 also draws one on the very first candle the lines exist; that is not a cross, so it is left out.
- **Arrows are drawn for the candles in the chart's window only** (6,000 at most): a 1-minute chart over a year has tens of thousands.
- **Six currencies, not eight.** The app has minutes for five dollar pairs only (EURUSD, GBPUSD, USDJPY, USDCAD, AUDUSD), so the meter covers USD, EUR, GBP, JPY, CAD and AUD: the 5 pairs plus 10 crosses worked out minute by minute (EURJPY = EURUSD x USDJPY). MT4 used 28 pairs. CHF and NZD would need their own minutes from FundedNext.
- **A cross's day range comes from minute closes,** so it can be a little narrower than the real cross's. Crosses are in italics in the meter.
- **The meter's moment** is the close of the last candle the replay revealed, and it reads only minutes that opened before it, from every pair. Outside a replay that is the end of the data.
- **The other pairs are loaded only when the meter is on** (about 12 MB each), the first time it is switched on.

## Not yet done

- **No Python reference values.** The other indicators have `indicator_golden.py`; these are checked by JavaScript tests only (hand-worked values, and the step-by-step calculation against the full one through a random replay).
- **Not compared with MT4's own output.** Nothing here ran MT4, so the Jurik port is checked for behaviour (flat stays flat, a rise is followed), not number for number.
- **No edge has been tested.** These are lagging indicators that mostly agree with each other. Whether "arrow + filter + strong vs weak currency" makes money is a question for the backtester, with in-sample and out-of-sample data, not for the chart.
- **No alerts** (MT4 had sound and email alerts on each flip).
