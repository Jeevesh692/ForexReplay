# Build log: ForexReplay v2

ForexReplay v2 is being built by Jeevesh Prakash working with Claude, an AI coding agent. Jeevesh sets the goals, makes the product and trading decisions, reviews each day's work and tests it. Claude proposes designs, writes the code and tests, and explains each day's code in a short walkthrough. Every entry records what was asked, what was built, and what was decided or changed.

Plan: two weeks, 28 Sep to 11 Oct 2026 (day 1 started early, on 27 Sep).

---

## Day 1: Sun 27 Sep 2026 · data pipeline and app shell

**Asked for (Jeevesh):** start the v2 build. EURUSD only, nothing below M5, data from Aug 2025, all times in India time. It must be presentable for AI-engineering roles and understood well enough to explain.

**Built (Claude):**
- Exported EURUSD M5 from the MT5 terminal (Symbols → Bars → Export): 82,604 candles, 1 Aug 2025 to 11 Sep 2026.
- `forex_replay/datapipe.py` reads both MT5 export formats, merges them (the newer file wins), converts broker server time to UTC, checks quality and writes monthly binary files. See [decision 0002](decisions/0002-market-data-and-clock.md).
- `forex_replay/server.py` is a local web server using only the standard library. It rebuilds data when an export is newer and downloads the chart library once.
- `web/` is the app shell: a TradingView-style layout (top bar, drawing toolbar, trading panel, status bar) and a data check page.
- `start_app.bat` starts the app with a double-click.
- Tests: 5 new Python tests for the pipeline (including daylight-saving weeks) and 3 for the server, plus 5 JavaScript tests. One JavaScript test reads the exact files Python wrote, so the two sides can't drift apart.

**Decisions:**
- Browser app on TradingView Lightweight Charts ([0001](decisions/0001-browser-app.md)).
- Broker server time is New York + 7h. This was verified from the data, not assumed: the week opens Monday 00:05 server time even in the March weeks where US and EU daylight saving differ.
- Prices are stored as integer points so that later fills are exact.

**Found along the way:**
- The MT5 login had expired, so the newest candles stop at 11 Sep 2026.
- Browsers disagree on "Sep" vs "Sept" in dates, so month names now come from the app's own list.

**How to check:** double-click `start_app.bat`. The browser should show "82,569 five-minute EURUSD candles", 0 bad candles, a price line from Aug 2025 to Sep 2026, the latest 200 candles drawn by TradingView's library, and "Chart library … ready" in the bottom bar.

---

## Day 2: Fri 2 Oct 2026 · the chart and timeframes

**Asked for (Jeevesh):** start day 2.

**Built (Claude):**
- `web/js/timeframes.js` builds M15, M30, H1, H4 and D1 candles from M5, with candle boundaries on the broker server clock so they match MetaTrader. It supports forming candles for replay. See [decision 0003](decisions/0003-timeframes-and-chart-time.md).
- `web/js/chart.js` is the real chart on TradingView Lightweight Charts: candles and volume, zoom and pan, a free crosshair, and India time on the axis.
- A legend in the chart's top-left corner shows the time, open, high, low, close, change and volume of the candle under the crosshair.
- Timeframe buttons keep your place in history when you switch. A "Go to" box jumps to a date and time in India time, and "Latest" returns to the newest candle. The last timeframe is remembered between visits.
- The day-1 data check moved to a "Data" tab. The browser tab now has an icon.
- The pipeline now writes `reference.json` (every H4 and D1 candle computed with pandas), and it rebuilds automatically when its output format changes.

**Tests:** 6 new JavaScript tests and 1 new Python test. One of them compares all 1,734 H4 and 289 D1 candles built in JavaScript with the pandas reference. Totals: 43 Python, 11 JavaScript. The interface was also driven in a headless browser: every timeframe, go-to-date, the crosshair legend and the Data tab, with no console errors.

**Decisions:**
- Higher-timeframe candles start on the broker server clock, not UTC or India time, so they match MetaTrader ([0003](decisions/0003-timeframes-and-chart-time.md)).
- India time on the axis is done by shifting timestamps at the chart boundary only.

**Found along the way:**
- The chart library read the computer's language setting and crashed on an unusual one in the test browser, so the chart's locale is now fixed to `en-IN`.
- The library wrote "Sept" where the rest of the app writes "Sep", so axis labels now use the app's own month names.

**How to check:** start the app. The chart opens on M15. Click M5 to D1 and the chart stays at the same place in history. Compare the last H4 candle with MetaTrader's H4 chart: open, high, low and close should be identical. Type a date into "Go to" and the chart centres on it.

---

## Day 3: Fri 2 Oct 2026 · replay and sessions

**Asked for (Jeevesh):** start day 3.

**Built (Claude):**
- `web/js/replay.js` is the replay clock: one position (M5 candles revealed), play and pause, six speeds, step forward and back, and a `furthest` marker for honest look-backs. See [decision 0004](decisions/0004-one-replay-clock.md).
- `TimeframeView` in `web/js/timeframes.js` gives each timeframe a display that contains only revealed candles plus one forming candle.
- Replay controls in the top bar: click "Replay", then click the candle to start from. Space plays and pauses, the arrow keys step, Shift + Right moves one M5 candle, End returns to live, and ✕ exits.
- The chart updates only the candles that changed while playing, and follows the newest candle when it is on screen.
- `web/js/sessions.js` and a chart primitive shade the Asia, London and New York sessions on M5 to H1, with a toggle and a colour key.

**Tests:** 13 new JavaScript tests (24 in total; Python stays at 43). The main one moves every timeframe view along 300 random replay moves and checks it against a fresh aggregate each time. In the headless browser, a scripted replay (pick a candle, step, switch timeframes, play, step back, return to live, exit) checked after every action that the chart held zero candles from after the replay clock.

**Decisions:**
- One clock for the whole app; every timeframe is derived from it ([0004](decisions/0004-one-replay-clock.md)).
- Sessions are defined in Tokyo, London and New York time, not in fixed India-time hours.

**Found along the way:**
- At 30x the first timer design revealed 40 candles a second, because it rounded candles-per-tick. The tick length is now derived from the speed, so every speed is exact.
- After switching timeframe mid-replay, the chart could land away from the replay edge and stop following it. Switching now stays at the newest candle if you were looking at it.
- Session name labels inside the chart overlapped where London and New York overlap, so the names moved to a colour key in the status bar.

**How to check:** go to a date, click "Replay", click a candle. Candles to its right disappear. Press Space: candles appear one by one. Switch to H1 while it plays: the last candle grows and the legend says "forming". Press Left: the clock turns amber and says "viewing history". Press End to return.

---

## Day 4: Fri 2 Oct 2026 · orders on the replay, and session settings

**Asked for (Jeevesh):** "Give me the control for those settings" (session hours and timezones), then start day 4.

**Built (Claude):**
- **Session settings.** A dialog (⚙ next to "Sessions") edits each session's name, timezone, start, end and colour, switches sessions on or off, and adds or removes them. Presets: standard sessions and ICT killzones. Each row previews its hours in India time. Settings are saved in the browser.
- `web/js/broker.js` is the trading engine, ported from `broker.py` and working in whole points. See [decision 0005](decisions/0005-trading-engine-in-the-browser.md).
- `forex_replay/golden.py` records 100 random scenarios (2,535 trades) from the Python engine for the JavaScript engine to match.
- `web/js/trading.js` feeds every newly revealed M5 candle to the engine exactly once, and accepts orders only while the replay is live.
- **Order ticket** in the right-hand panel: buy or sell, at market or at a price (limit or stop is worked out for you), stop loss and take profit typed in or picked by clicking the chart, with pips and R shown before you place the order.
- **On the chart:** entry, stop-loss and take-profit lines for active trades, and entry and exit markers with the R result for closed ones.
- **Lists** of open and pending trades (with floating R, Close and Cancel) and closed trades (reason, times, best R reached), with a running total.

**Tests:** 19 new JavaScript tests (43 in total) and 2 new Python tests (45 in total). The parity test compares all 2,535 recorded trades field by field. In the headless browser, a scripted session saved killzones and reloaded, placed a market buy and a limit sell, picked a stop loss from the chart, tried an invalid order, tried to trade while viewing history, played until both trades closed, and exited with a trade open.

**Decisions:**
- The engine runs in the browser and is held to the Python engine by recorded scenarios ([0005](decisions/0005-trading-engine-in-the-browser.md)).
- Fills are always resolved on M5 candles, even when stepping through H1 or H4.
- Sessions are user settings with presets, not constants in code.

**Found along the way:**
- The session table rows were 320 pixels tall because a cell reused a CSS class name (`preview`) left over from day 1. The class was renamed and the dead rule removed.
- The engine's rejection messages were written for programmers ("stop loss < entry < take profit"). They now read as plain sentences.

**How to check:** click ⚙, load "ICT killzones", save, and the shading and colour key change. Start a replay, press Buy, then "Buy at market", then Shift + Right: the trade opens at the next candle's open and three lines appear. Press Space and watch it hit the stop or the target.

---

## Day 5: Sat 3 Oct 2026 · account in $, lot sizing, and managing open trades

**Asked for (Jeevesh):** start day 5.

**Built (Claude):**
- `web/js/account.js` turns the engine's price results into money: lot size, profit and loss in $, commission, balance and equity. See [decision 0006](decisions/0006-account-and-trade-management.md).
- **Size on the ticket:** "Risk %" works out the lots so a stop-out loses that share of the balance (rounded down to 0.01 lots), or "Lots" uses a fixed size. The ticket shows lots, $ at risk and commission before you place the order.
- **Account strip** at the top of the panel: balance, equity, and the result of this run in $ and %.
- **Managing a trade:** BE (stop to entry), close 25% or 50%, Close, and "Close all".
- **Dragging:** stop-loss, take-profit and pending-entry lines can be dragged on the chart. A hint shows pips, R and $ while dragging; Esc cancels; an invalid position snaps back with the reason.
- The engine (`broker.py` first, then `broker.js`) gained a frozen first stop, moving levels, and partial closes.
- **Account settings** (starting balance, commission, minimum spread) in the panel, saved in the browser.
- Partial closes are marked on the chart, and the price scale keeps the lines of active trades on screen.

**Tests:** 19 new JavaScript tests (62 in total) and 7 new Python tests (52 in total). The recorded scenarios were regenerated with the new actions: 120 scenarios, 2,079 trades, 547 accepted moves, 353 refused moves, 146 partial closes; the JavaScript engine matches the Python engine on all of them. In the headless browser, a scripted session sized an order from risk, dragged a target and a stop, tried to drag a stop past the price, cancelled a drag with Esc, checked the chart still pans, used BE and both partial buttons, placed a limit order and dragged its entry and stop (it re-sized), clicked 50% and Close while the replay was playing at 100x, tried to act while viewing history, used Close all, and changed the settings and reloaded.

**Decisions:**
- Money is a separate layer on top of the engine; the engine stays in prices and R ([0006](decisions/0006-account-and-trade-management.md)).
- R is always measured against the stop the trade opened with.
- Size from risk is rounded down, never up.
- A pending order sized from risk % is re-sized when its stop or entry moves.

**Found along the way:**
- The MT5 export records a spread of 0 on about 95% of candles. With the minimum spread at 0 and no commission, most trades cost nothing, which flatters results. Commission now defaults to $7 per lot; this is an assumption to replace with the real account's figures.
- Manual closes used only the minimum spread, not the candle's recorded spread. Closing, placing and moving now all use the spread that applies at that moment.
- The trade list was rebuilt on every candle, so at high replay speeds a click on "Close" could be swallowed because the button was replaced mid-click. The list is now rebuilt only when a trade changes; floating numbers are updated in place.
- Stop and target lines could be off screen, because the price scale only fitted the candles. It now includes nearby trade lines.
- The engine's rejection messages in Python were still written for programmers; they now match the JavaScript wording.

**How to check:** start a replay. The ticket shows something like "1.00 lots · risk $100.00 + $7.00 commission". Press "Buy at market", then Shift + Right. Drag the red SL line up or down and watch the hint. Press 50%: the row says "0.50 of 1.00" and the balance goes up or down by what was banked. Press BE once the trade is in profit. Open "Account settings" at the bottom of the panel to change the starting balance, commission and minimum spread.

---

## Day 6: Sat 3 Oct 2026 · drawing tools

**Asked for (Jeevesh):** start day 6; "my broker has 4$ per lot price for my position".

**Built (Claude):**
- `web/js/drawings.js`: drawings as data anchored in time and price, handle and move rules, geometry, hit-testing, saving. See [decision 0007](decisions/0007-drawings.md).
- `web/js/drawinglayer.js`: paints drawings on the chart and handles the mouse.
- **Tools in the left bar:** trendline, horizontal line, rectangle, Fibonacci retracement (0, 0.382, 0.5, 0.618, 0.705, 0.79, 1, with the OTE band shaded), long position, short position, and "remove all".
- **Working with a drawing:** click to select, drag a handle to reshape, drag the body to move, Delete to remove, Esc to cancel. A small bar shows what is selected.
- **Long/short tool:** shows pips, R, lot size and dollars at risk. "Use in ticket" copies its entry, stop and target into the order ticket.
- Drawings are saved in the browser and stay in place across timeframes, replays and reloads.
- Commission default changed from the guessed $7 to the broker's $4 per lot. A saved setting still holding the guess is replaced; a value chosen on purpose is kept.

**Tests:** 12 new JavaScript tests (74 in total; Python stays at 52). They cover time-to-chart placement across a weekend gap and past the last candle, M5 points landing on the right H1 candle, Fibonacci prices, handle rules for the position tool, geometry, hit-testing and loading damaged saves. In the headless browser, a scripted session drew one of each tool (by clicking and by dragging), checked the chart did not pan while drawing, dragged a position's stop handle, used "Use in ticket", moved a trendline, checked an empty drag still pans, cancelled with Esc, deleted with the Delete key, switched timeframes, reloaded, drew during a replay, dragged a trade's stop line with drawings present, and cleared everything.

**Decisions:**
- Drawings are anchored in time and price, never pixels or candle numbers ([0007](decisions/0007-drawings.md)).
- One pure function lays a drawing out; painting and hit-testing both use its result.
- The position tool fills the ticket; it never places an order itself.
- A trade's stop or target line wins over a drawing under the same mouse position.

**Found along the way:**
- On a small Fibonacci the level names printed over each other; names closer than 12 pixels are now skipped.
- A drawing tool waiting for a click could have started a drag of a trade's stop line underneath; trade lines are now locked while a tool is active.

**How to check:** click the trendline tool on the left, then two points on the chart. Click the line: handles appear; drag one. Switch to H1 and back: the line stays on the same candles and prices. Click the Fibonacci tool, click a swing low then a swing high: the orange band is the OTE zone. Click the long tool and a price; drag the red and green edges; click "Use in ticket". Reload the page: the drawings are still there.

---

## Day 7: Sat 3 Oct 2026 · backtests you can save and resume, the journal, and a halfway checkpoint

**Asked for (Jeevesh):** start day 7; keep to the original plan and leave out the friend's suggestion (M1 candles for live-forming candles).

**Built (Claude):**
- Every replay is now a **backtest**, saved as you go: its trades (open ones too), its drawings, its settings and how far it got. See [decision 0008](decisions/0008-backtests-saved-as-actions.md).
- A backtest is saved as the **actions** you took, each with the time of its candle. `web/js/backtest.js` rebuilds a run by repeating them on the same candles, then checks every trade against the copy in the save and reports any difference.
- `web/js/trading.js` writes each action down (order, close, cancel, stop or target move, partial, close all, settings change) and can repeat one.
- **Backtests** button in the top bar: a list of saved backtests (name, journal, candle reached, trades, result in R and $, when saved) with Resume and Delete (two clicks). The journal for new replays is set there.
- ✕ now saves and leaves; open trades stay open in the backtest instead of being closed. The bottom bar shows the backtest's name and when it was last saved, or why it was not.
- **Journal:** saving adds the backtest's closed trades to `strategies/<journal>/trades.csv` in the v1 columns and on the broker server clock, once each. `forex_replay/backtests.py` keeps the files; `forex_replay/server.py` has four new routes for them.
- A new replay brings along only the chart drawings that sit wholly before its start.

**Tests:** 7 new JavaScript tests (81 in total) and 5 new Python tests (57 in total). The main one plays 60 random runs (5,952 actions and 2,523 trades in total, with refused actions, look-backs and settings changes mixed in), saves each through JSON, rebuilds it and requires identical trades, actions, balance and settings. To check the test can fail, the rebuild was broken on purpose (settings changes skipped): the test failed, and the change was undone. Others: a run saved and resumed half-way ends the same as one played straight through; a damaged save is reported; journal rows are written once, in server time; unsafe file names and non-JSON writes are refused.

In the in-app browser (on a throwaway journal, deleted afterwards): placed a market buy and a sell limit, drew a line, part-closed the buy, opened a third trade, left with ✕ (two trades still active), opened Backtests and pressed Resume: balance, trades, action list and position matched exactly, and the line was back. Then closed and cancelled, changed the minimum spread, traded again, reloaded the page in the middle of the replay, and resumed: everything matched, including the spread setting; leaving brought back the normal settings. A replay with no trades or drawings left no file. `python -m forex_replay report` read the journal the app wrote. No console errors.

**Decisions:**
- A backtest is saved as its actions and rebuilt by the engine, never as a copy of the engine's state ([0008](decisions/0008-backtests-saved-as-actions.md)).
- Backtests are files on disk next to the v1 journals, not browser storage, so clearing the browser cannot lose them.
- New replays journal into `manual_backtests` until Jeevesh picks another name, so nothing is written into `impulse_candle/trades.csv` by default.
- Leaving a replay no longer closes trades.
- `strategies/*/backtests/` is ignored by git: backtests are personal working files, like `impulse_candle/trades.csv`.

**Found along the way:**
- Drawings made before a replay used to come into it unchanged, including any drawn on candles the replay had hidden: a small look-ahead leak from day 6. Now only drawings wholly before the start come along.
- A settings change made while looking back would have been recorded at the candle on screen, but it takes effect at the live candle. It is now recorded at the live candle (there is a test for this).
- After leaving a replay that had nothing to save, the old "Backtest saved" message stayed in the panel. It is cleared now.
- pytest was not installed for the Python on this computer, so it was installed with `pip install --user pytest` (as the README says).

**How to check:** start a replay, place a trade and let it fill. The bottom bar says `Backtest "EURUSD from …" · saved …`. Press ✕: the trade's lines disappear. Click Backtests, then Resume: you are back at the same candle with the trade still open. Let it close, then open `strategies/manual_backtests/trades.csv`: the trade is there once, however many times it was saved.

### Checkpoint at the halfway mark

