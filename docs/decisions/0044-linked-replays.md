# 0044: Switching pairs in the middle of a replay (linked replays)

- **Date:** 6 Dec 2026
- **Status:** accepted
- **Decided by:** Jeevesh Prakash ("build the switching pairs in middle however hard it is", to trade whichever pair the strength meter shows moving), with Claude on how (marked below)

## What changed

During a replay on 1-minute candles, choosing another pair no longer ends the run. Three places do the switch:
- the pair picker
- a pair's row in the strength meter
- the **Switch** button in the new "Linked pairs" box

What happens on a switch:
1. **The session on screen is saved,** and the app opens on the other pair **at the same minute.**
2. **That pair's session** comes back with its trades if it had one; otherwise a new one starts there.
3. **Every other pair of the run keeps going in the background:**
   - pending orders fill
   - stops and targets are hit
   - each step forward on screen moves them to the same minute
4. **The "Linked pairs" box** in the trading panel lists each pair with its open trades and floating result, and the account across all of them.

## How (Claude's calls)

- **A switch still reloads the page,** as switching always has (decision 0021). The app is built around one pair's candles: the clock, both charts, the order-flow layer, the setup finder, the drawings. Making every one of those swap pairs while running would touch nearly every file. A reload keeps all of them as they are, at the cost of a second or two per switch.
- **Each pair stays an ordinary session,** in the same strategy. So:
  - its trades reach the journal and Analytics as before
  - it can be resumed on its own
  - its file carries the group (`group: { id, sessions }`), so resuming any pair of the group from Backtests brings the others back too
- **The pairs not on screen are "followers"** (`linked.js`): their saved session rebuilt on their own minutes by the normal rebuild, then moved forward with the replay. They are saved two seconds after they change, when you switch, and when the tab closes.
- **No look-ahead:** a follower is never moved past the newest minute the replay on screen has revealed. Looking back at history on screen does not move them.
- **One account:** an order is sized from this pair's balance plus what the other pairs have banked. That amount is recorded with each action (`elsewhere`), so a rebuild sizes every order the same.
- **A pair with no trades or drawings** is left out of the group when you switch away from it.

## Not yet done

- **Challenge mode** is refused for linked replays: its daily and maximum loss would be checked per pair, not on the whole account.
- **Swing (1-hour) replays** switch pairs as before (the run ends).
- **Pairs without the dollar** (EURGBP, GBPJPY...) cannot be traded: money on them needs a second rate (`pointValueFor`). Exporting them from MT5 is not enough on its own.
- **While the other pairs are loading,** an order is sized from this pair's balance only.
- **A switch is a page reload** (about 1-3 seconds with the other pairs' minutes to load).
