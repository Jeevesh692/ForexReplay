# asia_sweep report (fxcm data, parameter set default)

**UNVERIFIED: these results mean nothing until the trades have been checked on the chart against the manual log. They are the code's reading of the rules, not evidence of an edge.**

Costs: spread per pair from `configs/pairs.yaml` plus $4 a lot. R is net of costs unless it says gross.

## EURUSD and GBPUSD

| pair | trades | win_rate | avg_r_gross | expectancy_r | ci95_low | ci95_high | total_r | max_drawdown_r | longest_losing_streak | partial_rate |
|---|---|---|---|---|---|---|---|---|---|---|
| EURUSD | 200 | 0.450 | 0.076 | -0.007 | -0.160 | 0.145 | -1.495 | 15.540 | 9 | 0.340 |
| GBPUSD | 142 | 0.423 | -0.037 | -0.126 | -0.302 | 0.049 | -17.947 | 24.151 | 7 | 0.345 |

## All instruments

| pair | trades | win_rate | avg_r_gross | expectancy_r | ci95_low | ci95_high | total_r | max_drawdown_r | longest_losing_streak | partial_rate |
|---|---|---|---|---|---|---|---|---|---|---|
| EURUSD | 200 | 0.450 | 0.076 | -0.007 | -0.160 | 0.145 | -1.495 | 15.540 | 9 | 0.340 |
| GBPUSD | 142 | 0.423 | -0.037 | -0.126 | -0.302 | 0.049 | -17.947 | 24.151 | 7 | 0.345 |
| AUDUSD | 154 | 0.448 | 0.112 | 0.008 | -0.169 | 0.185 | 1.199 | 12.520 | 5 | 0.312 |
| NZDUSD | 163 | 0.436 | -0.003 | -0.117 | -0.282 | 0.048 | -19.071 | 19.945 | 11 | 0.301 |
| USDCAD | 254 | 0.425 | -0.000 | -0.126 | -0.265 | 0.012 | -32.100 | 37.585 | 7 | 0.299 |
| USDCHF | 230 | 0.426 | -0.007 | -0.123 | -0.260 | 0.013 | -28.319 | 35.580 | 14 | 0.348 |
| USDJPY | 173 | 0.439 | -0.045 | -0.132 | -0.291 | 0.027 | -22.813 | 26.101 | 10 | 0.260 |
| XAUUSD | 148 | 0.459 | -0.044 | -0.094 | -0.260 | 0.073 | -13.843 | 21.252 | 10 | 0.331 |

## Overall

|  | trades | win_rate | avg_r_gross | expectancy_r | ci95_low | ci95_high | total_r | max_drawdown_r | longest_losing_streak | partial_rate |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 1464 | 0.437 | 0.007 | -0.092 | -0.147 | -0.036 | -134.388 | 134.821 | 15 | 0.317 |

## By year (EURUSD and GBPUSD)

| year | trades | win_rate | avg_r_gross | expectancy_r | ci95_low | ci95_high | total_r | max_drawdown_r | longest_losing_streak | partial_rate |
|---|---|---|---|---|---|---|---|---|---|---|
| 2024 | 11 | 0.364 | -0.121 | -0.207 | -0.796 | 0.383 | -2.274 | 3.503 | 5 | 0.364 |
| 2025 | 171 | 0.474 | 0.166 | 0.085 | -0.092 | 0.261 | 14.469 | 13.418 | 8 | 0.322 |
| 2026 | 160 | 0.406 | -0.107 | -0.198 | -0.349 | -0.047 | -31.636 | 35.765 | 11 | 0.362 |

## By DST state

| state | trades | win_rate | avg_r_gross | expectancy_r | ci95_low | ci95_high | total_r | max_drawdown_r | longest_losing_streak | partial_rate |
|---|---|---|---|---|---|---|---|---|---|---|
| mismatch | 126 | 0.373 | -0.088 | -0.187 | -0.371 | -0.003 | -23.525 | 33.853 | 15 | 0.349 |
| summer | 761 | 0.427 | -0.019 | -0.118 | -0.196 | -0.039 | -89.606 | 92.785 | 11 | 0.298 |
| winter | 577 | 0.464 | 0.063 | -0.037 | -0.123 | 0.050 | -21.257 | 42.061 | 12 | 0.334 |

By-month figures are in the Excel workbook, sheet "By month".

## Variants, EURUSD and GBPUSD (sections 7, 8, 9)

