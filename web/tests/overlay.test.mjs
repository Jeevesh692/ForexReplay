// Run with:  node --test web/tests/*.test.mjs
// The overlay may never show what the replay has not reached.
import assert from "node:assert/strict";
import { test } from "node:test";

import { cleanOverlay, KINDS, nextSetup, tradeAt, visibleAt, zoneFromDrag } from "../js/overlay.js";

test("an item shows only once the clock has reached the moment it became known", () => {
  const items = [{ r: 100 }, { r: 200 }, { r: 300 }];
  assert.deepEqual(visibleAt(items, 200), [{ r: 100 }, { r: 200 }]);
  assert.deepEqual(visibleAt(items, 99), []);
  assert.equal(visibleAt(items, Infinity).length, 3); // outside a replay
  assert.deepEqual(visibleAt(undefined, 100), []);
});

const trade = { r: 1000, e_t: 1000, p_t: 1600, x_t: 2200 };

test("a trade appears at its entry, and its partial and exit only after they have happened", () => {
  assert.equal(tradeAt(trade, 999), null);
  const early = tradeAt(trade, 1300);
  assert.deepEqual([early.end, early.partial, early.closed], [1300, false, false]); // lines stop at now, not at the future exit
  const mid = tradeAt(trade, 1900);
  assert.deepEqual([mid.end, mid.partial, mid.closed], [1900, true, false]);
  const done = tradeAt(trade, 2500);
  assert.deepEqual([done.end, done.partial, done.closed], [2200, true, true]);
  assert.equal(tradeAt({ ...trade, p_t: null }, 2500).partial, false);
});

test("settings: off by default, everything ticked, nonsense ignored", () => {
  const s = cleanOverlay(null);
  assert.equal(s.on, false);
  assert.equal(Object.keys(s.kinds).length, KINDS.length);
  const saved = cleanOverlay({ on: true, kinds: { swings: false, fvgs: "no" } });
  assert.equal(saved.on, true);
  assert.equal(saved.kinds.swings, false);
  assert.equal(saved.kinds.fvgs, true);
  assert.equal(cleanOverlay({ on: "yes" }).on, false);
});

test("next setup: the first whose lead-in is still ahead of the clock", () => {
  const setups = [{ t: 1000 }, { t: 5000 }, { t: 9000 }];
  assert.equal(nextSetup(setups, 0, 600).t, 1000);
  assert.equal(nextSetup(setups, 500, 600).t, 5000); // 1000 - 600 has already passed
  assert.equal(nextSetup(setups, 9000, 0), null);
  assert.equal(nextSetup(undefined, 0, 0), null);
});

test("a marked zone keeps top above bottom whichever way the mouse went", () => {
  const down = zoneFromDrag("EURUSD", 1.105, 1.1, 1768392000);
  const up = zoneFromDrag("EURUSD", 1.1, 1.105, 1768392000);
  assert.deepEqual(down, up);
  assert.equal(down.top, 1.105);
  assert.equal(down.date, "2026-01-14");
});
