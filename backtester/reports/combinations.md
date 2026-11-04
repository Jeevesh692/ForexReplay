# Combinations

**UNVERIFIED: these results mean nothing until the trades have been checked on the chart against the manual log. They are the code's reading of the rules, not evidence of an edge.**

In-sample 2024-11-01 to 2026-05-31; out of sample 2026-06-01 to 2026-10-14. R is net of costs per trade.
The out-of-sample period was already used once (tune.py), so these numbers are a second look and a little less clean.

## EURUSD + GBPUSD, in-sample

| combination | EUR+GBP n | EUR+GBP R | EUR+GBP low | EUR+GBP high | EUR+GBP total R | EUR+GBP drawdown R |
|---|---|---|---|---|---|---|
| baseline (your rules) | 302 | -0.049 | -0.180 | 0.081 | -14.903 | 26.828 |
| A: no partial, 2R | 303 | -0.007 | -0.157 | 0.143 | -2.161 | 22.907 |
| B: A + never against H1 | 215 | 0.056 | -0.124 | 0.237 | 12.061 | 15.871 |
| C: A + never against H4 | 220 | 0.029 | -0.150 | 0.208 | 6.416 | 17.956 |
| D: B + stop 0.5 pip above H | 200 | 0.041 | -0.146 | 0.228 | 8.181 | 14.101 |
| E: D + max stop 11 pips | 130 | 0.090 | -0.150 | 0.330 | 11.676 | 12.700 |
| F: D with 2.5R | 200 | 0.040 | -0.164 | 0.243 | 7.917 | 18.776 |
| G: D with 1.5R | 200 | 0.054 | -0.110 | 0.218 | 10.813 | 13.464 |
| H: your zone partials + never against H1 | 215 | 0.002 | -0.156 | 0.161 | 0.511 | 16.030 |
| I: D + 50% at 1R, stop stays | 199 | 0.012 | -0.140 | 0.164 | 2.403 | 11.661 |

## EURUSD + GBPUSD, out of sample

| combination | EUR+GBP n | EUR+GBP R | EUR+GBP low | EUR+GBP high | EUR+GBP total R | EUR+GBP drawdown R |
|---|---|---|---|---|---|---|
| baseline (your rules) | 111 | -0.144 | -0.331 | 0.044 | -15.934 | 16.902 |
| A: no partial, 2R | 115 | -0.106 | -0.341 | 0.129 | -12.231 | 16.599 |
| B: A + never against H1 | 85 | -0.071 | -0.352 | 0.209 | -6.053 | 12.520 |
| C: A + never against H4 | 82 | -0.059 | -0.341 | 0.222 | -4.848 | 14.107 |
| D: B + stop 0.5 pip above H | 81 | -0.110 | -0.386 | 0.166 | -8.902 | 11.026 |
| E: D + max stop 11 pips | 57 | -0.217 | -0.535 | 0.101 | -12.374 | 13.376 |
| F: D with 2.5R | 81 | -0.168 | -0.453 | 0.117 | -13.639 | 13.940 |
| G: D with 1.5R | 81 | -0.088 | -0.344 | 0.167 | -7.159 | 9.861 |
| H: your zone partials + never against H1 | 82 | -0.126 | -0.343 | 0.091 | -10.344 | 11.388 |
| I: D + 50% at 1R, stop stays | 81 | -0.127 | -0.360 | 0.106 | -10.327 | 11.657 |

## Each pair, in-sample

| combination | EURUSD n | EURUSD R | GBPUSD n | GBPUSD R | USDJPY n | USDJPY R | USDCAD n | USDCAD R | AUDUSD n | AUDUSD R |
|---|---|---|---|---|---|---|---|---|---|---|
| baseline (your rules) | 181 | -0.046 | 121 | -0.055 | 166 | -0.192 | 234 | -0.064 | 143 | -0.035 |
| A: no partial, 2R | 182 | 0.009 | 121 | -0.031 | 175 | -0.233 | 240 | -0.072 | 147 | 0.015 |
| B: A + never against H1 | 126 | 0.076 | 89 | 0.028 | 108 | -0.205 | 158 | -0.105 | 96 | 0.022 |
| C: A + never against H4 | 133 | 0.028 | 87 | 0.030 | 127 | -0.288 | 156 | 0.009 | 110 | -0.008 |
| D: B + stop 0.5 pip above H | 115 | 0.038 | 85 | 0.045 | 106 | -0.167 | 152 | -0.098 | 84 | 0.046 |
| E: D + max stop 11 pips | 80 | 0.126 | 50 | 0.032 | 74 | -0.273 | 105 | -0.180 | 56 | 0.083 |
| F: D with 2.5R | 115 | 0.083 | 85 | -0.019 | 106 | -0.140 | 153 | -0.108 | 84 | 0.026 |
| G: D with 1.5R | 115 | 0.026 | 85 | 0.091 | 106 | -0.177 | 152 | -0.134 | 84 | 0.014 |
| H: your zone partials + never against H1 | 126 | 0.014 | 89 | -0.014 | 104 | -0.181 | 154 | -0.101 | 94 | -0.057 |
| I: D + 50% at 1R, stop stays | 115 | -0.015 | 84 | 0.049 | 104 | -0.119 | 152 | -0.141 | 84 | 0.017 |

## Each pair, out of sample

| combination | EURUSD n | EURUSD R | GBPUSD n | GBPUSD R | USDJPY n | USDJPY R | USDCAD n | USDCAD R | AUDUSD n | AUDUSD R |
|---|---|---|---|---|---|---|---|---|---|---|
| baseline (your rules) | 64 | -0.113 | 47 | -0.185 | 42 | -0.134 | 92 | -0.136 | 55 | 0.086 |
| A: no partial, 2R | 67 | -0.028 | 48 | -0.216 | 44 | -0.189 | 96 | -0.178 | 56 | 0.094 |
| B: A + never against H1 | 47 | 0.033 | 38 | -0.200 | 29 | -0.071 | 60 | -0.071 | 42 | 0.028 |
| C: A + never against H4 | 46 | -0.099 | 36 | -0.008 | 25 | -0.086 | 61 | -0.182 | 38 | -0.012 |
| D: B + stop 0.5 pip above H | 45 | 0.014 | 36 | -0.265 | 29 | -0.145 | 58 | -0.077 | 39 | -0.031 |
| E: D + max stop 11 pips | 34 | -0.094 | 23 | -0.399 | 26 | -0.253 | 47 | -0.074 | 30 | -0.111 |
| F: D with 2.5R | 45 | -0.091 | 36 | -0.265 | 29 | -0.083 | 58 | 0.019 | 39 | 0.033 |
| G: D with 1.5R | 45 | 0.056 | 36 | -0.269 | 29 | -0.050 | 58 | -0.134 | 39 | 0.055 |
| H: your zone partials + never against H1 | 45 | -0.106 | 37 | -0.150 | 29 | -0.030 | 59 | -0.050 | 41 | 0.008 |
| I: D + 50% at 1R, stop stays | 45 | -0.020 | 36 | -0.262 | 29 | -0.086 | 57 | -0.095 | 39 | -0.020 |
