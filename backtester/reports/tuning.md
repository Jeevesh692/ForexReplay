# Asia Sweep tuning

**UNVERIFIED: these results mean nothing until the trades have been checked on the chart against the manual log. They are the code's reading of the rules, not evidence of an edge.**

In-sample 2024-11-01 to 2026-05-31 (about 80%), out-of-sample 2026-06-01 to 2026-10-14 (about 20%). FXCM candles until 31 Jul 2025, FundedNext after. Scored on EURUSD + GBPUSD; `other_pairs` is USDJPY + USDCAD + AUDUSD.

Trials: 98.

## Baseline (your rules), in-sample

|  | trades | win_rate | expectancy_r | ci95_low | ci95_high | total_r | max_drawdown_r | longest_losing_streak | partial_rate | other_pairs_expectancy_r |
|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 302 | 0.437 | -0.049 | -0.180 | 0.081 | -14.903 | 26.828 | 12 | 0.281 | -0.096 |

## Max stop (EURUSD/GBPUSD pips; other pairs scale with ADR)

| setting | trades | win_rate | expectancy_r | ci95_low | ci95_high | max_drawdown_r | partial_rate | other_pairs_expectancy_r |
|---|---|---|---|---|---|---|---|---|
| 10 pips | 155 | 0.465 | 0.112 | -0.095 | 0.319 | 14.406 | 0.206 | -0.093 |
| 11 pips | 200 | 0.460 | 0.057 | -0.116 | 0.230 | 15.495 | 0.250 | -0.116 |
| 12 pips | 259 | 0.432 | -0.028 | -0.174 | 0.118 | 18.561 | 0.259 | -0.119 |
| 13 pips | 302 | 0.437 | -0.049 | -0.180 | 0.081 | 26.828 | 0.281 | -0.096 |
| 14 pips | 340 | 0.441 | -0.036 | -0.158 | 0.086 | 23.786 | 0.285 | -0.089 |
| 15 pips | 374 | 0.447 | -0.022 | -0.138 | 0.094 | 22.036 | 0.286 | -0.099 |
| 16 pips | 409 | 0.450 | -0.028 | -0.138 | 0.081 | 21.451 | 0.296 | -0.097 |
| 18 pips | 488 | 0.455 | -0.019 | -0.119 | 0.081 | 24.765 | 0.301 | -0.086 |
| 20 pips | 543 | 0.464 | -0.023 | -0.116 | 0.070 | 27.944 | 0.317 | -0.080 |
| no limit | 811 | 0.466 | -0.045 | -0.115 | 0.025 | 51.033 | 0.308 | -0.068 |

Plateau pick: **10 pips**. Adopted: it beats the baseline on both groups of pairs.

## Last time for a first setup (positions closed 22:00)

| setting | trades | win_rate | expectancy_r | ci95_low | ci95_high | max_drawdown_r | partial_rate | other_pairs_expectancy_r |
|---|---|---|---|---|---|---|---|---|
| until 17:30 | 302 | 0.414 | -0.063 | -0.200 | 0.073 | 33.824 | 0.285 | -0.103 |
| until 18:00 | 317 | 0.407 | -0.074 | -0.207 | 0.060 | 35.910 | 0.281 | -0.100 |
| until 18:30 | 326 | 0.411 | -0.058 | -0.190 | 0.074 | 31.399 | 0.282 | -0.087 |
| until 19:00 | 344 | 0.407 | -0.070 | -0.198 | 0.058 | 36.050 | 0.282 | -0.087 |
| until 19:30 | 354 | 0.407 | -0.077 | -0.201 | 0.048 | 38.773 | 0.288 | -0.078 |
| until 20:00 | 362 | 0.403 | -0.086 | -0.209 | 0.037 | 43.637 | 0.290 | -0.081 |
| until 21:00 | 369 | 0.401 | -0.091 | -0.213 | 0.030 | 45.310 | 0.285 | -0.079 |

Plateau pick: **until 18:00**. Not adopted: it does not beat the baseline on both groups of pairs.

## Time exit

