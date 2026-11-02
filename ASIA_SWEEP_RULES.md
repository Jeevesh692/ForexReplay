# Asia Sweep — Rulebook (Pilot Strategy)

> Dictated by me (the trader) on 2 Nov 2026 and cleaned up. Final version the same evening, with my answers to the open questions built in.
> Every rule is tagged:
> - **[MINE]** — I said it and I follow it myself. Code it exactly.
> - **[FILLED]** — I didn't specify it. The default comes from the shared rulebook in `PLAYBOOK_8_STRATEGIES.md` (section 2) or a reasonable choice. Make it a setting.
> - **[OPTION]** — not part of how I trade. Build it as a filter that is OFF by default, so I can test it later.
>
> Rules are written for the **short side** (Asia high swept → sell). The long side mirrors everything.

---

## 1. Market, timeframe, bias

| # | Rule | Tag |
|---|---|---|
| 1.1 | **Timeframe: 5-minute only.** All detection, entry, stop and target use M5 candles. | MINE |
| 1.2 | **Pairs:** run on every pair that has data, but **EURUSD and GBPUSD are the priority** — report them first and separately. I originally traded EURUSD only. | MINE |
| 1.3 | **No higher-timeframe bias.** I never check HTF trend, previous-day high/low, or any bias before taking this setup. | MINE |
| 1.4 | HTF bias filter (e.g. H1/H4 trend, or price vs. previous-day mid) as a setting, **default OFF**. | OPTION |

## 2. Time windows (all IST)

| # | Rule | Tag |
|---|---|---|
| 2.1 | **Asia range:** 5m candles opening from **05:30 to 11:25 IST** (the last candle closes at 11:30). | MINE |
| 2.2 | **AH / AL** = highest high and lowest low of those candles, **wicks included**. | MINE |
| 2.3 | **Sweep / entry window:** 5m candles opening from **11:30 to 17:30 IST**. I stop looking for a first trade at 17:30, before the New York session. | MINE |
| 2.4 | **Daylight saving.** Japan has no daylight saving, so the Asian session start (05:30 IST) never moves. London and New York do move by 1 hour. I backtested with **fixed IST times all year** (Jan–Sep), so the default is fixed IST. Add a setting `time_anchor: ist_fixed | london` where `london` shifts the windows 1 hour earlier during UK summer time, so we can compare both. | MINE (default) + OPTION |
| 2.5 | A candle is "inside a window" if its open time is ≥ start and < end. | FILLED (playbook 2.2) |

## 3. The sweep

| # | Rule | Tag |
|---|---|---|
| 3.1 | **Sweep of AH:** any 5m candle inside the window trades above AH. | MINE |
| 3.2 | **No minimum or maximum distance.** Price can go as far above AH as it wants; it just needs an MSS afterwards. | MINE |
| 3.3 | Minimum penetration `p` and maximum penetration `Pmax` (ADR10-scaled, playbook 2.1 / 2.6) as settings, **default OFF**. | OPTION |
| 3.4 | **Sweep extreme H** = the highest high since the sweep began. It keeps updating while price makes new highs. | FILLED |

## 4. Market structure shift (MSS) — my definition

| # | Rule | Tag |
|---|---|---|
| 4.1 | **Swing low (my definition):** a candle whose **low is lower than the lows of the 2 candles before it.** Only the 2 previous candles are compared; no candles after it are needed. | MINE |
| 4.2 | **MSS (short):** after AH is swept and price has made its high H, a 5m candle **closes below the most recent swing low that formed before the H candle.** That close is the MSS. The swing low can have formed at any time before H, **including during the Asian session.** | MINE |
| 4.3 | If price makes a new high (H updates) before the MSS, the reference swing low moves to the most recent swing low before the new H. | FILLED |
| 4.4 | Close only — a wick below the swing low does not count. | MINE |
| 4.5 | **No FVG, displacement or order-block requirement.** | MINE |
| 4.6 | Playbook-style MSS (fractal swing with 2 candles each side, displacement + FVG required, max candles from H) as an alternative setting, **default OFF**. | OPTION |
| 4.7 | Swing-low definition must be a setting (`swing_left_bars: 2`, `swing_right_bars: 0`) so we can compare it with the playbook fractal (2 / 2). | FILLED |

## 5. Entry, stop loss, take profit

| # | Rule | Tag |
|---|---|---|
| 5.1 | **Entry:** market sell as soon as the MSS candle closes. In the backtest this fills at the **open of the next candle** (playbook 2.11), which is effectively the same price. | MINE |
| 5.2 | **Stop loss: exactly at the high H. No buffer.** (Spread is handled by the cost model in section 10.) | MINE |
| 5.3 | SL buffer above H as a setting (`sl_buffer_pips` or a fraction of ADR10), **default 0 / OFF**. | OPTION |
| 5.4 | **Take profit: 2R.** | MINE |
| 5.5 | R:R target as a setting for tuning (e.g. 1.5 / 2 / 2.5 / 3). | OPTION |

## 6. Stop-size filter (important — this is a real rule of mine)

