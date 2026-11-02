# asia_sweep report (forexreplay data, parameter set default)

**UNVERIFIED: these results mean nothing until the trades have been checked on the chart against the manual log. They are the code's reading of the rules, not evidence of an edge.**

Costs: spread per pair from `configs/pairs.yaml` plus $4 a lot. R is net of costs unless it says gross.

## EURUSD and GBPUSD

| pair | trades | win_rate | avg_r_gross | expectancy_r | ci95_low | ci95_high | total_r | max_drawdown_r | longest_losing_streak | partial_rate |
|---|---|---|---|---|---|---|---|---|---|---|
| EURUSD | 195 | 0.405 | -0.011 | -0.097 | -0.249 | 0.056 | -18.862 | 27.070 | 8 | 0.292 |
| GBPUSD | 129 | 0.411 | -0.026 | -0.113 | -0.298 | 0.073 | -14.521 | 16.776 | 8 | 0.380 |

## All instruments

| pair | trades | win_rate | avg_r_gross | expectancy_r | ci95_low | ci95_high | total_r | max_drawdown_r | longest_losing_streak | partial_rate |
|---|---|---|---|---|---|---|---|---|---|---|
| EURUSD | 195 | 0.405 | -0.011 | -0.097 | -0.249 | 0.056 | -18.862 | 27.070 | 8 | 0.292 |
| GBPUSD | 129 | 0.411 | -0.026 | -0.113 | -0.298 | 0.073 | -14.521 | 16.776 | 8 | 0.380 |
| AUDUSD | 154 | 0.468 | 0.158 | 0.050 | -0.121 | 0.222 | 7.747 | 6.872 | 6 | 0.344 |
| USDCAD | 241 | 0.444 | 0.033 | -0.101 | -0.243 | 0.042 | -24.233 | 33.461 | 6 | 0.290 |
| USDJPY | 145 | 0.414 | -0.076 | -0.176 | -0.344 | -0.007 | -25.451 | 32.172 | 7 | 0.234 |
| XAUUSD | 151 | 0.464 | -0.044 | -0.092 | -0.256 | 0.071 | -13.952 | 21.361 | 10 | 0.331 |

## Overall

|  | trades | win_rate | avg_r_gross | expectancy_r | ci95_low | ci95_high | total_r | max_drawdown_r | longest_losing_streak | partial_rate |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 1015 | 0.434 | 0.009 | -0.088 | -0.154 | -0.022 | -89.272 | 101.576 | 9 | 0.308 |

## By year (EURUSD and GBPUSD)

| year | trades | win_rate | avg_r_gross | expectancy_r | ci95_low | ci95_high | total_r | max_drawdown_r | longest_losing_streak | partial_rate |
|---|---|---|---|---|---|---|---|---|---|---|
| 2025 | 104 | 0.442 | 0.096 | 0.015 | -0.216 | 0.246 | 1.537 | 8.653 | 8 | 0.250 |
| 2026 | 220 | 0.391 | -0.070 | -0.159 | -0.293 | -0.025 | -34.920 | 40.080 | 9 | 0.364 |

## By DST state

| state | trades | win_rate | avg_r_gross | expectancy_r | ci95_low | ci95_high | total_r | max_drawdown_r | longest_losing_streak | partial_rate |
|---|---|---|---|---|---|---|---|---|---|---|
| mismatch | 43 | 0.349 | -0.152 | -0.237 | -0.538 | 0.064 | -10.200 | 12.127 | 7 | 0.372 |
| summer | 665 | 0.406 | -0.025 | -0.125 | -0.208 | -0.041 | -82.831 | 95.135 | 9 | 0.287 |
| winter | 307 | 0.508 | 0.106 | 0.012 | -0.105 | 0.129 | 3.758 | 24.259 | 7 | 0.345 |

By-month figures are in the Excel workbook, sheet "By month".

## Variants, EURUSD and GBPUSD (sections 7, 8, 9)

