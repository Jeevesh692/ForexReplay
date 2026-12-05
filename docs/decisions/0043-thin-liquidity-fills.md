# 0043: Fills get worse on quiet candles (thin liquidity)

- **Date:** 6 Dec 2026
- **Status:** accepted
- **Decided by:** Jeevesh Prakash ("in some very low liquidity pools you don't get the entry at the required place, can it be done in ForexReplay"), with Claude on the model and the numbers (marked below)

## What changed

**In the engine** (`broker.py` and `broker.js`, the same rules in both): each candle can come with two numbers. Both are 0 unless the setting is on, and then every fill is exactly as before.

- **Slip:** orders that take the price fill that much worse:
  - market entries
  - stop entries
  - stop-loss exits

  A fill never goes past the candle's own high or low (no price outside it traded).
- **Depth:** orders that wait for a price fill only when the market trades *through* it by that much:
  - limit entries
  - take-profit exits

  A touch is not enough. They still fill at their own price, or at the open after a gap.

**Where the numbers come from** (`liquidity.js`, Claude's model): a candle's tick volume against the normal for that time of day. Normal is the mean of the same minute over the previous 20 trading days; only earlier days count.
- Thinness = normal / volume, from 1 to a cap (5 by default).
- Slip = "slippage at normal volume" x thinness. The default is 0.1 pip, so 0.5 pip on a 5x-thin candle.
- Depth = "trade-through for limits" x thinness. The default is 0.2 pip, so 1.0 pip at 5x.
- Both are rounded to whole points.

**Settings:** under Account settings, "Thin liquidity". **Off by default** (Claude's call): settings are saved with every backtest, so sessions saved before this rebuild exactly as they were. Turning it on is recorded like any settings change.

## Why tick volume

Spot forex has no public traded size. MT5's tick volume (how many times the price changed) is the only activity measure in the data, and it falls in the same places liquidity does: the Asian lull, the rollover at 17:00 New York, holidays. The spread is already in every fill (the data's own, per minute), so this adds the part the spread does not show: getting less than the price on the screen.

## Checked

- **Two engines, one truth:** the comparison fixture now has 60 more scenarios with random slip and depth on every candle (180 in all, 3,154 trades). JavaScript matches Python on every fill and exit.
- **Old scenarios unchanged:** the 120 old scenarios are identical, number for number, to the fixture before the change.
- **By hand:** a limit that is only touched does not fill; slippage stops at the candle's low; the normal volume uses earlier days only.

## Not yet done

- **Manual closes** (the Close button, partial closes) fill at the current price with no slip.
- **The mechanical backtester** (`forex_replay/mechanical`) still uses its flat 0.2-pip cost and does not call the thin-liquidity model.
- **The numbers are Claude's first guess.** Nothing has measured them against your own FundedNext fills. If you send live fills (requested vs filled price, with times), the defaults can be fitted to them.
