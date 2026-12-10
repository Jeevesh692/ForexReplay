// The currency strength meter and the candle clock (meter.js). Run with:  node --test web/tests/*.test.mjs
import assert from "node:assert/strict";
import { test } from "node:test";

import { Candles } from "../js/data.js";
import { cleanIndicators } from "../js/indicators.js";
import { meterAt, meterCurrencies, meterPairs, MinuteMonths, pairScore, secondsToClose, strengthStep } from "../js/meter.js";

/** 1-minute candles from rows [time, open, high, low, close]. */
function minutes(rows, digits = 5) {
  const c = new Candles(rows.length, digits);
  rows.forEach(([t, o, h, l, cl], i) => { c.time[i] = t; c.open[i] = o; c.high[i] = h; c.low[i] = l; c.close[i] = cl; });
  return c;
}

test("settings: the meter and clock switches are kept, odd values replaced by the defaults", () => {
  const s = cleanIndicators({ strength: { on: true, meter: "yes", clock: false } });
  assert.deepEqual(s.strength, { on: true, meter: true, clock: false });
  assert.equal(cleanIndicators(null).strength.on, false);
});

// ----- the meter -------------------------------------------------------------------------------------------

test("the pair's number: position in the day's range, negative on a down day", () => {
  assert.equal(pairScore({ open: 1, high: 3, low: 1, close: 3 }), 100);
  assert.equal(pairScore({ open: 1, high: 3, low: 1, close: 2 }), 50);
  assert.equal(pairScore({ open: 3, high: 3, low: 1, close: 1 }), -100);
  assert.equal(pairScore({ open: 3, high: 3, low: 1, close: 2.5 }), -25);
  assert.equal(pairScore({ open: 2, high: 2, low: 2, close: 2 }), null);
});

test("strength steps at 3, 10, 25, 40, 50, 60, 75, 90 and 97 percent", () => {
  assert.deepEqual([0, 3, 3.1, 10.5, 30, 45, 55, 70, 80, 95, 98, 100].map(strengthStep), [0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9]);
});

test("six currencies and fifteen pairs from the five dollar pairs; gold is left out", () => {
  const symbols = ["EURUSD", "GBPUSD", "USDJPY", "USDCAD", "AUDUSD", "XAUUSD"];
  assert.deepEqual(meterCurrencies(symbols), ["EUR", "GBP", "AUD", "USD", "CAD", "JPY"]);
  const pairs = meterPairs(symbols);
  assert.equal(pairs.length, 15);
  assert.deepEqual(pairs.filter((p) => p.synthetic).map((p) => p.symbol).sort(),
    ["AUDCAD", "AUDJPY", "CADJPY", "EURAUD", "EURCAD", "EURGBP", "EURJPY", "GBPAUD", "GBPCAD", "GBPJPY"]);
});

// One server day (Wednesday 4 Feb 2026, from 22:00 UTC the day before) of three minutes, then a fourth.
const T = Date.UTC(2026, 1, 4, 9, 0) / 1000;
const eur = minutes([[T, 110000, 110000, 110000, 110000], [T + 60, 110000, 110500, 110000, 110500], [T + 120, 110500, 110500, 110200, 110400], [T + 180, 110400, 112000, 110400, 112000]]);
const jpy = minutes([[T, 150000, 150000, 150000, 150000], [T + 60, 150000, 150000, 149000, 149000], [T + 120, 149000, 149500, 149000, 149500], [T + 180, 149500, 149500, 140000, 140000]], 3);

