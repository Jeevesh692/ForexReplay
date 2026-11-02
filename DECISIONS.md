# Backtester decisions

Every call Claude made alone while Jeevesh was away, as he asked. Each is a setting or a small change, so any of them can be overturned. The ones that could change results most come first in each section. Rule numbers are `ASIA_SWEEP_RULES.md`.

## Data

- **Focus on the last 1 to 2 years (Jeevesh, 2 Nov 2026: "I only need like 1 to 2 years").** The main run is the FundedNext candles you replay, about 15 months. A second run covers FXCM from 1 Nov 2024, about 2 years with gaps. The 14-year run was stopped before it finished. The older data is on disk but unused.

- **Source: FXCM, not Dukascopy.** Dukascopy's public feed now answers every request with HTTP 429 and points to a paid S3 bucket: it needs your own AWS account and bills you per download. Claude did not try to get round that limit. FXCM's public files are free and need no key: 1-minute bid and ask, 2012 onward, seven pairs. The script keeps a Dukascopy mode that stops at the 429.
- **No gold beyond the app's own 15 months.** FXCM has no XAUUSD, so gold uses the FundedNext minutes.
- **FXCM's clock was checked, not assumed.** On the overlap with FundedNext GBPUSD (69,163 M5 candles), 5-minute changes correlate 0.983 at zero shift and about 0.04 at 1 hour either way or 0.01 at 5 minutes, and median price difference is 0.1 pip. The match holds in every quarter, so it survives daylight saving. FXCM's times are UTC.
- **Files stay in `data_external/`, gitignored.** `data/` was only ever read.
- **The specs were copied into the repo root.** The brief says they are there; they were in Downloads.

## Costs

- **Spread per pair: the higher of two measurements, rounded up.** Both are means during 11:30–19:00 IST, FXCM from 2024 on and FundedNext's M1. FundedNext's own figure for EURUSD (mean 0.02 pip) is not believable as a real cost, so it was not used alone. See `configs/pairs.yaml`.
- **Slippage 0 by default** (`slippage_pips`). Section 10 says spread plus commission. The playbook's placeholder would add 0.5% of ADR10 to market entries and stops, about 0.35 pip on EURUSD, so these results are if anything flattering.
- **Spread is charged once per trade, in R, not by moving prices.** Rule 5.2 says the stop is exactly at H, and spread is handled by the cost model. So stops trigger on bid-chart prices. A real short's stop triggers on the ask, slightly sooner, so a few real stop-outs are missing from the gross figures.
- **Commission is $4 per lot, round turn.** Whether it is per side is still unconfirmed (see QUESTIONS.md).

## The MSS and the entry

- **The candle that prints H cannot also be the MSS** (`mss_on_extreme_candle: false`). Rule 4.2 says the close comes after H, and inside one candle that order cannot be seen. Set it to true to compare.
- **A swing low must be strictly lower than the two before it.** A tie does not count.
- **Stop too wide: the setup is skipped, but the side stays alive** (`after_skip: continue`). A new high and a new MSS may still give the first trade, because no trade was taken. Rule 8.1 only limits what follows a taken trade. `dead` is the alternative. This one could matter: see QUESTIONS.md.
- **A stop distance of exactly 13.0 pips is taken.** The rule says "more than 13".
- **Entry at or beyond the stop (a gap): skipped.**

## Second trades

- **"Fresh sweep of the new high" means trading above the highest high from the first trade's entry through its stop-out candle.**
- **A trade closed at the time exit, even at a loss, allows no second trade.** Rule 8.1 asks for a genuine stop-out.
- **With both sides on, a short and a long may be open together.** Rule 8.7 tracks each side independently; rule 8.2 is applied within a side.

## Partials

- **Zones are read at the moment of entry, and only zones wholly between entry and target count.**
- **Variant b fills at the zone's near edge.** Variant c decides at a candle's close, so it fills at the next candle's open.
- **Variant c counting:** against-candles count only while price is in the zone, and need not be consecutive. Sideways counts every candle since the touch. A close through the far edge drops that zone and moves to the next. Leaving the zone back toward entry resets the count.
- **Variant b, same candle reaching breakeven: counted as breakeven** (the worse order). On the entry candle only a wick strictly above entry counts, because the open itself is the entry.
- **After a partial the rest is 50%** (`partial_fraction`). R is always measured on the original stop distance.

## Clocks and days

- **`time_anchor: london` moves every window an hour earlier in UK summer except the Asia start**, because rule 2.4 says the 05:30 start never moves.
- **A morning with under 2 hours of Asia candles is no trading day** (`min_asia_candles: 24`). That is missing data, not a skip-day filter, so rule 9.2 stands.
- **Rule 6.5's ADR scaling uses EURUSD's ADR10 on the same day.** If EURUSD has no candles then, it falls back to 70 pips.

## Zones

- **Round bonus grids:** 50 pips for currency pairs and $10 for gold.
- **A bounce must come after the hit, not in the same candle.** A test caught this: without it, one wide candle counted as hit and bounce together.
- **A lone pivot can become a zone** if it earns the bounces and the strength. Rule 11.2 sets no minimum pivot count.

## Tooling

- **Overlay data comes from FundedNext candles, not FXCM,** so marks sit on the chart you replay.
- **FVGs on the overlay use the playbook's minimum (0.01 × ADR10), with one median ADR10.** They are only drawn; the Asia Sweep does not use them.
- **Zones on the overlay are a snapshot at 11:30 IST each day.** Partials read zones at each entry, so a trade later in the day can use a slightly different set.
- **Mark zone records the replay's "now", or the chart's right edge outside a replay,** so the comparison asks the algorithm about the same moment you were looking at.
- **Next setup = the first sweep of either side of the Asia range.** It uses loose conditions on purpose. It only moves forward, like playing the replay.
- **The max-stop study uses FXCM 2024 and 2025 only, and no partials.** 2026 stays unseen, so a choice made from it can still be tested honestly. Gold has too little data to hold any back.
- **No tuning was done.** All reported numbers use the rulebook's defaults; variants are listed, none chosen by results.
- **Changes to the app:** two toolbar buttons plus Next setup, one dialog, `overlay.js`, and two routes in `server.py`. The overlay is off by default. Nothing was pushed or deployed.
- **The app's normal "start day" routine (build log, version) was not followed** on this branch; these files replace it until you merge.
