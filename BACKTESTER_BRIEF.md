# Backtester Brief — Strategy Coding, Reconciliation & Tuning

> Handoff from a planning discussion (1 Nov 2026). Read this fully before writing any code.
> The trader (me) will add the exact rules for each strategy below in the "Strategy rules" section.

---

## 1. Context

- I trade forex intraday using session-based, liquidity, SMC/ICT concepts (sweeps, MSS, FVG, order blocks, Fibonacci). No indicator strategies (RSI/MACD/MA crossovers).
- I have **ForexReplay**, my own bar-replay/backtesting app (this repo). Charts are in **India time (IST)**.
- Broker cost: **$4 per lot commission**, plus spread.
- Background: ~1 year as a research consultant at WorldQuant, so I'm used to parameter tuning with in-sample / out-of-sample discipline.
- **For now, all testing happens inside ForexReplay**, using its data. No MT5 / TradingView for this phase.

## 2. Goal

Code my strategies in Python so they can be backtested automatically, **but only after the code's trades match how I actually trade them manually.** Then let me tune parameters from a settings file, the way I tuned alphas at WorldQuant, with overfitting guardrails built in.

Manual testing of 12 strategies × 1 year × 3 pairs would take ~540–720 hours. Automation is meant to replace most of that.

## 3. The problem we must solve first

I previously had ChatGPT (free plan) code my **Asia sweep strategy**. The coded version gave very bad results in MT5 / TradingView. When I tested it manually, results were fairly good.

There are three possible reasons. Assume it's a mix until proven otherwise:

1. **Code wrong or too loose.** Terms like "MSS", "sweep", "displacement" were never given exact numeric definitions, so the code took many trades I'd never take. Also check for:
   - Session times wrong because of broker server time vs IST, or daylight-saving changes
   - Swing points detected on a different timeframe from the one I look at
   - SL and TP both hit inside one candle, with the wrong one assumed to fill first
2. **I used a real filter the code didn't have.** When trading manually I relied heavily on **support/resistance levels in the Asian session**. That is a candidate edge and must be turned into explicit rules.
3. **My manual results may be flattered.** Hindsight, skipping ugly days, perfect fills, ignoring spread and commission. The manual result must also earn trust.

## 4. Reconciliation process (do this before any large backtest)

1. **Rulebook, term by term.** For every term (sweep, MSS, FVG, displacement, S/R level, session range), agree a numeric definition with me. Ask me questions until each one is unambiguous. Scale size thresholds by ADR (e.g. 10-day average daily range) so rules work across pairs and volatility regimes.
2. **Make the code show its work.** Draw what the code detects onto the ForexReplay chart: swings, Asia range, sweeps, MSS, FVGs, S/R levels, entries/SL/TP, and exits. I will scroll through and say "yes, that's what I mean" or "no". Adjust definitions until I agree.
3. **Trade-by-trade comparison.** I'll provide an Excel log of manual trades. Run the code on the same days and sort every trade into:
   - **Both took it** → check entry, SL, TP, and result match
   - **Only I took it** → find the hidden rule I used and codify it as a filter, or mark it as hindsight
   - **Only the code took it** → find which condition I'd have rejected it on, and fix the definition

   Produce a mismatch report for each round. Repeat until the match rate is high.
4. **Identical costs and fills on both sides.** Spread, $4/lot commission, entry on the next candle after the signal (no same-candle look-ahead), and a conservative rule when SL and TP are both inside one candle (assume SL first unless lower-timeframe data says otherwise).
5. **No look-ahead.** Swing/pivot points that need right-side candles to confirm must only be usable after those candles have closed.
6. **One blind manual test.** After reconciliation, I'll test manually on an unseen period without peeking. If the edge survives, it's real.
7. **Hybrid fallback.** If some of my judgement can't be coded, build a semi-automated mode: the code finds candidate setups, I accept/reject each one in ForexReplay with one click, and every decision is logged so we can later study what I'm filtering on.

## 5. Parameter tuning (WorldQuant-style, with guardrails)

**Config-driven:** every threshold lives in one settings file (YAML or similar), never hard-coded. Example parameters:

| Parameter | Example |
|---|---|
| Sweep depth | fraction of ADR10 |
| MSS swing strength / lookback | candles each side, max bars back |
| Minimum FVG size | fraction of ADR10 |
| Session windows | IST start/end, DST-aware |
| SL buffer | fraction of ADR10 or pips |
| Reward-to-risk target | e.g. 1.5, 2, 3 |
| Partial exit | on/off, level, move to breakeven |
| S/R filter | touch count, tolerance, lookback days |
| News filter | on/off, minutes around event |

