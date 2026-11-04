# ForexReplay v2.7.0

Jump to setup time, and setup-to-setup replay, built from 4 Nov 2026.

## What is new

- **Jump to setup time.** Each strategy can have a jump, set in the Strategies dialog (the **Jump** button on its row):
  - a session's start or end, from the standard sessions or the ICT killzones, each in its own city's clock
  - or a time of day in any zone, with an optional offset in minutes (for example the Tokyo close − 15 min)

  During a replay, **J** (or **⇥ Setup**) goes to the next one and pauses. It skips weekends and closed days and never goes back.
- **Next session open.** **1**, **2** and **3** (or the Tokyo, London and NY buttons) go to the next Tokyo, London or New York open.
- **Nothing is skipped.** Every 1-minute candle on the way is still played, so stops, targets, pending orders and challenge limits work as if you had played through. If a trade or order is open, the jump stops on the candle where it fills or closes, and says so.
- **Setup-to-setup replay.** For the Asia Sweep and the 8 playbook strategies, a strategy's **Setups** choice makes a replay go to where each setup appears. Once your trade has closed, it moves on to the next setup by itself. Run `python -m backtester.setups` to find the setups.
- **An Excel workbook per strategy.** Every save rewrites `strategies/<name>/<name>_log.xlsx`, with two sheets:
  - **Summary:** trades, win rate, R, profit factor, drawdown, streaks, dollars.
  - **Trades:** one row per trade: SL pips, outcome, R, pips and dollars.

## Tests

118 Python tests in `tests/`, 55 in `backtester/tests/` and 167 JavaScript tests, all passing. The new ones cover:

- targets across the different US and UK clock changes
- weekends, a target already passed, offsets and gaps
- a stop hit in the middle of a jump: the jump stops there, with the same result as playing through
- rebuilding 30 random sessions that used jumps
- checking the `jump` setting on both sides

The key tests were broken on purpose (no weekend skip, no early stop, the wrong clock, Python accepting any session) and failed each time.