| # | Rule | Tag |
|---|---|---|
| 6.1 | If the stop distance (entry → H) is **more than 13 pips, skip the trade.** Trades with 14–16+ pip stops lost me more than they made. | MINE |
| 6.2 | This is the default with **no exceptions**: even when I moved the stop above a resistance level to get it under 13 pips, results were not good. | MINE |
| 6.3 | **Tightened-stop option, default OFF** (`sl_tighten_to_resistance: false`). When ON: if the stop is > 13 pips, look for a resistance zone (section 11) between the entry and H; place the SL just above the highest one that keeps the stop ≤ 13 pips; skip if none qualifies. Also allow the simpler candidate "a swing high that formed after H and before the MSS" (a lower high on the way down). Report results with this ON vs OFF. | OPTION |
| 6.4 | `max_sl_pips: 13` is a setting. **EURUSD and GBPUSD: fixed 13 pips.** | MINE |
| 6.5 | **Other pairs/instruments: ADR-scaled by default.** 13 pips means different things on other pairs (JPY pairs use 0.01 per pip; gold is a different unit entirely). `max_sl_mode: pips | adr`, where `adr` converts 13 pips into a fraction of EURUSD's ADR10 and applies that fraction to each pair. | MINE |
| 6.6 | **Per-instrument max-stop study (exploratory).** I want to learn which maximum stop size works best on each instrument. For every pair, run a grid of max-stop values (e.g. 0.10–0.30 × that pair's ADR10, plus the pip equivalents) and report expectancy, trade count and win rate per value. Show it as a heatmap/table, pick values from a stable plateau, not a single best cell, and flag the results as in-sample. | MINE |

## 7. Partial exit at support (my discretion — must be codified and tested)

| # | Rule | Tag |
|---|---|---|
| 7.1 | What I do: if, after entry, price **stalls** (moves sideways, or prints candles against my direction — bullish candles when I'm short — then dips and prints bullish candles again) **at a level that acted as support in the last 3–4 days**, I close **half** the position and move the SL to **breakeven**. | MINE |
| 7.2 | **This is my main way of managing trades.** I take the partial on **most** trades; running the full position to 2R is less common. So the results of this strategy depend heavily on how well the support definition (section 11) matches what I see. | MINE |
| 7.3 | Codified default: **support** = a qualifying zone from section 11, between the entry and the TP. Price is **at the zone** when a candle's low enters it. **Stall** = `partial_stall_candles` (default 2) candles closing against the trade while price is in the zone, **or** `partial_sideways_candles` (default 4) candles that fail to close beyond the zone's far edge. | FILLED |
| 7.4 | Build 3 variants and compare each against my manual log: (a) **no partials**, (b) **partial at the first zone touch**, (c) **partial on touch + stall** (7.3). **Default: (c).** Also report how often each variant takes a partial; the right one should take it on most trades, like I do. | FILLED |

## 8. Trades per day and re-entry

| # | Rule | Tag |
|---|---|---|
| 8.1 | **Second trade allowed only if the first trade is a genuine loss** — price went through H and hit my full SL. | MINE |
| 8.2 | **No second trade while the first is still open.** If the first trade hasn't hit SL or TP yet, I wait. | MINE |
| 8.3 | The second trade **may be taken after 17:30 IST**, into the New York session. | MINE |
| 8.4 | End of the second-trade window: setting `reentry_end_ist`, **default 18:30 IST**, so a second trade has some time before the 19:00 close in 9.1. | FILLED |
| 8.5 | The second trade needs a **fresh sweep and a fresh MSS**: a new sweep (of the new high made by the stop-out, or of the other side of the Asian range) plus a new MSS, with all the same rules. | MINE |
| 8.6 | If a trade wins, or ends at breakeven after a partial, no further trade **on that side** that day. | FILLED (8.1 implies it) |
| 8.7 | **Trade both sides (testing default).** An AH sweep can produce a short and an AL sweep can produce a long on the same day; track each side independently, each with its own re-entry rules (8.1–8.5). This is for gathering results, not how I'd necessarily trade live. Cap: `max_trades_per_day`, default 4 (2 per side). Report results for both-sides vs. first-side-only. | MINE |
| 8.8 | **First-side-only option, default OFF** (`first_side_only: false`): if both AH and AL are swept, trade only the side that completes an MSS first, max 2 trades per day. | OPTION |

## 9. Open-trade handling and filters

| # | Rule | Tag |
|---|---|---|
| 9.1 | **Time exit around 19:00–19:30 IST.** Any trade still open is closed at the open of the `time_exit_ist` candle. **Default 19:00 IST; also report 19:30.** Until then, a trade runs to SL, TP, or BE after a partial. | MINE |
| 9.2 | **No news filter, no day-of-week filter, no skip days.** | MINE |
| 9.3 | News filter (playbook 2.10), Asia-range width filter (skip if AW > 0.40 × ADR10, playbook strategy 1), and day-of-week filter as settings, **all default OFF**. | OPTION |

## 10. Costs and fills

Use the brief's cost model: spread (setting per pair) + **$4 per lot commission**. Fill rules from playbook 2.11: market entries fill at the next candle's open; if one candle touches both SL and TP, count it as SL; record gross R and net R.

## 11. Support/resistance zones — codifying my discretion

**What I mean by support/resistance:** not a single line but a **price range** where candles have pushed through and then **changed direction several times**, visible when I zoom out over the last 3–4 days. It can act as support, then resistance, then support again.

### 11.1 Where the method comes from

Build the definition from three well-known sources, so it matches how discretionary traders mark levels rather than something invented:

1. **Pivot clustering into zones** — the approach of the popular open-source TradingView indicator *Support Resistance Channels* (LonesomeTheBlue): find pivot highs and lows, group pivots that fall within a maximum channel width, and rank channels by strength. Highs and lows are clustered **together**, which captures zones that flipped between support and resistance.
2. **Bounce counting with decay** — Chung & Bellotti (2021), *Evidence and Behaviour of Support and Resistance Levels in Financial Time Series* (arXiv 2101.07410): S/R levels found algorithmically in intraday data reverse price significantly; a level that price has **bounced off more times** is more likely to bounce again; the bounce probability **decays over time**.
3. **Operational hit/bounce test and round numbers** — Osler (2000), *Support for Resistance: Technical Analysis and Intraday Exchange Rates*, FRBNY Economic Policy Review: a "hit" is price coming within a tiny distance of the level; a "bounce" is price being back on its original side a fixed time later (15 or 30 minutes). Published FX levels stopped trends more often than random levels, and most of them sat on round numbers (ending in 0 or 5). Note her finding that the firms' own **strength ratings didn't predict bounces** — so our strength score must be validated against data, not trusted.

### 11.2 Algorithm (all values are settings)

| Step | Default |
|---|---|
| **Lookback:** use only data from the last `sr_lookback_days` before the current candle (no look-ahead). | 4 days |
| **Pivot timeframe:** find pivots on the "zoomed-out" chart. | M15 (M5 as an option) |
| **Pivots:** fractal highs/lows with `sr_pivot_bars` on each side, usable only after the right-side candles close. | 3 |
| **Clustering:** sort all pivot prices (highs and lows together); group pivots whose prices lie within `sr_zone_max_width`; a zone spans the lowest to highest pivot in its group. Pick zones greedily by pivot count, no overlaps. | 0.05 × ADR10 (≈3–4 pips on EURUSD) |
| **Hit:** a 5m candle's range enters the zone. | — |
| **Bounce:** after a hit, price moves at least `sr_bounce_min` away from the zone on the side it came from **before** a candle closes beyond the zone's far edge. A close through the zone followed by a bounce from the other side also counts (a flip). | 0.10 × ADR10 (≈7 pips) |
| **Strength:** sum of bounces, each weighted by recency `0.5 ^ (age_hours / sr_half_life_hours)`, plus `sr_round_bonus` if the zone contains a 00 or 50 level. | half-life 24 h, round bonus 0.5 |
| **Qualifying zone:** strength ≥ `sr_min_strength`, and at least `sr_min_bounces` raw bounces. | 1.5 and 2 |

### 11.3 Calibration against my own eyes (do this before trusting it)

1. Add a simple **"mark zone" tool** to ForexReplay: I drag a horizontal box over a price range I consider S/R; it saves the zone (pair, date, top, bottom) to JSON.
2. I'll mark zones on ~20 days.
3. Compare the algorithm's zones with mine for the same moments: **recall** (how many of my zones it found) and **precision** (how many of its zones I'd agree with), using overlap of the price ranges.
4. Tune the 11.2 settings to maximise agreement. Show a small results table per setting change.
5. Then check the partial-exit trades from section 7 against the partials in my manual trade log.

If agreement stays poor after tuning, use the **hybrid mode** for partials: the code highlights candidate zones on the chart and I confirm with one click; every confirm/reject is logged so we can learn what I'm actually using.

---

## Note: compare with playbook Strategy 1

Playbook **Strategy 1 (London Judas Sweep)** is a close cousin of this strategy with stricter rules (minimum/maximum sweep distance, displacement + FVG in the MSS, limit entry at the FVG midpoint, target at the opposite side of the Asian range, acceptance filter). Once the Asia Sweep matches my manual trades, run both on the same data and compare. It will show which of the extra filters, if any, actually help.

---

## Answered questions (2 Nov 2026) — already built into the rules above

- Asia range uses wicks. MSS reference is the swing low before H, and it can be from the Asian session. No SL buffer (option only). No second trade while the first is open; second trade needs a fresh sweep + MSS. Time exit 19:00 (also test 19:30). 13 pips fixed for EURUSD/GBPUSD, ADR-scaled for other instruments, plus the per-instrument max-stop study.

## Still open (Claude Code: put these in QUESTIONS.md)

1. **Support zones (section 11):** after the calibration round, do the algorithm's zones match the ones I draw? Which does it miss or add?
2. **Second-trade window:** is 18:30 IST the right latest start for a second trade, given the 19:00 time exit?
