# asia_sweep report (forexreplay data, parameter set default)

**UNVERIFIED: these results mean nothing until the trades have been checked on the chart against the manual log. They are the code's reading of the rules, not evidence of an edge.**

Costs: spread per pair from `configs/pairs.yaml` plus $4 a lot. R is net of costs unless it says gross.

## EURUSD and GBPUSD

| pair | trades | win_rate | avg_r_gross | expectancy_r | ci95_low | ci95_high | total_r | max_drawdown_r | longest_losing_streak | partial_rate |
|---|---|---|---|---|---|---|---|---|---|---|
| EURUSD | 195.000 | 0.405 | -0.011 | -0.097 | -0.249 | 0.056 | -18.862 | 27.070 | 8.000 | 0.292 |
| GBPUSD | 129.000 | 0.395 | -0.026 | -0.134 | -0.320 | 0.051 | -17.329 | 18.640 | 8.000 | 0.380 |

## All instruments

| pair | trades | win_rate | avg_r_gross | expectancy_r | ci95_low | ci95_high | total_r | max_drawdown_r | longest_losing_streak | partial_rate |
|---|---|---|---|---|---|---|---|---|---|---|
| EURUSD | 195.000 | 0.405 | -0.011 | -0.097 | -0.249 | 0.056 | -18.862 | 27.070 | 8.000 | 0.292 |
| GBPUSD | 129.000 | 0.395 | -0.026 | -0.134 | -0.320 | 0.051 | -17.329 | 18.640 | 8.000 | 0.380 |

## Overall

|  | trades | win_rate | avg_r_gross | expectancy_r | ci95_low | ci95_high | total_r | max_drawdown_r | longest_losing_streak | partial_rate |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 324.000 | 0.401 | -0.017 | -0.112 | -0.229 | 0.006 | -36.191 | 41.559 | 9.000 | 0.327 |

## By year (EURUSD and GBPUSD)

| year | trades | win_rate | avg_r_gross | expectancy_r | ci95_low | ci95_high | total_r | max_drawdown_r | longest_losing_streak | partial_rate |
|---|---|---|---|---|---|---|---|---|---|---|
| 2025 | 104.000 | 0.442 | 0.096 | 0.007 | -0.224 | 0.238 | 0.736 | 8.836 | 8.000 | 0.250 |
| 2026 | 220.000 | 0.382 | -0.070 | -0.168 | -0.302 | -0.034 | -36.928 | 41.559 | 9.000 | 0.364 |

## By DST state

| state | trades | win_rate | avg_r_gross | expectancy_r | ci95_low | ci95_high | total_r | max_drawdown_r | longest_losing_streak | partial_rate |
|---|---|---|---|---|---|---|---|---|---|---|
| mismatch | 15.000 | 0.400 | -0.052 | -0.132 | -0.700 | 0.435 | -1.984 | 5.434 | 5.000 | 0.400 |
| summer | 200.000 | 0.340 | -0.108 | -0.206 | -0.354 | -0.057 | -41.126 | 44.404 | 9.000 | 0.305 |
| winter | 109.000 | 0.514 | 0.154 | 0.063 | -0.138 | 0.265 | 6.919 | 8.382 | 5.000 | 0.358 |

By-month figures are in the Excel workbook, sheet "By month".