- **Where the plan stands:** days 1 to 7 are done on 3 Oct. The build log's plan runs 28 Sep to 11 Oct, which puts day 7 on 4 Oct, so the work is on schedule, not behind. (`docs/plan.md` said the plan started on 29 Sep and was three days behind; the two documents disagreed. Moving the dates is not needed for now.)
- **Tests:** 57 Python and 81 JavaScript tests, all passing. The engine parity test still matches every recorded Python trade; the engine rules did not change today.
- **Built so far:** data pipeline, chart M5 to D1 in India time, replay with forming candles, sessions, orders with SL and TP, account in $ with risk sizing and commission, partials and breakeven, draggable lines, drawings, and now saved, resumable backtests with a journal.
- **Known gaps, collected from the decision records:** typing a new stop for an open trade, trailing stops, margin (0006); colours, rays, text, snapping, undo, tool shortcuts (0007, day 9); lots and dollars in the journal, renaming backtests (0008, day 10).
- **Waiting on Jeevesh:** day 12 (AI trade review or two charts, by day 11); whether the $4 commission is round turn or per side; the friend's intrabar request stays parked (needs an MT5 export and a fresh MT5 login).

---

## Day 8: Sat 3 Oct 2026 · prop-firm challenge mode

**Asked for (Jeevesh):** start day 8.

