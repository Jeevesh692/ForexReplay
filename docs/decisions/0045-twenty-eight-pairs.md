# 0045: All 28 currency pairs

- **Date:** 6 Dec 2026
- **Status:** accepted; the data itself is still to be exported on Jeevesh's laptop
- **Decided by:** Jeevesh Prakash ("28 currencies ... those data have not been done", to trade whichever pair the strength meter shows moving), with Claude on how (marked below)

## What changed

**Getting the data:** `python -m forex_replay bars` (`forex_replay/mt5bars.py`) reads the 28 pairs of EUR, GBP, AUD, NZD, USD, CAD, CHF and JPY from the MT5 terminal.
- **What it reads:**
  - 1-minute candles from 31 Jul 2025
  - H1, H4 and D1 candles for 4 years
- **Where it writes:** into `data/`, in MT5's own Export Bars format, so `python -m forex_replay data` and the app's start read them as before.
- **Broker names:** it finds suffixed names (EURGBP.r).
- **Bar limit:** it warns when the minutes start more than a week late, the sign of MT5's "Max bars in chart" limit (decision 0021).
- **Pricing:** `datapipe.SYMBOLS` now prices all 28 pairs: 5 digits, 3 for yen pairs, a pip of 10 points.

**Money on pairs without the dollar** (`account.js`): a point on EURGBP is worth a pound per lot, on GBPJPY 100 yen per lot.
- **Conversion:** it is turned into dollars with the second currency's dollar pair (GBPUSD, USDJPY) at the moment it happens. That pair's latest minute at or before the candle is used, never a later one.
- **Which moment counts:**
  - risk: when the order was placed
  - each partial close: when it was closed
  - the result: when the trade closed
  - the floating result: now
- **Why at those moments** (Claude's call): a balance must not drift after a trade has closed, and a rebuild must come out the same.
- **What the app needs:** the dollar pair has to be there too. Opening a cross without it says which pair to export.

**The strength meter** reads every pair there are minutes for, real crosses included. It works a pair out from the dollar pairs only when it has no minutes of its own.
- **Light loading** (Claude's call): loading 28 whole histories in the browser would be about 350 MB. It loads only the month files covering the three days up to the moment, about 1 MB a pair.
- **Switching:** clicking any real pair in the meter switches to it, crosses included.

## Not yet done

- **The export** has to be run on the laptop with MT5 open and logged in (Claude cannot reach MT5).
- **No real crosses have been opened in the app yet**, since none exist yet. The money is checked by tests on made-up candles only.
- **Size in git:** decided by Jeevesh on 6 Dec 2026 ("commit all of those things and push it"): the exports are committed, as CLAUDE.md says. The export of 6 Dec 2026 is 112 files, 159 MB: 23 new pairs, and newer files (to Dec 2026) for the 5 dollar pairs already in git, which the app merges with the older ones (the newer file wins).
- **The website build** copies every pair: about 13 MB each.
