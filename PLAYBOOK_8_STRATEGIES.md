> **Note for Claude Code:** this is the original 8-strategy playbook, converted from its published page.
> - **Section 2 (shared rulebook)** is the source of default definitions: ADR10 thresholds, swings, MSS, sweeps, FVG, fill rules. Use it to fill any gap in my own rules.
> - **Section 4** has the full mechanical rules for strategies 1–8. Code those as written.
> - For the **Asia Sweep**, `ASIA_SWEEP_RULES.md` overrides this document wherever they differ (e.g. my swing-low and MSS definitions).
> - Ignore the tool references (TradingView, FX Replay, FX Backtest): all testing now happens in ForexReplay.

# Eight Mechanical Session & Liquidity Strategies for a Forex Prop Challenge

A backtesting playbook for EURUSD, GBPUSD and XAUUSD, written for an IST-based SMC/ICT trader.

> **Read this first.** This is an educational research plan, not financial advice, and I'm not a financial advisor. None of these strategies is known to be profitable. Each one is a *hypothesis* with a plausible market-structure story, written tightly enough that your backtest can confirm or kill it. Treat the win-rate and frequency numbers below as rough priors to be replaced by your own data.

---

## 0. Assumptions (your brackets were blank)

You left the bracketed fields as examples, so I filled them with those examples plus typical prop-firm terms. If your real values differ, the rules still work; only the IST schedule and the prop-fit notes change.

| Item | Assumed value |
| --- | --- |
| Pairs | EURUSD, GBPUSD, XAUUSD |
| Your trading hours | 12:00–22:00 IST |
| Timeframes | 15m context, 1m–5m execution (two strategies deliberately use H1/15m triggers so you can compare) |
| Prop rules | 2-step challenge; 5% daily loss limit; 10% max loss (static, from starting balance); 8% target phase 1, 5% phase 2; minimum 4 trading days; no time limit; high-impact-news restriction of ±2 minutes on the funded stage. These are common patterns, not any specific firm's terms. |
| Tool | TradingView bar replay or FX Replay |
| Risk per trade (for testing) | 0.5% of balance |

Check two firm-specific details before anything else, because they change what "safe" means: (1) whether the daily loss limit is measured on balance or equity (floating P&L), and (2) the exact reset time of the "day" (many firms reset at midnight server/CE(S)T time, which lands around 03:30–04:30 IST).

---

## 1. Time zones and daylight saving

IST never changes. London and New York do, and not on the same dates. The fix is simple: **anchor every rule to its home clock (London or New York), set your chart to that time zone while backtesting, and only convert to IST for your live schedule.** Every strategy below states its home clock.

**Conversion to IST**

| Home clock | On standard time | On summer time |
| --- | --- | --- |
| London | GMT (UTC+0) → add **5h30** | BST (UTC+1) → add **4h30** |
| New York | EST (UTC−5) → add **10h30** | EDT (UTC−4) → add **9h30** |

**Key anchors in IST**

| Event | Home time | IST (winter) | IST (summer) |
| --- | --- | --- | --- |
| End of Asian range (strategy 1) | 06:00 London | 11:30 | 10:30 |
| Frankfurt open | 07:00 London | 12:30 | 11:30 |
| London open | 08:00 London | 13:30 | 12:30 |
| US tier-1 data | 08:30 New York | 19:00 | 18:00 |
| US cash equity open | 09:30 New York | 20:00 | 19:00 |
| 10:00 NY data (ISM etc.) | 10:00 New York | 20:30 | 19:30 |
| WM/Reuters London fix | 16:00 London | 21:30 | 20:30 |
| 11:30 New York | 11:30 New York | 22:00 | 21:00 |

**DST switch dates**

* Rule: US summer time runs from the 2nd Sunday of March to the 1st Sunday of November. UK/EU summer time runs from the last Sunday of March to the last Sunday of October. The same rule applies to every year you backtest.
* 2026: US Mar 8 – Nov 1; UK Mar 29 – Oct 25. **Mismatch weeks:** Mar 8–28 and Oct 25–31.
* 2027: US Mar 14 – Nov 7; UK Mar 28 – Oct 31. **Mismatch weeks:** Mar 14–27 and Oct 31–Nov 6.

During mismatch weeks New York is only 4 hours behind London, so US data prints at 12:30 London instead of 13:30. Because each strategy uses its own home clock, the rules stay correct; just look up the IST time for that week. Tag mismatch-week trades in your journal so you can check whether they behave differently.

---

## 2. The shared rulebook (definitions every strategy uses)

The goal is that two people replaying the same day take the same trades. Every SMC/ICT term below has exactly one meaning in this document.

### 2.1 The ruler: ADR10

**ADR10** = the average of (high − low) of the last 10 completed daily candles. Compute it once, before the session, and write down the derived thresholds. It is a unit of measurement, not a signal; it lets one rule work on EURUSD and gold, and in both 2021 and 2026 volatility.

"Daily candle" means the New York 17:00 close convention (check your data feed uses this).