| variant | trades | win_rate | expectancy_r | ci95_low | ci95_high | max_drawdown_r | longest_losing_streak | partial_rate |
|---|---|---|---|---|---|---|---|---|
| partial-a/both-sides/exit-19:00 | 345 | 0.417 | -0.006 | -0.143 | 0.132 | 24.172 | 11 | 0 |
| partial-a/both-sides/exit-19:30 | 345 | 0.388 | -0.021 | -0.164 | 0.122 | 24.518 | 11 | 0 |
| partial-a/first-side/exit-19:00 | 324 | 0.420 | 0.006 | -0.137 | 0.148 | 19.657 | 11 | 0 |
| partial-a/first-side/exit-19:30 | 324 | 0.395 | -0.005 | -0.152 | 0.143 | 20.159 | 11 | 0 |
| partial-b/both-sides/exit-19:00 | 335 | 0.460 | -0.187 | -0.257 | -0.116 | 62.594 | 8 | 0.687 |
| partial-b/both-sides/exit-19:30 | 335 | 0.463 | -0.181 | -0.252 | -0.110 | 60.829 | 8 | 0.690 |
| partial-b/first-side/exit-19:00 | 314 | 0.468 | -0.191 | -0.263 | -0.118 | 59.944 | 8 | 0.685 |
| partial-b/first-side/exit-19:30 | 314 | 0.471 | -0.185 | -0.258 | -0.112 | 58.305 | 8 | 0.688 |
| partial-c/both-sides/exit-19:00 | 342 | 0.439 | -0.057 | -0.172 | 0.059 | 35.765 | 11 | 0.342 |
| partial-c/both-sides/exit-19:30 | 342 | 0.424 | -0.056 | -0.176 | 0.063 | 35.332 | 11 | 0.345 |
| partial-c/first-side/exit-19:00 | 321 | 0.439 | -0.051 | -0.170 | 0.068 | 29.657 | 11 | 0.349 |
| partial-c/first-side/exit-19:30 | 321 | 0.427 | -0.047 | -0.171 | 0.076 | 28.431 | 11 | 0.352 |

## Variants, all instruments

| variant | trades | win_rate | expectancy_r | ci95_low | ci95_high | max_drawdown_r | longest_losing_streak | partial_rate |
|---|---|---|---|---|---|---|---|---|
| partial-a/both-sides/exit-19:00 | 1490 | 0.390 | -0.082 | -0.146 | -0.018 | 131.196 | 18 | 0 |
| partial-a/both-sides/exit-19:30 | 1490 | 0.370 | -0.080 | -0.147 | -0.014 | 135.217 | 16 | 0 |
| partial-a/first-side/exit-19:00 | 1415 | 0.389 | -0.081 | -0.147 | -0.015 | 123.962 | 17 | 0 |
| partial-a/first-side/exit-19:30 | 1415 | 0.370 | -0.078 | -0.146 | -0.009 | 125.553 | 15 | 0 |
| partial-b/both-sides/exit-19:00 | 1411 | 0.466 | -0.140 | -0.176 | -0.104 | 197.715 | 13 | 0.704 |
| partial-b/both-sides/exit-19:30 | 1411 | 0.467 | -0.138 | -0.175 | -0.101 | 194.733 | 13 | 0.710 |
| partial-b/first-side/exit-19:00 | 1338 | 0.471 | -0.137 | -0.174 | -0.100 | 183.523 | 13 | 0.706 |
| partial-b/first-side/exit-19:30 | 1338 | 0.472 | -0.136 | -0.173 | -0.098 | 181.425 | 13 | 0.711 |
| partial-c/both-sides/exit-19:00 | 1464 | 0.437 | -0.092 | -0.147 | -0.036 | 134.821 | 15 | 0.317 |
| partial-c/both-sides/exit-19:30 | 1464 | 0.424 | -0.090 | -0.147 | -0.033 | 132.356 | 15 | 0.325 |
| partial-c/first-side/exit-19:00 | 1390 | 0.435 | -0.094 | -0.151 | -0.037 | 131.287 | 14 | 0.318 |
| partial-c/first-side/exit-19:30 | 1390 | 0.422 | -0.092 | -0.151 | -0.034 | 128.634 | 14 | 0.326 |

Each row is one trial; 12 variants were run. None was chosen by results: the default (partial c, both sides, 19:00) was fixed by the rulebook.
