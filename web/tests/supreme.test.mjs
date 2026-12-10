// The Forex Profit Supreme system (decision 0042). Run with:  node --test web/tests/*.test.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { Candles } from "../js/data.js";
import { cleanIndicators, computeIndicators, DEFAULT_INDICATORS, IndicatorEngine } from "../js/indicators.js";
import { meterAt, meterCurrencies, meterPairs, MinuteMonths, pairScore, secondsToClose, strengthStep } from "../js/meter.js";
import { ReplayClock } from "../js/replay.js";
import {
  computeSupreme, dlineColour, FPS_COLOURS, jurik, lwma, signalArrows, supremeBars, supremeDline, supremeFilter, supremeSignal,
} from "../js/supreme.js";
import { TimeframeView } from "../js/timeframes.js";

const fixture = JSON.parse(readFileSync(new URL("./fixtures/indicators_golden.json", import.meta.url), "utf-8"));
const f = fixture.candles;
const candles = Candles.fromBuffer(new Int32Array(f.time.map((t, i) => [t, f.open[i], f.high[i], f.low[i], f.close[i], f.volume[i], 0]).flat()).buffer);
const ALL = { signal: true, bars: true, filter: true, dline: true, meter: true, clock: true };

/** 1-minute candles from rows [time, open, high, low, close]. */
function minutes(rows, digits = 5) {
  const c = new Candles(rows.length, digits);
  rows.forEach(([t, o, h, l, cl], i) => { c.time[i] = t; c.open[i] = o; c.high[i] = h; c.low[i] = l; c.close[i] = cl; });
  return c;
}

test("LWMA weights the newest value n times and the oldest once", () => {
  const out = lwma([1, 2, 3, 4, 5], 3);
  assert.ok(Number.isNaN(out[0]) && Number.isNaN(out[1]));
  assert.equal(out[2], (3 * 3 + 2 * 2 + 1 * 1) / 6);
  assert.equal(out[4], (3 * 5 + 2 * 4 + 1 * 3) / 6);
});

test("Signal: +1 while LWMA 5 is above LWMA 13, an arrow only where it flips", () => {
  const closes = [...Array.from({ length: 30 }, (_, i) => 100 + i), ...Array.from({ length: 30 }, (_, i) => 129 - 2 * i)];
  const s = supremeSignal(closes);
  for (let i = 0; i < 12; i++) assert.equal(s[i], 0, "nothing before the slow line exists");
  assert.equal(s[20], 1, "rising: the fast line is above");
  assert.equal(s[59], -1, "falling: the fast line is below");
  const arrows = signalArrows(s, 0, closes.length);
  assert.equal(arrows.length, 1, "one cross, and the first value is not an arrow");
  assert.equal(arrows[0].up, false);
  assert.ok(arrows[0].index > 30 && arrows[0].index < 40, `the cross comes a few candles after the top (${arrows[0].index})`);
});

test("Bars: blue above RSI 21 = 50, red below, normal before RSI exists", () => {
  const up = supremeBars(Array.from({ length: 40 }, (_, i) => 100 + i + (i % 3 === 0 ? -0.5 : 0)));
  assert.equal(up[20], 0);
  assert.equal(up[30], 1);
  const down = supremeBars(Array.from({ length: 40 }, (_, i) => 100 - i));
  assert.equal(down[30], -1);
});

test("Jurik smoothing: a flat series settles flat, a steady rise is followed closely", () => {
  // MT4 starts all seven state numbers at the first value, two of which are really changes (should be 0),
  // so the first candles jolt. The port keeps that; it dies away within a few dozen candles.
  const flat = jurik(new Array(200).fill(1.2345));
  assert.ok(Math.abs(flat[1] - 1.2345) > 0.1, "the start-up jolt is MT4's, kept on purpose");
  for (let i = 150; i < 200; i++) assert.ok(Math.abs(flat[i] - 1.2345) < 1e-9, `settled by candle ${i}: ${flat[i]}`);
  const rise = jurik(Array.from({ length: 200 }, (_, i) => i));
  assert.ok(Math.abs(rise[199] - 199) < 2, `it lags a steady rise by little: ${rise[199]}`);
});

