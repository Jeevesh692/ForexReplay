// Linked replays: switching pairs in the middle of a replay (decision 0044).
//
// A linked replay is several backtest sessions, one per pair, that share one moment in time and one account.
// The pair on screen is an ordinary session (its chart, its clock, its trading panel). Every other pair of the
// group is a "follower": its saved session rebuilt in the background on its own minutes, moved forward to the
// same moment whenever the replay on screen moves forward, so its orders fill and its stops and targets are
// hit while you watch another pair. Followers are saved as they change, so each pair's session is always a
// normal session that can be resumed on its own, and its trades reach the strategy's journal as usual.
//
// Switching pairs saves the session on screen and reloads the app on the other pair at the same moment
// (as switching always has: decision 0021). What was on screen becomes a follower; what was a follower comes
// to the screen with its trades.
//
// No look-ahead: a follower is never moved past the newest minute the replay on screen has revealed.
// One account: an order is sized from the balance of every pair together (Trading.elsewhere, recorded with
// each action so a rebuild sizes it the same).

import { rebuild, snapshot } from "./backtest.js";

export const GROUP_KEY = "forexreplay.linked";

/** The linked replay this tab is in: { id, journal, sessions: { SYMBOL: sessionId } }, or null. */
export function loadGroup(storage = globalThis.localStorage) {
  try {
    const g = JSON.parse(storage.getItem(GROUP_KEY) || "null");
    return g && typeof g.id === "string" && g.sessions && typeof g.sessions === "object" ? g : null;
  } catch { return null; }
}

export function saveGroup(group, storage = globalThis.localStorage) {
  try { storage.setItem(GROUP_KEY, JSON.stringify(group)); } catch { /* private mode: not kept */ }
}

export function clearGroup(storage = globalThis.localStorage) {
  try { storage.removeItem(GROUP_KEY); } catch { /* private mode */ }
}

export function newGroupId(now = new Date(), random = Math.random) {
  return `lk-${now.toISOString().replace(/[-:]/g, "").replace("T", "-").slice(0, 15)}-${random().toString(36).slice(2, 6).padEnd(4, "0")}`;
}

/** Number of candles revealed when the newest one is the last that opened at or before `time`. */
export function positionAt(candles, time) {
  let lo = 0, hi = candles.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (candles.time[mid] <= time) lo = mid + 1; else hi = mid;
  }
  return lo;
}

/** Notes and drawings of a saved session, as snapshot() reads them; a follower does not change them. */
const keepNotes = (saved) => ({ toJSON: () => saved.notes || {}, get: (id) => (saved.notes || {})[id] || {} });
const keepDrawings = (saved) => ({ toJSON: () => saved.drawings });

/** One pair of the group that is not on screen. */
export class Follower {
  /**
   * @param {object} o { saved: the session file, loaded: { manifest, candles } of its pair, pointValue, store }
   */
  constructor({ saved, loaded, pointValue, store }) {
    this.saved = saved;
    this.symbol = saved.symbol;
    this.manifest = loaded.manifest;
    this.m5 = loaded.candles;
    this.store = store;
    const result = rebuild(saved, { m5: this.m5, pipPoints: this.manifest.pip_points, pointValue, barSeconds: this.manifest.bar_seconds });
    this.trading = result.trading;
    this.problems = result.problems;
    this.dirty = false;
    this.queue = Promise.resolve();
  }

  get clock() { return this.trading.clock; }

  /** Move forward to the minute at or before `time` (the newest minute on screen). Returns true if anything moved. */
  advanceTo(time) {
    const target = positionAt(this.m5, time);
    if (target <= this.clock.position) return false;
    this.clock.moveTo(target);
    this.dirty = true;
    return true;
  }

  /** Money banked on this pair since its run began (closed results, after commission). */
  get banked() { return this.trading.balance - this.trading.account.settings.startingBalance; }

  /** Floating result of its open trades, in dollars, at its newest minute. */
  get floating() { return this.trading.equity - this.trading.balance; }

  get counts() {
    const t = this.trading.broker.trades;
    return { open: t.filter((x) => x.status === "OPEN").length, pending: t.filter((x) => x.status === "PENDING").length };
  }

  /** The session file as it stands now. `group` is written into it, so any pair can bring the whole group back. */
  data(group) {
    const meta = { id: this.saved.id, name: this.saved.name, journal: this.saved.journal, created: this.saved.created, startTime: this.saved.startTime, group };
    return snapshot(meta, {
      trading: this.trading, drawings: keepDrawings(this.saved), notes: keepNotes(this.saved), m5: this.m5, clock: this.clock,
      manifest: this.manifest, timeframe: this.saved.timeframe, orderflow: this.saved.orderflow || null,
    });
  }

  /** Save if anything changed since the last save; saves go out one after another. */
  save(group) {
    if (!this.dirty) return this.queue;
    this.dirty = false;
    const data = this.data(group);
    this.queue = this.queue.then(() => this.store.putBacktest(data)).catch((err) => { this.dirty = true; throw err; });
    return this.queue;
  }

  /** The tab is closing: send the save without waiting. */
  saveNow(group) {
    if (!this.dirty) return;
    try { this.store.putBacktestNow(this.data(group)); } catch { /* the tab is going away */ }
  }
}

/** The whole account across the pair on screen and its followers: { balance, equity } in dollars. */
export function combinedAccount(trading, followers) {
  let balance = trading.balance, equity = trading.equity;
  for (const f of followers) { balance += f.banked; equity += f.banked + f.floating; }
  return { balance, equity };
}
