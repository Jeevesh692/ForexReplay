// Linked replays: switching pairs in the middle of a replay (decision 0044). Run with:  node --test web/tests/*.test.mjs
import assert from "node:assert/strict";
import { test } from "node:test";

import { rebuild, snapshot } from "../js/backtest.js";
import { Candles } from "../js/data.js";
import { combinedAccount, Follower, loadGroup, positionAt, saveGroup, clearGroup } from "../js/linked.js";
import { ReplayClock } from "../js/replay.js";
import { Side, Trading } from "../js/trading.js";

const T0 = Date.UTC(2026, 1, 4, 9, 0) / 1000;

/** 1-minute candles: a slow rise from `start` by `step` points a minute. */
function rising(n, start, step) {
  const c = new Candles(n, 5);
  for (let i = 0; i < n; i++) {
    const o = start + i * step;
    c.time[i] = T0 + i * 60; c.open[i] = o; c.close[i] = o + step; c.high[i] = o + step + 2; c.low[i] = o - 2; c.volume[i] = 50;
  }
  return c;
}
const manifest = (symbol) => ({ symbol, digits: 5, pip_points: 10, bar_seconds: 60 });
const nothing = { toJSON: () => [] };
const memoryStore = () => ({ saved: [], async putBacktest(d) { this.saved.push(d); return {}; }, putBacktestNow(d) { this.saved.push(d); } });

/** A saved session on `m5`: a buy limit placed at minute 5, below the market. */
function savedSession(m5, symbol) {
  const clock = new ReplayClock(m5.length);
  const trading = new Trading({ m5, clock, pipPoints: 10, pointValue: 1 });
  clock.start(6);
  trading.place({ side: Side.BUY, type: "pending", price: m5.close[5] - 30, stopLoss: m5.close[5] - 130, takeProfit: m5.close[5] + 200 });
  return snapshot({ id: "bt-x", name: "x", journal: "j", created: "", startTime: m5.time[5] }, {
    trading, drawings: nothing, notes: null, m5, clock, manifest: manifest(symbol), timeframe: "M15",
  });
}

test("positionAt: candles revealed up to and including a minute, never one after it", () => {
  const c = rising(10, 110000, 5);
  assert.equal(positionAt(c, T0 - 1), 0);
  assert.equal(positionAt(c, T0), 1);
  assert.equal(positionAt(c, T0 + 3 * 60), 4);
  assert.equal(positionAt(c, T0 + 3 * 60 + 59), 4, "a minute that opens later is not reached");
  assert.equal(positionAt(c, T0 + 1e6), 10);
});

test("a follower moves with the replay on screen, and never past its newest minute", () => {
  // Falls 40 points over minutes 6-8 (the limit fills), then rises: the target is hit later.
  const m5 = rising(200, 110000, 3);
  for (let i = 6; i < 9; i++) { m5.low[i] = m5.open[5] - 60; }
  const saved = savedSession(m5, "GBPUSD");
  const store = memoryStore();
  const f = new Follower({ saved, loaded: { manifest: manifest("GBPUSD"), candles: m5 }, pointValue: 1, store });
  assert.deepEqual(f.problems, []);
  assert.deepEqual(f.counts, { open: 0, pending: 1 });
  assert.equal(f.advanceTo(T0 + 5 * 60), false, "already there");
  assert.equal(f.advanceTo(T0 + 7 * 60), true);
  assert.equal(f.clock.position, 8, "minutes 0-7 revealed, nothing later");
  assert.deepEqual(f.counts, { open: 1, pending: 0 }, "the limit filled while another pair was on screen");
  f.advanceTo(T0 + 199 * 60);
  assert.deepEqual(f.counts, { open: 0, pending: 0 });
  assert.ok(f.banked > 0, `the target paid: ${f.banked}`);
});

test("a follower's save is a normal session: it rebuilds on its own to the same trades", async () => {
  const m5 = rising(200, 110000, 3);
  for (let i = 6; i < 9; i++) m5.low[i] = m5.open[5] - 60;
  const store = memoryStore();
  const f = new Follower({ saved: savedSession(m5, "GBPUSD"), loaded: { manifest: manifest("GBPUSD"), candles: m5 }, pointValue: 1, store });
  f.advanceTo(T0 + 150 * 60);
  await f.save({ id: "lk-1", sessions: { EURUSD: "bt-a", GBPUSD: "bt-x" } });
  const data = store.saved.at(-1);
  assert.deepEqual(data.group, { id: "lk-1", sessions: { EURUSD: "bt-a", GBPUSD: "bt-x" } });
  assert.equal(data.furthestTime, T0 + 150 * 60);
  assert.deepEqual(rebuild(data, { m5, pipPoints: 10, pointValue: 1, barSeconds: 60 }).problems, []);
  await f.save(null);
  assert.equal(store.saved.length, 1, "nothing changed: not saved again");
});

test("one account: sized from every pair's balance, and a rebuild sizes the same", () => {
  const m5 = rising(100, 110000, 1);
  const order = { side: Side.BUY, type: "market", stopLoss: 109900, takeProfit: 110500 };
  const sizeWith = (elsewhere) => {
    const clock = new ReplayClock(m5.length);
    const t = new Trading({ m5, clock, pipPoints: 10, pointValue: 1 });
    clock.start(20);
    t.elsewhere = elsewhere;
    t.place(order);
    return t;
  };
  const alone = sizeWith(0), linked = sizeWith(10000);
  const units = (t) => t.account.sizeOf(t.broker.trades[0]).units;
  assert.equal(units(linked), 2 * units(alone), "10,000 banked elsewhere doubles a 10,000 balance");
  assert.equal(linked.actions[0].elsewhere, 10000);
  const saved = snapshot({ id: "a", name: "a", journal: "j", created: "", startTime: m5.time[19] }, {
    trading: linked, drawings: nothing, notes: null, m5, clock: { furthest: 20 }, manifest: manifest("EURUSD"), timeframe: "M15",
  });
  const again = rebuild(saved, { m5, pipPoints: 10, pointValue: 1, barSeconds: 60 });
  assert.deepEqual(again.problems, []);
  assert.equal(units(again.trading), units(linked));
});

test("the combined account adds what every other pair banked and has floating", () => {
  const trading = { balance: 10100, equity: 10050 };
  const followers = [{ banked: 200, floating: -30 }, { banked: -50, floating: 10 }];
  assert.deepEqual(combinedAccount(trading, followers), { balance: 10250, equity: 10050 + 200 - 30 - 50 + 10 });
});

test("the group is kept in this browser until the linked replay ends", () => {
  const box = new Map();
  const storage = { getItem: (k) => box.get(k) ?? null, setItem: (k, v) => box.set(k, v), removeItem: (k) => box.delete(k) };
  assert.equal(loadGroup(storage), null);
  saveGroup({ id: "lk-1", journal: "j", sessions: { EURUSD: "bt-a" } }, storage);
  assert.deepEqual(loadGroup(storage).sessions, { EURUSD: "bt-a" });
  clearGroup(storage);
  assert.equal(loadGroup(storage), null);
});