| setting | trades | win_rate | expectancy_r | ci95_low | ci95_high | max_drawdown_r | partial_rate | other_pairs_expectancy_r |
|---|---|---|---|---|---|---|---|---|
| close at 19:00 | 302 | 0.437 | -0.049 | -0.180 | 0.081 | 26.828 | 0.281 | -0.096 |
| close at 19:30 | 302 | 0.417 | -0.056 | -0.190 | 0.078 | 29.146 | 0.281 | -0.096 |
| close at 20:00 | 302 | 0.407 | -0.073 | -0.208 | 0.062 | 33.601 | 0.281 | -0.106 |
| close at 20:30 | 302 | 0.411 | -0.072 | -0.207 | 0.064 | 34.230 | 0.285 | -0.100 |
| close at 21:00 | 302 | 0.414 | -0.066 | -0.202 | 0.070 | 34.761 | 0.285 | -0.093 |
| close at 22:00 | 302 | 0.414 | -0.063 | -0.200 | 0.073 | 33.824 | 0.285 | -0.103 |
| close at 23:00 | 302 | 0.414 | -0.062 | -0.199 | 0.074 | 33.565 | 0.285 | -0.106 |

Plateau pick: **close at 19:00**. Not adopted: it does not beat the baseline on both groups of pairs.

## Target, no partials

| setting | trades | win_rate | expectancy_r | ci95_low | ci95_high | max_drawdown_r | partial_rate | other_pairs_expectancy_r |
|---|---|---|---|---|---|---|---|---|
| 0.5R | 297 | 0.613 | -0.165 | -0.248 | -0.082 | 49.364 | 0 | -0.129 |
| 1.0R | 302 | 0.513 | -0.062 | -0.173 | 0.049 | 24.214 | 0 | -0.107 |
| 1.25R | 303 | 0.485 | -0.016 | -0.139 | 0.107 | 22.760 | 0 | -0.118 |
| 1.5R | 303 | 0.452 | -0.011 | -0.144 | 0.123 | 21.510 | 0 | -0.112 |
| 1.75R | 303 | 0.422 | -0.018 | -0.160 | 0.125 | 25.657 | 0 | -0.100 |
| 2.0R | 303 | 0.406 | -0.007 | -0.157 | 0.143 | 22.907 | 0 | -0.099 |
| 2.5R | 303 | 0.380 | 0.001 | -0.163 | 0.165 | 24.805 | 0 | -0.082 |
| 3.0R | 303 | 0.356 | -0.013 | -0.188 | 0.161 | 28.950 | 0 | -0.094 |

Plateau pick: **3.0R**. Adopted: it beats the baseline on both groups of pairs.

## Partials (target 2R)

| setting | trades | win_rate | expectancy_r | ci95_low | ci95_high | max_drawdown_r | partial_rate | other_pairs_expectancy_r |
|---|---|---|---|---|---|---|---|---|
| none | 303 | 0.406 | -0.007 | -0.157 | 0.143 | 22.907 | 0 | -0.099 |
| zone: first touch | 293 | 0.451 | -0.211 | -0.287 | -0.134 | 61.810 | 0.662 | -0.113 |
| zone: touch + stall (baseline) | 302 | 0.437 | -0.049 | -0.180 | 0.081 | 26.828 | 0.281 | -0.096 |
| 50% at 0.5R, stop to BE | 297 | 0.613 | -0.235 | -0.317 | -0.154 | 70.040 | 0.606 | -0.174 |
| 50% at 0.75R, stop to BE | 302 | 0.560 | -0.130 | -0.232 | -0.028 | 40.754 | 0.550 | -0.137 |
| 50% at 1R, stop to BE | 302 | 0.513 | -0.091 | -0.205 | 0.023 | 29.487 | 0.490 | -0.124 |
| 50% at 1.5R, stop to BE | 303 | 0.452 | -0.041 | -0.174 | 0.092 | 23.010 | 0.376 | -0.118 |
| 33% at 1R, stop to BE | 302 | 0.513 | -0.100 | -0.218 | 0.017 | 33.526 | 0.490 | -0.129 |
| 50% at 1R, stop stays | 302 | 0.421 | -0.038 | -0.161 | 0.085 | 23.561 | 0.490 | -0.101 |
| no partial, BE at 1R | 302 | 0.275 | -0.120 | -0.248 | 0.009 | 41.695 | 0 | -0.140 |

Plateau pick: **none**. Not adopted: it does not beat the baseline on both groups of pairs.

## MSS definition

