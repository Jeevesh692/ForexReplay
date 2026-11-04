# Backtester summary

Branch `backtester`, local only. Nothing was pushed, merged or deployed. `main` and `data/` are unchanged.

> **Every result here is unverified** until you check the trades on the chart against your manual log. So far they show how the code reads your rules, not whether the strategy works.

## What was built

| Phase | Result |
|---|---|
| 0 Data | `DATA_INVENTORY.md`; download script; 7 pairs from FXCM, because Dukascopy now needs a paid AWS account |
| 1 Engine | `backtester/`: IST and DST handling, ADR10, costs, fill rules, YAML settings, Excel log, stats report |
| 2 Detection | Swings, sessions, sweeps, both MSS versions, displacement, FVG, order block, previous day, round numbers, S/R zones (`detect.py`, `sr_zones.py`) |
| 3 Chart | Overlay and Mark zone in ForexReplay, plus the zone comparison script |
| 4 Asia Sweep | Your rules, all three partial variants, both-sides vs first-side, 19:00 and 19:30 exits, max-stop study |
| 5 Next setup | Scanner (from the overlay export), a Next setup button, Take and Skip logging |

You changed the scope to 1 to 2 years, so the 14-year run was stopped. The older data is on disk but unused.

**Not done:** the trade-by-trade comparison (needs your manual log), the 8 playbook strategies, the Chart Fanatics four, the news filter's calendar, the hybrid accept/reject mode beyond Take and Skip, a 2× cost table, and an automatic in-sample and out-of-sample split.

## How to run it

```bash
python -m backtester.run --source forexreplay --variants
```

This is the main run, on the candles you replay. It writes `backtester/output/asia_sweep_forexreplay.xlsx` and `backtester/reports/asia_sweep_forexreplay.md`.

```bash
python -m backtester.run --since 2024-11-01 --variants
```

This is about 2 years of FXCM data. To change a setting for one run, add for example `--set rr=2.5 partial_variant=a`. Permanent settings are in `backtester/configs/asia_sweep.yaml`.

```bash
python -m backtester.export_overlay
```

Run this after changing rules, so the chart shows the new trades.

```bash
python -m pytest backtester/tests
```

That runs the backtester's tests.

## The overlay and Mark zone

1. Start the app and press **Overlay**. Tick **Show the overlay**, and choose which marks to show.
2. Start a replay. Only what had closed by the current candle shows.
3. Press **Mark zone**, then drag up or down over a price range. Press it again to finish. Zones save to `backtester/marked_zones.json`.
4. After about 20 days, compare with the code's zones:

```bash
python -m backtester.compare_zones --grid
```

**Next setup** works during a replay, and stops 12 five-minute candles before the next sweep (change it in the Overlay dialog). Take and Skip go to `backtester/setup_decisions.jsonl`.

## First results (defaults, net of costs)

| Data | Pair | Trades | Win rate | Expectancy (R) | 95% range |
|---|---|---|---|---|---|
| FundedNext, 15 months | EURUSD | 195 | 40.5% | -0.097 | -0.249 to +0.056 |
| | GBPUSD | 129 | 41.1% | -0.113 | -0.298 to +0.073 |
| | Six instruments | 1,015 | 43.4% | -0.088 | -0.154 to -0.022 |
| FXCM, from Nov 2024 | EURUSD | 200 | 45.0% | -0.007 | -0.160 to +0.145 |
| | GBPUSD | 142 | 42.3% | -0.126 | -0.302 to +0.049 |

Before costs the code's trades are about break-even, and EURUSD and GBPUSD alone cannot be told apart from zero. This does not match your manual results, which is the point of the next step.

Other first readings, none of them tuned on:

- **Partials:** variant c takes a partial on about 33% of EURUSD and GBPUSD trades, and you said you take one on most. Variant b takes 72%, closer to you, but its results are the worst (-0.165R). So the zones or the stall rule do not yet match what you do.
- **First side only vs both sides:** about the same. **19:00 vs 19:30:** about the same.
- **Summer vs winter:** on all six instruments, summer -0.125R (665 trades), winter +0.012R (307 trades). London-anchored windows did not fix it (`reports/time_anchor.md`). It may be noise: this is one period, and it was not a planned test.
- **Max stop:** 2024 to 2025 shows no clear plateau on EURUSD or GBPUSD at any limit. The 13-pip limit was not better than wider ones there, but every range includes zero. See `reports/max_stop_study.md`.

## What is unverified

- All detections and trades, by your eye.
- Costs: spreads are estimates, and commission may be per side. Slippage is 0, so results may be flattering.
- Stops trigger on bid-chart prices (rule 5.2), so a real short would be stopped slightly sooner.
- FXCM's clock was checked on GBPUSD only. FXCM has gaps in 2025 and 2026, about 100 days in 2026.
- Gold's 100 oz contract size.

## Top questions (all 19 in `QUESTIONS.md`)

1. Can you send your manual trade log? It is what the whole comparison depends on.
2. Check about 20 code trades with the overlay: is that your MSS?
3. Mark zones on about 20 days, so we can fix the partials.
4. Is the $4 commission round turn or per side?
5. After a skipped wide stop, would you take a later setup on the same side the same day?

All judgement calls are in `DECISIONS.md`.

## Setup-to-setup replay (added 4 Nov 2026)

1. **Find the setups.** Run this once, and again after new data:

   ```bash
   python -m backtester.setups
   ```

2. **Choose a strategy's setups.** In **Strategies**, each strategy has a Setups menu in its Log column: Asia Sweep or one of the 8 playbook strategies. New strategies get it in the add form.
3. **Replay.** Start a replay of that strategy and it goes straight to the first setup and pauses. Zoom out, trade it, and play on. When the trade has closed and nothing is open or waiting, it moves to the next setup by itself after a moment. **Skip** jumps without trading.
4. **Excel.** Every save rewrites `strategies/<name>/<name>_log.xlsx`, with two sheets:
   - **Summary:** trades, wins, losses, breakevens, win rate, R, profit factor, drawdown, streaks, dollars.
   - **Trades:** one row per trade, with times in IST.

   Your existing strategies get theirs at their next save.

Setups are "where it starts to form", not full entry rules. The definitions are in `backtester/setups.py`. Post-news has no calendar yet: it finds days with a 15-minute 08:30 New York move of at least 0.25 × ADR10, so check the calendar for each one. The Chart Fanatics four need their rules.