**Why guardrails matter:** at WorldQuant an alpha ran across thousands of stocks daily, so each tuning decision had a huge sample behind it. Here one strategy on 3 pairs gives maybe 100–300 trades a year. Tuning 15–20 parameters on that will find noise that looks amazing.

Build in:

- **Tune 3–5 important parameters at a time** on coarse grids, not all at once.
- **Robustness heatmaps.** Show results across neighbouring parameter values; I pick the middle of a stable plateau, never an isolated peak.
- **Same parameters on all pairs.** Pooling pairs increases sample size and is itself a robustness test.
- **In-sample / out-of-sample split.** Hold out the most recent period and look at it once. Walk-forward testing where data allows.
- **Count trials.** Record how many parameter combinations were tried per strategy; report a deflated Sharpe or similar adjustment.
- **2× cost stress test.** Strategy must stay positive with doubled spread + commission.
- **Report per strategy:** trade count, win rate, average R, expectancy with 95% confidence interval, max drawdown, longest losing streak, results by pair, by month/year, and by DST state.

## 6. Plan

**Phase 1 — Pilot: Asia sweep strategy**
- My rules are in `ASIA_SWEEP_RULES.md`. I'll also provide my manual trade log (Excel) and the old ChatGPT code if I can find it.
- First audit the old code and list what it got wrong.
- Then run the full reconciliation process (Section 4) until code and manual results agree.

**Phase 2 — Shared components**
- Once the pilot is reconciled, the definitions (sweep, MSS, FVG, S/R, ADR, sessions) become a shared library reused by every strategy.

**Phase 3 — Remaining strategies**
- Code each strategy from my rules using the shared library, with a quick check against ~20 manually replayed trades each.
- Some strategies only apply to certain pairs (e.g. EUR/GBP SMT needs both EURUSD and GBPUSD; the Fix reversal is for USD pairs). Don't force every strategy onto every pair.

**Phase 4 — Tuning and selection**
- Parameter tuning with the guardrails in Section 5, then out-of-sample check, then pick the strategies to forward-test on demo.

## 7. Strategies to code

Rule files in the repo root:
- `ASIA_SWEEP_RULES.md` — my own pilot strategy. Rules tagged [MINE] are exactly how I trade; [FILLED] are defaults to confirm; [OPTION] are filters OFF by default.
- `PLAYBOOK_8_STRATEGIES.md` — section 2 is the shared rulebook (default definitions for everything), section 4 has the full rules for strategies 1–8.

Where my own rules and the playbook disagree, **my rules win** for my strategy.

**Pilot**
- [ ] Asia Sweep (my own) — rules: `ASIA_SWEEP_RULES.md`

**8-strategy prop challenge playbook** — rules: `PLAYBOOK_8_STRATEGIES.md`, section 4
- [ ] 1. London Judas Sweep
- [ ] 2. Previous-Day High/Low Turtle Soup (H1)
- [ ] 3. Fibonacci 62–79% Pullback
- [ ] 4. NY Opening Range Breakout
- [ ] 5. Post-News Displacement Pullback
- [ ] 6. Post-Fix Dollar Reversal
- [ ] 7. Round-Number Stop-Cascade Continuation
- [ ] 8. EUR/GBP SMT Divergence

**Chart Fanatics playbook (4 strategies)**
- [ ] A. _name + rules to be added_
- [ ] B. _name + rules to be added_
- [ ] C. _name + rules to be added_
- [ ] D. _name + rules to be added_

These may contain discretionary judgement; if so, use the hybrid mode (Section 4, step 7).

## 8. Working rules for Claude Code

- Ask me before assuming any definition. If a rule is ambiguous, list the possible readings and let me choose.
- Show detections on the chart before trusting any statistics.
- Never tune on the out-of-sample period.
- Keep results logging fast: auto-export trades to an Excel workbook (one row per trade: date, pair, session, strategy, direction, entry, SL, TP, R result, parameters used), so I don't have to log by hand.
- Before starting, check which pairs and date ranges ForexReplay currently has data for, and tell me.
- **Data for other pairs:** I think ForexReplay only has EURUSD right now. I want to test other pairs too (GBPUSD first, then the other majors and gold). Write a script that downloads free historical data (e.g. Dukascopy), converts it to 5-minute candles in the same format ForexReplay uses, and saves it in a separate folder, never overwriting existing data. Get as many years as practical, since the algo isn't limited to the ~1 year I replay manually.