**Built (Claude):**
- `web/js/challenge.js`: the challenge rules and state. A profit target on the balance, a daily loss limit from the day's starting balance, and a fixed maximum loss, with days starting at 17:00 New York. See [decision 0009](decisions/0009-challenge-mode.md).
- `web/js/trading.js` checks the rules after every M5 candle, with each open trade at its worst price in that candle, and again after each action. On a breach it closes open trades at that candle's close and cancels orders; on a pass it cancels orders; either way the run stops accepting orders.
- **Challenge box** in the trading panel: a switch, three presets (8% target, 10% target, phase 2 with 5%) and the three limits. During a replay it is locked and shows three bars (profit towards the target, today's loss, loss from the start), the worst day, the lowest equity and the number of trading days.
- The replay pauses the moment a challenge passes or fails, and the panel says why. Trades closed by a failure are labelled "closed: challenge failed" (`CHALLENGE_STOP` in the journal).
- The starting balance cannot change during a challenge.
- Challenge rules and how the challenge ended are saved with the backtest. A resumed backtest ends on the same candle, and the rebuild checks that. The Backtests list marks PASSED and FAILED runs.

**Tests:** 8 new JavaScript tests (89 in total; Python stays at 57). They cover a wick through the daily limit that closes back up (still a failure), touching a limit exactly (not a failure), a sell measured at the high plus the spread, the daily reset at 17:00 New York, the fixed maximum-loss floor, a target that only passes once nothing is open, and the locked starting balance. Two deliberate breaks were tried: measuring at the candle's close instead of its worst price (5 of 8 tests failed), and leaving out the spread (the sell test failed). Both changes were undone. The random rebuild test now runs half of its 60 runs as challenges with tight limits (9 passed, 16 failed, 5 still running), and every rebuild ends the same way as the original.

In the in-app browser (throwaway journal, deleted afterwards): turned on the 8% preset with a real click, started a replay, tried to change the starting balance (refused, with the reason), sold 3.50 lots risking 7% into a rising market and played. The challenge failed on Fri 14 Aug 2026, 11:30 IST. The worst price took equity to $9,464.50, which broke the $500 daily limit; the trade was closed at that candle's close for -$511.00, and the replay paused with the panel and order ticket explaining why. After a page reload, Resume rebuilt the same failure on the same candle. With the switch off, the next replay showed "off for this run" and had no limits. No console errors. Screenshots could not be taken because the app window was hidden, so the layout was checked through the page text, not by eye.

**Decisions:**
- Rules are checked on every M5 candle at its worst prices, not only at candle closes ([0009](decisions/0009-challenge-mode.md)).
- The day boundary is the broker server's midnight (17:00 New York).
- The daily limit is a % of the starting balance, measured from the day's starting balance; the maximum loss is a fixed floor.
- A breach closes trades at that candle's close and ends the run; rules and the starting balance are locked for the length of a run.
- The challenge is a money rule next to the account, not part of the engine; `broker.py` and `broker.js` are unchanged, so the parity fixture did not need regenerating.

**Found along the way:**
- "Close all" wrote its action down before closing the trades, so a challenge could not see the target banked until the next candle. The action is now recorded after the closes.
- The first failing trade was labelled "closed by you", which is wrong; it now has its own exit reason.
- With random trades and loose limits, almost every random challenge failed, so the test's limits were tightened on the target side until passes happened too. The point is to exercise both endings in the rebuild, not to model a trader.

**How to check:** in the trading panel, tick "Challenge mode" (or click "8% target"). Start a replay, set Risk % to 7 and sell with a 20-pip stop. Press Space. If price runs against you, the replay stops when the daily bar fills: the box says FAILED with the time and the reason, and the ticket is greyed out. Open Backtests: the run is marked FAILED, and Resume brings it back in the same state.

---

## Day 9: Sat 3 Oct 2026 · more drawing tools, colours, magnet, undo and shortcuts

**Asked for (Jeevesh):** start day 9.

**Built (Claude):**
- **New tools:** ray, horizontal ray, vertical line (with its India time) and text notes (click, type, Enter; double-click to change). See [decision 0010](decisions/0010-drawing-styles-magnet-undo-shortcuts.md).
- **Colour and line style** for lines, rays, rectangles and notes, from the bar that appears when a drawing is selected. Each tool remembers the last colour and style for new drawings. Fibonacci and the position tools keep their meaningful colours.
- **Magnet** (button, or Alt + M): new points and dragged handles snap to the nearest open, high, low or close of the candle under the mouse. Hold Ctrl to flip it for one move. It only sees candles on the chart, so it cannot snap to a hidden price during a replay.
- **Undo and redo** for drawings (Ctrl + Z, Ctrl + Y, or the tool-bar arrows), up to 100 steps, starting fresh with each run. Trades cannot be undone.
- **Keyboard shortcuts:** Alt + T, R, H, J, V, B, F, L, S, N for the tools, plus `?` for a list of every key. `web/js/shortcuts.js` holds the one table both the keys and the list are built from.
- The tool column scrolls in short windows instead of being cut off.

**Tests:** 6 new JavaScript tests (95 in total; Python stays at 57). They cover:
- a ray carrying on past the edge at the same slope, and not behind its first point; a horizontal ray starting at its candle; the vertical line and its label
- text notes clickable over their whole width, and empty or over-long text refused
- colours and styles kept only from the fixed list and only on the tools that take them
- the magnet picking the nearest open, high, low or close, leaving prices past the candles alone, and never snapping to the hidden part of a forming H1 candle
- undo and redo through add, move, delete and clear, with ids restored, redo cleared by a new change, no step for a non-change, the 100-step limit, and a fresh history after loading
- shortcuts matching modifiers exactly, Cmd as Ctrl, no two shortcuts on one key, and a shortcut for every tool

In the in-app browser, the real mouse and keyboard handlers were driven with dispatched events, because the app window was hidden and screenshots could not be taken. Checked:
- Alt + R ray with two clicks; Alt + J and Alt + V
- the magnet on: a horizontal line landed on the candle's low of 1.16140
- with Ctrl held, the same click did not snap
- red and dashed applied, two undos took them off, and redo put the colour back
- the next horizontal line came out red and dashed
- a text note typed and saved with Enter, changed by double-click, and nothing kept on Esc
- Delete, then Ctrl + Z brought the note back
- `?` opened the 22-row list
- Alt + F picked the Fibonacci tool, and its key press was cancelled
- a new replay started with no undo history
- drawings, colours and styles survived a reload
No console errors. The page's visual layout was not checked by eye.

**Decisions:**
- Strong magnet (always snaps); Ctrl flips it ([0010](decisions/0010-drawing-styles-magnet-undo-shortcuts.md)).
- Undo covers drawings only, never trades, and never crosses into another run.
- Only colours from a fixed list of eight are accepted from a save.
- Fibonacci and position tools are not recoloured.
- Tool shortcuts follow TradingView's Alt + letter scheme, matched on the physical key.

**Found along the way:**
- The hidden browser pane shrank the page to 0 × 0 pixels, so the first scripted clicks found no chart. The page was given a fixed 1280 × 800 size and reloaded for the check. This was the test setup, not the app.
- With twelve more buttons the tool column would have been cut off in a short window; it now scrolls.
- The horizontal line's price label used the line's colour by accident of its role name; labels now follow the drawing's chosen colour on purpose.

**How to check:** press Alt + R and click two points: the line carries on past the second. Click it, pick red and dashed in the bar above the chart. Press Ctrl + Z twice: it is blue and solid again. Turn on the magnet (the U-shaped button, or Alt + M) and draw a horizontal line near a candle: it sits exactly on that candle's high, low, open or close. Press Alt + N, click, type a note, press Enter. Press `?` for every shortcut.

---

## Day 10: Sun 4 Oct 2026 · trade journal: notes, tags, screenshots

**Asked for (Jeevesh):** add basic indicators to day 13 together with speed and fixes; start day 10.

**Built (Claude):**
- **Plan:** day 13 is now "speed and fixes, plus basic indicators". Proposed set: SMA, EMA, RSI and VWAP, computed from revealed candles only; which ones exactly is still Jeevesh's call.
- **Journal box** under the trade lists. Click any trade (open, pending or closed) to write a note, toggle tags or type your own, and see its screenshots (click one for full size, × removes it). Trades with a note show ✎, and 📷 with a count.
- **Screenshots:** taken automatically when an order is placed and when it closes (a switch turns this off), and by hand with "Add screenshot". Each has a caption strip (symbol, timeframe, trade, entry or exit, time, backtest). They are saved as PNG files in `strategies/<journal>/screenshots/`. See [decision 0011](decisions/0011-trade-journal.md).
- `web/js/tradenotes.js` keeps the notes and tags and tidies anything loaded. `web/js/journalpanel.js` is the box; `web/js/screenshots.js` takes and uploads pictures.
- Notes are saved with the backtest and come back on Resume. They are not trading actions and never affect a rebuild.
- **Journal CSV:** new columns `lots`, `pnl_usd`, `commission_usd`, `note`, `tags`, `screenshots`. Old journals are widened automatically, keeping every row, and a note written after a trade closed updates its row.
- **Server:** `GET`, `PUT` and `DELETE /api/screenshots/<journal>/<name>.png`, accepting only real PNG files under safe names.

**Tests:** 5 new JavaScript tests (100 in total) and 4 new Python tests (61 in total). They cover:
- tag tidying, and damaged entries keeping only what is usable (an unsafe screenshot name like `../../etc/passwd` is dropped)
- notes, tags and screenshots kept per trade, an emptied entry disappearing, and tag choices ordered by use
- notes travelling in the backtest save and on each trade, without disturbing the rebuild
- an old v1 journal widened with its rows kept
- money and notes reaching the journal, and a later note updating the row while a changed result is ignored
- screenshots refused unless they are PNG with a safe name, and the server refusing non-PNG uploads

In the in-app browser (throwaway journal, deleted afterwards):
- a market buy got an entry screenshot when placed and an exit screenshot when it closed
- a click on its row opened the journal; a typed note, a chip tag and a typed tag were saved
- the journal CSV row had the lots, -$104.00, $4.00 commission, the note, both tags and all three screenshot names
- the saved pictures were decoded: 952 × 754 pixels with thousands of green and red candle pixels, about 50 KB each. Two were opened and looked at: the entry shows the stop and target lines, the exit shows the stop-out candle and the -1.00R marker
- Space typed in the note box did not play the replay
- leaving and resuming brought back the note, tag and both screenshots, with no new automatic pictures
No console errors.

**Decisions:**
- Notes are metadata saved with the backtest, not engine actions ([0011](decisions/0011-trade-journal.md)).
- Screenshots are files on disk next to the journal, not pictures inside the backtest file.
- Automatic screenshots at placement and exit are on by default.
- The journal CSV is widened in place rather than written to a new file, so v1 and v2 trades stay in one journal.
- Notes may change a journal row after it is written; results may not.

**Found along the way:**
- The first exit screenshot showed the chart one candle too early: the engine hears about a candle before the chart draws it. Automatic pictures now wait until the chart has drawn it, and the second check showed the stop-out candle and the exit marker.
- The keyboard shortcuts ignored typing in one-line boxes but not in the new multi-line note box, so Space while typing would have played the replay. Multi-line boxes are now ignored too.
- Resume failed with "journal.pick is not a function": inside the resume code, the name `journal` already meant the journal folder name. The box's variable is now `journalBox`.
- A note typed and then followed within 0.4 seconds by a tag click could have been wiped from the box before it was saved. The box now never redraws text that is still waiting to be saved.

**How to check:** start a replay and buy at market. Let the trade close. Click it in "Closed": the journal box opens with two screenshots (entry and exit). Click one to see it full size. Type a note, click "A+ setup", type a tag of your own and press Enter. Leave with ✕, then Resume from Backtests: the note, tags and pictures are still there. Open `strategies/manual_backtests/trades.csv`: the last columns hold the lots, dollars, note, tags and screenshot names.

---

## Day 11: Sun 4 Oct 2026 · analytics page

**Asked for (Jeevesh):** start day 11.

**Built (Claude):**
- **Analytics tab** next to Chart and Data. It reads a journal's `trades.csv` and filters by run, side, session and tag. See [decision 0012](decisions/0012-analytics-page.md).
- **Tiles:** trades, win rate, expectancy, total R and $, profit factor, payoff, maximum drawdown, streaks, average MFE, worst day, average duration, commission.
- **Equity curve** in R, trade by trade, with a crosshair, and a **histogram** of results in half-R bands.
- **Worth knowing:** the v1 prop-firm check at a chosen risk %, losing trades that had been +1R first, and challenge runs passed and failed.
- **Breakdowns** by session, weekday, side, exit reason, tag and run, and a **trades table** with notes, tags and screenshot links.
- `web/js/analytics.js` computes the statistics with the definitions of `forex_replay/stats.py`. `forex_replay/stats_golden.py` records what `stats.py` says about 40 random journals, and the JavaScript must match every number.
- Server: `GET /api/journals` and `GET /api/journal/<name>` (read only).

**Tests:** 5 new JavaScript tests (105 in total) and 3 new Python tests (64 in total).
- The parity test compares more than 2,000 numbers (17 statistics, four breakdowns and the prop-firm figures for 39 non-empty journals, plus an empty one) with what `stats.py` recorded.
- To check it can fail, the code was broken on purpose twice, and each time the test failed; both changes were undone. The breaks: grouping the worst day by date only (not run and date), and counting exactly +0.05R as a win.
- Other tests: empty cells never count as zero; drawdown from the starting zero; streaks through breakevens; a trade with two tags in both tag groups; histogram buckets; give-backs; money totals; filters.
- Python tests: the recorded file is still what `stats.py` gives and covers the awkward cases; journals are listed and read safely.

In the in-app browser:
- **Jeevesh's `impulse_candle` journal** (read only, not changed): 24 trades, 50.0% win rate, -0.23R expectancy, -5.53R total, profit factor 0.54, payoff 0.54, 6.60R drawdown, streaks 3 / 5, MFE 1.45R, worst day -2.0R. All match `python -m forex_replay report` on the same file, once the rounding fix below was in.
- **A throwaway journal of 32 trades** made through the app, with tags and a note containing HTML: +13.82R total, +0.43R expectancy, 4.08R drawdown, 990 min average. All match the report.
- **Filters and safety:** the FOMO tag filter showed 6 of 32 trades. The HTML note appeared as plain text and did not run. Both hover readouts worked.
- **Screenshots** were taken and looked at; they led to the fixes below.
- No console errors. The throwaway journal was deleted afterwards.

**Decisions:**
- The page reads the journal CSV, not the backtest files ([0012](decisions/0012-analytics-page.md)).
- Statistics are computed in the browser for instant filtering, and held to `stats.py` by a recorded comparison, like the engines.
- Trades are taken in logged order, as `stats.py` does.
- The prop-firm line keeps v1's fixed 8 / 5 / 10 rules; per-run challenge results come from challenge mode itself.

**Found along the way:**
- The page said 33 min average duration where the report said 32: the average is exactly 32.5. Python prints halves to the even number; the page now rounds the same way.
- The report says when only some trades have an MFE; the page now does too ("only 3 of 24 have it").
- In the first screenshot the Total R numbers sat on top of their bars in the breakdown tables. The number now has its own column. The histogram's axis title was cramped against the tick labels and got more room.
- A test script ran past the browser tool's time limit, because every simulated candle redraws the chart. It was left to finish rather than run again.

**How to check:** click "Analytics" in the top bar. Pick a journal; the tiles, the equity curve and the tables fill in. Choose a tag in the filter row and every number changes to just those trades. Compare with `python -m forex_replay report strategies/<journal>/trades.csv`: the same numbers.

---

## Day 12: Sun 4 Oct 2026 · two charts side by side

**Asked for (Jeevesh):** two charts side by side (not AI trade review); start day 12.

**Built (Claude):**
- **"2 charts"** button in the top bar. The second chart sits on the right with its own timeframe menu (H4 to start), on the same replay clock. See [decision 0013](decisions/0013-two-charts.md).
- **Shared drawings:** draw on either chart and the drawing appears on both. `web/js/layergroup.js` makes the two drawing layers act as one: one tool, one selection, one undo history, one magnet.
- Trade lines and markers on both charts, draggable on either. Ticket prices and the replay start can be picked on either.
- **Crosshair sync:** hovering one chart puts the other's crosshair and legend on the candle containing the same moment.
- Journal screenshots capture both charts side by side.
- Session shading, "Go to", "Latest" and End apply to both charts.
- `web/js/chart.js` gained the crosshair hooks; `web/js/main.js` now treats each chart as a "pane" with its own timeframe and view.

**Tests:** 5 new JavaScript tests (110 in total; Python stays at 64). They cover:
- a tool waiting on both charts and switching off on both after one draws
- one selection across both charts
- Esc dropping a tool, then a selection
- magnet and colour defaults reaching both charts
- a removed chart taking no part
- two views of the same timeframe on one clock both hearing every candle, with the forming candle on M15 and H1 showing the newest close and nothing later

In the in-app browser:
- **Replay:** the split showed M15 and H4 at equal widths. With the clock running, the H4 chart had 1,671 of its 1,734 candles, and its forming candle closed at exactly the newest M5 close.
- **Trades:** a market buy's entry, stop and target lines were on both charts.
- **Drawing:** a horizontal line drawn on H4 sat at the same price on M15. The tool switched off on both, and selecting the line on M15 cleared the H4 selection.
- **Crosshair, with real mouse hovers:** M15 at 14:15 put H4 on its 10:30 candle (the 4-hour candle containing 14:15), H4 at 06:30 put M15 on 06:30, and moving away put both back on the newest candle.
- **Layout and timeframe:** switching to one chart and back during a replay brought the H4 chart up to the clock with the trade lines; switching it to D1 and back worked.
- **Screenshot:** the automatic entry screenshot held both charts, captioned "EURUSD M15 + H4", and was looked at.
- No console errors.

**Decisions:**
- The second chart is a full companion (drawing, dragging lines, picking prices), not a picture ([0013](decisions/0013-two-charts.md)).
- Drawings are shared between the charts because they are stored in time and price; nothing is converted.
- The main chart leads: timeframe buttons, replay steps and the backtest's timeframe follow it.
- Each chart has its own TimeframeView.

**Found along the way:**
- The second chart's crosshair moved to the right candle, but its legend stayed on the newest candle. The chart library sends no hover event for a crosshair placed by code, so the legend is now updated directly.
- A first check of the crosshair used simulated mouse moves, which the chart library ignores; it proved nothing. The check was redone with real mouse hovers in the in-app browser.
- The new two-chart screenshot code first filled the gap between charts with the text colour; caught while reading the change, before it ran.

**How to check:** click "2 charts" in the top bar. Pick H4 in the right chart's menu. Start a replay on the left chart and press Space: both charts move together, and the H4 candle forms as the M15 candles arrive. Draw a horizontal line on H4: it appears on M15 at the same price. Hover over M15: the H4 crosshair jumps to the 4-hour candle that contains it.

---

## Day 13: Sun 4 Oct 2026 · replay speed, fixes, and indicators

**Asked for (Jeevesh):** start day 13 (speed and fixes, plus the basic indicators added to this day on 4 Oct).

**Built (Claude):**
- **Indicators:** SMA, EMA, daily VWAP on the candles, and RSI in its own panel with lines at 70 and 30. An "Indicators" button opens their settings (on or off, periods). They apply to both charts, and the legend shows their values. See [decision 0014](decisions/0014-indicators-and-replay-speed.md).
- `web/js/indicators.js`: the four definitions, plus `IndicatorEngine`, which recomputes only the candles a replay step changed.
- **Replay speed:** from 101 ms to about 3 ms per candle (8.7 ms with all four indicators). The causes were found by measuring each part, not by guessing:
  - the chart library's markers plugin (replaced by our own primitive)
  - redrawing twice per candle (now once)
  - rebuilding the closed-trades list on every candle (now only when it changes)
  - re-creating trade lines and markers on every candle (now only when they change)
- **Fixes:**
  - the bar for a selected drawing covered the chart legend; it now sits at the bottom of the chart
  - the legend did not show changed indicators until the next candle

**Tests:** 5 new JavaScript tests (115 in total) and 2 new Python tests (66 in total).
- **Python reference:** SMA, EMA, RSI and VWAP must match a second, plain-Python writing of the same definitions on 900 candles across 5 server days, including zero-volume candles and a stretch with no losses. Breaking each indicator on purpose (EMA started from one price, RSI smoothed with the wrong weights, VWAP not starting again each day) made the test fail every time; each change was undone.
- **Step-by-step engine:** it must equal the full calculation after every one of 400 random replay steps on M5, M15 and H1. Breaking its VWAP day restart made it fail.
- **No look-ahead:** after everything has been shown and a replay then starts, each indicator line must stop at the last revealed candle, and its values must equal those calculated on the full data.
- **Python tests:** the recorded file is up to date, and the reference calculations give the right answers on numbers you can check by hand.

In the in-app browser:
- **Speed** was timed with 40 closed trades and one open on a 21,000-candle M15 chart:
  - before: 101 ms per candle
  - after: 2.9 ms (3.9 in a later run), 3.2 ms with two charts, 8.7 ms with all four indicators
  - 1,473 candles of trading took 2.6 seconds, where the same run had passed the browser tool's 45-second limit before
- **Indicators:**
  - all four switched on through the dialog; RSI opened its own panel
  - after 300 replay steps every indicator's last point equalled a fresh calculation and sat on the newest candle, on both charts
  - switching EMA off and on updated the legend at once
- **Markers** drawn by the new primitive were looked at on a chart with 40 trades.
- No console errors.

**Decisions:**
- Indicators are worked out from the chart's candles only, step by step, and held to a plain-Python reference ([0014](decisions/0014-indicators-and-replay-speed.md)).
- Trade markers are drawn by our own primitive instead of the library's plugin.
- All redrawing for one replay step happens once, right after the step.

**Found along the way:**
- **Look-ahead in the first version of the indicators.** SMA, EMA and RSI read the full storage behind the replay's candle list instead of only its revealed candles, so on a replay started after looking at the whole chart, their lines ran into the hidden future. The browser check caught it (the chart library refused an update that went back in time). The first no-look-ahead test had missed it because it never checked where the lines ended; it does now, and fails on the old code. Nothing else reads that storage directly (searched).
- With the indicators working, a step took 19 ms because all four were worked out again over every candle; the step-by-step engine brought the calculation to 0.01 ms.
- Re-applying each indicator line's title on every step made the chart library redo its layout; it is now applied only when the title changes.
- Real playback at 100× could not be timed: the browser slows timers in a window that is not on screen. The figures above are the app's own work per step.

**How to check:** start a replay with a few trades and press Space at 100×: the candles keep up. Click "Indicators", tick all four: three lines over the candles and an RSI panel below. Step back with ←: the lines end where the candles end, never further right.

---

## Day 14: Sun 4 Oct 2026 · release v2.0.0, README, CV bullet

**Asked for (Jeevesh):** start day 14.

**Built (Claude):**
- **README** rewritten around v2: what it does, how to run it, how it is tested (the three recorded comparisons), how it was built and who decided what, the architecture, what is not done, and v1 as its own section with its results unchanged.
- **Screenshots** of the real app for the README (`docs/app-v2.jpg`, `docs/analytics-v2.jpg`). They were taken in the in-app browser on a throwaway journal, which was deleted afterwards. The analytics screenshot is labelled as a scripted test run, not a strategy.
- **`docs/cv.md`:** a one-line and a three-line CV entry, worded around what Jeevesh did (the code was written by Claude), with the seven ideas to be ready to explain in an interview.
- **`docs/release-notes-v2.0.0.md`:** release notes to paste into a GitHub release.
- Version 2.0.0 (was 2.0.0-dev), and the git tag `v2.0.0`.
- **Fix:** the analytics page showed a sideways scrollbar; its own vertical scrollbar took 5 px of width. It no longer scrolls sideways.

**Tests:** no new tests; 66 Python and 115 JavaScript, all passing.
- **Fresh clone:** the repository was cloned into an empty folder. There, both suites passed (115 of 115 JavaScript tests after building the market data with `python -m forex_replay data`; 3 skip without it, by design). The app then started, downloaded the chart library, and loaded all 82,569 candles in the browser.

**Decisions:**
- The README leads with v2 and keeps v1 as a section; v1's published results are unchanged.
- The CV entry says the app was built by directing an AI coding agent, not "built" alone.
- The release is a git tag plus release notes. There is no GitHub command-line tool on this computer, so the GitHub release page itself is left for Jeevesh to create from the tag (paste `docs/release-notes-v2.0.0.md`).

**Found along the way:**
- The browser asks for `/favicon.ico` although the page sets its own icon; the server logs a harmless 404 for it.
- The scratch folder's path was too long for git on Windows, so the fresh-clone check ran in a short temporary folder, deleted afterwards.

**How to check:** open the repository on GitHub: the README shows the two screenshots and the test table. Under Tags, `v2.0.0` points at this commit. To make the release page, choose "Draft a new release", pick the tag `v2.0.0`, and paste `docs/release-notes-v2.0.0.md`.

### The two weeks in numbers

- 14 days of plan done on 4 Oct 2026, one commit per day (`v2 day 1` to `v2 day 14`).
- 14 design records, one build-log entry per day.
- 66 Python and 115 JavaScript tests, including three recorded comparisons between the JavaScript and Python versions.
- About 6,400 lines of JavaScript in `web/js` and 3,300 lines of Python in `forex_replay` (v1 and v2 together), counted on day 14.

---

## After v2.0.0: Sun 4 Oct 2026 · position tool stop and target, and setting the balance (v2.0.1)

**Asked for (Jeevesh):** "When I am using long and short forecasting tools, I am not able to adjust SL and TP; fix that. Also make me able to change my balance according to my desire."

**What was wrong (found by reproducing it with a real mouse in the in-app browser):** a long/short position is 24 candles wide, and it is usually placed at the newest candle, near the right edge, where the chart leaves only 8 candles of room. Most of the box ran past the edge, under the price scale. Its stop and target handles sat in the middle of the whole box, so they were off screen and could not be grabbed. The labels were centred there too and were cut off.

**Built (Claude):**
- The stop and target handles (and the width handle) now sit in the middle of the part of the box you can see. The labels are kept inside the chart.
- When handles are close together (a small position), the one nearest the mouse is grabbed, not the first in the list.
- Typed levels: selecting a long/short position shows **SL** and **TP** boxes in the bar at the bottom of the chart. Type a price and press Enter. The same rules as dragging apply: a long's stop stays below its entry, its target above. The boxes follow the handles while you drag, and the change can be undone.
- **Set your balance:** click the Balance figure at the top of the trading panel, type any amount, press Enter.
  - Before a replay, that becomes the starting balance.
  - During a replay, the balance becomes exactly that from then on. It is recorded with the backtest, so a resumed run comes back the same.
  - During a challenge it is refused, because the challenge limits are measured from the starting balance.
- The allowed balance is now $1 to $1,000,000,000 (it was $100 to $100,000,000), with cents.
- The "Starting balance" field in Account settings no longer asks for steps of $100.

**Tests:** 5 new JavaScript tests (120 in total; Python stays at 66).
- **Off-screen handles:** a position running off the right edge keeps its stop, target and width handles on screen, and the stop can be grabbed and dragged. With the old layout this test fails.
- **Nearest handle** on a small position.
- **Labels** staying inside the chart.
- **Balance:** setting it before and during a run (to exactly the amount typed), refusing nonsense, a resumed backtest coming back with the same balance, and refusal during a challenge.

In the in-app browser, with the real mouse and keyboard:
- placed a long position at the newest candle; all three handles were on screen
- dragged the stop from 1.15918 to 1.15843: the ratio became 1.14R and the SL box followed
- typed 1.16400 in the TP box and pressed Enter: the target moved, the ratio became 2.18R, and the position stayed selected
- after a reload the labels sat fully inside the chart
- clicked the balance, typed 25000 and pressed Enter: it showed $25,000.00, was saved, and the position tool re-sized to 1.42 lots (1%, $248.50)
- no console errors

**How to check:** pick the long tool and click at the newest candle. Drag the red handle down and the green handle up; or type prices in the SL and TP boxes at the bottom of the chart and press Enter. Click "Balance" at the top of the panel, type an amount, press Enter.

---

## After v2.0.1: Sun 4 Oct 2026 · a position's stop or target collapsing onto the entry (v2.0.2)

**Asked for (Jeevesh):** "When I am using the long forecasting tool and I click on SL, it disappears; same with the short position but with TP."

**What was wrong:** reproduced with the real mouse in the in-app browser, with the magnet on. Nudging a long's stop handle by 4 pixels threw the stop to one point under the entry (1.16061 for an entry of 1.16062). The red zone vanished, the ratio read 200R, and the size note said 100 lots.

The magnet always snapped to the nearest open, high, low or close of the candle under the mouse, however far away it was. A long placed below the candles there has every candle price above its entry. The "nearest" price was then above the entry, and the stop was clamped against the entry. A short's target, below its entry, collapsed the same way. With the magnet off it did not happen, which is why the first check (magnet off) could not reproduce it.

**Built (Claude):**
- The magnet now pulls a point only when a candle price is within 12 pixels of the mouse, like TradingView's weak magnet. Further away, the point stays where the mouse is. This applies to every tool.
- A position's stop or target never takes a magnet price on the wrong side of the entry; the handle then follows the mouse.
- Tooltips, the shortcut list and the magnet hint describe the new behaviour.

**Tests:** 2 new JavaScript tests (122 in total; Python stays at 66).
- **Weak magnet:** it snaps a price 3 points from a candle's high, leaves one 80 points away alone, and still snaps any distance when no limit is given.
- **Position guard:** a long's stop and a short's target refuse a magnet price on the wrong side of the entry, and keep one on the right side.
- One expectation in the second test was first written wrong (a short's target of 110020 against an entry of 110030 is on the right side) and was corrected.

In the in-app browser, with the real mouse and the magnet on:
- **Long:** the same 4-pixel nudge left the stop on the right side, and dragging it further moved it to 1.15886 (19.6 pips, 1.02R).
- **Short:** a 4-pixel nudge on the target moved it to 1.15995, still below the entry of 1.16204. Both zones stayed visible.
- No console errors.

**Decisions:** the strong magnet of [0010](decisions/0010-drawing-styles-magnet-undo-shortcuts.md) is replaced by a weak one (12 pixels), and position levels never cross their entry because of the magnet.

**How to check:** turn the magnet on (the U button). Place a long below some candles and drag its red handle a little: the red zone stays. Do the same with a short's green handle.

---

## After v2.0.2: Sun 4 Oct 2026 · ATR and ADR, and your own Fibonacci levels (v2.0.3)

**Asked for (Jeevesh):** "Add the setting to calculate ADR or ATR or whatever, and give me the control to add more or reduce the number of levels in Fibonacci."

**Built (Claude):**
- **ATR** in the Indicators box: average true range (Wilder) over N candles of the chart's own timeframe, in pips, in a panel under the chart. The panels are kept in order (RSI, then ATR) when one is switched off.
- **ADR** in the Indicators box: average daily range over the last N **completed** broker-server days, in pips, shown in the legend. Today is never part of its own average.
- **ADR levels** (optional): today's low + ADR and today's high − ADR, from the candles revealed so far, as quiet grey dashed lines. They move as the day develops, and are not shown on D1.
- **Fibonacci levels per drawing:** select a Fibonacci, click **Levels**, then:
  - tick or untick levels, change them, remove them with ×, or add your own; extensions are allowed (−0.27 or −0.618 beyond the end of the move, 1.272 or 1.618 beyond its start)
  - pick a preset (standard with OTE, classic 0.236 to 1, with extensions)
  - turn the OTE shading on or off
- **"Save as default"** makes new Fibonacci drawings start with your levels. Levels are saved with the drawing and can be undone. A saved file with odd levels falls back to the standard set.
- **Broker day:** trading days are now identified by their date on the broker clock (`serverDate`), for VWAP, ADR and challenge mode.

**Tests:** 4 new JavaScript tests (126 in total) and 1 new Python test (67 in total).
- **ATR and ADR** must match a plain-Python reference: ADR over 1,500 hourly candles (about two months, across the US clock change), ATR on M5 and hourly candles.
- **Today stays out:** ADR keeps the same value all through a day, however wide that day becomes.
- **Hand checks:** the Python reference gives the right answers on numbers you can check by hand.
- **Step by step:** the step-by-step engine equals the full calculation through a random replay with ATR and ADR switched on.
- **Fibonacci:** custom levels including extensions, the OTE zone switched off, old drawings without levels showing the standard set, and damaged levels cleaned.
- **Checking the tests can fail:** letting today's range into its own ADR made two tests fail; the change was undone.

In the in-app browser:
- **ADR value:** on M15 it was 41.443 pips, equal to the average of the last 14 completed daily candles worked out separately.
- **ATR panel:** RSI and ATR each got a panel; with RSI switched off, ATR moved up and no empty panel was left. ADR levels switched off cleanly and were absent on D1.
- **Fibonacci, through the real mouse handlers:**
  - a new one showed the standard 7 levels, and the Levels button opened the box
  - the extensions preset gave 13 levels; unticking −2 left it out
  - adding 1.272, which was already there, did not double it; 2.618 was added
  - the OTE shading was switched off
  - level 50 was refused with a message
  - "Save as default" made the next Fibonacci start with the same 13 levels
  - undo worked
- **Screenshot:** it showed the extended Fibonacci, the ADR levels, the ATR panel and the legend values.
- No console errors.

**Found along the way:**
- The first JavaScript ADR found one more completed day than Python on the weekend the US clocks changed (8 Mar 2026). The day was identified by its start in UTC, worked out with the clock offset of the moment, so the same broker day got two different starts either side of the change. Real EURUSD data has no candles then (the market is shut), so charts were not affected, but the test data runs through weekends. Days are now identified by their broker-clock date.
- On D1, the legend still listed the ADR levels whose lines were hidden; it no longer does.

**How to check:** Indicators → tick ATR and ADR (and "show today's ADR levels"). Draw a Fibonacci, click it, click Levels, choose "With extensions", add 2.618, press Apply.

---

## After v2.0.3: Sun 4 Oct 2026 · the ADR plan: ADR as a unit of measurement (v2.0.4)

**Asked for (Jeevesh):** "I was talking about using ADR like this", with his table. ADR10 is the average high − low of the last 10 completed daily candles (New York 17:00 close), worked out once before the session. It is a unit of measurement, not a signal. His thresholds are multiples of it:

| | Meaning | × ADR10 |
|---|---|---|
| p | minimum sweep penetration | 0.02 |
| Pmax | maximum sweep penetration (beyond it: a breakout) | 0.30 |
| b | stop / target buffer | 0.02 |
| minStop | skip a trade with a smaller stop | 0.08 |
| Displacement size | 1m · 5m · 15m · H1 | 0.04 · 0.08 · 0.15 · 0.25 |
| FVG minimum | 1m/5m · 15m | 0.01 · 0.02 |
| R:R floor | for structural targets | 1.5 (a ratio) |

**Built (Claude):**
- **An ADR plan card** in the trading panel. It shows ADR10 for today and every threshold in pips, plus which days it was worked out from. It is fixed for the whole day.
- During a replay "today" is the replay's day, and only days the replay has passed are averaged. The app's daily candle already closes at 17:00 New York (decision 0003), so the convention matches.
- **Editable:** every multiplier, every name, the number of ADR days, and the R:R floor. Rows can be added or removed; "Reset" goes back to the table above. The plan is saved in the browser.
- **Order ticket warnings:** a stop smaller than minStop, or reward:risk under the floor, gets a warning under the size line. It never blocks the order.
- `web/js/adrplan.js` holds the plan and the arithmetic; `web/js/adrpanel.js` is the card.

**Tests:** 4 new JavaScript tests (130 in total; Python stays at 67).
- **ADR:** the mean of the 10 completed days before today, equal to averaging the chart's own last 10 completed D1 candles, unchanged through the day, and no number until 10 days have completed.
- **The worked example:** ADR10 of 70 pips gives p 1.4, Pmax 21, b 1.4, minStop 5.6 and 5m displacement 5.6 pips.
- **Warnings and storage:** the order warnings, and a damaged plan from storage made safe.

In the in-app browser:
- **ADR value:** outside a replay ADR10 was 46.0 pips (11 Sep, from the days 28 Aug to 10 Sep), equal to the last 10 completed daily candles worked out separately.
- **Thresholds:** p 0.9, Pmax 13.8 and minStop 3.7 pips.
- **In a replay:** the card showed the replay's day (13 Aug: 51.6 pips) and stayed fixed while the day went on.
- **Ticket warnings:** a 3-pip stop with a 4-pip target showed both warnings; a 12-pip stop with a 30-pip target showed none.
- **Editing:** changing minStop to 0.2 updated it and was saved; Reset brought the table back.
- No console errors.

**Found along the way:** in a first screenshot the names were cut off in the narrow panel ("p · minim…"). Each threshold now takes two lines: the name, then "0.02 × ADR = 0.9 pips". The longest name (Pmax) is still clipped at this panel width; clicking it shows the whole text.

**How to check:** look at "ADR plan" in the trading panel. Start a replay: it shows that day's ADR10 and thresholds. Type a stop smaller than minStop in the ticket: a warning appears under the size.

---

## After v2.0.4: Sun 4 Oct 2026 · an online version, shared by link (v2.0.5)

**Asked for (Jeevesh):** "Push this website through GitHub for free." Then: "Only those who can access its link will be able to use it." Choices made: anyone with the link (not email codes), and the repository stays public.

**What was decided:** GitHub Pages on a free account is public, at a predictable address, so it cannot be "link only". The site goes on **Cloudflare Pages** (free) at a hard-to-guess address that is not written in the repository, and asks search engines not to list it. See [decision 0015](decisions/0015-online-version.md).

**Built (Claude):**
- `web/js/store.js`: one set of calls for backtests, journals and screenshots, with two stores.
  - The desktop app keeps files on disk through its server, exactly as before.
  - The online version keeps backtests in the visitor's browser and builds the analytics journal from them, in the same columns as `trades.csv`.
  - Screenshots are not kept online; their controls are hidden, with a note.
- The backtests panel, the analytics page, the journal box and resume now go through the store instead of calling the server directly.
- `python -m forex_replay site`: builds the static website with the market data, the chart library, `site.json` (which tells the app it is online) and the search-engine opt-out.
- `requirements-site.txt` (pandas and numpy only), for a quicker build on Cloudflare.
- Online, the status bar says "online · backtests are saved in this browser", and the Backtests dialog explains where they are kept.

**Tests:** 4 new JavaScript tests (134 in total) and 1 new Python test (68 in total).
- **Browser store:** saving, listing, opening and deleting; counting newly closed trades; listing journals; a damaged store reading as empty; a full store saying so in plain words.
- **Journal rows:** online rows match what the server writes (broker-clock times, session, weekday, pips, duration), and the analytics page reads them the same way.
- **Where it runs:** the app works out which store to use from `site.json`.
- **The site build:** it copies the app without its tests, adds the opt-out and `site.json`, builds again over an earlier build, and refuses to wipe a folder that is not a build or to build inside `web/`.

In the in-app browser:
- **The website, served by a plain file server with no Python app behind it (as Cloudflare will serve it):**
  - it loaded 82,569 candles
  - a replay with two trades was saved in the browser, listed in Backtests, and resumed ("every trade matches the save") with its note
  - the analytics page showed both trades (+0.50R) with the tag and the note
  - the screenshot controls were hidden
- **The desktop app** still saved a backtest to disk through its server, and did not touch browser storage.

**Found along the way:**
- The first online load crashed at start-up: hiding the screenshot switch replaced its label's text, which deleted the switch itself before it was used. The switch is now hidden and a note added beside it (and a CSS rule that kept showing hidden labels was fixed). It was caught in the test of the website before anything was published.
- Building the website inside the OneDrive folder failed: OneDrive had turned the earlier build's `css` folder into a read-only synced placeholder that could not be deleted. The build now clears read-only flags before deleting. Locally the site was built outside OneDrive; Cloudflare builds on its own machines.

**How to check:** run `python -m forex_replay site --out` with a folder outside OneDrive, then `python -m http.server --directory` that folder, and open it. The status bar says "online", and backtests save in the browser.

---

## Journal day 1: Tue 13 Oct 2026 · strategies, each with its own sessions

**Asked for (Jeevesh):** "I have 10 different strategies in my mind, so I want them stored in sessions: one backtesting session for liquidity sweep, one for Asian sweep, one for dollar reversal." Each with its Excel journal filled automatically, with screenshots, and progress saved so he can leave a strategy, test another and come back, "even when I close my computer and open it after 1 week". He had already written two logger specs and workbooks (NBB and liquidity sweep) in another chat. Asked where he will backtest, he chose **the desktop app** (the workbooks refresh from CSV files beside them).

**Planned:** `docs/plan-strategy-journals.md`, seven days. Day 1 is the strategies themselves; days 2 to 6 build the NBB and sweep loggers exactly to his specs (copied in as `docs/plan-nbb-logger.md` and `docs/plan-sweep-logger.md`, with their decision numbers moved to 0018 and 0019 because 0016 and 0017 were taken); day 7 is a checklist for strategies without a logger.

**Built (Claude):**
- `forex_replay/strategy_folders.py`: lists every strategy folder with its label, logger, sessions, latest session, journal rows and workbooks; creates a strategy or changes its label or logger (`strategy.json`). Named so as not to clash with v1's `forex_replay/strategies/` package.
- Server: `GET /api/strategies`, `PUT /api/strategies/<name>` (JSON only, like the other writes).
- `web/js/strategies.js`: the same folder-name rule as Python, checks, and the list built from saved sessions for the online version. Both stores gained `listStrategies` and `putStrategy`.
- The Backtests dialog became **Strategies**: every strategy (most recently used first) with Resume (its latest session) and New session, a form to add one with its log, and the chosen strategy's sessions below. The toolbar shows the strategy in use; the status bar names it with the session.
- Set up Jeevesh's two strategies with their logs and workbooks: `strategies/nbb/` (NBB Trader playbook, NBB log, `NBB_Backtest_Log.xlsx`) and `strategies/liquidity_sweep/` (Liquidity sweep (Marco), sweep log, `Sweep_Backtest_Log.xlsx`). The workbooks are not committed (git ignores `.xlsx`).

**Tests:** 4 new Python tests (72 in total) and 5 new JavaScript tests (139 in total).
- folder names from labels, the same examples in both languages
- the list: sessions counted per strategy, the newest one to resume, journal rows, workbooks (Excel's `~$` lock files left out), most recently used first, older journals included, empty folders left out
- changing a strategy keeps its sessions and journal; unsafe names, empty or long labels, unknown logs and a damaged `strategy.json` are handled
- the server refuses non-JSON writes and unknown logs
- online, strategies are kept with the sessions in the browser
- the desktop store calls `fetch` as a plain function (failed before the fix with "Illegal invocation", passes after)

In the in-app browser, on the desktop app:
- the dialog listed impulse_candle (24 trades), NBB and Liquidity sweep with their logs and workbooks
- added "Asian sweep" (folder `asian_sweep`), pressed New session, picked a candle, placed a buy; reloaded the page: the session was listed with its open trade
- resumed it, stepped forward, then New session on NBB: the Asian sweep session was saved first, the NBB session started, a sell filled and its automatic screenshot was written to `strategies/nbb/screenshots/`
- Resume on Asian sweep brought it back at 02:40 IST with the buy open: "1 action(s) repeated; every trade matches the save"
- the test sessions were then deleted from disk

**Found along the way:**
- Automatic and manual screenshots had been failing since v2.0.5 with "Failed to execute 'fetch' on 'Window': Illegal invocation", and the save when a tab closes was failing silently for the same reason. Cause and fix in [decision 0017](decisions/0017-strategies.md). Every other save worked, so no session was lost, but no screenshot has been written since 4 Oct.
- Disabled Resume buttons looked the same as enabled ones; they are now dimmed.

**How to check:** start the app, press **Strategies** in the toolbar. Add a strategy, press New session, pick a candle and place a trade. Then New session on another strategy, and Resume on the first: it opens where you left it. Close the app, open it again: the Strategies list still has both.

---

## Journal days 2 to 4: Tue 13 Oct 2026 · the NBB log

**Asked for (Jeevesh):** "I want to automatically measure for all of my trades... start day 2 and build until day 4 is complete." The contract is his spec, `docs/plan-nbb-logger.md`, and his workbook `NBB_Backtest_Log.xlsx`.

**Built (Claude):**
- **Day 2, groundwork and pre-session fields.**
  - `forex_replay/loglib.py`, shared with the sweep logger: New York and server clocks, M5 candles read once from the app's own data files, 15m/H4/D1/weekly candles built from a cut of them, Wilder ATR as in the browser, swings, and CSV files rewritten safely and keyed by session.
  - In `forex_replay/nbb.py`: ADR(5), daily and weekly structure, bias, Asian range, the 00:00 open, PDH/PDL/PWH/PWL, the PD arrays (FVG, order block and breaker on D1 and H4) and the nearest one, and `nbb_days.csv`.
  - A save of a strategy with `"logger": "nbb"` writes the log. A logger error is reported and never blocks the save. Added `python -m forex_replay nbb <strategy>` to rebuild.
- **Day 3, setup fields.** H2, H1, L1, the displacement candle with its size against ATR and its body, the rule Fibonacci walk (moved by lower lows, fixed by a close above the previous high, final at the first 0.62 touch in a killzone), opposite arrays in the way, your entry and stop on the rule Fibonacci, and your own Fibonacci drawing.
- **Day 4, after the setup.**
  - PENDING until 16:00 New York has been replayed.
  - The 0.62 fill time, deepest levels in the killzone and in total, resolution, the level at 16:00, break-even, target momentum, and the Phase 2 simulation.
  - Finished rows are reused on later saves, so saving every 1.5 seconds stays quick.
  - The status bar says "NBB log: N trade(s), N day(s)" after each save.
- Buys are measured on mirrored candles, so the rules exist once. Every judgment call where the spec left room is listed in [decision 0018](decisions/0018-nbb-logger.md).

**Tests:** 14 new Python tests (86 in total); JavaScript unchanged at 139. They run on a hand-built day (`tests/nbb_day.py`) whose every expected number is worked out in its comments.
- every field of a built sell setup, down to Phase 2 = 2.95R (half at 0.0: 0.82R; the runner to H2 minus ADR: 2.13R)
- the same day upside down gives the buy mirror, field by field
- no look-ahead: deleting every candle after the order, with price running above H2 later, changes no PRE or SETUP field; a replay stopped at 12:00 gives PENDING and blank POST fields
- a weak displacement is still logged; no H1 gives NO_SETUP
- one candle through both ends resolves as the stop
- a lower low after the leg was fixed moves the 0.0
- saving twice gives identical files; PENDING turns COMPLETE; another session's rows are kept
- reusing finished rows gives byte-for-byte the files a full recompute gives
- the headers are the spec's column lists, read from the spec file
- day rows from Monday 00:00 to Wednesday 12:00 are Monday, Tuesday and Wednesday
- the structure rule; Wilder ATR; the save hook (and that a logger failure keeps the save); the rebuild command

I broke four rules on purpose, one at a time:
- reading past the order
- checking the target before the stop
- not waiting for 16:00
- never moving the leg after it is fixed

Each made a test fail. The first one at first did not: the setup code guards against reading past the order in two places. I added a price spike after the order to the test, and removing both guards then failed it.

**In the in-app browser:**
- Started an NBB session on 11 Mar 2026 from the Strategies dialog, sold at market at 07:30 New York, and replayed past 16:00.
- The status bar said "NBB log: 1 trade(s), 0 day(s)". There were no day rows because the session started after that day's 00:00.
- `strategies/nbb/nbb_log.csv` had every column filled, for example:
  - H2 1.16456 at 03:15, H1 1.16410, L1 1.16276
  - displacement at 03:30, 2.36 × ATR
  - resolution TARGET at 11:00
- The test session was deleted afterwards.

**Checked with the workbook:** 80 made-up trades on real candles were logged and pasted into a copy of `NBB_Backtest_Log.xlsx` in Excel. Every sheet recalculated with no error cells, and every Stats section filled. Details in [decision 0018](decisions/0018-nbb-logger.md).

**Found along the way:**
- **Speed.** The first version spent most of its time looking up New York daylight saving for every hour of history. Caching it took a day's pre-session fields from 0.08 to 0.03 seconds.
- **Saves were too slow.** A save recomputed every trade, which would have slowed saves to seconds in long sessions. Finished rows are now reused.
- **A leftover test session came back.** After journal day 1, the in-app browser still had the test Asian sweep session open, and saved it again when the app's server restarted. That is the app keeping work safe, as designed. It was test data, so it was deleted.

**How to check:**
1. Start the app and open **Strategies**. Press **New session** on **NBB Trader playbook** and replay a morning: draw your Fibonacci, place the 0.62 limit with the stop at H2, and let it close. Carry on past 16:00 New York.
2. Open `strategies/nbb/nbb_log.csv`. `h2_price`, `fib_0` and `user_fib_*` should match your chart, and `entry_fib_level` should be about 0.62.
3. In `strategies/nbb/NBB_Backtest_Log.xlsx`, do the one-time setup on its Start here sheet, then Data > Refresh All.

---

## Journal days 5 to 7: Tue 13 Oct 2026 · the sweep log, checklists, and sharing the features (v2.1.0)

**Asked for (Jeevesh):** "start day 5 and build until day 7 is complete, and I want to add this as a feature in github, so that my friend can use it too, but not with same strategies... he should only have access to features, not the strategy excel file, as he may mistakenly enter into my session and update the wrong trades."

**Built (Claude):**
- **Days 5 and 6, the sweep log** (`forex_replay/sweep.py`, to `docs/plan-sweep-logger.md`):
  - **The 08:00 map:** PDH/PDL, overnight high and low, 30m swings untaken and moved away at least 0.5 × ATR within 5 weekdays, and equal levels; the rulebook map at 1.0 × ATR and 2 days.
  - **The sweep before the entry:** break, close back, extreme, closes beyond; the rule entry and stop; the six nearest opposite levels; whether the big move had already happened.
  - **After the setup:** PENDING until 16:00 is replayed; stop hit, best move before the stop, the 16:00 result, and the Phase 2 simulation.
  - **Counts:** trade of the day and attempt at the same level, and `sweep_days.csv` with the sweeps in the 08:00 to 11:00 window.
  - **Shared parts** (the trade columns, mirroring for buys, reading earlier rows) moved into `loglib.py`; the NBB output is unchanged, checked by its 14 exact-value tests.
  - **Rebuild command:** `python -m forex_replay sweep <strategy>`.
- **Day 7, checklists:**
  - Your own questions per strategy (Yes/No, a choice, or a number), edited from **Checklist** in the Strategies dialog and answered in the journal box.
  - The answers are saved with the trade's note, and written to `checklist_log.csv`, one column per question.
- **Sharing:**
  - `strategies/` is ignored by git except its README. The personal files that were in the repository (`impulse_candle`, and the NBB and sweep `strategy.json`) were untracked; they are still on Jeevesh's computer.
  - The README has the steps for a friend to use the app for their own strategies.
  - See [decision 0020](decisions/0020-checklists-and-sharing.md).
- **Release v2.1.0.**

**Tests:** 18 new Python tests (104 in total) and 2 new JavaScript tests (141 in total).
- **The sweep:** a hand-built day with every number worked out in `tests/sweep_day.py`:
  - every field of a sell, down to Phase 2 = 2.08R; its buy mirror; no look-ahead (a spike through ONH after the entry changes nothing measured before it); PENDING before 16:00
  - a run of 3 closes is still logged; a candle through the stop and the target is the stop, and its low is not counted in the best move
  - the map rules (a swing taken before 08:00 is off the map, two close swings are one EQ level, a swing at the overnight high is dropped, a swing that moved away 0.74 × ATR is on the app's map but not the rulebook's); ONH outranks a swing when both are swept
  - saving twice is identical; reused rows give the same files as a full recompute; trade-of-day and level-attempt counts
  - the headers; day rows; only the strategy's own log runs; rebuild; weekday ages
- **Checklists:** questions cleaned the same way in both languages; answers kept and written as the browser keeps them; one column per question; a renamed question keeps its old column; no checklist, no file.
- **File locks:** a file held by another program is retried, then explained.

I broke four sweep rules on purpose, one at a time:
- reading past the entry
- checking the target before the stop
- not waiting for 16:00
- keeping taken swings on the map

Each made a test fail.

**In the in-app browser:**
- Gave Liquidity sweep a checklist of two questions through the real editor ("Was it the first sweep of the day?" Yes/No; "Entry trigger": Close back inside, Engulfing, FVG).
- Started a session on 11 Mar 2026, sold at 08:40 New York, and answered both questions in the journal box.
- Restarted the server, resumed: the answers were still there. Replayed past 16:00.
- The status bar said "SWEEP log: 1 trade(s), 1 day(s) · checklist: 1 trade(s)":
  - `checklist_log.csv` had Yes and Engulfing under the two questions.
  - `sweep_log.csv` had the trade (NO_SETUP: the sell did not follow a sweep above).
  - `sweep_days.csv` counted 2 sweeps in the window.
- The test session and checklist were removed afterwards.

**Checked with the workbook:** 80 made-up trades on real candles were logged and pasted into a copy of `Sweep_Backtest_Log.xlsx` in Excel. There were no error cells and every Stats section filled. "Days with at least one sweep" (30) matched the logger's own count. Details in [decision 0019](decisions/0019-sweep-logger.md).

**Found along the way:**
- **The app would not start.** The new checklist code in the journal box used a helper before it was defined. No test covers that panel; the browser check caught it at once.
- **Checklist answers saved but did not show.** The journal box skipped redrawing while anything inside it had focus, which was meant to protect a number being typed. A clicked Yes button kept focus, so it never lit up. It now holds back only while a number box has focus.
- **"Access is denied" writing `sweep_log.csv`.** OneDrive was uploading the file a moment after it was created, and Windows will not replace a file another program holds. This would have happened in real use, and with Excel holding the CSV too. Log files are now moved into place with retries, and the status bar explains if one stays locked.
- **My first Excel check of the sweep workbook showed all zeros.** That was my check, not the logger: I cut the checking script's output short, which stopped it before it saved the copy. Rerun properly, it filled.
- **Two old test sessions came back.** The built-in browser kept pages from earlier checks open, and they saved their sessions again when the server restarted: the NBB one from days 2 to 4, and the Asian sweep one from day 1. That is the app protecting unsaved work, as designed; they were test data and were deleted. Browser checks now end by closing the tab with the server stopped, which CLAUDE.md now says.

**How to check:**
1. **The sweep log:** open **Strategies**, press **New session** on Liquidity sweep, replay a New York morning, and take a sweep trade at the close back with the stop beyond the sweep. Replay past 16:00, then open `strategies/liquidity_sweep/sweep_log.csv`: `level_type` and `level_price` should be the level you traded, and `stop_diff_pips` about 0.
2. **A checklist:** press **Checklist** beside any strategy, add a question, and save. Pick a trade: the question is in the journal box. After a save, `checklist_log.csv` has your answer.
3. **Sharing:** on GitHub the `strategies` folder shows only its README.

---

## After v2.1.0: Wed 14 Oct 2026 · GBPUSD and USDJPY (v2.2.0)

**Asked for (Jeevesh):** "Add GBP/USD and USD/JPY data too", with 1-minute candles for all three; then "add those data in the app". TradingView was discussed and set aside (its terms forbid scraping, its history is short, and it has no spread). MT5 it was.

**Getting the data:**
- The Five Percent Online terminal was open but not logged in: its journal said "authorization ... failed (Invalid account)". Jeevesh logged in to a FundedNext demo account.
- I read the candles with MetaQuotes' `MetaTrader5` Python package, installed with his permission (48 KB, from PyPI, read-only use).
- FundedNext's EURUSD matched the existing Five Percent Online file to a median 0.1 pip with no time shift (6.5 pips or more with a one-hour shift), so the server clocks agree.
- The M5 files cover 31 Jul 2025 to 14 Oct 2026. The M1 files stopped at 99,999 candles (8 Jul 2026), MT5's "Max bars in chart" limit.

**Built (Claude):**
- The data pipeline builds every pair with an M5 export (`SYMBOLS`: EURUSD, GBPUSD, and USDJPY with 3 digits) and writes `web/data/symbols.json`, at app start, in `python -m forex_replay data` and in the website build.
- A pair picker in the toolbar. Switching saves the session on screen and reloads the app on the other pair. Resume on another pair's session opens that pair first.
- USDJPY money converted to dollars at each price: size at the entry, closed parts at their exit prices, open trades at the price now. Pips come from the data (`pip_points`), so the chart's ATR and ADR in pips are right on USDJPY too.
- Leftover "EURUSD" labels on the page now show the pair.
- See [decision 0021](decisions/0021-more-pairs.md).

**Tests:** 1 new Python test (105 in total) and 3 new JavaScript tests (144 in total).
- every pair with an export is built with its own digits (147.250 stored as 147250 exactly) and listed; M1 files are left alone; an unchanged pair is not rebuilt
- a point is worth $1 a lot on pairs quoted in dollars and 100 yen in dollars on USDJPY; a pair without the dollar is refused
- USDJPY size from risk, profit converted at the exit price, partial closes each at their own price, open trades at the price now; never priced without a price
- EURUSD money is unchanged

**Built data:**
- GBPUSD: 89,584 M5 candles, 0 bad, 55 short gaps
- USDJPY: 89,552 M5 candles, 0 bad, 59 short gaps
- EURUSD unchanged: 82,569 candles, 229 short gaps

**In the in-app browser:**
- The picker listed the three pairs. USDJPY loaded with 3-decimal prices.
- A 10-pip stop with 1% risk sized to 1.58 lots risking $99.82.
- The trade hit its target 201 points up for +$194.07, the same cent as worked by hand from the saved file. `trades.csv` showed USDJPY, 10.0 pips risk, 20.1 pips profit.
- Switched to EURUSD, pressed Resume on the USDJPY session: the app reopened on USDJPY with every trade matching.
- GBPUSD loaded.
- The test strategy was deleted after leaving the replay and closing the tab.

**Not done:**
- The new data files are not committed (Jeevesh's call: broker data in a public repository).
- M1 is not used yet.

---

## After v2.2.0: Wed 14 Oct 2026 · the replay runs on 1-minute candles (v2.3.0)

**Asked for (Jeevesh):** "make the app use 1-minute candles", after MT5's max bars was set to Unlimited and the full M1 history was read (about 446,000 candles a pair).

**Checked first:**
- M5 built from FundedNext's GBPUSD minutes matched FundedNext's own GBPUSD M5 on 100% of candles.
- For EURUSD, the same comparison against the old Five Percent Online M5 file matched on only 0.25%: same clock, different broker prices. So all three pairs now come from FundedNext.
- There were no saved sessions to convert.

**Built (Claude):**
- **Data:**
  - The pipeline reads only M1 exports, plain or compressed (`.csv.gz`), into `web/data/<pair>/M1`.
  - The three M1 files are kept compressed in git (about 5 MB each).
  - Built: EURUSD 445,308, GBPUSD 445,279, USDJPY 444,818 minutes, 0 bad candles, fewer than 1% of minutes missing (quiet minutes).
- **The replay:**
  - An M1 button; the clock steps one minute; every timeframe is built from the minutes; fills happen on the minutes.
  - Replay speeds up to 300 minutes a second.
  - Sessions record `barSeconds`, and Resume refuses a session replayed on another candle size.
- **The logs:**
  - They measure M5 built from the minutes, counting only 5-minute candles that had closed at the moment in question (`loglib.closed_cut`).
  - The entry's spread comes from its exact minute.
- **The chart:**
  - It holds a window of candles (3,000, at most 6,000) that moves as you scroll or jump, instead of all 445,000.
  - Indicators are still worked out on every candle.
- See [decision 0022](decisions/0022-one-minute-candles.md).

**Tests:** 5 new Python tests (110 in total); JavaScript at 144. The JavaScript real-data test still found the browser's H4 and D1 candles, now built from the minutes, equal to pandas.
- M5 built from minutes equals the original candles
- the closed-candle rule, at 08:37 and 08:39
- a minute session logs exactly what the 5-minute one did when the times line up (NBB and sweep, trades and days)
- an entry at 08:38 does not see a sweep confirmed on the candle closing at 08:40, one at 08:40 does, and deleting later minutes changes nothing measured before
- the entry spread from the fill minute
- letting the logs see the forming candle on purpose made 2 tests fail

**In the in-app browser (GBPUSD, 445,279 minutes):**
- The app loaded in about 4 to 7 seconds, with M1 in the timeframe bar.
- **First version, too slow:** switching timeframe took 2 to 5 seconds, and a replay step took 114 ms.
- **Finding the cause:**
  - My own code took nearly nothing; the time was inside the chart library's `update`.
  - A bare chart with the same candles and the same options updated in 0.7 ms, and a brand-new chart built with the app's own code in 0.5 ms.
  - The difference was the mouse: with it over the chart, the library works out the crosshair again across every candle it holds. That costs about 1 ms per 1,000 candles: 96 ms at 89,000.
- **After the window:** switching timeframe 0.2 to 0.6 s, jumping to Aug 2025 0.76 s, back to the newest candles 0.43 s, one step with the mouse over the chart 9 ms.
- **A trade:** placed 08:38 New York, filled on the 08:39 minute; the session saved with `barSeconds: 60`. No console errors.
- The test session was deleted after leaving the replay and closing the tab.

**Found along the way:**
- The mouse-over-chart cost was already there with M5: about 90 ms a step at 83,000 candles. The day-13 figure of about 3 ms a step was measured with the mouse elsewhere.
- **The first window was still too big.** It ran from a jump back to the newest candle (430,000 candles, 4 seconds). It now has limits on both sides.
- OneDrive held the old `web/data/<pair>/M5` folder, so deleting it failed. The build now removes the files and leaves an empty folder if it must.

**How to check:**
1. Start the app and press **M1**.
2. Start a replay, then press Shift + → to step a minute at a time, or Space to play.
3. Jump to an old date with **Go to**, scroll left and right, then press **Latest**.

---

## After v2.3.0: Tue 20 Oct 2026 · offline check, profit by day and month, drawdown in dollars (v2.3.1)

**Asked for (Jeevesh):** backtest on a train with no internet, and know whether he can start a session, trade, and see trades, P&L, profit by day and month, drawdown and the rest per strategy and session; build whatever is missing.

**What was already there:** offline use, new sessions and trading, and the analytics page per strategy (Journal menu) and per session (Run filter), with trades, win rate, expectancy, total R and dollars, profit factor, drawdown in R, streaks, worst day, an equity curve, and breakdowns by market session, weekday, side, exit and tag. **Missing:** profit by day, profit by month, and drawdown in dollars.

**Built (Claude):**
- In `forex_replay/stats.py`, held to the browser by `stats_golden.json` (whose random journals now have dollar amounts):
  - `period_table` (trades, win rate, total R, net $ per day or month, by the day the trade closed, newest first)
  - `max_drawdown_usd`
- `web/js/analytics.js`: `periodTable` and `maxDrawdownMoney`, the same rules.
- The analytics page: "By month" and "By day" tables (each says how many periods were up), and the dollar drawdown beside the R drawdown.
- See [decision 0023](decisions/0023-profit-by-period-and-offline.md).

**Tests:** 1 new Python test (111 in total) and 1 new JavaScript test (145 in total).
- by day, by month and the dollar drawdown worked by hand: a day with +$196 and -$104 is +$92; a row without dollars counts in trades and R only; dollars going 0, 196, 92, -12, 134 have a largest fall of $208
- every day, month and dollar drawdown of the 40 random journals matches stats.py

**In the in-app browser:**
- Made a strategy and a session on EURUSD minutes and took 5 trades over four days.
- The analytics page for that strategy showed:
  - 5 trades, +0.97R, +$72.05
  - max drawdown 1.02R / -$106.00
  - May 2026: 5 trades, +$72.05
  - by day: -$106.00, +$192.08, +$90.00, -$104.03, which add up to +$72.05
- The session appeared in the Run filter.
- **Offline:** every request of the session went to `localhost`, and no `https://` request was made. The page, stylesheet, chart library (`vendor/`), code and data are all files on this computer.
- The test session was deleted after leaving the replay and closing the tab.

**How to check:**
1. Switch off Wi-Fi and start the app.
2. Open **Strategies**, press **New session**, and trade.
3. Open **Analytics**, pick the strategy in **Journal** and the session in the run menu: the totals, the drawdown in R and $, **By month** and **By day** are there.

---

## Same day: the dollar figures other replay tools show (v2.3.2)

**Asked for (Jeevesh):** why start the app online before a trip, and whether he can close the laptop and come back hours later; and "every basic data like P&L etc. for that session which are normally given in other FX replays", added if missing.

**Answered:**
- Starting online first is not needed on his computer. The chart library is already in `web/vendor/`, and data builds from `data/` on the computer. Only a brand-new copy needs the internet once, for the chart library.
- Closing the lid (sleep) keeps everything open. A full shutdown is fine too: sessions save a moment after every change, and Resume brings them back.

**Missing, compared with what replay tools usually show:** gross profit and loss, average and largest win and loss in dollars, profit factor in dollars, best day, long vs short in dollars, starting and ending balance, return %, drawdown % of the balance, an equity curve in dollars, and average planned reward:risk.

**Built (Claude):**
- `stats.py` `money_stats` and a net-dollar column on `breakdown`, held to `analytics.js` by `stats_golden.json`.
- Sessions record their starting balance.
- A Money row of tiles on the analytics page, a Net $ column on every breakdown, and an R / $ switch on the equity curve.
- See [decision 0023](decisions/0023-profit-by-period-and-offline.md).

**Tests:** 1 new Python test (112 in total) and 1 new JavaScript test (146 in total).
- **Worked by hand:** a breakeven trade that paid $4 commission is a dollar loss; the balance 10,000 → 10,196 → … → 10,130 gives return 1.3% and drawdown 212 / 10,196 = 2.08%.
- **Browser against Python:** every dollar figure and every breakdown's net dollars match on the 40 random journals.
- The regenerated comparison file happened to lose its empty journal, which the coverage test caught; journal 0 is now always empty.

**In the in-app browser:** a session with 6 closed trades on EURUSD minutes.
- The Money tiles read: gross +$376.30 / −$406.60, profit factor 0.93, average +$188.15 / −$101.65, largest +$189.15 (+2.01R) / −$103.00 (−1.01R), best day +$189.15, worst day −$204.92, balance $10,000.00 → $9,969.70, return −0.30%, drawdown 4.07%.
- By side: BUY +$173.50, SELL −$203.80. The equity curve in dollars ended at −$30.30.
- Python's `money_stats`, run on the saved journal file, gave the same numbers.
- No console errors. The test session was deleted after leaving the replay and closing the tab.

**How to check:** open **Analytics**, pick a strategy, and pick one session in the run menu. Then look at the **Money** tiles, the **Net $** columns, and press **$** above the equity curve.

---

## Same day: longer H1, H4 and D1 history, and USDCAD and AUDUSD (v2.4.0)

**Asked for (Jeevesh):** as much higher-timeframe data as possible for the three pairs, up to 4 years of daily candles, and two more of the most liquid pairs.

**Chosen:** USDCAD and AUDUSD. After EURUSD, USDJPY and GBPUSD come USDCNY, USDCAD and AUDUSD; USDCNY is not offered by FundedNext or most brokers.

**What MT5 had:** asked repeatedly, FundedNext's server gave H1, H4 and D1 history from 1 Jan 2024 for EURUSD, GBPUSD, USDJPY and USDCAD, and much further for AUDUSD (D1 back to 1993), capped here at 4 years (20 Oct 2022).

**Checked before building:** where MT5's own H1, H4 and D1 candles overlap the minutes, they equal the candles built from the minutes: 100% of 7,224 H1, 1,806 H4 and 301 D1 candles each for EURUSD, USDJPY and AUDUSD.

**Built (Claude):**
- **Data:**
  - Exported H1, H4 and D1 for five pairs, and M1 for USDCAD and AUDUSD; 17 compressed files, about 11 MB.
  - The pipeline writes each pair's older candles (those closed before its first minute, at most 4 years back) to `<pair>/<tf>/history.bin` and lists them in the manifest. A newer history export counts as new data.
- **The app:** `TimeframeView` puts the history in front of the candles built from the minutes (it never changes and is never forming), and loads it per pair. A click on a history candle to start a replay says where the minutes begin.
- **The pairs:** USDCAD and AUDUSD added. USDCAD money is converted from Canadian dollars at each price, as USDJPY's is from yen.
- See [decision 0024](decisions/0024-longer-history-and-two-more-pairs.md).

**Tests:** 1 new Python test (113 in total) and 1 new JavaScript test (147 in total), plus new cases in an existing one.
- the history step keeps a day that closed before the first minute, and drops one more than 4 years old and one overlapping the minutes
- the joined view: history first; an overlapping history hour replaced by the one built from minutes; only the forming hour changes as the replay moves; before any minute, the history alone with nothing forming
- AUDUSD priced like EURUSD; USDCAD at 1.37000 = $0.73 a point per lot

**Built data:**
- USDCAD 450,512 and AUDUSD 450,830 minutes from 1 Aug 2025
- history H1 9,836 / H4 2,467 / D1 412 candles for four pairs, and H1 17,218 / H4 4,328 / D1 723 for AUDUSD

**In the in-app browser:**
- The pair menu listed five pairs.
- AUDUSD's D1 chart showed Nov 2022 to Jan 2023 after a jump (switching to D1: 263 ms).
- Clicking a 2022 daily candle to start a replay gave "A replay can start from Fri 01 Aug 2025, 05:30 IST, where the 1-minute candles begin."
- USDCAD: a 10-pip stop at 1.3669 with 1% risk sized to 1.36 lots risking $99.49, matching the hand calculation.
- No console errors. The test strategy was deleted after leaving the replay and closing the tab.

**How to check:** pick AUDUSD, press **D1**, and scroll left to October 2022. On EURUSD, D1 goes back to January 2024.

---

## 20 Oct 2026: replay on 1-hour candles for swing strategies (v2.4.1)

**Asked for (Jeevesh):** replay on the higher timeframes for swing strategies, without the lower-timeframe data; "test and commit, no need for automatic log".

**Built (Claude):**
- A **Candles** menu beside the pair: 1-minute (from 1 Aug 2025) or 1-hour (swing). The 1-hour mode steps through the older H1 history and on through hours built from the minutes. H4 and D1 are built from those hours, and fills are resolved on hourly candles.
- Timeframes finer than an hour are switched off in that mode. Sessions remember their candles, so Resume opens the right mode and pair.
- Fix: after a resume on another pair, the address tidy-up used the page's own `history` variable (the older candles) instead of the browser's.
- See [decision 0025](decisions/0025-replay-on-hourly-candles.md) (written on 25 Oct with the gold entry; it was missing from that commit).

**Tests:** 1 new JavaScript test (148 in total): hours built from minutes after the H1 history, with no overlap and nothing from the future.

**Found along the way:** the NBB and sweep logs measure 5-minute candles, so 1-hour sessions belong in strategies without an automatic log.

**How to check:** pick **1-hour (swing)** in the Candles menu, start a replay on H4 in 2024, and trade it.

---

## 25 Oct 2026: gold (XAUUSD) (v2.5.0)

**Asked for (Jeevesh):** add XAUUSD. He exported M1, H1, H4 and D1 from MT5 to Downloads.

**Built (Claude):**
- **Data:** `data/XAUUSD_M1_mt5_2025-07_2026-10.csv.gz`, 435,592 minutes, 31 Jul 2025 to 22 Oct 2026.
- **Lot size per symbol:** `SymbolSpec.contract_size` (100,000 for pairs, 100 ounces for gold) goes into the manifest, and `pointValueFor` uses it. On gold a $0.01 point is $1 a lot; a pip is taken as $0.10.
- **Daily files:** the MT5 reader accepts exports without a time column (D1 has none), each day opening at server midnight.
- See [decision 0026](decisions/0026-gold.md).

**Not added:** the gold H1, H4 and D1 exports start on 27 Oct 2025, after the minutes begin, so they give no older history; gold has no 1-hour swing mode yet.

**Tests:** 1 new Python test (114 in total) and 1 new JavaScript test (149 in total).
- a daily file without a time column; gold's digits, pip and lot size; EURUSD still 100,000
- 1% of $10,000 with a $10 (1,000-point) stop on gold sizes to 0.10 lots risking $100; with the currency lot size it would refuse the trade

**Found along the way:** 248 of the 251 gold gaps of 30 minutes to 6 hours end at 18:00 New York, mostly 61 minutes long: gold's daily break. So the server clock conversion (New York + 7) is right for gold too.

**In the in-app browser:** the pair menu lists six pairs. XAUUSD loads 4,35,592 M1 candles (1 Aug 2025 05:30 to 23 Oct 2026 02:29 IST), and the M15 chart draws around $4,024. The ADR plan reads ADR10 596.5 pips ($59.65 a day). No trade was placed in the browser: the selected strategy was Jeevesh's own, and a replay would have saved a session into it. Sizing is checked by the unit test only.

**How to check:** pick **XAUUSD**, start a replay, and set a stop $10 away with 1% risk on $10,000. The size should read 0.10 lots.

**Merged on push:** GitHub held Yuvraj Sharma's pull request #1 (an account balance graph and a P&L calendar on the analytics page, with 2 JavaScript tests), merged by Jeevesh on 22 Oct. It touched none of the gold files. After the merge: 114 Python and 151 JavaScript tests, all passing. The PR's features were not checked in the browser this time.

---

## 28 Oct 2026: five SMAs and five EMAs at once (v2.6.0)

**Asked for (Jeevesh):** several EMAs and SMAs on the chart with different periods, for an EMA/SMA crossover strategy.

**Built (Claude):**
- **Indicators dialog:** a "Moving averages" table with SMA 1–5 and EMA 1–5. Each line has a tick box, a period and a colour picker. The defaults are SMA 10/20/50/100/200 and EMA 9/21/50/100/200, all off.
- **Settings:** `cleanIndicators` keeps a list of five per kind. A single SMA or EMA saved before this change becomes line 1, and a colour must be a `#rrggbb` value.
- **Lines and legend:** each line carries its own colour to the chart, the legend and the price axis.
- **Step-by-step engine:** one array per line. The SMA uses a running sum, so five lines up to SMA 200 stay quick on minute charts.
- See [decision 0027](decisions/0027-several-moving-averages.md).

**Tests:** 1 new JavaScript test (152 in total), and 2 existing ones changed.
- several lines at once give the same values as one alone; lines appear in order (SMAs, then EMAs); bad colours are refused
- an old one-line setting becomes line 1
- the step-by-step engine equals the full calculation through a random replay on M5, M15 and H1, now with five moving averages on
- Python unchanged: 114.

**In the in-app browser:**
- An old-style saved setting (SMA 30, EMA 50) loaded as SMA 1 = 30 and EMA 1 = 50, both on.
- Through the dialog: EMA 9, EMA 21 (colour set to white), SMA 50 and SMA 200 on. All four drew on EURUSD M15, each labelled on the price axis in its colour, with values in the legend. They were still there after a reload.
- All ten lines on the 1-minute chart (445,308 candles): working them out took 165 ms, once, when the setting changed.
- Fixed on sight: "Period" in the lower table had started wrapping onto its own line.
- No console errors other than the usual `site.json` 404 (the page checking whether it is the website). The test settings were removed from the browser pane afterwards.

**Not checked:** a replay running with many lines on; only the full calculation was timed.

**How to check:** press **Indicators** and tick EMA 1 (9) and EMA 2 (21). Start a replay on M15 and watch the two lines cross.


---

## 4 Nov 2026: jump to setup time (v2.7.0)

**Asked for (Jeevesh):** from `JUMP_TO_SETUP_BRIEF.md`: one key that takes the replay straight to a strategy's setup moment and pauses there, with no overshooting at 300x. Each strategy needs a setting for it, and there should be quick jumps to the next Tokyo, London and New York open.

**Built (Claude):**
- **`jump` in `strategy.json`:** a session's start or end from either preset, or a time of day in a zone, plus an offset. It is checked the same way in `web/js/jump.js` and `forex_replay/strategy_folders.py`, and a damaged value reads as none. It is edited with the **Jump** button in the Strategies dialog.
- **The jump:** `ReplayClock.jumpTo` reveals every base candle one at a time and can stop after any of them.
  - **Keys:** **J** or **⇥ Setup** jumps to the strategy's time; **1**, **2** and **3** to the Tokyo, London and New York opens.
  - **Limits:** it only moves forward, only from the live edge, and skips weekends.
  - **Early stop:** it stops where an open trade or order fills or closes, or a challenge ends, and the hint bar says why.
- See [decision 0028](decisions/0028-jump-to-setup-time.md) and `docs/release-notes-v2.7.0.md`.

**Tests:** 1 new Python test (115 in total) and 10 new JavaScript tests (162 in total).
- the next target across the US and UK clock changes (8 Mar and 1 Nov in the US, 29 Mar and 25 Oct in the UK), a weekend, a target already passed, an offset and a short gap
- an open trade's stop hit mid-jump: the jump stops on that candle, with the same trade as playing minute by minute
- 30 random sessions with jumps rebuild exactly
- the setting checked in Python and in JavaScript
- **Broken on purpose, to check the tests catch it:**
  - no weekend skip: 2 tests failed
  - no early stop: 1 failed
  - UTC instead of the city clock: 2 failed
  - Python accepting any session: 1 failed

  All pass again after restoring.

**Found along the way:** the broker's `exitTime` is a candle index, not a clock time.

**In the in-app browser** (built and checked on the backtester branch first, with a test strategy deleted afterwards and the server stopped first):
- **Jumps:**
  - "Asia end" landed at 14:30 IST (18:00 Tokyo) and paused. J again: the next day. Friday 13 Mar went to Monday 16 Mar.
  - With a buy open, J stopped at 14:31 ("trade #1 filled") and at 14:57 ("trade #1 closed", +1.00R, +$95.00).
- **Saving:** leaving, reloading and resuming gave the same time, trade and balance ($10,095.00).
- **The New York KZ start**, set in the Jump editor and saved to `strategy.json`, landed at 17:30 IST until Fri 6 Mar and at 16:30 IST from Mon 9 Mar.
- **The opens:** 1, 2 and 3 landed at 05:30 (Tokyo), 13:30 (London, before the UK change) and 17:30 IST (New York).
- **Looking back at history:** the buttons were disabled with a tooltip, and End brought them back.

**Not checked:** November in the app. The data ends on 14 Oct; the tests cover it.

**How to check:** in Strategies, press **Jump: none** on a strategy and choose "Asia end". Start a replay and press J.


---

## 4 Nov 2026: Bollinger Bands (v2.8.0)

**Asked for (Jeevesh):** add the Bollinger Bands indicator.

**Built (Claude):**
- **`bollinger()` in `indicators.js`:** an SMA basis with bands at ± k population standard deviations of the same closes, TradingView's definition.
  - **Settings:** period (default 20) and standard deviations (default 2, from 0.1 to 10).
  - **In the Indicators dialog:** a Bollinger row, under Others.
  - **On the chart:** three lines (teal bands, an orange basis), each named on the price axis and in the legend.
- **Replays:** the step-by-step engine shares the one-candle function, so a replay step recomputes only what changed.
- **Python reference:** `indicator_golden.py` writes the bands for 20 / 2 and 10 / 1.5. The fixture was regenerated; its candles and its 18 existing series came out identical.
- See [decision 0029](decisions/0029-bollinger-bands.md).

**Tests:** 2 new JavaScript tests (164 in total). Python unchanged at 115.
- **Against Python:** both settings match on 900 candles, and the basis equals the SMA.
- **By hand:** closes 1 to 5 give 3 ± 2√2; flat closes give bands on the basis.
- **Settings:** the defaults, values in range, nonsense refused, and steps of 0.1.
- **Replay:** the step-by-step test now runs with Bollinger on.

**In the in-app browser** (EURUSD M15):
- Ticking Bollinger drew the three lines. The legend read BB 20 2 upper 1.12123, basis 1.12061, lower 1.11999, which is 6.2 pips each side.
- Changing Std dev to 2.5 widened them at once, to 1.12138 and 1.11983. The setting was saved.
- No console errors. The test setting was removed from the browser pane afterwards.

**How to check:** press **Indicators** and tick **Bollinger**. Change Period or Std dev and the bands follow.

---

## 5 Nov 2026: setup finder (v2.9.0)

**Asked for (Jeevesh):** add the RSI + Bollinger setup indicator to ForexReplay, since he exits on his own judgement. He should be able to jump to the moment a setup appears and be told to buy or sell there and then, so he does not miss it.

**Built (Claude, from a chat session working on a copy of the project):**
- **`web/js/setups.js`:** finds the setup on closed 4-hour candles with the backtested rules: RSI 70/30, a Bollinger touch, a reversal close, a stop 2 pips past the 3-candle extreme, skip when wider than 1.8 ATR or under 5 pips, and a 1R target. See [decision 0030](decisions/0030-setup-finder.md).
- **⇥ Next setup (N):** plays forward candle by candle to the close of the next setup's 4-hour candle and pauses (at most 60 days; it also stops where an open trade changes).
- **Stopping at setups:** playing pauses at each one, and J, 1, 2 and 3 stop there too. This can be switched off.
- **The card:** BUY or SELL now, entry, stop in pips and ATR, target, lot size from your risk %, **Buy / Sell at market** (tags the trade "setup finder") or **Ticket**.
- **Markers:** an arrow per setup and a grey "skip" dot per skipped one, on every chart and timeframe.
- **Settings:** a Setup finder section at the bottom of the Indicators dialog, with **Back to the tested rules**. They are kept in the browser.
- **`jump.js`:** `jumpClock` takes an extra stop check, used by the finder.
- N added to the shortcut list.

**Tests:** 9 new JavaScript tests (173 in total). Python unchanged at 115.
- **Rules:** a SELL and its mirror BUY on designed candles, with the exact stop and target; skip for wide or small stops; a 2R target.
- **No look-ahead:** changing every candle after the first k never changes the setups on those k.
- **On the replay's own candles:** a setup appears only when its 4-hour candle has closed, never while it forms.
- **The jump:** it reveals one candle at a time and stops exactly at the close.
- **Settings:** bad values fall back to the defaults.
- **Real EURUSD data:** walking the clock to every 4-hour close finds exactly the setups on the whole history.
- `jumpClock`'s extra stop check.

**Checked in Chromium (Playwright) against the real EURUSD data:**
- **M1 base, replay from 25 Sep 2026:** N stopped at the BUY setup of 30 Sep 2026 02:30 IST, entry 1.13407, stop 1.13097 (31.0 pips, 1.43 ATR), 0.31 lots at 1%. These are the same levels as the Python backtest.
  - **Buy at market** placed #1. It filled at the next minute's open plus spread (1.13433) with that stop and target.
  - **Playing at 300×** on M15 stopped by itself at the next setup (2 Oct 02:30 IST), one minute after the close.
  - **Ticket** copied the stop and target as a market order, and London jumps stopped at setups on the way.
- **1-hour swing mode, replay from Mar 2024:** N found SELL setups on 7 and 8 Mar 2024.
- D1, H1 and two charts all showed the markers. A refused setting (99 ATR) snapped back to 1.8.
- No console errors, other than the existing 404 for `site.json`, which is how the app tells the local server from the website.

**Found along the way:**
- Two setups can fall on back-to-back candles under the same rules. They are kept, as tested (see the decision).
- The first card position covered the newest candles of the right-hand chart in two-chart layout, so it moved to the left.
- In this environment `test_indicator_golden` fails on the untouched code too: Python 3.13 rounds a few values differently. Expect it to pass on your Python 3.11.

**How to check:** Indicators, then at the bottom tick **Find setups**. Start a replay and press **N**: the replay stops at the next setup, and a card on the left says BUY or SELL with the levels. Press **Buy/Sell at market** to take it, or step on to skip it.

---

## 5 Nov 2026: zoom and scroll buttons (v2.9.1)

**Asked for (Jeevesh):** add TradingView's chart buttons (zoom out, zoom in, scroll left, scroll right, reset), from a screenshot.

**Built (Claude, from a chat session working on a copy of the project):**
- **`ChartView.buildNav` and `navigate` in `chart.js`:** five buttons at the bottom of each chart's candle pane, shown while the mouse is over the chart. Both charts have their own.
  - **− and +** show 25% more or fewer candles, keeping the right edge where it is (at least 10 candles).
  - **‹ and ›** move by an eighth of the candles on screen. They stop at the newest candle and at the first one, and the 6,000-candle window reaches further on its own, as when dragging.
  - **↻** puts the price scale back to automatic and shows the newest candles at the usual zoom (160 candles).
  - Holding a button repeats it after 0.35 s.
  - The buttons sit above the RSI and ATR panels: they are placed from the candle pane's height when the mouse comes in.
- **Clicks on the buttons are ignored** by trade-line dragging and by the drawing tools (`onChartNav`), so a click with a tool armed draws nothing.

**Tests:** no new automated tests: this is mouse handling on the chart library, which the Node tests do not load. 173 JavaScript tests still pass, and Python is unchanged.

**In Chromium (Playwright), EURUSD H1 with RSI on:**
- The buttons appeared on hover above the RSI panel.
- Two presses of + zoomed in; four of − zoomed out to about three weeks.
- Holding ‹ for 1.5 s scrolled back about a month.
- ↻ returned to the newest candle at the usual zoom.
- With the horizontal-line tool armed, clicking › drew nothing.
- No console errors.

**How to check:** hover over the chart. The buttons appear at the bottom centre. Hold ‹ to scroll back, and press ↻ to come back.

---

## 5 Nov 2026: closed trades leave the chart (v2.9.2)

**Asked for (Jeevesh):** remove the trade details from the chart once a trade is done: zoomed out, and on low timeframes, the labels and then the arrows covered the candles.

**Built (Claude):** `markersFor` in `main.js` now draws markers for open trades only: the entry arrow with its #id, and a dot for each partial close. A closed trade leaves no arrow, dot or label on the chart. It is still in the Closed list, the journal, its screenshots and Analytics. The entry and exit screenshots are taken as before; the exit picture no longer has the R label on it.

**Tests:** 173 JavaScript tests pass; Python is unchanged. In Chromium on EURUSD M15, two market buys were placed and the first was closed: its arrow went, and the open one kept its arrow, its #2 label and its lines.

**How to check:** close a trade. Its marker disappears; open trades keep theirs.



---

## 5 Nov 2026: opening range indicator (v2.9.3)

**Asked for (Jeevesh):** an indicator that draws each session's opening-range midpoint as lines, which disappear after a jump to another session. Written in Claude chat as `opening-range.patch`. Jeevesh asked Claude Code to apply it, test it, check it on XAUUSD M5, and commit and push.

**Built (written in Claude chat, applied by Claude Code):**
- **`latestOpeningRange()` in `indicators.js`:** the high and low of the candles opening in [start, start + minutes), New York time (default 09:30 for 30 minutes). Only the latest day's range is drawn.
- **On the chart:** a yellow 2 px midpoint, and a dashed purple high and low that can be switched off.
- **Replays:** the step-by-step engine flags `redraw` when a new day's range blanks the old one, and the chart then sends the whole line again.
- **Settings:** Start, Minutes, and "show the high and low", in the Indicators dialog.
- See [decision 0031](decisions/0031-opening-range.md).

**Applying it:**
- **Committed first:** the setup-finder work from Claude chat (v2.9.0 to v2.9.2) was still uncommitted, so it went in first as its own commit, unchanged.
- **One file by hand:** the patch applied cleanly except `index.html`, where the chat work had added the Setup finder section next to the same spot. The Opening range row was added by hand, after Bollinger.
- **Renumbering:** the patch's decision was numbered 0030, already the setup finder's, so it became 0031 (Jeevesh's choice). So did the version: 2.9.3 rather than 2.9.0, since 2.9.2 was already written.

**Tests:** 6 new JavaScript tests (179 in total); Python unchanged at 115.
- by hand in US summer and winter
- M5 and M15 the same as M1, and H1 blank
- the next day clears the old range, and a weekend keeps Friday's
- a range still forming during a replay
- the settings, and the engine's redraw flag

The step-by-step replay test runs with the range on.

**In the in-app browser** (XAUUSD M5, a test strategy whose jump is New York KZ end, deleted afterwards with the server stopped first):
- **First jump:** the replay started at 05:50 IST on 5 Aug 2025. J landed at 19:30 IST, and the legend read **OR 09:30 mid 3374.44, high 3379.65, low 3369.23**, as asked.
- **Second jump:** J landed at 6 Aug 19:30 IST with high 3373.55, low 3365.24, mid 3369.39.
- **The old lines:** hovering over 5 Aug from 19:40 IST onward, and over 6 Aug before its range, read "–" for the opening range. The old lines were gone.

**How to check:** in Indicators, tick **Opening range**. Replay a New York session on M5 and jump past 10:00 New York: the three lines appear from 09:30. Jump to the next day and they move.


---

## 5 Nov 2026: breakout candle marker (v2.10.0)

**Asked for (Jeevesh):** a "Breakout candle" marker for his NY Opening Range Breakout strategy, as an option of the Opening range indicator, to his exact rules.
- **The breakout candle:** the first M5 candle opening 10:00 to 10:55 New York that closes above ORH + b or below ORL − b.
- **The buffer b:** $1.00 on gold, 1 pip on a currency pair.
- **Displacement:** body at least 60% of the range, and a range of at least half of ORW.
- **On the chart:** a green arrow for "enter next open" and a grey one for "no trade", or "No breakout". The legend gives the figures.
- **Rules about time:** the marker is judged on closed M5 candles only, and only the latest day's marker is shown.

**Built (Claude):**
- **The rules (`web/js/breakout.js`):** `judgeBreakout` applies them, and `BreakoutFinder` builds M5 from the base minutes and counts only the M5 candles closed at the replay's position. `describeBreakout` writes the words.
- **The Opening range row:** "mark the breakout candle" (on by default) and a buffer for the pair on screen, saved per symbol.
- **On the chart (`markersFor` in `main.js`):** the marker goes on the M1, M5 or M15 candle that holds the M5 candle's close, and the hovered breakout candle's legend gives body %, size and what it needed.
- **Marker labels stay inside the chart's edges.** In the browser the label on the newest candle had run under the price axis.
- See [decision 0032](decisions/0032-breakout-candle.md).
- **Before starting:** `opening-range.patch` had already been applied and removed (v2.9.3). Its decision is 0031.

**Tests:** 9 new JavaScript tests (188 in total); Python unchanged at 115.
- **Hand-made candles:**
  - a close above ORH but not above ORH + b is not counted
  - the first close outside passes and is green
  - the first one fails while a later one would pass, so still no trade
  - the size test fails, and both tests fail
  - a downward breakout
  - no close outside gives "No breakout", only after the 10:55 candle closes
- **Clocks:** summer and winter (13:30 and 14:30 UTC).
- **Replay:** absent while the candle forms, and shown the minute it closes.
- **Placement:** on the M1 and M15 candle that holds the close; only the latest day.
- **Settings:** the buffer defaults and per-symbol values.
- **Real XAUUSD, every figure from the brief:**
  - 5 Aug: the 10:00 wick is not counted; 10:20 closes 3382.17, body 79%, 6.81 / 5.21, green.
  - 6 Aug: 10:00 closes 3373.59, not counted; 10:20 closes 3375.89, body 85%, 3.55 / 4.16, grey, size failed.
- **Broken on purpose:**
  - counting the forming candle: 2 tests failed
  - ignoring the buffer: 3 failed
  - checking past the first close outside: 2 failed

  All pass again after restoring. The opening-range settings test was updated for the two new fields.

**In the in-app browser** (XAUUSD M5, a test strategy whose jump is New York KZ end, deleted afterwards with the server stopped first):
- **5 Aug, at the jump:** J landed at 19:30 IST, with the range lines and no marker.
- **5 Aug, stepping on:** still none at 19:50 IST (the 10:00 New York candle closed inside). At 19:55 IST the green "Displacement – enter next open" arrow appeared, and the legend read "body 79% · size 6.81 / needs 5.21".
- **6 Aug:** J went to 19:30 IST, where the 5 Aug marker and lines had gone. At 19:55 IST the grey "Not displacement – no trade (size under ½ ORW)" arrow appeared, and the legend read "body 85% · size 3.55 / needs 4.16".
- **Other timeframes:** M15 showed it on the 19:45 candle; H1 showed nothing.
- **Console:** no errors except the usual `site.json` 404.

**How to check:** tick Indicators → Opening range (the breakout box is ticked). Replay XAUUSD M5 on 5 Aug 2025 and press J for the New York KZ end. Step forward five candles to 19:55 IST.

---

## 9 Nov 2026: order flow, Phases 1 (code) and 2, on the `orderflow` branch

**Asked for (Jeevesh):** an Auction Market Theory and synthetic order-flow toolkit, in ten phases, stopping after each one.
- **Phase 1:** tick data, built into M1 bars and 15-second buckets with same-slot baselines.
- **Phase 2:** a volume profile engine (POC, value area, HVNs, LVN zones), shared by Python and the browser and held to golden cases.

**Decided first (Jeevesh, when asked):**
- **The ticks:** FundedNext's own ticks through MT5. Dukascopy still answers HTTP 429 and needs an AWS account of his own.
- **Where:** a new `orderflow` branch.
- **pyarrow:** installed, for the Parquet copies.

**Built (Claude):**
- **Phase 1:**
  - `forex_replay/ticks.py` downloads and caches the ticks.
  - `forex_replay/flow.py` does the mid, the tick rule, M1 and 15-second bars, 20-day same-slot baselines with no look-ahead, the trading day from 17:00 New York, the quality report, and the browser's and backtester's files.
  - `web/js/flowdata.js` reads the files.
  - Two commands: `python -m forex_replay ticks download` and `flow build`.
  - See [decision 0033](decisions/0033-order-flow-data.md).
- **Phase 2:** `forex_replay/profile.py` and `web/js/profile.js`, the same definition twice, with `forex_replay/profile_golden.py`. See [decision 0034](decisions/0034-volume-profile.md).

**Tests:** 21 new Python tests (136 in total) and 5 new JavaScript tests (193 in total).
- **Phase 1:**
  - the tick rule
  - the clock in summer and winter, and the 17:00 New York day boundary
  - the baseline never reading today or later
  - a slot with no bar counting as 0
  - weekends, gaps and spread spikes
  - an end-to-end build whose files read back exactly
  - the cached downloads
  - the browser reading Python's golden sample
- **Phase 2:**
  - hand examples for the bins, the value area, ties, smoothing, HVNs and LVN zones
  - the cursor
  - 45 golden profiles that JavaScript matches exactly
- **Broken on purpose:** three changes to the profile rules each made tests fail. The value-area tie was at first caught only on the Python side; a tie case was added to the golden file and the JavaScript tests.

**Found along the way:**
- **MT5 was not logged in** ("Authorization failed"), so no ticks are downloaded yet. Phase 1 finishes with the download, the real file sizes, how far FundedNext's tick history goes, and the quality report.
- **My arithmetic:** two expected values in my own Phase 1 test were wrong (220,001 for 220,010); the code was right.

**Not checked in the browser:** nothing is drawn yet. The profile appears on the chart in Phase 3.

**How to check:**

```bash
python -m pytest tests/test_flow.py tests/test_profile.py
node --test web/tests/profile.test.mjs web/tests/flowdata.test.mjs
```

## 9 Nov 2026: order flow, Phase 1 (data) and Phase 3 (profile tools), on the `orderflow` branch

**Asked for (Jeevesh):**
- "start phase 3 and mt5 is logged in with new account".
- **Phase 3 of the brief:** a fixed range and an anchored volume profile to draw on the chart, the prior day's POC, VAH and VAL, and naked POCs, every number a setting, and no look-ahead.

**Phase 1, finished:**
- **The download:** the ticks came down from the new FundedNext demo account (FundedNext-Server 3). EURUSD runs from 1 Aug 2025 and gold only from 25 Aug 2026. Sizes, gaps and spikes are in [decision 0033](decisions/0033-order-flow-data.md).
- **Spike rule changed (Claude):** a spread spike is now measured against a day's median of at least 1 pip, not 1 point. With 1 point, ordinary EURUSD minutes on days with a near-zero median counted as spikes. All 4,715 EURUSD spikes that remain are at the 16:00 to 18:59 New York rollover.

**Built (Claude), Phase 3:**
- `web/js/profiletool.js`: the two tools' settings, their drawing (histogram, POC, VAH and VAL, LVN zones), the profile's time window, and `ProfileLevels`, which paints the prior day's levels and naked POCs.
- `day_levels` (Python) and `dayLevels` (JavaScript), one definition, with 10 golden cases added to `profile_golden.json`.
- **The drawing tools**, wired in:
  - `drawings.js`, `drawinglayer.js` and `layergroup.js`, so profiles save, reload, select, move and delete like any drawing
  - Alt + P and Alt + A in `shortcuts.js`
- **The Order flow dialog** in `main.js` and `index.html`: defaults, the bin per pair, the automatic levels, and **Profile settings** for one profile.
- See [decision 0035](decisions/0035-profile-tools.md).

**Tests:** 1 new Python test (137 in total) and 7 new JavaScript tests (200 in total).
- the day levels against Python's golden answers, and by hand (a naked POC touched only once the touching bar has closed)
- bars after the cursor make no difference
- the settings' defaults and refusals
- profiles saved and reloaded
- the time window
- a profile stopping at the cursor and growing with it
- the drawing's layout

**Checked in the browser:**
- **EURUSD M15, no replay:** a fixed range profile drew its histogram, the POC in yellow, VAH, VAL and an LVN zone.
- **EURUSD M15, in a replay from 13 Oct 2026:**
  - **The anchored profile** ended at the last revealed candle. After stepping on to 18:00 IST its VAH had moved from 1.11900 to 1.11910, and it still ended at the cursor.
  - **The prior-day lines** started at 02:30 IST (17:00 New York). An nPOC line stopped where price touched it.
  - **Saved and resumed:** the session file held the profile with its settings, and resuming it drew the profile again.
- **XAUUSD M15:** a fixed range profile with 0.50 bins and two LVN zones, and the prior-day levels.
  - **Profile settings:** moving one profile's histogram to the right worked.
- **Cleaned up:** the test session's folder (`strategies/manual_backtests`, created by the check) was removed with the server stopped, and the Order flow settings were reset.

**Found along the way:**
- **No cache, no levels:** `dayLevels` called without a cache computed nothing (`cache && cache.get(key)` is `null`, not `undefined`). The app always passes one, so it never showed, but the new test caught it. Fixed.
- **Gold showed no prior-day levels outside a replay:** its order-flow files run to 9 Nov 2026, past its candles (23 Oct). Outside a replay the cursor is now the chart's last candle.

**Not done:** the README and `docs/plan.md` are left as they are until the order-flow branch is merged.

**How to check:**

```bash
python -m pytest tests/test_profile.py tests/test_flow.py
node --test web/tests/profiletool.test.mjs web/tests/profile.test.mjs
```

## 9 Nov 2026: order flow, Phase 4 (market state labels), on the `orderflow` branch

**Asked for (Jeevesh):** "start phase 4". The brief:
- **Accepted** above or below the previous day's value area: 2 consecutive 30-minute closes outside it.
- **Rejected:** traded outside, then a 30-minute close back inside within 60 minutes, before a second outside close.
- **Shown** as labels on the chart and in a status box; times and thresholds are settings.

**Built (Claude):**
- **The definition, twice:** `forex_replay/marketstate.py` and `web/js/marketstate.js`, with `forex_replay/state_golden.py` writing 252 golden cases.
- **In the app:**
  - a status box at the bottom right of the chart
  - "Acc ↑", "Rej ↓" squares on the candles, on any timeframe
  - a Market state section in the Order flow dialog (on/off, labels, 15/30/60-minute candles, closes for acceptance, the rejection window)
- **`logicalToX`** in `drawings.js`, the fix below.
- See [decision 0036](decisions/0036-market-state.md).

**Tests:** 10 new Python tests (146 in total) and 5 new JavaScript tests (205 in total).
- **Hand examples:** acceptance; a wick rejection; one outside close allowed, two not; the window's edge; the state through a day; only today's bars.
- **Golden:** JavaScript matches all 252 cases.
- **No look-ahead:** bars after the cursor, or past an array's length, change nothing.
- **The fix:** the position between candles.

**Checked:**
- **On real data:** Python and JavaScript gave the same states and labels at 10 cursors on EURUSD over a year.
- **In the browser, EURUSD M15 in a replay from 14 Oct 2026, 03:30 IST:**
  - **03:30:** "Inside value", with VAH 1.12020 and VAL 1.11810.
  - **06:15:** "Above value" after one close above.
  - **06:45:** "Accepted above", with "Acc ↑" on the 06:00 candle (the 06:30 close at 1.12034), the same label as Python's.
- **XAUUSD M15 on 22 Oct 2026:**
  - **Labels:** Rej ↑ at about 04:30 IST, three Rej ↓ while price chopped around VAL, then Acc ↓ at 09:30.
  - **The box:** "Accepted below".
- **Cleaned up:** the settings changed for the check were reset. The replay saved no session (no trade or drawing).

**Found along the way:**
- **The prior-day lines ended at the chart's left edge outside a replay.** The cursor falls part-way into a candle past the last one, and for such a position the chart library answers null, which was drawn at x = 0. Phase 3's checks happened to land on whole candles. A shared `logicalToX` now works out the position between the two whole candles, for the levels and for all drawings (an anchored profile had the same weakness).
- **My test was wrong once:** I expected "Inside value" where the rule gives a second rejection, because price went out and back within 60 minutes again. The code was right; the test now says so.
- **The status box covered the legend** on a narrow window, at the top right and then one row down. It moved to the bottom right, over the volume bars.

**Open for Jeevesh:** price chopping around VAL or VAH gives a rejection label at every return inside. Should only the first on each side be labelled until an acceptance or a new day?

**How to check:**

```bash
python -m pytest tests/test_marketstate.py
node --test web/tests/marketstate.test.mjs
```

## 9 Nov 2026: order flow, Phase 5 (synthetic order flow), on the `orderflow` branch

**Asked for (Jeevesh):** "start phase 5". The brief:
- **RVOL** in a panel and the tooltip.
- **Bubbles** from 15-second buckets (RVOL ≥ 3 and a move of 1.5 pips / $0.50), sized by RVOL.
- **Absorption:** RVOL ≥ 3 without a move.
- **A CVD panel** with resets, a fallback without ticks, delta bars and an optional divergence flag.
- **Every threshold a setting,** and a master toggle.

**Built (Claude):**
- **The definitions, twice:** `forex_replay/orderflow.py` and `web/js/orderflow.js`, with `forex_replay/orderflow_golden.py`.
- **The app:**
  - `FlowSeries`, which keeps RVOL, delta and CVD up to date step by step
  - `BubbleLayer`, which paints the bubbles
  - `FlowMonths` in `flowdata.js`, which loads the 15-second buckets a month at a time
  - `chart.js`: RVOL and CVD panels (histogram bars and a line, the delta bars on their own scale)
  - `main.js`: the settings, the legend line for bubbles, divergence markers, picking a CVD anchor on the chart, and Alt + O
- **The dialog:** a "Synthetic order flow" section in the Order flow dialog.
- See [decision 0037](decisions/0037-synthetic-order-flow.md).

**Tests:** 10 new Python tests (156 in total) and 8 new JavaScript tests (213 in total).
- **Hand examples:** RVOL, bubble and absorption rules, sizes, delta and CVD, resets, a missing baseline, the fallback, the cursor, divergence both ways, and the summer and winter day start.
- **Golden:** JavaScript matches all 148 cases.
- **The step-by-step series:** it equals a full recompute.
- **No look-ahead:** minutes and buckets after the cursor change nothing.
- **The month loader:** it fetches only the months asked for, once each.

**Checked:**
- **On real data:** Python and JavaScript give the same October totals for both pairs (decision 0037).
- **In the browser, EURUSD M15:**
  - **The panels:** RVOL bars and the CVD line with delta bars; the legend reads "RVOL 0.74x · CVD −57 · Δ −21".
  - **Loading:** the 15-second file loaded only for October.
  - **What drew:** absorption circles, mostly at the rollover, and a few bubbles.
- **In a replay at 04:00 IST on 14 Oct:**
  - the newest bubble's bucket closed at 03:55
  - the legend showed "high activity, no progress" over a candle with absorption
  - Alt + O hid all of it and showed it again
  - picking an anchor at 13 Oct 06:30 restarted the CVD there
  - divergence markers appeared
- **XAUUSD on 25 Aug 2026:** the fallback CVD runs until 03:30 IST, where the ticks begin. RVOL is blank, with no 20 days of baseline yet.
- **Cleaned up:** the settings changed for the check were reset. No session was saved.

**Found along the way:**
- **The month loader never fetched in the browser** ("Illegal invocation": the browser's `fetch` called as a method of another object). Node's test did not show it. It now wraps `fetch`.
- **The anchored CVD before the anchor** ran from the data's first minute and flattened the line. Those candles are now blank.
- **The chart's panel code re-created a panel's series** only when its id matched the panel's name. The delta bars ("delta" in the CVD panel) would have stayed in the wrong panel when another panel was switched off. It now goes by the panel each series sits in.
- **My test was wrong once:** RVOL of a candle mixing fallback minutes and tick minutes comes from the tick minutes. The code was right.

**Open for Jeevesh:**
- **The rollover:** many EURUSD absorption circles are at it. Should a window around it be left out?
- **15-second profiles** still load every month (decision 0037).

**How to check:**

```bash
python -m pytest tests/test_orderflow.py
node --test web/tests/orderflow.test.mjs web/tests/flowdata.test.mjs
```

## 9 Nov 2026: order flow, Phase 6 (trigger panel), on the `orderflow` branch

**Asked for (Jeevesh):** "start phase 6".
- **The panel:** for the current 5-minute candle, a pass/fail light for:
  - body ≥ 50% of the range
  - range ≥ 1.2 × ATR(14)
  - a close in the top or bottom 25%
  - RVOL ≥ 1.5
  - a bubble rule that can be switched on
- **The overall light:** green only when all the rules switched on pass for the chosen direction.

**Built (Claude):**
- **The rules, twice:** `forex_replay/trigger.py` and `web/js/trigger.js`, with `forex_replay/trigger_golden.py`.
- **The panel:** "Trigger 5m" in the side panel (`index.html`, `app.css`), wired in `main.js`, with:
  - the candle it judges
  - Long / Short
  - a light and a value per rule
  - a box per rule
  - settings
  - full explanations on hover
- **Phase 5's bubbles now carry their delta,** for the bubble rule's "opposite absorption". The Phase 5 golden file was regenerated; only that field changed.
- See [decision 0038](decisions/0038-trigger-panel.md).

**Tests:** 7 new Python tests (163 in total) and 6 new JavaScript tests (219 in total).
- **Golden:** the candle, its ATR and the four rules (384 cases), the bubble rule (120), the overall light (40).
- **The chart's own 5-minute candles** are the same as the panel's.
- **No look-ahead.**
- **Hand examples,** including candles exactly on every line.

**Checked:**
- **On real data:** Python from the raw M1 file gives the panel's numbers for the last EURUSD candle: body 0.90, close 0.075, ATR 2.741 pips, range 1.459×.
- **In the browser, EURUSD:**
  - **Outside a replay:** "14:00 IST · forming, 4 of 5 min"; body 90% ✓, range 4.0 pips = 1.46× ✓, close at 8% ✗ (long), RVOL 0.74x ✗.
  - **In a replay at 05:45 IST:** it judged the 05:40 candle, "closed".
  - **With a fixed range profile** drawn over the night and the bubble rule on: "not in an LVN" above the zone; stepping back to 04:45 IST put the 04:40 candle in the zone, "0 with, 0 against".
  - **Short:** fails the close rule where long passed it.
- **Cleaned up:** the settings changed for the check were reset. The test session folder (`strategies/manual_backtests`, created by the check at 14:05) was removed after the server was stopped.

**Found along the way:**
- **Not caught at first:** making "at least" into "more than" for the range rule was not caught by any test, because no case sat exactly on the line. Tests of candles exactly on every line were added; the change is now caught.
- **The panel was too cramped at a narrow window:** values were cut off. The rule names are now short, and the full wording is in each row's tooltip.

**How to check:**

```bash
python -m pytest tests/test_trigger.py
node --test web/tests/trigger.test.mjs
```

## 9 Nov 2026: order flow, Phase 7 (position tool with costs), on the `orderflow` branch

**Asked for (Jeevesh):** "start phase 7". The brief:
- **Inputs:** account size, risk %, entry, stop and target.
- **Outputs:** stop in pips, lot size, R:R and cost in R.
- **Cost per round trip:** spread from the data, $4 a lot commission (with a per-side toggle), and slippage (0.2 pip).
- **Warnings:** stop under or over the pair's limits; target under 2R (Model A) or 1.5R (Model B).
- **R always after costs.**

**Built (Claude):**
- **The sums, twice:** `forex_replay/costs.py` and `web/js/costs.js`, with `forex_replay/costs_golden.py`.
- **The Long/Short drawings** show the costs and R after costs on their labels, with a warning line when needed (`drawings.js`, `main.js`).
- **"Charged per side"** is a new account setting, applied by the account itself (`account.js`, `tradingpanel.js`).
- **Position tool settings** under Account settings: slippage, model, target minimums, stop limits for the pair.
- See [decision 0039](decisions/0039-position-costs.md).

**Tests:** 5 new Python tests (168 in total) and 6 new JavaScript tests (224 in total).
- **Golden:** 240 cases.
- **Hand examples:** size, costs, R after costs, per side, shorts, wrong sides, each warning, USDJPY sizing.
- **The account** charges twice when "per side" is on.
- **The labels:** the costs appear, and the warning line never overlaps the stop's label.

**Checked in the browser:**
- **EURUSD, 10-pip stop:** 1.00 lots, $100 of risk, costs 0.06R ($6.00), 1.94R after costs at the 2.00R target, Model A's warning.
- **With a 4.4-pip stop and per side on:** 2.27 lots, costs 0.23R ($22.70), 4.32R after costs, "stop under 6 pips".
- **Gold, $1.00 stop:** 1.00 lots, $100, costs 0.48R ($48.00), both warnings.
- **Cleaned up:** "per side" was turned back off, the tool's settings reset, and the two test drawings removed. No replay was saved.

**Found along the way:**
- **The warnings ran the entry label off the chart,** and then overlapped the stop's label on a short box. They now sit on their own line beyond the stop's label.
- **A blank maximum stop** was stored as a number the settings refused, which would have quietly brought back the 20-pip limit. Fixed.

**Open for Jeevesh:**
- Should the journal's R also be after costs?
- Should risk default to the brief's 0.5% or stay at 1%?
- Should the ticket show the cost line?

**How to check:**

```bash
python -m pytest tests/test_costs.py
node --test web/tests/costs.test.mjs web/tests/account.test.mjs
```

## 9 Nov 2026: order flow, Phase 8 (trade logger and Excel export), on the `orderflow` branch

**Asked for (Jeevesh):** "continue". The brief:
- **On every trade:** store it, and export to .xlsx, appending to an existing log workbook format if there is one, otherwise making one.
- **The fields:**
  - the trade: date, pair, session, model
  - the state and its deciding 30-minute close
  - the LVN zone and its retracement, and whether it is near an old VAH or VAL
  - the trigger stats
  - entry, stop, target, stop pips, lots
  - cost in R, result after costs, MFE and MAE
  - whether POC was reached, the exit reason, tags and the screenshot path
- **Logging a trade takes under 10 seconds,** with everything the app knows filled in.

**Built (Claude):**
- **The log itself:** `forex_replay/oflog.py`, a new strategy log "orderflow" writing `orderflow_log.csv` and `OrderFlow_Backtest_Log.xlsx` on every save. Only the workbook's Log sheet is rewritten. It works out every field from the saved session with the Phase 2–7 definitions, at the moment the order was placed.
- **Reading the data:** `flow.read_flow` reads the browser's order-flow files.
- **Wired in:**
  - **The logger lists:** `strategy_folders.py`, `strategies.js`.
  - **The save writes it:** `backtests.run_logger`.
  - **The rebuild command:** `python -m forex_replay orderflow <strategy>`.
- **The questions:** a new order-flow strategy gets two checklist questions, Model (A/B) and Exit reason when the app cannot tell. The brief's preset tags join the journal box's suggestions.
- **Saves carry the order-flow settings in use** (`backtest.snapshot`, `main.js`), so the log measures with your settings.
- See [decision 0040](decisions/0040-orderflow-log.md).

**Tests:** 9 new Python tests (177 in total) and 1 new JavaScript test (225 in total).
- **A made-up market where every answer is known:**
  - state and its close
  - costs and the result after costs
  - the trigger candle (the closed one, with its last minute)
  - POC reached y / n / pending
  - every exit reason, and your answer replacing it
  - the LVN zone and its leg from a profile drawing
- **The files:** the CSV, and the workbook keeping your own sheets.
- **The default checklist.**
- **A save carries the settings.**

**Checked in the browser, end to end:**
1. Made a test strategy with the log; it got the two questions.
2. Took a long limit on EURUSD on 13 Oct 2026; it closed at its target (+2.00R).
3. Answered model A, tagged "news day", and left the replay.
4. The CSV and the workbook (46 columns) held it all:
   - **State:** rejected below, decided at 07:30 IST.
   - **The trigger numbers:** for the 10:50 IST candle, exactly the panel's (body 44%, range 1.46×, close at 4%, RVOL 0.87).
   - **Costs:** 0.060R, and 1.94R after costs.
   - **POC:** reached.
   - **Screenshots:** both.
5. **Speed:** the same trade from Python on real data took 1.8 seconds and gave the same numbers.
6. **Cleaned up:** the test strategy folder and the remembered strategy choice were removed after the server stopped.

**Found along the way:**
- **Not caught at first:** measuring the decision at the start of the order's minute instead of its close was not caught by the first tests, because the made-up candle came out the same either way. A check that tells them apart (the candle's close at 58% of its range, not 50%) was added; it is caught now.
- **My own test was wrong once:** about where the profile's leg starts. Day 2's first minute opens at day 1's last close, so the leg begins lower. The code was right.
- **A made-up time after the data ends** gives blank trigger columns, as it should. I checked this rather than assume it.

**How to check:**

```bash
python -m pytest tests/test_oflog.py
python -m forex_replay orderflow <strategy>
```

## 9 Nov 2026: order flow, cleanup before Phase 9, on the `orderflow` branch

**Asked for (Jeevesh):** "does building phase 7 and 8 made a copy for all the features we already had", then "yes do the cleanup first, then phase 9".

**What was checked:** Phases 7 and 8 reuse the app's own position drawing, account sizing and commission, and the logs' save hook, columns, journal box and checklist. Four repeats were found.

**Done (Claude):**
- **Dollars per point:** `point_value` moved from `oflog.py` into `costs.py`, and is now held to the app's `account.js` `pointValueFor` by 30 golden cases, USDJPY included. Before, nothing tested it.
- **One ATR in Python:** `loglib.wilder_atr` now calls `indicator_golden.atr`, the definition the chart's ATR is held to. Before switching, the two were compared on 200 random cases and all 89,640 EURUSD 5-minute candles: no difference at all. The NBB and sweep logs' tests still pass.
- **One session definition for v2 in Python:** `sessions.STANDARD` (Asia, London, New York, each in its own city's clock), held to `web/js/sessions.js`'s standard set by a test that reads that file. The log uses it, and so will the backtester. The old v1 `SESSIONS` (broker clock) stay for v1.
- **Left as it was:** `checklist_log.csv`, which repeats the Model and Exit answers for an order-flow strategy; harmless.

**Tests:** 179 Python and 226 JavaScript, all passing.
- **My test was wrong once:** it forgot that Tokyo opens at 00:00 UTC.

## 9 Nov 2026: order flow, Phase 9 (mechanical backtester), on the `orderflow` branch

**Asked for (Jeevesh):** "yes do the cleanup first, then phase 9".
- **Models A and B** with every parameter in a YAML file.
- **Trades** in the Phase 8 log format.
- **A summary:** trades, win rate, expectancy after costs, profit factor, max drawdown at 0.5% risk, longest losing streak, results by pair, session, model and tag, and the rejection → POC rate.
- **Management and limits** as the brief lists them.
- **A mode that checks your manual trades against the rules.**

**Built (Claude):**
- **The package `forex_replay/mechanical/`:**
  - `config.py`: defaults, the YAML, `--set`
  - `engine.py`: Models A and B, management and limits, on `broker.py` and the Phase 2–7 definitions
  - `report.py`: files and the summary, through `oflog.trade_row` and `stats.py`
  - `compare.py`: your trades against the rules
- **`configs/mechanical.yaml`** (every number) and **`configs/news.csv`** (empty: yours to fill).
- **The command:** `python -m forex_replay mbt run|compare`. Output goes to `mechanical_output/` (gitignored).
- **`profile.server_day`** now remembers each hour's answer: the same results, twice as fast.
- See [decision 0041](decisions/0041-mechanical-backtester.md).

**Tests:** 9 new Python tests (188 in total); JavaScript unchanged (226).
- **A made-up market where Model A must trade:**
  - the trigger, the stop under the zone
  - breakeven at +1R to entry + costs, stopped at 0.00R after costs
  - the same decision with later data cut away
- **Limits, news, settings,** and the comparison (same, different, yours only).
- **Broken on purpose:** breakeven without costs, and a stop ignoring the zone; each caught.

**Run on real data (baseline settings):**
- **EURUSD,** 28 Aug 2025 to 14 Oct 2026:
  - 4 trades, all losses or breakeven: −3.26R after costs, 1.60% drawdown
  - 756 setups or triggers turned down, with reasons; the four trigger rules together are rarely met (decision 0041 has the counts)
- **XAUUSD:** no trades in its month of usable history.
- **Rejections:** 567 of 942 (60%) reached the prior POC.
- **Comparison on "marco"** (read only): 37 of your trades and 1 trade only the rules took, each with a reason.

**Found along the way:**
- **The log's LVN differed from the engine's:** the saved profile ran on past the setup. It now ends where the engine read it.
- **Finding the trading day was slow,** and is now remembered per hour.
- **Three mistakes in my made-up market;** the engine was right each time.

**How to check:**

```bash
python -m pytest tests/test_mechanical.py
python -m forex_replay mbt run --name baseline
python -m forex_replay mbt run --name loose --set trigger.min_rvol=1.2
```

## 10 Nov 2026: order flow, a live Bubbles control, on the `orderflow` branch

**Asked for (Jeevesh):** "Give me the control ... I can test by how much multiple of volumes I will want bubbles to form not a fix one like 1x,2x,3x".

**Built (Claude):**
- **A Bubbles panel** in the side panel, shown when bubbles or absorption are on:
  - a **slider and a number box** for the RVOL multiple a bubble forms from, any value from 0.5x to two decimals; the chart follows while you drag
  - the **medium and large size** thresholds
  - the **price moves in pips** (a bubble's minimum and absorption's maximum)
  - a **count** of the bubbles and absorption on screen
- **The bottom of the range** went from 1x to 0.5x (`cleanFlowLayer`, the Order flow dialog). Changes are saved as before.
- **The backtester** already took any value: `--set bubbles.min_rvol=2.35`.

**Tests:** 1 new JavaScript test (227 in total): 2.35x kept, 0.5x accepted, 0.4x refused, a 2.4x bucket a bubble from 2.35x but not from 3x. Python unchanged (188).

**Checked in the browser** (EURUSD M5, 14 Oct 2026; on port 8766, since 8765 was in use):
- **At 3x:** 0 bubbles and 60 absorption on screen.
- **At 1.6x:** 1 bubble and 265 absorption, as the slider moved.
- **Typed values:** 2.35x was kept exactly, and a 0.8-pip bubble move was saved as 0.00008.
- **Cleaned up:** the settings were reset afterwards.

## 10 Nov 2026: order flow, finer volume profiles, on the `orderflow` branch

**Asked for (Jeevesh):** "also make the volume profiles more finer".

**Built (Claude):**
- **Finer by default:** profiles you draw now start at 0.2 pip on EURUSD and $0.10 on gold (`FINE_BINS`), instead of 1 pip and $0.50. Profiles already drawn keep their own bin.
- **A Detail slider** in the bar under a selected profile, from 0.05 pip (half a point, the finest the data has) to 20 pips, on a log scale.
  - **While you drag,** the profile redraws.
  - **When you let go,** it is one change: one Ctrl + Z undoes the whole drag.
- **Two separate bins** (Claude's call):
  - **The prior day's levels, naked POCs and the market state** keep their own bin (1 pip / $0.50), so their numbers, the backtester and the order-flow log do not change.
  - **The Order flow dialog** now has a field for each: "Bin size" for new profiles, and "Bin for these levels and the market state".
- **Fine bars** (under 4 pixels tall) are drawn without the 1-pixel gap, which would otherwise eat them.

**Tests:** 1 new JavaScript test, and 1 extended (228 in total).
- **The defaults:** fine for new profiles; your own choice wins; the levels' bin is kept separately.
- **The slider's scale:** there and back, and clamped.
- **Fine bars:** touch with no gap.

Python unchanged (188).

**Checked in the browser** (EURUSD M5, 14 Oct 2026, on port 8766):
- **A new fixed range profile** came out at 0.20 pip.
- **Dragged to 0.05 pip,** the histogram was smooth, and the drawing saved 0.000005.
- **One Ctrl + Z** brought back 0.00002.
- **The dialog** showed 0.00002 for new profiles and 0.0001 for the levels.
- **Cleaned up:** the drawing and settings were removed afterwards.

## 6 Dec 2026: the Forex Profit Supreme system, on the `orderflow` branch

**Asked for (Jeevesh):** "rebuild it and put in my forex replay", about the MT4 pack *Forex Profit Supreme System* (Signal, Bars, Filter, Dline, Clock and the Meter).

**Built (Claude):**
- **`web/js/supreme.js`:** the four chart parts, each with a full calculation and a step-by-step one (`SupremeEngine`, driven by `IndicatorEngine`):
  - **Signal:** LWMA 5 / 13 crossover arrows.
  - **Bars:** candles blue while RSI 21 > 50, red below.
  - **Filter:** the MT4 Jurik smoothing ported as written; a histogram panel.
  - **Dline:** MACD 12/26 as dots in pips, white at a zero cross.
- **`web/js/meter.js`:** the currency-strength meter (MT4's formulas), for 6 currencies and 15 pairs (5 dollar pairs + 10 crosses built from them), and the candle clock.
- **The Indicators dialog:** one "Forex Profit Supreme" switch with a tick box per part.
- **The chart (`chart.js`):** candle colours per candle, Signal arrows merged with the trade markers, two new panels.
- **The meter box (`main.js`):** under the legend, folds to its title when clicked; loads the other pairs the first time it is on.

**Tests:** 15 new JavaScript tests (243 in total, all passing):
- **Hand-worked values:** LWMA, the pair's number on up and down days, the strength steps, a meter with EURUSD, USDJPY and the EURJPY cross.
- **No look-ahead:** a big move in a minute after the moment asked changes nothing.
- **Step by step = full:** through a random replay on M5, M15 and H1, every value of every part.
- **Settings:** parts kept, odd values replaced.

Python unchanged (no Python files touched); not run here (no pytest in Claude's shell).

**Not checked in a browser.** Claude could not open the app this time; the check below is for Jeevesh.

**How to check:**
1. Start the app, open Indicators, tick **Forex Profit Supreme** (all parts are ticked under it).
2. EURUSD M15: candles turn blue and red, arrows appear at crosses, two panels open under the chart, and the meter box sits under the legend.
3. Start a replay and step: the meter's numbers and the clock in its title move with each step; the meter's time is the replay's time.
4. Switch the pair to XAUUSD: the meter still shows the six currencies.

**Decision:** [0042](decisions/0042-forex-profit-supreme.md).

## 6 Dec 2026: fills get worse on quiet candles, on the `orderflow` branch

**Asked for (Jeevesh):** "in some very low liquidity pools you don't get the entry at the required place, can it be done in forex replay".

**Built (Claude):**
- **The engine** (`broker.py`, then `broker.js`): optional slip and depth per candle.
  - **Market and stop entries, and stop losses:** fill worse by the slip, never past the candle.
  - **Limits and take profits:** fill only once the price trades through them by the depth.
- **`web/js/liquidity.js`:** slip and depth from each candle's tick volume against the same minute's average over the previous 20 days.
- **Account settings, "Thin liquidity":** on/off (off by default), slippage at normal volume (0.1 pip), trade-through for limits (0.2 pip), thinnest counted (5x).
- **Backtests:** rebuilt with the same settings, so they come back identical.

**Tests:**
- **The engine fixture:** regenerated with 60 thin-liquidity scenarios (180 scenarios, 3,154 trades). The 120 old scenarios are unchanged.
- **New tests:** 3 JavaScript engine tests, 3 liquidity tests and 2 Python engine tests.
- **Totals:** 249 JavaScript tests, all passing.
- **Python:** run in Claude's own copy without `data/` and `docs/`: 181 passed, including every engine test. 9 failed on files that copy did not have (docs, data, pyarrow). Run `python -m pytest` on your laptop to confirm the full 190.

**Not checked in a browser** (Claude could not open the app this time).

**How to check:**
1. Account settings → tick "Realistic fills on quiet candles".
2. Replay EURUSD around 02:30 IST (the rollover, very thin). Put a buy limit exactly at a low that later gets touched once: it should not fill.
3. A market order there should fill a little above the ask shown.

**Decision:** [0043](decisions/0043-thin-liquidity-fills.md).

## 6 Dec 2026: switching pairs in the middle of a replay, on the `orderflow` branch

**Asked for (Jeevesh):** "build the switching pairs in middle however hard it is", to trade whichever pair the Supreme Meter shows moving.

**Built (Claude):**
- **`web/js/linked.js`:** the group of sessions kept in the browser, and `Follower`. A follower is a pair not on screen: its saved session rebuilt on its own minutes, moved forward to the minute on screen and saved as it changes.
- **Switching** with the pair picker, a meter row or the Switch button keeps the replay going at the same minute. Other pairs' orders fill and their stops and targets are hit in the background.
- **"Linked pairs" box** in the trading panel: each pair's open trades and floating result, plus balance and equity across all pairs.
- **One account:** orders are sized from every pair's banked money (`Trading.elsewhere`, recorded with each action).
- **Resuming** any session of a group from Backtests brings the others back.

**Tests:** 6 new JavaScript tests (255 in total, all passing):
- **Where a follower stops:** at the minute on screen and never past it.
- **A follower's trades:** its limit fills and its target is hit while another pair is on screen.
- **Its save:** rebuilds on its own with no differences.
- **Sizing:** comes from both pairs, and a rebuild sizes the same.
- **The combined account.**
- **The group in storage.**

**Not checked in a browser** (Claude could not open the app this time).

**How to check:**
1. Replay EURUSD on M15; place a buy limit below the market.
2. Pick GBPUSD in the pair picker. The app reopens on GBPUSD at the same minute, with "Linked pairs" listing EURUSD.
3. Play GBPUSD forward until the time EURUSD's limit should fill: its row turns to "1 open" with a floating result.
4. Click **Switch** on EURUSD: back on EURUSD at the GBPUSD minute, with the trade open.

**Decision:** [0044](decisions/0044-linked-replays.md).

## 6 Dec 2026: all 28 currency pairs, on the `orderflow` branch

**Asked for (Jeevesh):** the data for all 28 pairs, so the meter and switching cover every currency.

**Built (Claude):**
- **`python -m forex_replay bars`** (`forex_replay/mt5bars.py`): exports the 28 pairs' minutes (from 31 Jul 2025) and 4 years of H1/H4/D1 from MT5 into `data/`. It finds suffixed broker names and warns about the bar limit.
- **`datapipe.SYMBOLS`:** prices all 28 pairs.
- **Money on crosses** (`pointValueFor`, `dollarRate`): the second currency turned into dollars with its dollar pair, at the moment of each event. The account knows "now" from the replay.
- **The meter:** uses every real pair (crosses too) and loads only the months around the moment (`MinuteMonths`). Any real pair can be clicked to switch.

**Tests:**
- **Python:** 4 new (the 28 names, the pricing, broker suffixes, an export read back through `read_mt5_csv`). Run in Claude's own copy: 13 passed in the exporter and data pipeline files.
- **JavaScript:** 5 new (cross money at the moment, risk vs result moments, all 28 real, a real cross over a worked-out one, month-only loading). 260 in total, all passing.

**Not checked:** the export against MT5, and the app with real cross data (neither exists yet).

**How to check:**
1. Open MT5 and log in.
2. `python -m forex_replay bars`. Each pair prints its minute count. Any "WARNING" means set Max bars in chart to Unlimited and run again.
3. `python -m forex_replay app`: the picker lists 29 symbols.
4. Open EURGBP and place a trade. The risk in dollars should be the pips x lots x about $12.5 per pip (a pound per point at GBPUSD ~1.25).
5. Tick the Meter: 8 currencies and 28 pairs, none in italics.

**Decision:** [0045](decisions/0045-twenty-eight-pairs.md).

## 6 Dec 2026: laptop and GitHub brought in line

**Asked for (Jeevesh):** check that the ForexReplay on the laptop is up to date with GitHub; if not, commit everything and push so the two match.

**Found (Claude):**
- **`orderflow`:** 4 commits not on GitHub (Forex Profit Supreme, thin liquidity, linked replays, the 28 pairs), plus an uncommitted `--terminal` option for `python -m forex_replay bars`, and the 28 pairs' export: 112 data files, 159 MB.
- **`main`:** 2 commits behind GitHub (the Claude workflow, pull request #4).
- **`backtester`:** never pushed: 7 commits of the Asia Sweep backtester existed only on the laptop.
- **Untracked local files:**
  - `data_external/`: 736 MB of raw FXCM downloads
  - `backtester/output/`: run outputs
  - `.claude/`: Claude's preview settings

**Done:**
- Committed the `--terminal` option and the data. Decision 0045's open question (the data in git) was settled by Jeevesh's instruction.
- The untracked local files are gitignored, not committed. They are too big or only meant for this laptop.
- Pushed `orderflow` and `backtester`, and moved the laptop's `main` up to GitHub's.

**Tests:** 194 Python and 260 JavaScript, all passing, before committing.