| setting | trades | win_rate | expectancy_r | ci95_low | ci95_high | max_drawdown_r | partial_rate | other_pairs_expectancy_r |
|---|---|---|---|---|---|---|---|---|
| sweep candle may be the MSS (your answer, baseline) | 302 | 0.437 | -0.049 | -0.180 | 0.081 | 26.828 | 0.281 | -0.096 |
| MSS must be a later candle | 302 | 0.437 | -0.046 | -0.176 | 0.084 | 25.859 | 0.285 | -0.085 |
| swing low: 3 candles before | 208 | 0.418 | -0.072 | -0.226 | 0.083 | 22.357 | 0.288 | -0.108 |
| swing low: fractal 2 + 2 | 276 | 0.438 | -0.051 | -0.187 | 0.084 | 24.115 | 0.286 | -0.084 |
| playbook MSS (displacement + FVG) | 55 | 0.418 | -0.096 | -0.386 | 0.193 | 10.096 | 0.327 | -0.002 |

Plateau pick: **MSS must be a later candle**. Adopted: it beats the baseline on both groups of pairs.

## Higher-timeframe structure

| setting | trades | win_rate | expectancy_r | ci95_low | ci95_high | max_drawdown_r | partial_rate | other_pairs_expectancy_r |
|---|---|---|---|---|---|---|---|---|
| off (baseline) | 302 | 0.437 | -0.049 | -0.180 | 0.081 | 26.828 | 0.281 | -0.096 |
| H1: only with the trend | 87 | 0.437 | 0.015 | -0.245 | 0.276 | 11.714 | 0.241 | -0.063 |
| H1: never against it | 215 | 0.447 | 0.002 | -0.156 | 0.161 | 16.030 | 0.274 | -0.113 |
| H4: only with the trend | 91 | 0.429 | -0.094 | -0.329 | 0.140 | 11.118 | 0.308 | 0.055 |
| H4: never against it | 220 | 0.455 | 0.009 | -0.147 | 0.165 | 17.425 | 0.282 | -0.088 |
| previous-day midpoint | 156 | 0.468 | 0.005 | -0.181 | 0.192 | 10.892 | 0.244 | -0.019 |

Plateau pick: **H1: only with the trend**. Adopted: it beats the baseline on both groups of pairs.

## Yesterday's type (known before the session)

| setting | trades | win_rate | expectancy_r | ci95_low | ci95_high | max_drawdown_r | partial_rate | other_pairs_expectancy_r |
|---|---|---|---|---|---|---|---|---|
| any (baseline) | 302 | 0.437 | -0.049 | -0.180 | 0.081 | 26.828 | 0.281 | -0.096 |
| after a trend day | 98 | 0.449 | 0.001 | -0.246 | 0.247 | 14.767 | 0.194 | -0.068 |
| after a mixed day | 108 | 0.426 | -0.142 | -0.351 | 0.068 | 17.630 | 0.269 | -0.128 |
| after a range day | 96 | 0.438 | 0.004 | -0.220 | 0.227 | 8.803 | 0.385 | -0.083 |

Plateau pick: **after a range day**. Adopted: it beats the baseline on both groups of pairs.

## Other filters and rules (Claude's options)

| setting | trades | win_rate | expectancy_r | ci95_low | ci95_high | max_drawdown_r | partial_rate | other_pairs_expectancy_r |
|---|---|---|---|---|---|---|---|---|
| baseline | 302 | 0.437 | -0.049 | -0.180 | 0.081 | 26.828 | 0.281 | -0.096 |
| Asia range at most 0.4 x ADR10 | 257 | 0.432 | -0.077 | -0.213 | 0.059 | 28.028 | 0.307 | -0.114 |
| sweep at least 0.02 x ADR10 | 233 | 0.446 | -0.041 | -0.188 | 0.105 | 13.966 | 0.288 | -0.114 |
| stop at least 0.08 x ADR10 | 260 | 0.435 | -0.066 | -0.203 | 0.071 | 26.514 | 0.300 | -0.110 |
| stop 0.5 pip above H | 278 | 0.457 | -0.028 | -0.163 | 0.107 | 15.956 | 0.291 | -0.062 |
| stop 1 pip above H | 255 | 0.447 | -0.034 | -0.177 | 0.108 | 17.378 | 0.286 | -0.053 |
| one trade per side | 266 | 0.429 | -0.045 | -0.186 | 0.096 | 21.956 | 0.267 | -0.097 |
| first side only | 284 | 0.444 | -0.044 | -0.179 | 0.091 | 23.456 | 0.282 | -0.108 |
| after a skipped wide stop, side is dead | 286 | 0.437 | -0.045 | -0.179 | 0.089 | 28.213 | 0.287 | -0.101 |
| windows follow London summer time | 329 | 0.435 | -0.053 | -0.176 | 0.071 | 32.160 | 0.283 | -0.091 |

