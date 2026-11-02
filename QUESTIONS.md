# Questions for Jeevesh

Most important first. Nothing here stopped the work; each has a default in `DECISIONS.md`.

## Needed before the results can mean anything

1. **Your manual trade log.** The brief's trade-by-trade comparison (both took it, only you, only the code) could not be done without the Excel log. Please add it and tell me the file. The old ChatGPT code would help too, if you find it.
2. **Check 20 or so trades on the chart.** Turn on the Overlay and say "yes, that's what I mean" or "no" to the swings, sweeps and MSS. The brief says to do this before trusting any statistic.
3. **Are the partials close to yours?** You take a partial on most trades (rule 7.2). See the partial rate in the report: if the code's is far below "most", the zones or the stall rule do not match what you see.

## From ASIA_SWEEP_RULES.md ("Still open")

4. **Support zones:** after you mark about 20 days, do the algorithm's zones match yours? Which does it miss or add? Run `python -m backtester.compare_zones --grid`.
5. **Second-trade window:** is 18:30 IST the right latest start for a second trade, given the 19:00 time exit?

## New ones, about rule readings

6. **After a skipped stop:** if the stop is over 13 pips and you skip, then price makes a new high and a new MSS with a smaller stop, would you take that? The code does (`after_skip: continue`).
7. **The candle that makes H:** if one candle sweeps AH and also closes below the swing low, is that an MSS for you? The code says no; it needs a later candle.
8. **Second trade's fresh sweep:** rule 8.5 says the new high made by the stop-out. The code uses the highest high from entry through the stop-out candle. Right?
9. **Both sides open together:** with both-sides on, a short and a long can run at once. Rule 8.2 was read as applying within a side. Right?
10. **A stall when price leaves the zone:** the code resets the count if price leaves the zone back toward entry. Is that how you see it?
11. **Time exit at a loss:** a trade closed at 19:00 at a loss allows no second trade (the window is over anyway for most). Agreed?

## Facts to confirm

12. **Commission:** is $4 per lot round turn, or per side? Per side would double it.
13. **Gold's contract size** in MT5 (Specification, "Contract size"). 100 oz is assumed, and it changes gold's commission in R.
14. **Real spreads:** FundedNext records almost no EURUSD spread (mean 0.02 pip). A week of logging spreads on your demo at your entry times would replace my estimates.
15. **Gold history:** FXCM has none. Older M1 from MT5, or a Dukascopy S3 account, would extend gold past 15 months.
16. **News calendar:** the news filter is built but off, and there is no calendar file. Which calendar do you want to use (the playbook suggests Forex Factory)?

## Housekeeping

17. **Dukascopy:** it now needs your own paid AWS account. FXCM covers the currency pairs. Do you want it anyway, mainly for gold?
18. **`data_external/` in OneDrive:** about 500 MB and thousands of small files, synced for no benefit, and the likely reason OneDrive showed you its big-change message. Moving it out would show as thousands of deletions and raise that same prompt, so I left it. Tell me if you want it moved. If you do, choose "keep the deletions" for that folder only.
19. **The other 8 playbook strategies and the Chart Fanatics four** are not coded. This job covered the Asia Sweep and the shared library.
