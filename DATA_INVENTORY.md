# Data inventory

Checked 2 Nov 2026. Times in every file below are read as stated, then converted to UTC; IST is UTC + 5:30 all year.

## How the repo stores and loads data

The app is plain JavaScript over a small Python server. `forex_replay/datapipe.py` reads MT5 exports from `data/`, turns server time into UTC, and writes monthly binary files to `web/data/<PAIR>/` (generated, gitignored). The replay clock steps through 1-minute candles, and every timeframe is built from those. `data/` was only read for this work.

## In ForexReplay (`data/`, from FundedNext; server time = New York + 7 hours)

| Pair | M1 from | M1 to | M1 candles in file | H1/H4/D1 from |
|---|---|---|---|---|
| EURUSD | 31 Jul 2025 | 14 Oct 2026 | 445,814 | 1 Jan 2024 |
| GBPUSD | 31 Jul 2025 | 14 Oct 2026 | 445,782 | 1 Jan 2024 |
| USDJPY | 31 Jul 2025 | 14 Oct 2026 | 445,324 | 1 Jan 2024 |
| USDCAD | 31 Jul 2025 | 20 Oct 2026 | 451,348 | 1 Jan 2024 |
| AUDUSD | 31 Jul 2025 | 20 Oct 2026 | 451,663 | 20 Oct 2022 |
| XAUUSD | 31 Jul 2025 | 22 Oct 2026 | 437,092 | none usable (decision 0026) |

The brief guessed the app had only EURUSD; it has six instruments. Older M5 exports for EURUSD, GBPUSD and USDJPY are in `data/` and are not read by the app. Zero-spread minutes: EURUSD 69%, GBPUSD 4%, the others about 0%.

## Downloaded (`data_external/`, from FXCM; not in git)

M5 candles built from FXCM's 1-minute bid and ask, in MT5 export format with server time, so `forex_replay.datapipe.read_mt5_csv` reads them.

| Pair | M5 candles | From (UTC) | To (UTC) |
|---|---|---|---|
| GBPUSD | 1,071,747 | 2 Jan 2012 | 30 Oct 2026 |
| EURUSD | 1,072,313 | 2 Jan 2012 | 30 Oct 2026 |
| USDJPY | 1,071,403 | 2 Jan 2012 | 30 Oct 2026 |
| USDCAD | 1,071,478 | 2 Jan 2012 | 30 Oct 2026 |
| AUDUSD | 1,071,498 | 2 Jan 2012 | 30 Oct 2026 |
| NZDUSD | 1,071,077 | 2 Jan 2012 | 30 Oct 2026 |
| USDCHF | 1,069,880 | 2 Jan 2012 | 30 Oct 2026 |

**Gaps.** The same weeks are missing for every pair. Gaps over 5 days, by the date data returns:

| Back on | Length |
|---|---|
| 9 Jul 2023 | 9 days |
| 1 Sep 2024 | 9 days |
| 12 Jan 2025 | 30 days |
| 27 Jun 2025 | 7 days |
| 27 Jul 2025 | 16 days |
| 9 Aug 2026 | 100 days |

So 2025 and 2026 are thin in this source. The FundedNext minutes cover most of that time; the two sources are not mixed. ADR10 just after a gap uses days from before it.

**Clock check.** Against FundedNext GBPUSD on 69,163 shared candles: correlation of 5-minute changes 0.983 at zero shift, about 0.04 at an hour either way; median price difference 0.1 pip; holds in every quarter from Q3 2025 to Q4 2026. Checked for GBPUSD only.

**Gold:** FXCM has none, so the backtester uses the FundedNext minutes, about 15 months.

## Spread measured (11:30–19:00 IST, pips)

| Pair | FXCM mean, 2024 on | FundedNext M1 mean | Used in `pairs.yaml` |
|---|---|---|---|
| EURUSD | 0.23 | 0.02 | 0.3 |
| GBPUSD | 0.37 | 0.24 | 0.4 |
| USDJPY | 0.45 | 0.54 | 0.6 |
| USDCAD | 0.35 | 0.26 | 0.4 |
| AUDUSD | 0.22 | 0.24 | 0.3 |
| NZDUSD | 0.26 | none | 0.3 |
| USDCHF | 0.45 | none | 0.5 |
| XAUUSD | none | 4.10 | 4.5 ($0.45) |

The spread is one number for all years. Spreads in 2012–2015 were probably wider, which was not measured, so early-year net results may be flattered.

## To refresh

```bash
python -m backtester.download_data
```

Files already on disk are skipped. To rebuild the M5 files only, add `--build-only`.