| Symbol | Meaning | Value |
| --- | --- | --- |
| p | Minimum sweep penetration | 0.02 × ADR10 |
| Pmax | Maximum sweep penetration (beyond this it's a breakout, not a sweep) | 0.30 × ADR10 |
| b | Stop / target buffer | 0.02 × ADR10 |
| minStop | Skip any trade whose stop distance is smaller than this | 0.08 × ADR10 |
| Displacement size | Minimum candle range to qualify as displacement | 1m: 0.04 · 5m: 0.08 · 15m: 0.15 · H1: 0.25 (× ADR10) |
| FVG minimum | Smallest gap that counts | 1m/5m: 0.01 × ADR10 · 15m: 0.02 × ADR10 |
| R:R floor | For structural targets, skip if reward/risk is below | 1.5 |

Example: EURUSD ADR10 = 70 pips → p = 1.4, Pmax = 21, b = 1.4, minStop = 5.6, 5m displacement ≥ 5.6 pips.

### 2.2 Candles and windows

A candle is identified by its **open time**. A candle is "inside a window" if its open time is ≥ the start and < the end. "Close" always means the candle's body close; wicks never confirm anything.

### 2.3 Swing high / swing low (fractal)

A **swing high** is a candle whose high is strictly greater than the highs of the 2 candles before it and greater than or equal to the highs of the 2 candles after it. A swing low mirrors this. A swing point is **confirmed** only after the 2 following candles have closed, so you can never use it before then (this prevents look-ahead bias). Swing points are always measured on the timeframe the rule names.

### 2.4 Break of structure (BOS) and market structure shift (MSS)

* **BOS (bullish):** a candle closes above the most recent confirmed swing high on that timeframe. Bearish mirrors.
* **MSS (bullish, after a sweep of a low):** let SX be the sweep's extreme low. The **reference high** is the most recent confirmed swing high whose candle printed *before* the SX candle. An MSS occurs when a candle closes above the reference high within the number of candles the strategy allows (counted from the SX candle), **and** at least one candle between the SX candle and the MSS candle (inclusive) is a displacement candle that created an FVG in the MSS direction. Bearish mirrors.

### 2.5 Liquidity levels used

* **Asian range (AH/AL):** high and low of 00:00–06:00 London.
* **PDH/PDL:** previous daily candle's high and low. **PDmid** = their midpoint.
* **Pre-NY range (PNH/PNL):** high and low of 00:00–08:00 New York.
* **Round-number grid:** defined in strategy 7.

### 2.6 Sweep vs. acceptance

* **Sweep of a high H:** a candle trades above H by at least p. The **sweep extreme SX** is the highest price reached since the first penetration and keeps updating while it stays ≤ H + Pmax. If price ever trades above H + Pmax, it's not a sweep; the setup is dead.
* **Acceptance:** a candle *closes* beyond the level by more than the strategy's acceptance threshold. Acceptance kills reversal setups on that side.

### 2.7 Displacement

A **displacement candle** has a body ≥ 60% of its total range **and** a range ≥ the displacement size for its timeframe (table 2.1).

### 2.8 Fair value gap (FVG) and consequent encroachment (CE)

Take three consecutive candles 1, 2, 3.

* **Bullish FVG:** low of candle 3 > high of candle 1. Zone = [high of 1, low of 3].
* **Bearish FVG:** high of candle 3 < low of candle 1. Zone = [high of 3, low of 1].
* The FVG is **created** when candle 3 closes, and must be at least the FVG minimum size.
* **CE** = the midpoint of the zone.
* "The most recent FVG at or before candle X" = the qualifying FVG whose candle 3 closed latest, not later than candle X.

### 2.9 Order block (OB)

Used only in strategy 3. A **bullish OB** is the last down-close candle (close < open) before the first bullish displacement candle of a leg, searching back at most 3 candles from that displacement candle. If there is no down-close candle in those 3, the leg has no OB. The OB zone is that candle's full range (high to low). Bearish mirrors with up-close candles.

### 2.10 News and calendar rules (global)

* Pick **one** economic calendar (for example Forex Factory) and use its highest-impact flag as the definition of "high-impact." Don't switch calendars mid-test.
* **Tier-1 US releases** (used by strategies 4, 5, 8): Nonfarm Payrolls, CPI, Retail Sales, Core PCE when released at 08:30 NY. Use the actual release timestamp on the calendar; dates occasionally shift.
* **Global flatten rule** (all strategies except 5): close any open trade 5 minutes before a high-impact release in either currency of the pair (USD for gold). No new entries from 5 minutes before until 30 minutes after that release.
* **Skip days:** US or UK bank holidays, Dec 24 – Jan 2, and any day with shortened trading hours.

### 2.11 Execution conventions for replay (the fill rules)

1. A **market entry** fills at the open of the candle after the signal candle.
2. A **limit order** counts as filled only if price trades *through* the limit by at least one typical spread. A touch is not a fill.
3. If one candle touches both stop and target, count it as a **stop**.
4. If a limit order fills on a candle that also touches the stop, count it as a **loss**.
5. **Time exits** fill at the open of the candle at the exit time.
6. No moving to breakeven, no partials, no trailing. Management variants can be tested later as separate, pre-written variants.
7. Record both **gross R** and **net R** (after spread, commission and slippage; see section 6).

### 2.12 Risk and exposure (global)

* Risk 0.5% per trade in testing.
* EURUSD long, GBPUSD long and XAUUSD long are all "short USD" and belong to one exposure bucket (shorts likewise). Hold at most one open trade per bucket per strategy.
* In live trading across several strategies, stop for the day after −1.5% or 2 losing trades, whichever comes first.
* **All eight strategies are intraday**: no overnight or weekend holds, no swap costs.

---

## 3. Prop-firm math referenced throughout

**Losing streaks.** For a win rate W over 100 trades, the *typical* longest losing streak is roughly log(100·W) ÷ log(1/(1−W)). Real samples regularly run 2–4 losses longer than this.

| Win rate | Typical longest streak in 100 trades | Drawdown of that streak at 0.5% risk | At 1% risk |
| --- | --- | --- | --- |
| 30% | ~9–10 | ~4.5–5% | ~9–10% |
| 35% | ~8 | ~4% | ~8% |
| 40% | ~7 | ~3.5% | ~7% |
| 45% | ~6 | ~3% | ~6% |
| 50% | ~5–6 | ~2.5–3% | ~5–6% |

The implication: against a 10% max-loss limit, **1% risk per trade on a 30–35% win-rate strategy is dangerous**; 0.5% is survivable.

**Break-even win rate** for a fixed reward of R per 1 unit of risk = 1 ÷ (1 + R), before costs. 1.5R → 40%. 2R → 33.3%. 2.4R → 29.4%. 3R → 25%.

**Trades needed to pass.** An 8% target at 0.5% risk is about 16R. Trades needed ≈ 16 ÷ (net expectancy per trade in R). At +0.2R that's ~80 trades; at +0.3R, ~53. Low-frequency strategies at low risk are slow. This speed-vs-survival trade-off is exactly what the Monte Carlo step in section 6 measures.

---

## 4. The eight strategies

Each strategy tests a different market behaviour: session-open reversal, daily-level failed breakout, trend pullback, volatility expansion, news continuation, benchmark-fix flow, stop-cascade continuation, and intermarket divergence. Short-side rules are written out where it's clearer; the opposite side always mirrors them.

---

### Strategy 1 — London Judas Sweep

**One line:** Fade the first raid on the Asian range during the London open, after a 5-minute MSS.

**Market logic.** EUR and GBP trade on thin liquidity during Asian hours, so the overnight range is usually narrow and its edges are obvious to everyone. Stop-losses and breakout stop-orders accumulate just beyond those edges. Carol Osler's studies of a large bank's actual order book found that stop-loss orders cluster just beyond salient price levels and that triggering them produces short, self-reinforcing "price cascades" (Osler 2003, 2005). When European liquidity arrives, trading activity and volatility jump sharply, a pattern well documented in the intraday-seasonality literature (Andersen & Bollerslev 1998; Ito & Hashimoto 2006). A large participant who needs to buy can fill against the sell-stops under the Asian low; once that pool is absorbed and no new sellers appear, price snaps back. ICT's "Judas swing" story (deliberate manipulation) isn't proven. The mechanical explanation, stop-cascade exhaustion plus liquidity provision at the open, is enough, and it's testable.

**Pairs and window.** GBPUSD and EURUSD primary. XAUUSD as a separate test (London is the hub of the OTC gold market, so gold also reacts at this open). Home clock: **London**.

| Phase | London | IST (UK winter) | IST (UK summer) |
| --- | --- | --- | --- |
| Asian range | 00:00–06:00 | 05:30–11:30 | 04:30–10:30 |
| Early-sweep check | 06:00–07:30 | 11:30–13:00 | 10:30–12:00 |
| Sweep and entry window | 07:30–10:30 | 13:00–16:00 | 12:00–15:00 |
| Time exit | 13:00 | 18:30 | 17:30 |

The window starts at 07:30 London so it fits your 12:00 IST start in both seasons.

**Rules (short side; longs mirror)**

*Bias:* none from a higher timeframe. Direction comes from which side is swept first; the 15m chart is used only for the acceptance filter.

*Pre-session*

1. Compute ADR10 and thresholds. Mark AH and AL. Let AW = AH − AL.
2. Skip the pair today if AW > 0.40 × ADR10, or if a high-impact event for either currency is scheduled 06:30–10:30 London (USD events for gold).
3. If price traded above AH by ≥ p between 06:00 and 07:30 London, the high side is dead today (same logic for AL). If both are dead, skip.

*Setup*

4. **Sweep:** a 5m candle inside the window trades above AH by ≥ p. Track SX. If SX exceeds AH + Pmax, this side is dead.
5. **Acceptance filter:** if any 15m candle closes above AH + 0.10 × ADR10 before the MSS, this side is dead and the pair is finished for the day.
6. **MSS (5m):** within 12 candles of the candle that printed the current SX, a 5m candle closes below the reference low (section 2.4), with a qualifying displacement candle and bearish FVG in the move. If SX updates, restart the 12-candle count from the new SX candle.

*Entry trigger*

7. Sell limit at the CE of the most recent bearish 5m FVG at or before the MSS candle. The order lives for 6 candles after the MSS close. Cancel if unfilled by then, or if price reaches the target first.

*Stop and target*

8. Stop = SX + b.
9. Target = AL + b.
10. Skip the trade if reward ÷ risk < 1.5, or if the stop distance < minStop.

*Invalidation and no-trade*

11. Time exit at 13:00 London (before US data). The global flatten rule applies.
12. One trade per pair per day, first qualifying side only. If both AH and AL are swept before any MSS forms, no trade.

**Where it fails.** Trend days where London opens and never looks back, especially after big overnight news or inside a strong daily trend. The acceptance filter removes some of these, but "sweep, fake MSS, continuation" will be your main loss type. It also struggles when Asia already trended (range broken early), on Mondays and pre-holiday sessions, and in quiet August weeks when London fails to expand (you'll see many time exits). 5m stops are small, so this is cost-sensitive: one pip of spread can be 15–20% of R.

**Expected characteristics (priors).** About 3–6 trades per pair per month. Targets typically 2–4R. Win rate plausibly 30–45%.

**Prop fit.** At most one loss per pair per day, and EURUSD/GBPUSD share an exposure bucket, so daily risk from this strategy is usually 0.5% and at most 1% (if one pair's trade closes before the other triggers). Expect streaks of ~8 losses somewhere in 100 trades (about −4% at 0.5% risk). Positions are closed before US data, which keeps it compatible with strict news rules.

**Learning resources**

* Papers: Osler, C. (2003), "Currency Orders and Exchange Rate Dynamics: An Explanation for the Predictive Success of Technical Analysis," *Journal of Finance*. Osler, C. (2005), "Stop-loss orders and price cascades in currency markets," *Journal of International Money and Finance*. Andersen, T. & Bollerslev, T. (1998), "Deutsche Mark–Dollar Volatility: Intraday Activity Patterns, Macroeconomic Announcements, and Longer Run Dependencies," *Journal of Finance*. Ito, T. & Hashimoto, Y. (2006), "Intraday seasonality in activities of the foreign exchange markets: Evidence from the electronic broking system," *Journal of the Japanese and International Economies*.
* Books: Richard Lyons, *The Microstructure Approach to Exchange Rates* (MIT Press). Kathy Lien, *Day Trading and Swing Trading the Currency Market* (Wiley), for session characteristics.
* YouTube channels: The Inner Circle Trader (origin of the "Judas swing" and "killzone" vocabulary), TJR.
* Search terms: `ICT Judas swing London open`, `Asian range liquidity sweep London`, `ICT London killzone`, `Osler stop loss orders price cascades`.

---

### Strategy 2 — Previous-Day High/Low "Turtle Soup" (H1)

**One line:** Fade a failed break of yesterday's high or low, confirmed by an hourly close back inside.

**Market logic.** PDH and PDL are probably the most-watched intraday reference levels in FX, so breakout buy-stops and protective stops pile up just beyond them (the same order-clustering mechanism Osler documented). When price pokes through and immediately closes back inside, the breakout buyers are trapped, and their stop-outs add fuel to the reversal. Linda Raschke and Laurence Connors popularised this as "Turtle Soup," originally a fade of failed 20-day breakouts. This version deliberately uses a *slow* trigger (H1 close) so you can compare it with the 5m triggers in strategies 1 and 8: fewer false signals and lower cost drag, but wider stops. The evidence for failed-breakout edges is mostly practitioner-based. There's also a known counter-force: in trending regimes, breaks of prior highs tend to continue.

**Pairs and window.** EURUSD, GBPUSD, XAUUSD. Home clock: **London**.

| Phase | London | IST (UK winter) | IST (UK summer) |
| --- | --- | --- | --- |
| Sweep candles (H1 opens) | 08:00–15:00 | 13:30–20:30 | 12:30–19:30 |
| Latest entry | 15:00 | 20:30 | 19:30 |
| Time exit | 16:30 | 22:00 | 21:00 |

**Rules (short at PDH; longs at PDL mirror)**

*Bias:* none. Direction comes from which level fails.

*Setup*

1. Mark PDH, PDL, PDmid. If price already traded above PDH before 08:00 London today, the PDH side is dead today.
2. **Sweep candle:** an H1 candle opening 08:00–15:00 London trades above PDH by ≥ p, with its high ≤ PDH + Pmax.
3. **Confirmation:** that same H1 candle, or the next one, closes below PDH.
4. If the sweep candle contains a high-impact release for either currency, the setup is void. News-driven breaks carry real information and tend not to fail (Andersen et al. 2003).

*Entry trigger*

5. Market sell at the open of the H1 candle after confirmation, but only if that open is at or before 15:00 London.

*Stop and target*

6. Stop = highest high from the sweep candle through the confirmation candle, + b.
7. Target = PDmid.
8. Skip if reward ÷ risk < 1.5, if the stop distance < minStop, or if the stop distance > 0.40 × ADR10.

*Invalidation and no-trade*

9. Time exit at 16:30 London. Global flatten rule applies.
10. One trade per pair per day; first qualifying level only.

**Where it fails.** Persistent one-directional regimes (a strong USD trend, or a sustained gold rally) where you keep fading breaks that eventually go. Days when the break happens on a data release (filtered). Slow afternoons where price stalls between the level and PDmid and the time exit takes a small loss. Wide H1 stops mean small position sizes, so gold's contract minimums may force you to round risk.

**Expected characteristics (priors).** About 3–6 trades per pair per month. 1.5–3R. Win rate plausibly 35–50%.

**Prop fit.** Moderate. Market entries on H1 are easy to replicate live and less sensitive to spread than 1–5m entries. A cluster of losses in a trending month is the main risk, so check its drawdown in a year like 2022 (strong USD trend) separately.

**Learning resources**

* Books: Laurence Connors & Linda Bradford Raschke, *Street Smarts: High Probability Short-Term Trading Strategies* (the "Turtle Soup" pattern). Adam Grimes, *The Art and Science of Technical Analysis* (Wiley), on failed breakouts and pullbacks.
* Papers: Osler (2003), as above. Andersen, T., Bollerslev, T., Diebold, F. & Vega, C. (2003), "Micro Effects of Macro Announcements: Real-Time Price Discovery in Foreign Exchange," *American Economic Review*.
* YouTube: The Inner Circle Trader (previous-day high/low as "buy-side/sell-side liquidity").
* Search terms: `Linda Raschke turtle soup`, `previous day high low liquidity sweep`, `failed breakout reversal strategy`, `ICT buy side sell side liquidity`.

---

### Strategy 3 — Displacement Leg → Fibonacci 62–79% Pullback

**One line:** After a 15m break of structure with displacement, buy (or sell) a deep retracement into the 62–79% zone when it overlaps an FVG or order block.

**Market logic.** This is the trend-continuation member of the set. A displacement candle that breaks structure is a footprint of aggressive, one-sided order flow; order-flow research shows flow carries information and moves prices persistently rather than randomly (Evans & Lyons 2002), and large orders are typically split and executed over time, which is why impulses often resume after a pause. The 62–79% band is a standardised way of saying "a deep pullback that hasn't erased the leg." Be honest with yourself about the Fibonacci part: there is no solid academic evidence that 61.8% or 78.6% are special numbers. Any edge here comes from (a) pullback-in-trend behaviour and (b) the self-fulfilling clustering of orders around widely-watched levels (Osler 2000). Technical rules in FX have historically shown some profitability that has decayed over time as markets adapted (Menkhoff & Taylor 2007; Neely, Weller & Ulrich 2009).

**Pairs and window.** EURUSD, GBPUSD, XAUUSD. Home clock: **London**.

| Phase | London | IST (UK winter) | IST (UK summer) |
| --- | --- | --- | --- |
| BOS candle must open | 07:30–14:45 | 13:00–20:15 | 12:00–19:15 |
| Entries allowed | 07:30–15:30 | 13:00–21:00 | 12:00–20:00 |
| Time exit | 16:30 | 22:00 | 21:00 |

**Rules (long side; shorts mirror)**

*Bias (15m):* bullish when the setup below exists; the BOS direction is the bias.

*Setup*

1. **BOS with displacement:** a 15m candle closes above the most recent confirmed 15m swing high (call it H\_ref). The BOS candle or the candle immediately before it must be a 15m displacement candle.
2. **Anchor low L0** = the lowest low of all 15m candles from the H\_ref candle through the BOS candle.
3. **Leg high LH** = the highest high reached from the BOS candle onward. LH keeps updating until price first trades at or below the 50% level, LH − 0.5 × (LH − L0). At that moment the leg is **frozen**.
4. **Size filter:** at freeze, LH − L0 must be ≥ 0.30 × ADR10.
5. **Confluence:** the zone from 61.8% to 78.6% retracement (LH − 0.618·leg down to LH − 0.786·leg) must overlap at least partly with a bullish 15m FVG or a bullish 15m OB created inside the leg.

*Entry trigger*

6. At freeze, place a buy limit at the 70.5% retracement: LH − 0.705 × (LH − L0).
7. If the freeze candle itself already trades through the 70.5% level, skip (you couldn't have placed the order in time).
8. The order lives for 16 15m candles or until 15:30 London, whichever comes first.
9. If price makes a new high above LH before filling, cancel and restart from step 3 with the new LH.

*Stop and target*

10. Stop = L0 − b.
11. Target = LH − b. This gives roughly 2.2–2.4R by construction.
12. Skip if the stop distance < minStop.

*Invalidation and no-trade*

13. Time exit at 16:30 London. Global flatten rule applies.
14. Maximum 2 trades per pair per day, never two open at once on the same pair.

**Why this uses a resting limit and not a 1m trigger.** It gives you one strategy in the set with a pure resting-order entry, which is the easiest kind to replay without hindsight. A 1m-MSS entry inside the zone is a legitimate variant, but test it only as a separately written variant and count it as an extra trial (section 7).

**Where it fails.** Choppy, two-sided days with BOS in both directions. V-shaped reversals where a 79% pullback becomes a 100% reversal (your most common loss). Late-day legs that run out of time. News spikes that create "legs" with no follow-through (filtered by the flatten rule, but legs formed just before the no-entry window still count).

**Expected characteristics (priors).** About 4–8 trades per pair per month. ~2.3R fixed. Win rate plausibly 30–40%, so break-even sits near 30%.

**Prop fit.** Moderate variance. Up to 2 losses per pair per day is possible, so rely on the global daily stop. Streaks of 9–10 losses are plausible at a 30–35% win rate: keep risk at 0.5%.

**Learning resources**

* Books: Constance Brown, *Fibonacci Analysis* (Bloomberg Press). Adam Grimes, *The Art and Science of Technical Analysis*.
* Papers: Osler, C. (2000), "Support for Resistance: Technical Analysis and Intraday Exchange Rates," *FRBNY Economic Policy Review*. Evans, M. & Lyons, R. (2002), "Order Flow and Exchange Rate Dynamics," *Journal of Political Economy*. Menkhoff, L. & Taylor, M. (2007), "The Obstinate Passion of Foreign Exchange Professionals: Technical Analysis," *Journal of Economic Literature*. Neely, C., Weller, P. & Ulrich, J. (2009), "The Adaptive Markets Hypothesis: Evidence from the Foreign Exchange Market," *Journal of Financial and Quantitative Analysis*.
* YouTube: The Inner Circle Trader, TJR, Rayner Teo (pullback trading in general).
* Search terms: `ICT fibonacci 62 79 retracement`, `fair value gap fibonacci confluence`, `order block fibonacci entry`, `trading pullbacks in a trend`.

---

### Strategy 4 — New York Opening Range Breakout (compression filter)

**One line:** Trade the first displacement close outside the 09:30–10:00 New York range, on days when the range is compact and the day still has room to run.

**Market logic.** This is the volatility-expansion member of the set. Toby Crabel's work on opening range breakouts showed that expansion often follows contraction. The US cash equity open concentrates institutional order flow, which spills into USD pairs and especially gold, where US futures trading is a major venue for price discovery during New York hours. Intraday volatility shows a clear bump around US hours (Andersen & Bollerslev 1998). In US equity markets, early-session returns have been found to predict late-session returns (Gao, Han, Li & Zhou 2018), though that evidence is from equities, not FX. The honest caveat: spot FX has no opening auction, so the 09:30 anchor is borrowed from equities. Gold is the most natural fit.

**Pairs and window.** XAUUSD primary; EURUSD and GBPUSD secondary. Home clock: **New York**.

| Phase | New York | IST (US winter) | IST (US summer) |
| --- | --- | --- | --- |
| Opening range (OR) | 09:30–10:00 | 20:00–20:30 | 19:00–19:30 |
| Breakout candle must open | 10:00–11:00 | 20:30–21:30 | 19:30–20:30 |
| Time exit | 11:30 | 22:00 | 21:00 |

**Rules (long side; shorts mirror)**

*Bias:* none; the breakout direction decides.

*No-trade days*

1. Skip tier-1 US release days (strategy 5 owns those), FOMC days, and days with a high-impact release at 10:00 NY.

*Setup*
2. ORH and ORL = high and low of the six 5m candles from 09:30 to 09:55. ORmid = midpoint. ORW = ORH − ORL.
3. **Compression filter:** ORW must be between 0.08 × ADR10 and 0.25 × ADR10.
4. **Room filter:** the range from 03:00 to 09:30 NY must be ≤ 0.70 × ADR10.

*Entry trigger*

5. The **first** 5m candle opening 10:00–11:00 NY that closes above ORH + b or below ORL − b decides the day.
6. If that candle is a 5m displacement candle, enter at market on the next candle's open in its direction. If it isn't, no trade today.

*Stop and target*

7. Stop = ORmid − b.
8. Target = entry + 2R.
9. Skip if the stop distance < minStop.

*Invalidation*

10. Time exit at 11:30 NY. One trade per pair per day. No reversal trade after a failed breakout.

**Where it fails.** False breakouts, which are literally the pattern strategy 2 is betting on, so these two strategies partly hedge each other. Quiet days before big events. Summer and holiday weeks. Retests of the range that tag the midpoint stop before the move continues. In winter the time exit lands exactly at 22:00 IST, the end of your window.

**Expected characteristics (priors).** About 5–8 trades per pair per month after filters. Fixed 2R. Win rate plausibly 35–45%.

**Prop fit.** Simple, fast, and easy to execute live. Daily exposure is one trade per bucket. News-rule friendly because it skips tier-1 days and 10:00 releases.

**Learning resources**

* Books: Toby Crabel, *Day Trading with Short Term Price Patterns and Opening Range Breakout* (1990; out of print and hard to find). Connors & Raschke, *Street Smarts* (range-contraction patterns).
* Papers: Gao, L., Han, Y., Li, S. & Zhou, G. (2018), "Market Intraday Momentum," *Journal of Financial Economics*. Andersen & Bollerslev (1998), as above.
* YouTube: I don't know of a channel that covers FX opening-range breakouts rigorously enough to single out; use the search terms below and judge each video against these rules.
* Search terms: `Toby Crabel opening range breakout`, `NR7 opening range breakout`, `gold New York open breakout strategy`, `opening range breakout backtest`.

---

### Strategy 5 — Post-News Displacement Pullback (US tier-1 data)

**One line:** Let a tier-1 US release make its first move, then buy or sell a 50% retracement of that 15-minute impulse in the same direction.

**Market logic.** This is the event-driven member. Macro surprises move exchange rates almost instantly (Andersen, Bollerslev, Diebold & Vega 2003), but the adjustment doesn't finish in the first second: news also changes order flow, which keeps pushing prices for some time afterward (Evans & Lyons 2008). The strategy skips the unplayable first spike and tries to capture that second, flow-driven phase. The honest caveat is that most of the price adjustment happens immediately, so the part left for you is smaller, and "knee-jerk" reversals are common.

**Pairs and window.** EURUSD, GBPUSD, XAUUSD, but in live trading **take only one per event** (they're the same USD bet). Fix the priority order in advance (for example XAUUSD → EURUSD → GBPUSD) and don't change it. In backtesting, record all three so you have enough trades. Home clock: **New York**.

| Phase | New York | IST (US winter) | IST (US summer) |
| --- | --- | --- | --- |
| Release (T) | 08:30 | 19:00 | 18:00 |
| Impulse measurement | 08:30–08:45 | 19:00–19:15 | 18:00–18:15 |
| Limit order live | 08:45–10:00 | 19:15–20:30 | 18:15–19:30 |
| Time exit | 11:30 | 22:00 | 21:00 |

**Rules (bullish impulse; bearish mirrors)**

*Events:* tier-1 list only (NFP, CPI, Retail Sales, Core PCE at 08:30 NY).

*Setup (5m)*

1. Use the three 5m candles opening 08:30, 08:35 and 08:40.
2. **Direction:** bullish if the 08:40 candle closes above the 08:30 candle's open.
3. **Anchor high** = highest high of the three candles. **Anchor low** = lowest low of the three. Impulse = anchor high − anchor low.
4. **Size:** impulse ≥ 0.25 × ADR10, else skip.
5. **Displacement:** at least one of the three candles is a 5m displacement candle in the impulse direction that created a bullish FVG.
6. **Whipsaw filter:** if the 08:40 candle closes below the 50% level of the impulse, skip.
7. Skip if another high-impact release is scheduled between 08:45 and 11:30 NY.

*Entry trigger*

8. At 08:45, place a buy limit at anchor low + 0.5 × impulse. Valid until 10:00 NY. Cancel if the target is reached first.

*Stop and target*

9. Stop = anchor low − 0.05 × ADR10 (a wider buffer than usual, because post-news spreads and wicks are larger).
10. Target = entry + 1.5R.

*Invalidation*

11. Time exit at 11:30 NY. This strategy is exempt from the global flatten rule (it only exists around news), but it still respects the "one USD bucket" rule.

**Where it fails.** Mixed releases (for example strong headline payrolls with weak wages or big revisions) that spike one way and reverse. Moves that are fully priced in the first 30 seconds. Retracements that go well beyond 50%. Your costs will be highest here: spreads widen around releases and slippage is real, so use the news-window cost multipliers in section 6.

**Expected characteristics (priors).** About 3–5 events per month, so 3–5 trades per pair per month and only one per event live. 1.5R. Win rate plausibly 40–55%. Low sample size is the central problem: you need several years of data per pair.

**Prop fit.** The strategy you must check against your firm's news rules. Entry comes at least 15 minutes after the release, which clears most "±2 to ±5 minute" restrictions, but some firms restrict *holding* through news or apply different rules on funded accounts. Read the fine print. Low frequency means this strategy alone would pass slowly; it's more useful as a complement to another strategy.

**Learning resources**

* Papers: Andersen, Bollerslev, Diebold & Vega (2003), as above. Evans, M. & Lyons, R. (2008), "How is macro news transmitted to exchange rates?," *Journal of Financial Economics*.
* Books: Kathy Lien, *Day Trading and Swing Trading the Currency Market* (news-trading sections). Richard Lyons, *The Microstructure Approach to Exchange Rates*.
* YouTube: TJR and The Inner Circle Trader both discuss trading around CPI and NFP in their own frameworks.
* Search terms: `trading NFP retracement forex`, `CPI release gold price reaction`, `macro announcement exchange rate order flow`, `ICT news candle fair value gap`.

---

### Strategy 6 — Post-Fix Dollar Reversal (London 4pm)

**One line:** After the dollar strengthens into the London 4pm fix and prints a new session extreme, buy EURUSD or GBPUSD once a 1m MSS confirms the post-fix reversal.

**Market logic.** This is the flow-driven member, and it has the strongest direct academic evidence of the set. The WM/Reuters 4pm London fix is the benchmark many asset managers, index funds and corporates execute against, so predictable order flow concentrates around it. Krohn, Mueller & Whelan (2024, *Journal of Finance*) document that the US dollar tends to appreciate in the run-up to the major FX fixes and depreciate afterwards, with the drifts persisting for hours and the pattern present across years and currencies; they attribute it to dealers managing inventory risk while supplying dollars at the fixes. Evans (2018) studies trading and price behaviour around the WM/Reuters fix, and Melvin & Prins (2015) show that month-end equity-hedge rebalancing creates predictable flows at the fix. After the 2013–2014 benchmark scandal, regulators pushed reforms including a wider fix calculation window (FSB 2014).

This design follows the published direction: **long EURUSD/GBPUSD only** (short USD) after the fix. A short-side version would be testing something the research doesn't support. The SMC layer (new-low sweep plus 1m MSS) is a filter I added; it is not part of the research.

**Pairs and window.** EURUSD and GBPUSD only. The research covers currencies; gold's benchmark is a separate auction with different mechanics, so I haven't included it. Home clock: **London**.

| Phase | London | IST (UK winter) | IST (UK summer) |
| --- | --- | --- | --- |
| Pre-fix drift measurement | 13:00–15:55 | 18:30–21:25 | 17:30–20:25 |
| Fix (F) | 16:00 | 21:30 | 20:30 |
| Trigger window | 16:05–16:40 | 21:35–22:10 | 20:35–21:10 |
| Time exit | 17:00 | 22:30 | 21:30 |

**Your hours conflict in winter:** the trade runs until 22:30 IST. Either extend your window by 30 minutes from November to March, or test winter trades separately and decide in advance whether you'll take them.

**Rules (longs only)**

*Bias:* short USD after the fix, conditional on USD strength before it.

*Setup*

1. **Pre-fix dollar strength:** the close of the 5m candle opening at 15:55 is below the open of the 5m candle opening at 13:00 by at least 0.15 × ADR10.
2. **Liquidity taken:** between 15:00 and 16:05 (1m candles), price trades below the lowest low printed between 12:00 and 15:00. Call the lowest price from 15:00 to 16:05 **X**.
3. If price trades below X after 16:05, the setup is void.

*Entry trigger (1m)*

4. **MSS:** between 16:05 and 16:40, a 1m candle closes above the reference high (the most recent confirmed 1m swing high printed before the X candle), with a qualifying 1m displacement candle and bullish FVG in the move up from X.
5. Buy limit at the CE of the most recent bullish 1m FVG at or before the MSS candle. The order lives for 10 candles.

*Stop and target*

6. Stop = X − b.
7. Target = entry + 2R.
8. Skip if the stop distance < minStop.

*Invalidation*

9. Time exit at 17:00 London. One trade per day across both pairs (same bucket); if both qualify, take EURUSD (decide your rule in advance).
10. Tag last-business-day-of-month trades. Month-end is when fix flows are largest, so compare that subgroup, but only as a pre-planned comparison.

**Where it fails.** The pre-fix dollar move may be real information rather than temporary flow pressure, in which case there's no reversal. The paper's effect is an average across many days and is small per day in price terms, so retail CFD spreads can consume it. The strategy only captures the first hour of a drift that research says lasts longer. Liquidity thins as London closes, which increases slippage. The 1m trigger requires good 1m history, which some replay plans limit.

**Expected characteristics (priors).** About 2–4 trades per pair per month. Fixed 2R. Win rate plausibly 35–45%.

**Prop fit.** Low frequency and a late window. Useful as a second, low-correlation strategy rather than a standalone way to pass. Costs matter a lot at 1m stop sizes.

**Learning resources**

* Papers: Krohn, I., Mueller, P. & Whelan, P. (2024), "Foreign Exchange Fixings and Returns around the Clock," *Journal of Finance* 79(1). Evans, M. (2018), "Forex trading and the WMR Fix," *Journal of Banking & Finance*. Melvin, M. & Prins, J. (2015), "Equity hedging and exchange rates at the London 4 p.m. fix," *Journal of Financial Markets*. Financial Stability Board (2014), *Foreign Exchange Benchmarks: Final Report*.
* Books: Larry Harris, *Trading and Exchanges: Market Microstructure for Practitioners* (Oxford University Press), for dealer inventory and liquidity provision.
* YouTube: I'm not aware of a channel that covers fix flows rigorously; use the search terms.
* Search terms: `WM Reuters 4pm fix explained`, `month end rebalancing forex fix`, `FX fixing dollar return pattern`, `Krohn Mueller Whelan FX fixings`.

---

### Strategy 7 — Round-Number Stop-Cascade Continuation

**One line:** When a 15m displacement candle closes through a round number, buy the retest and target just before the next round number.

**Market logic.** This one comes almost directly from Osler's research. Using a bank's actual order book, she found that take-profit orders cluster *at* round numbers (which tends to stop trends there) while stop-loss orders cluster *just beyond* them (which tends to accelerate trends once the level breaks) (Osler 2000, 2003, 2005). This strategy bets on the second effect: once a round number breaks with displacement, the stop cascade continues toward the next level. The target is set just short of the next round number to exit before the take-profit cluster. Kathy Lien's "fade the double zeros" setup bets on the first effect, so the two approaches are competing hypotheses and your data decides. Caveat: Osler's order data is from around 2000, and round numbers are now watched by everyone, including algorithms.

**Pairs and window.** EURUSD, GBPUSD, XAUUSD. Home clock: **London**.

| Phase | London | IST (UK winter) | IST (UK summer) |
| --- | --- | --- | --- |
| Breakout candle must open | 07:30–15:15 | 13:00–20:45 | 12:00–19:45 |
| Entries allowed until | 16:15 | 21:45 | 20:45 |
| Time exit | 16:30 | 22:00 | 21:00 |

**The grid (spacing G)**

* EURUSD and GBPUSD: every 00 and 50 level (for example 1.1700, 1.1750). G = 50 pips.
* XAUUSD: at the start of each calendar year in your test, take the previous year's average daily range and choose G from {$10, $25, $50, $100}, whichever is closest to 0.6 × that range. Write it down and don't change it within the year. (Gold's price and volatility have changed too much for one fixed grid to work across years.)

**Rules (long side; shorts mirror)**

*Bias (15m):* the breakout direction.

*Setup*

1. A 15m candle that **opened below** grid level L **closes above** L + 0.05 × ADR10, and is a 15m displacement candle.
2. That close must be below L + 0.5 × G (the move isn't already halfway to the target).

*Entry trigger*

3. Buy limit at L + 0.03 × ADR10, placed at the breakout candle's close. It lives for 4 15m candles (one hour). Cancel if the target is reached first.

*Stop and target*

4. Stop = L − 0.15 × ADR10.
5. Target = L + G − 0.03 × ADR10.
6. Skip if reward ÷ risk < 1.5.

*Invalidation*

7. Time exit at 16:30 London. Global flatten rule applies (news breakouts behave differently).
8. Maximum 2 trades per pair per day, never two open at once.

**Where it fails.** Breaks that immediately reverse (the take-profit clustering effect wins). Retests that don't hold. Chop around a level on quiet days. Grid choice for gold is the most arbitrary element, so it's also the easiest place to overfit; don't tune it.

**Expected characteristics (priors).** About 4–8 trades per pair per month. Roughly 2.4–3.6R depending on G relative to ADR10. Win rate plausibly 28–40%.

**Prop fit.** High-R, lower-win-rate profile: expect long losing streaks (10+ is realistic), so 0.5% risk or lower. Works well paired with a higher-win-rate strategy to smooth the equity curve.

**Learning resources**

* Papers: Osler (2000), Osler (2003) and Osler (2005), as above.
* Books: Kathy Lien, *Day Trading and Swing Trading the Currency Market* (the "fading the double zeros" setup, the opposing hypothesis).
* YouTube: Rayner Teo (general support/resistance and breakout-retest concepts).
* Search terms: `Osler stop loss orders round numbers`, `round number psychological levels forex`, `breakout retest strategy`, `fading double zeros Kathy Lien`.

---

### Strategy 8 — EUR/GBP SMT Divergence at the New York Open

**One line:** When one of EURUSD/GBPUSD takes its pre-New York extreme and the other fails to, trade the weaker pair after a 5m MSS.

**Market logic.** This is the intermarket member. ICT's "SMT divergence" compares correlated pairs: if EURUSD makes a new high but GBPUSD doesn't, the dollar-driven push is not being confirmed. One useful and non-obvious point: because EURUSD ÷ GBPUSD = EURGBP, a divergence between the two is exactly a move in EURGBP. The signal is saying "EUR is stronger than GBP right now, *during* a dollar-weak push." Shorting the pair that failed (GBPUSD in that example) combines a failed USD push with relative weakness. There is **no direct academic evidence for SMT**. The closest analogue is relative-value (pairs) trading, studied mainly in equities (Gatev, Goetzmann & Rouwenhorst 2006), which is a different horizon and asset class.

**Pairs and window.** EURUSD and GBPUSD together (you need both charts synced). A gold–silver version is possible but should be a separate, pre-written test. Home clock: **New York**.

| Phase | New York | IST (US winter) | IST (US summer) |
| --- | --- | --- | --- |
| Pre-NY range | 00:00–08:00 | 10:30–18:30 | 09:30–17:30 |
| Divergence window | 08:00–10:30 | 18:30–21:00 | 17:30–20:00 |
| Time exit | 11:30 | 22:00 | 21:00 |

**Rules (bearish divergence; bullish mirrors)**

*No-trade days:* tier-1 US release days (strategy 5 owns them). The global flatten rule covers 10:00 NY releases.

*Setup*

1. Mark PNH and PNL for both pairs.
2. **Sweep on pair A:** between 08:00 and 10:30 NY, pair A trades above its PNH by ≥ p (A's own ADR10).
3. **Failure on pair B:** from 08:00 NY until the close of the second 5m candle after A's sweep candle, pair B's high stays below B's PNH. Divergence confirmed; B is the **weak** pair.
4. **B's failure high (FH)** = B's highest high from 08:00 NY up to divergence confirmation.
5. If B trades above its PNH before the entry trigger, the setup is void.

*Entry trigger (on pair B, 5m)*

6. **MSS:** within 12 candles after A's sweep candle, a 5m candle on B closes below B's reference low (the most recent confirmed swing low printed before B's FH candle), with a qualifying displacement candle and bearish FVG in the move down from FH.
7. Sell limit on B at the CE of the most recent bearish FVG at or before the MSS candle. The order lives for 6 candles.

*Stop and target*

8. Stop = FH + b.
9. Target = entry − 2R.
10. Skip if the stop distance < minStop.

*Invalidation*

11. Time exit at 11:30 NY. One trade per day.
12. If both pairs sweep their PNH, or neither does, there's no setup.

**Where it fails.** The lagging pair simply catches up and takes its own high a few minutes later (your stop sits below that untouched high, which is itself a liquidity pool). Divergences caused by EUR- or GBP-specific news, where the relationship is temporarily broken. Days when the two pairs decouple for structural reasons. Practical risk: replaying two synchronised charts is fiddly; confirm your tool supports it before committing.

**Expected characteristics (priors).** About 3–6 trades per month in total. Fixed 2R. Win rate plausibly 35–45%.

**Prop fit.** Low frequency, one trade per day, one bucket. Moderate streak risk. Stops above the failure high are tight, so costs matter.

**Learning resources**

* Papers: Gatev, E., Goetzmann, W. & Rouwenhorst, K. G. (2006), "Pairs Trading: Performance of a Relative-Value Arbitrage Rule," *Review of Financial Studies* (the relative-value analogue only).
* YouTube: The Inner Circle Trader (SMT is his term).
* Search terms: `ICT SMT divergence`, `SMT divergence EURUSD GBPUSD`, `correlated pairs divergence forex`, `EURGBP cross relationship EURUSD GBPUSD`.

---

## 5. Comparison table

IST windows are shown as *summer / winter* for each strategy's home clock. Frequencies and win rates are priors, not results.

| # | Strategy | Market behaviour | IST window | Pairs | Trigger | Entry | Target | Trades / pair / month | Win-rate prior | Break-even WR | Cost sensitivity | Main failure mode |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | London Judas Sweep | Session-open reversal | 12:00–17:30 / 13:00–18:30 | GU, EU (XAU separate) | 5m MSS | Limit at FVG CE | Opposite Asian extreme (2–4R) | 3–6 | 30–45% | 25–40% | High | Trend days |
| 2 | PDH/PDL Turtle Soup | Daily-level failed breakout | 12:30–21:00 / 13:30–22:00 | EU, GU, XAU | H1 close back inside | Market | PDmid (1.5–3R) | 3–6 | 35–50% | 25–40% | Low | Trending regimes |
| 3 | Fib 62–79% Pullback | Trend continuation | 12:00–21:00 / 13:00–22:00 | EU, GU, XAU | 15m BOS + leg freeze | Resting limit at 70.5% | Leg high (~2.3R) | 4–8 | 30–40% | ~30% | Medium | V-reversals, chop |
| 4 | NY Opening Range Breakout | Volatility expansion | 19:00–21:00 / 20:00–22:00 | XAU (EU, GU) | 5m displacement close | Market | 2R | 5–8 | 35–45% | 33% | Medium | False breakouts |
| 5 | Post-News Pullback | Event continuation | 18:00–21:00 / 19:00–22:00 | One of three per event | 15-min impulse | Limit at 50% | 1.5R | 3–5 | 40–55% | 40% | Very high | Whipsaw releases |
| 6 | Post-Fix Dollar Reversal | Benchmark flow | 17:30–21:30 / 18:30–22:30 | EU, GU (longs only) | 1m MSS | Limit at FVG CE | 2R | 2–4 | 35–45% | 33% | High | Pre-fix move was real information |
| 7 | Round-Number Cascade | Stop-cascade continuation | 12:00–21:00 / 13:00–22:00 | EU, GU, XAU | 15m displacement through level | Limit retest | Next level (2.4–3.6R) | 4–8 | 28–40% | 22–29% | Medium | Take-profit clustering wins |
| 8 | SMT Divergence | Intermarket relative weakness | 17:30–21:00 / 18:30–22:00 | EU + GU together | 5m MSS on weak pair | Limit at FVG CE | 2R | 3–6 (total) | 35–45% | 33% | High | Laggard catches up |

**How the strategies relate.** Strategies 1, 2 and 8 form a "reversal family," and 3 and 7 form a "continuation family," so expect results within a family to be correlated. Strategies 2 and 4 are near-opposite bets (failed breakout vs. real breakout); if both look profitable, check that they aren't fed by different subsets of days in a way that looks like luck. Strategy 6 has the strongest direct research support. Strategy 5 has solid research on the *mechanism* but the thinnest sample for you to test with.

---

## 6. Backtesting plan

### 6.1 Stages

**Stage 0: rule-clarity check (before any real testing).** Pick 20 random trading days. Replay one strategy on them. Then either have a friend replay the same days independently, or replay them yourself again a week later without looking at your first log. If the two trade lists agree on fewer than 90% of trades, rewrite the ambiguous rule now. This is the only stage where rule edits are free.

**Stage 1: screening (in-sample, calendar 2023).** Run all eight strategies on their primary pairs, replaying **every trading day in order**. The aim is to kill broken ideas (clearly negative expectancy, or rules that keep producing ambiguous calls), not to pick a winner.

**Stage 2: full in-sample (Jan 2021 – Dec 2023).** Run the survivors on all their pairs. Aim for 200+ trades per strategy, pooled across pairs.

**Stage 3: out-of-sample (Jan 2024 – Dec 2025).** Freeze the rules. Test only your top two or three. Run each once.

**Stage 4: holdout (Jan – Aug 2026).** Finalist(s) only, once.

**Stage 5: forward demo (4–8 weeks, ideally 30+ trades).** Trade the finalist on a demo with the same platform and instrument specs as your prop firm. The point is to confirm live spreads, fills and your own execution match your assumptions, and that results sit inside the out-of-sample distribution.

**Why these periods.** 2021–2023 contains a strong USD trend (2022) as well as ranging stretches, so it tests both reversal and continuation ideas. 2024–2025 contains different regimes, including a strong gold rally. Keeping 2026 untouched gives you one honest final check. Avoid browsing 2024–2026 charts while designing.

**Data caveats.** Check how far back your replay plan's 1m and 5m history goes before committing to these dates. If 2021 intraday data isn't available, shift the periods but keep the three-way split. Also consider coding the simplest strategies (2, 4 and 7 are the easiest) in Pine Script or Python: automated tests remove hindsight bias and give many more trades. If you use TradingView's strategy tester, check how it fills orders inside a bar so its assumptions match section 2.11.

### 6.2 Sample size

With 100 trades, a measured win rate is only accurate to roughly ±10 percentage points (95% confidence). Expectancy is even noisier, and high-R strategies need more trades because their results vary more:

| Profile | True expectancy | SD per trade | Trades needed before the 95% interval excludes zero |
| --- | --- | --- | --- |
| 1.5R target, 50% win rate | +0.25R | 1.25R | ~100 |
| 2R target, 40% win rate | +0.20R | 1.47R | ~210 |
| 3R target, 30% win rate | +0.20R | 1.83R | ~320 |

Practical rule: 100 trades to judge anything, 200+ before selecting, 300+ for high-R strategies such as 1, 3 and 7. Strategies 5, 6 and 8 are low-frequency; you'll need to pool pairs and may need to add earlier years (e.g., 2018–2020) as extra in-sample data. Be honest if you can't reach the numbers.

### 6.3 Spreads, commission and slippage

**Measure your real costs.** Open a demo on your prop firm's platform and log the spread at your actual entry times for one to two weeks, including around 08:30 NY and 16:00 London. Convert commission per lot into pips (or dollars for gold).

**Placeholder until you've measured:**

| Condition | Round-turn cost (spread + commission) | Extra slippage |
| --- | --- | --- |
| Normal hours | 1.5% of ADR10 (≈ 1 pip on EURUSD with a 70-pip ADR) | Market and stop entries: +0.5% of ADR10. Limit entries: 0 |
| Tier-1 news window (strategy 5) | 4× normal | 4× normal |
| London fix window (strategy 6) | 2× normal | 2× normal |

**Net R per trade** = gross R − (total cost in price ÷ stop distance). A 1-pip cost on a 6-pip stop is 0.17R per trade, which is why strategies with tight 1m/5m stops are the most cost-sensitive.

**Stress test:** recompute every summary at 2× costs. Anything that turns negative is fragile.

### 6.4 What to record

**Per trade:** ID, date, weekday, pair, strategy, DST state (UK/US summer, winter, mismatch week), news-day flag, month-end flag, ADR10, direction, signal time, entry time and price, stop, target, stop distance (in price and as a multiple of ADR10), exit time and price, exit type (target, stop, time, flatten), gross R, cost in R, net R, MAE and MFE in R, minutes in trade, screenshot link, and an ambiguity flag with a note.

**Also log** setups that qualified but didn't fill (a high unfilled rate tells you the entry is too greedy) and every skipped day with its reason.

**Per-strategy summary:** number of trades, trades per month, win rate with its confidence interval, average win and average loss in R, net expectancy with its 95% interval, profit factor, standard deviation of R, longest losing streak, maximum drawdown in R, worst single day in R, percentage of days with two losses, how often trades reach +1R before losing (from MFE), and the correlation of daily R with each other strategy. Split results by year, pair and DST state as a sanity check, never as a way to pick favourable subsets.

### 6.5 The metric that decides: challenge pass probability

Win rate and profit factor don't answer your real question. Run a Monte Carlo simulation using your **out-of-sample** trades:

1. Resample whole trading days (keeping each day's trades together, so same-day loss clusters are preserved).
2. Apply your risk per trade, costs, the daily loss limit, the max loss limit and the profit target.
3. Run 10,000 simulated challenges.
4. Record pass probability, breach probability, median number of trades and trading days to pass, and the distribution of maximum drawdown.
5. Repeat at 0.25%, 0.5%, 0.75% and 1% risk, and choose the risk level with the best pass probability at a breach probability you can live with.

---

## 7. Choosing the best strategy without fooling yourself

**The core problem.** Test eight strategies and one will look best even if none has an edge. If each strategy's measured expectancy has a standard error of about 0.1R (roughly 200 trades), the best of eight zero-edge strategies will show about **+0.14R on average purely by chance** (the expected maximum of eight independent standard normal draws is about 1.42 standard errors). A +0.15R in-sample "winner" at 200 trades is not evidence of anything.

**Practices that protect you**

1. **Pre-register.** Freeze this document (or your edited version) with a date before replaying a single day. Every later change gets a version number and a written reason.
2. **Count your trials.** Every variant you try (a different stop, filter or window) is another trial. Keep a trial log, and demand a higher bar the more you've tried; the Deflated Sharpe Ratio (Bailey & López de Prado 2014) formalises this.
3. **Replay every day, in order.** Never find setups by scrolling around. Hide future candles, and log skipped days.
4. **Only fix ambiguity, never results.** The one legitimate mid-test rule change is when two readers interpret a rule differently, and then you re-run every day already tested.
5. **Prefer plateaus to peaks.** If you test parameters at all, test a small, pre-chosen neighbourhood (for example a 62–79% vs. 50–79% zone, or b = 0.02 vs. 0.03 × ADR10). Pick a strategy that is acceptable across the whole neighbourhood, not one with a sharp peak.
6. **Same rules on every pair.** No pair-specific tweaks. A strategy that only works on one pair with one parameter set is probably noise.
7. **Decide the selection criteria in advance.** For example: (a) positive out-of-sample net expectancy that sits inside the in-sample confidence interval, ideally with the 95% lower bound above zero; (b) still positive at 2× costs; (c) the best Monte Carlo pass probability at your chosen risk; (d) losing streaks and drawdowns compatible with your firm's limits; (e) no single year or pair supplying all the profit.
8. **Look at out-of-sample data once.** If you tweak rules after a disappointing out-of-sample result and re-test on the same period, that period has become in-sample. That is what the 2026 holdout is for.
9. **Consider two strategies instead of one.** Two modestly positive, weakly correlated strategies (one reversal, one continuation) can produce a higher pass probability than the single best one, because they add frequency and smooth drawdowns. Choose the pair at the out-of-sample stage, not by combing in-sample results.
10. **Formal tools, if you go quantitative:** White's Reality Check, Hansen's SPA test, the Probability of Backtest Overfitting, and walk-forward analysis.

---

## 8. Reading list for backtesting and statistics

**Books**

* David Aronson, *Evidence-Based Technical Analysis* (Wiley). Data-mining bias explained for traders.
* Robert Pardo, *The Evaluation and Optimization of Trading Strategies* (Wiley). Walk-forward analysis.
* Kevin Davey, *Building Winning Algorithmic Trading Systems* (Wiley). Strategy development through Monte Carlo and live testing.
* Ernest Chan, *Quantitative Trading* (Wiley).
* Marcos López de Prado, *Advances in Financial Machine Learning* (Wiley). Chapters on backtest overfitting.
* Van K. Tharp, *Trade Your Way to Financial Freedom*. R-multiples and expectancy.

**Papers**

* Bailey, D., Borwein, J., López de Prado, M. & Zhu, Q. (2014), "Pseudo-Mathematics and Financial Charlatanism: The Effects of Backtest Overfitting on Out-of-Sample Performance," *Notices of the American Mathematical Society*.
* Bailey, D. & López de Prado, M. (2014), "The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting and Non-Normality," *Journal of Portfolio Management*.
* Bailey, D., Borwein, J., López de Prado, M. & Zhu, Q. (2017), "The Probability of Backtest Overfitting," *Journal of Computational Finance*.
* White, H. (2000), "A Reality Check for Data Snooping," *Econometrica*.
* Hansen, P. R. (2005), "A Test for Superior Predictive Ability," *Journal of Business & Economic Statistics*.
* Sullivan, R., Timmermann, A. & White, H. (1999), "Data-Snooping, Technical Trading Rule Performance, and the Bootstrap," *Journal of Finance*.
* Harvey, C. & Liu, Y. (2015), "Backtesting," *Journal of Portfolio Management*.

**YouTube search terms:** `walk forward analysis trading`, `Monte Carlo simulation trading strategy`, `probability of backtest overfitting`, `Pine Script strategy tester tutorial` (the official TradingView channel is a good starting point for Pine Script).

---

*Final reminder: prop challenges are designed so that most attempts fail, and a backtest is only as honest as the process behind it. Pass the challenge by surviving first; the strategy only has to be modestly positive if the risk and the testing are done right.*