| variant | trades | win_rate | expectancy_r | ci95_low | ci95_high | max_drawdown_r | longest_losing_streak | partial_rate |
|---|---|---|---|---|---|---|---|---|
| partial-a/both-sides/exit-19:00 | 329 | 0.386 | -0.060 | -0.201 | 0.081 | 38.385 | 10 | 0 |
| partial-a/both-sides/exit-19:30 | 329 | 0.368 | -0.068 | -0.213 | 0.077 | 40.018 | 10 | 0 |
| partial-a/first-side/exit-19:00 | 301 | 0.395 | -0.038 | -0.186 | 0.110 | 34.797 | 13 | 0 |
| partial-a/first-side/exit-19:30 | 301 | 0.379 | -0.042 | -0.195 | 0.111 | 36.430 | 13 | 0 |
| partial-b/both-sides/exit-19:00 | 313 | 0.422 | -0.165 | -0.235 | -0.096 | 55.683 | 10 | 0.719 |
| partial-b/both-sides/exit-19:30 | 313 | 0.425 | -0.159 | -0.228 | -0.089 | 53.460 | 10 | 0.728 |
| partial-b/first-side/exit-19:00 | 285 | 0.428 | -0.161 | -0.233 | -0.088 | 48.531 | 8 | 0.723 |
| partial-b/first-side/exit-19:30 | 285 | 0.432 | -0.156 | -0.229 | -0.083 | 47.037 | 8 | 0.733 |
| partial-c/both-sides/exit-19:00 | 324 | 0.407 | -0.103 | -0.221 | 0.015 | 40.080 | 9 | 0.327 |
| partial-c/both-sides/exit-19:30 | 324 | 0.395 | -0.109 | -0.230 | 0.012 | 40.452 | 9 | 0.327 |
| partial-c/first-side/exit-19:00 | 296 | 0.416 | -0.087 | -0.210 | 0.037 | 33.621 | 10 | 0.331 |
| partial-c/first-side/exit-19:30 | 296 | 0.402 | -0.092 | -0.219 | 0.035 | 33.993 | 10 | 0.331 |

## Variants, all instruments

| variant | trades | win_rate | expectancy_r | ci95_low | ci95_high | max_drawdown_r | longest_losing_streak | partial_rate |
|---|---|---|---|---|---|---|---|---|
| partial-a/both-sides/exit-19:00 | 1039 | 0.391 | -0.085 | -0.161 | -0.008 | 102.829 | 14 | 0 |
| partial-a/both-sides/exit-19:30 | 1039 | 0.368 | -0.098 | -0.177 | -0.019 | 114.098 | 12 | 0 |
| partial-a/first-side/exit-19:00 | 972 | 0.391 | -0.084 | -0.163 | -0.005 | 92.436 | 15 | 0 |
| partial-a/first-side/exit-19:30 | 972 | 0.367 | -0.097 | -0.179 | -0.015 | 101.695 | 15 | 0 |
| partial-b/both-sides/exit-19:00 | 969 | 0.454 | -0.142 | -0.184 | -0.100 | 140.682 | 10 | 0.710 |
| partial-b/both-sides/exit-19:30 | 969 | 0.453 | -0.141 | -0.184 | -0.098 | 138.973 | 10 | 0.716 |
| partial-b/first-side/exit-19:00 | 905 | 0.454 | -0.144 | -0.188 | -0.100 | 131.759 | 10 | 0.708 |
| partial-b/first-side/exit-19:30 | 905 | 0.454 | -0.144 | -0.188 | -0.099 | 130.797 | 10 | 0.714 |
| partial-c/both-sides/exit-19:00 | 1015 | 0.434 | -0.088 | -0.154 | -0.022 | 101.576 | 9 | 0.308 |
| partial-c/both-sides/exit-19:30 | 1015 | 0.425 | -0.091 | -0.159 | -0.023 | 103.730 | 9 | 0.314 |
| partial-c/first-side/exit-19:00 | 950 | 0.435 | -0.093 | -0.162 | -0.024 | 96.659 | 9 | 0.306 |
| partial-c/first-side/exit-19:30 | 950 | 0.424 | -0.097 | -0.168 | -0.027 | 99.379 | 9 | 0.312 |

Each row is one trial; 12 variants were run. None was chosen by results: the default (partial c, both sides, 19:00) was fixed by the rulebook.