test("the meter: real pairs from their minutes, crosses from the two dollar pairs", () => {
  const m = meterAt({ EURUSD: eur, USDJPY: jpy }, T + 180); // three minutes revealed
  const pair = (s) => m.pairs.find((p) => p.symbol === s);
  assert.ok(Math.abs(pair("EURUSD").score - 80) < 1e-9, "up day: 1.1040 in 1.1000-1.1050 is 80%");
  assert.ok(Math.abs(pair("USDJPY").score - -50) < 1e-9, "down day: 149.500 is half way down from 150.000 to 149.000");
  // EURJPY minute closes: 165.000, 1.105 x 149 = 164.645, 1.104 x 149.5 = 165.048 (open 165.000): up day.
  const hi = 1.104 * 149.5, lo = 1.105 * 149;
  assert.ok(Math.abs(pair("EURJPY").score - 100) < 1e-9, `EURJPY closes at the day's high: ${pair("EURJPY").score}`);
  assert.ok(hi > 165 && lo < 165);
  const strength = Object.fromEntries(m.currencies.map((c) => [c.currency, c.strength]));
  // EUR: EURUSD at 80% (step 7) and EURJPY at 100% (9) -> 8.
  // JPY is the second currency of both: USDJPY at exactly 50% (step 4, not above 50; turned round 5) and EURJPY (9, turned 0) -> 2.5.
  assert.equal(strength.EUR, 8);
  assert.equal(strength.JPY, 2.5);
  assert.equal(m.currencies[0].currency, "EUR", "strongest first");
});

test("the meter never reads a minute that has not opened before the moment asked", () => {
  const before = meterAt({ EURUSD: eur, USDJPY: jpy }, T + 180);
  const cut = (c, n) => { const out = new Candles(n, c.digits); for (const k of ["time", "open", "high", "low", "close"]) out[k].set(c[k].subarray(0, n)); return out; };
  assert.deepEqual(before, meterAt({ EURUSD: cut(eur, 3), USDJPY: cut(jpy, 3) }, T + 180), "the fourth minute (a big move) changed nothing");
  assert.notDeepEqual(before, meterAt({ EURUSD: eur, USDJPY: jpy }, T + 240));
});

test("the clock: seconds left in the chart's newest candle", () => {
  assert.equal(secondsToClose(900, 900, 1500), 300);
  assert.equal(secondsToClose(900, 900, 1800), 0);
});

test("all 28 pairs: eight currencies, every pair real, nothing worked out", () => {
  const C = ["EUR", "GBP", "AUD", "NZD", "USD", "CAD", "CHF", "JPY"];
  const all = C.flatMap((a, i) => C.slice(i + 1).map((b) => a + b));
  const pairs = meterPairs([...all, "XAUUSD"]);
  assert.equal(pairs.length, 28);
  assert.ok(pairs.every((p) => !p.synthetic));
  assert.deepEqual(meterCurrencies(all), C);
});

test("a real cross wins over one worked out from the dollar pairs", () => {
  // EURJPY's own minutes say it fell all day; the dollar pairs would say it rose.
  const own = minutes([[T, 165000, 165000, 165000, 165000], [T + 60, 165000, 165000, 164000, 164000]], 3);
  const m = meterAt({ EURUSD: eur, USDJPY: jpy, EURJPY: own }, T + 120);
  const p = m.pairs.find((x) => x.symbol === "EURJPY");
  assert.equal(p.synthetic, false);
  assert.equal(p.score, -100);
});

test("the meter loads only the month files around the moment", async () => {
  const manifest = { digits: 5, months: [
    { file: "EURGBP/M1/2026-01.bin", first: 1000, last: 2_000_000 },
    { file: "EURGBP/M1/2026-02.bin", first: 2_000_060, last: 4_000_000 },
    { file: "EURGBP/M1/2026-03.bin", first: 4_000_060, last: 6_000_000 }] };
  const bar = (t) => new Int32Array([t, 85000, 85010, 84990, 85005, 10, 1]).buffer;
  const asked = [];
  const fetchFn = async (url) => {
    asked.push(url);
    if (url.endsWith("manifest.json")) return { ok: true, json: async () => manifest };
    return { ok: true, arrayBuffer: async () => bar(url.includes("2026-02") ? 2_000_060 : 4_000_060) };
  };
  let ready = 0;
  const months = new MinuteMonths({ fetchFn, onReady: () => ready++ });
  assert.equal(months.get("EURGBP", 4_100_000), null, "loading");
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(months.get("EURGBP", 4_100_000), null, "manifest in, months loading");
  await new Promise((r) => setTimeout(r, 0));
  const c = months.get("EURGBP", 4_100_000);
  assert.equal(c.length, 2, "February (three days back reach it) and March");
  assert.deepEqual(asked.filter((u) => u.endsWith(".bin")).sort(), ["data/EURGBP/M1/2026-02.bin", "data/EURGBP/M1/2026-03.bin"]);
  assert.ok(ready >= 2);
});