Plateau pick: **stop 0.5 pip above H**. Adopted: it beats the baseline on both groups of pairs.

## What kind of days (baseline trades, in-sample, no tuning)

### By weekday

|  | trades | win_rate | expectancy_r | ci95_low | ci95_high | total_r |
|---|---|---|---|---|---|---|
| Monday | 49 | 0.388 | 0.001 | -0.348 | 0.350 | 0.031 |
| Tuesday | 56 | 0.429 | -0.213 | -0.495 | 0.069 | -11.937 |
| Wednesday | 65 | 0.492 | -0.088 | -0.344 | 0.168 | -5.735 |
| Thursday | 63 | 0.429 | -0.102 | -0.381 | 0.177 | -6.432 |
| Friday | 69 | 0.435 | 0.133 | -0.166 | 0.432 | 9.170 |

### By day type, same day (HINDSIGHT: not knowable at entry)

|  | trades | win_rate | expectancy_r | ci95_low | ci95_high | total_r |
|---|---|---|---|---|---|---|
| mixed | 108 | 0.481 | 0.030 | -0.190 | 0.249 | 3.202 |
| range | 88 | 0.500 | 0.163 | -0.087 | 0.414 | 14.369 |
| trend | 106 | 0.340 | -0.306 | -0.510 | -0.103 | -32.475 |

### By yesterday's type

|  | trades | win_rate | expectancy_r | ci95_low | ci95_high | total_r |
|---|---|---|---|---|---|---|
| mixed | 108 | 0.426 | -0.142 | -0.351 | 0.068 | -15.311 |
| range | 96 | 0.438 | 0.004 | -0.220 | 0.227 | 0.353 |
| trend | 98 | 0.449 | 0.001 | -0.246 | 0.247 | 0.054 |

### By H1 structure vs the trade (+1 with, -1 against)

|  | trades | win_rate | expectancy_r | ci95_low | ci95_high | total_r |
|---|---|---|---|---|---|---|
| -1 | 87 | 0.414 | -0.177 | -0.403 | 0.049 | -15.414 |
| 0 | 129 | 0.450 | -0.014 | -0.213 | 0.184 | -1.868 |
| 1 | 86 | 0.442 | 0.028 | -0.235 | 0.290 | 2.379 |

### By H4 structure vs the trade

|  | trades | win_rate | expectancy_r | ci95_low | ci95_high | total_r |
|---|---|---|---|---|---|---|
| -1 | 82 | 0.390 | -0.206 | -0.438 | 0.026 | -16.916 |
| 0 | 129 | 0.473 | 0.082 | -0.127 | 0.291 | 10.608 |
| 1 | 91 | 0.429 | -0.094 | -0.329 | 0.140 | -8.596 |

## The combination

Changes adopted: `max_sl_pips=10.0`, `rr=3.0`, `partial_variant=a`, `mss_on_extreme_candle=False`, `htf_filter=with_trend`, `htf_timeframe=H1`, `prev_day_filter=range`, `sl_buffer_pips=0.5`.

| in-sample | trades | win_rate | expectancy_r | ci95_low | ci95_high | total_r | max_drawdown_r | longest_losing_streak | partial_rate | other_pairs_expectancy_r |
|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 302 | 0.437 | -0.049 | -0.180 | 0.081 | -14.903 | 26.828 | 12 | 0.281 | -0.096 |
| tuned | 18 | 0.444 | 0.349 | -0.490 | 1.189 | 6.285 | 4.418 | 4 | 0 | 0.113 |

Best target per weekday, chosen in-sample: Monday 1.5R, Tuesday 3.0R, Wednesday 1.5R, Thursday 3.0R, Friday 2.5R.

## Out of sample (looked at once)

| unseen 20% | trades | win_rate | expectancy_r | ci95_low | ci95_high | total_r | max_drawdown_r | longest_losing_streak | partial_rate | other_pairs_expectancy_r |
|---|---|---|---|---|---|---|---|---|---|---|
| baseline (your rules) | 111 | 0.378 | -0.144 | -0.331 | 0.044 | -15.934 | 16.902 | 9 | 0.387 | -0.071 |
| tuned (adopted changes) | 5 | 0.200 | -0.689 | -1.501 | 0.122 | -3.446 | 3.446 | 3 | 0 | -0.284 |
| best target per weekday | 115 | 0.348 | -0.129 | -0.374 | 0.117 | -14.793 | 15.872 | 9 | 0 |  |

About 4.5 months is a small sample: a difference inside the 95% ranges proves nothing either way.