test("Filter turns up when the smoothed close clears the smoothed high, and down below the smoothed low", () => {
  const n = 120;
  const rows = Array.from({ length: n }, (_, i) => {
    const mid = i < 60 ? 100000 + i * 20 : 101200 - (i - 60) * 20;
    return [i * 60, mid, mid + 5, mid - 5, mid + (i < 60 ? 4 : -4)];
  });
  const s = supremeFilter(minutes(rows));
  assert.equal(s[50], 1);
  assert.equal(s[110], -1);
});

test("Dline is EMA 12 - EMA 26, white where it crosses zero", () => {
  const closes = Array.from(candles.close);
  const d = supremeDline(closes);
  assert.ok(Number.isNaN(d[24]) && Number.isFinite(d[25]));
  const cross = Array.from(d).findIndex((v, i) => i > 25 && Number.isFinite(d[i - 1]) && (d[i - 1] > 0) !== (v > 0) && v !== 0);
  assert.ok(cross > 0, "the fixture crosses zero somewhere");
  assert.equal(dlineColour(d, cross), FPS_COLOURS.dCross);
  assert.equal(dlineColour(d, 30), d[30] > 0 ? FPS_COLOURS.dUp : FPS_COLOURS.dDown);
});

test("the step-by-step engine equals the full calculation through a random replay", () => {
  let seed = 7;
  const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const settings = cleanIndicators({ fps: { on: true, ...ALL } });
  for (const tf of ["M5", "M15", "H1"]) {
    const clock = new ReplayClock(candles.length);
    const view = new TimeframeView(candles, tf);
    const engine = new IndicatorEngine();
    clock.start(40);
    view.setPosition(clock.position);
    let lines = engine.compute(view.display, settings);
    let checked = 0;
    for (let step = 0; step < 300; step++) {
      const r = rand();
      if (r < 0.75) clock.advance(1 + Math.floor(rand() * 3));
      else if (r < 0.9) clock.stepBack(view);
      else clock.backToLive();
      const change = view.setPosition(clock.position);
      if (change.reset) lines = engine.compute(view.display, settings);
      else if (change.to >= change.from) lines = engine.compute(view.display, settings, change.from);
      const full = computeIndicators(view.display, settings);
      assert.deepEqual(lines.map((l) => l.id), full.map((l) => l.id));
      for (let k = 0; k < full.length; k++) {
        for (let i = 0; i < full[k].values.length; i++) {
          const a = lines[k].values[i], b = full[k].values[i];
          assert.ok((Number.isNaN(a) && Number.isNaN(b)) || Math.abs(a - b) < 1e-7, `${tf} step ${step} ${full[k].id}[${i}]: ${a} vs ${b}`);
          checked++;
        }
      }
    }
    assert.ok(checked > 5000, `${tf}: only ${checked} values checked`);
  }
});

test("a part switched off is not worked out or drawn", () => {
  const lines = computeSupreme(candles, { ...ALL, bars: false, dline: false });
  assert.deepEqual(lines.map((l) => l.id), ["fpsSignal", "fpsFilter"]);
  assert.deepEqual(computeIndicators(candles, DEFAULT_INDICATORS).filter((l) => l.id.startsWith("fps")), [], "off by default");
});

test("settings: the parts are kept, odd values replaced by the defaults", () => {
  const s = cleanIndicators({ fps: { on: true, signal: false, meter: "yes", clock: false } });
  assert.deepEqual(s.fps, { on: true, signal: false, bars: true, filter: true, dline: true, meter: true, clock: false });
  assert.equal(cleanIndicators(null).fps.on, false);
});

// ----- the meter -------------------------------------------------------------------------------------------

test("the pair's number: position in the day's range, negative on a down day (MT4's formula)", () => {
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
