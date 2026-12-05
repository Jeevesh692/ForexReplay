// Thin liquidity (decision 0043). Run with:  node --test web/tests/*.test.mjs
import assert from "node:assert/strict";
import { test } from "node:test";

import { cleanSettings } from "../js/account.js";
import { Candles } from "../js/data.js";
import { Liquidity, normalVolume, thinness } from "../js/liquidity.js";

/** Three days of 1-minute candles at the same two times of day, with the volumes given. */
function days(volumes) {
  const c = new Candles(volumes.length * 2);
  volumes.forEach(([a, b], d) => {
    const t = Date.UTC(2026, 1, 2 + d, 9, 0) / 1000;
    c.time[2 * d] = t; c.volume[2 * d] = a;
    c.time[2 * d + 1] = t + 60; c.volume[2 * d + 1] = b;
  });
  return c;
}

test("normal volume: the same minute on earlier days only, never the candle's own day", () => {
  const c = days([[100, 10], [50, 20], [80, 30]]);
  const n = normalVolume(c);
  assert.ok(Number.isNaN(n[0]) && Number.isNaN(n[1]), "no history on the first day");
  assert.equal(n[2], 100);
  assert.equal(n[4], 75);
  assert.equal(n[5], 15);
});

test("thinness runs from 1 (normal or busier) to the cap", () => {
  assert.equal(thinness(100, 100, 5), 1);
  assert.equal(thinness(300, 100, 5), 1);
  assert.equal(thinness(25, 100, 5), 4);
  assert.equal(thinness(1, 100, 5), 5);
  assert.equal(thinness(0, 100, 5), 5, "no ticks counts as one");
  assert.equal(thinness(10, NaN, 5), 1, "no history: treated as normal");
});

test("slip and depth in whole points; nothing at all when thin fills are off", () => {
  const c = days([[100, 100], [100, 100], [25, 100]]);
  const liq = new Liquidity(c, 10);
  const on = cleanSettings({ thinFills: true, slipPips: 0.1, depthPips: 0.2, thinCap: 5 });
  assert.deepEqual(liq.at(4, on), [4, 8], "a quarter of the usual volume: 4x thin -> 0.4 and 0.8 pip");
  assert.deepEqual(liq.at(5, on), [1, 2], "normal: 0.1 and 0.2 pip");
  assert.deepEqual(liq.at(4, cleanSettings({})), [0, 0], "off by default");
});
