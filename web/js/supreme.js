// The Forex Profit Supreme system, rebuilt from its MT4 files (decision 0042).
//
// Jeevesh had the MT4 pack (Forexprofitsupreme Signal, Bars, Filter, Dline, Clock and the Meter, 2013).
// Read line by line, each part is a standard indicator under a new name; this file does the same sums
// on the candles the replay has revealed, so none of them can see a hidden candle:
//
//   Signal  arrows where a 5 LWMA crosses a 13 LWMA of the closes (both linear-weighted, MT4's MODE_LWMA)
//   Bars    candles coloured blue while RSI 21 is above 50, red while it is below
//   Filter  a histogram that turns up when the close's Jurik-smoothed value rises above the previous
//           candle's smoothed high, and down when it falls below the previous candle's smoothed low
//   Dline   MACD (EMA 12 - EMA 26 of the closes) as dots: green above zero, red below, white on a cross
//
// The Clock and the Meter live in main.js and meter.js: they need the replay clock and other pairs.
//
// Each part has a full calculation (used by computeIndicators and the tests) and a step-by-step one in
// SupremeEngine (used by the chart). A test requires the two to agree through a random replay.

export const FPS_PARTS = ["signal", "bars", "filter", "dline", "meter", "clock"];
export const FPS_SETTINGS = Object.freeze({ fast: 5, slow: 13, rsi: 21, rsiLevel: 50, smooth: 5, phase: 0, macdFast: 12, macdSlow: 26 });

/** Linear-weighted moving average: the newest value counts n times, the oldest once. NaN for the first n-1. */
export function lwma(values, n) {
  const out = new Float64Array(values.length).fill(NaN);
  for (let i = n - 1; i < values.length; i++) out[i] = lwmaAt(values, n, i);
  return out;
}

function lwmaAt(values, n, i) {
  let sum = 0;
  for (let k = 0; k < n; k++) sum += (n - k) * values[i - k];
  return sum / ((n * (n + 1)) / 2);
}

/**
 * Signal: +1 while the fast LWMA is above the slow one, -1 while below, carried over when they are equal.
 * 0 before both exist. An arrow belongs on candle i when the value changes from +1 to -1 or back
 * (signalArrows); the first value after the start is not an arrow, as nothing crossed.
 */
export function supremeSignal(closes, fast = FPS_SETTINGS.fast, slow = FPS_SETTINGS.slow) {
  const out = new Float64Array(closes.length);
  for (let i = 0; i < closes.length; i++) out[i] = signalStep(closes, fast, slow, i, i > 0 ? out[i - 1] : 0);
  return out;
}

function signalStep(closes, fast, slow, i, prev) {
  if (i < slow - 1) return 0;
  const f = lwmaAt(closes, fast, i), s = lwmaAt(closes, slow, i);
  return f > s ? 1 : f < s ? -1 : prev;
}

/** Candle indexes in [from, to) where the signal flips: [{ index, up }]. */
export function signalArrows(signal, from, to) {
  const out = [];
  for (let i = Math.max(from, 1); i < to; i++) {
    const a = signal[i - 1], b = signal[i];
    if (a !== 0 && b !== 0 && a !== b) out.push({ index: i, up: b > 0 });
  }
  return out;
}

/**
 * Bars: +1 when RSI (Wilder, as indicators.js) is above `level`, -1 below, 0 at exactly the level or before
 * RSI exists (the candle keeps its normal colour).
 */
export function supremeBars(closes, n = FPS_SETTINGS.rsi, level = FPS_SETTINGS.rsiLevel) {
  const out = new Float64Array(closes.length);
  let gain = 0, loss = 0;
  for (let i = 0; i < closes.length; i++) {
    if (i < n) { out[i] = 0; continue; }
    if (i === n) {
      gain = 0; loss = 0;
      for (let j = 1; j <= n; j++) { const ch = closes[j] - closes[j - 1]; if (ch > 0) gain += ch; else loss -= ch; }
      gain /= n; loss /= n;
    } else {
      const ch = closes[i] - closes[i - 1];
      gain = (gain * (n - 1) + Math.max(ch, 0)) / n;
      loss = (loss * (n - 1) + Math.max(-ch, 0)) / n;
    }
    out[i] = barState(gain, loss, level);
  }
  return out;
}

function barState(gain, loss, level) {
  const r = loss === 0 ? 100 : 100 - 100 / (1 + gain / loss);
  return r > level ? 1 : r < level ? -1 : 0;
}

// ----- the Jurik smoothing in ForexprofitsupremeFilter -------------------------------------------------
// Ported from the MT4 code as it is (its function f0_3), including its quirks: ten numbers of state per
// candle, a 10-candle average of the step size and a 30-candle average of that. MT4 reads an array before
// its start as 0, so this does too. The state only looks back 30 candles, so it is kept in a ring of 64
// candles rather than for every candle (on 1-minute charts that saves about 100 MB).

const RING = 64;
const SLOTS = 10;

/** The constants of a Jurik smoothing of length `len` and phase `phase` (MT4's SmoothPeriod and SmoothPhase). */
export function jurikConstants(len, phase) {
  const half = (len - 1) / 2;
  const logLen = Math.max(Math.log(Math.sqrt(half)) / Math.log(2) + 2, 0);
  const pow = Math.max(logLen - 2, 0.5);
  return {
    logLen, pow,
    avgLen: Math.trunc(Math.min(Math.max(4 * len, 30), 150)),
    beta: Math.sqrt(half) * logLen,
    phaseRatio: Math.max(Math.min(phase, 100), -100) / 100 + 1.5,
    k: half / (half + 2),
    cap: Math.pow(logLen, 1 / pow),
  };
}

/** Jurik state for one series, kept for the last RING candles. */
export class JurikRing {
  constructor(len, phase) {
    this.c = jurikConstants(len, phase);
    this.buf = new Float64Array(RING * SLOTS);
  }

  get(i, s) { return i < 0 ? 0 : this.buf[(i % RING) * SLOTS + s]; }
  put(i, s, v) { this.buf[(i % RING) * SLOTS + s] = v; }

  /** Smooth value x at candle i (every candle before i must have been stepped, in order). Returns the smoothed value. */
  step(x, i) {
    const c = this.c;
    if (i === 0) {
      for (let s = 0; s < 7; s++) this.put(0, s, x);
      for (let s = 7; s < SLOTS; s++) this.put(0, s, 0);
      return x;
    }
    const d72 = x - this.get(i - 1, 5);
    const d80 = x - this.get(i - 1, 6);
    let s7 = 0;
    if (Math.abs(d72) > Math.abs(d80)) s7 = Math.abs(d72);
    if (Math.abs(d72) < Math.abs(d80)) s7 = Math.abs(d80);
    this.put(i, 7, s7);
    const s8 = this.get(i - 1, 8) + (s7 - this.get(i - 10, 7)) / 10;
    this.put(i, 8, s8);
    let s9;
    if (i < c.avgLen) {
      let sum = 0, count = 0;
      for (; count < c.avgLen && i - count >= 0; count++) sum += this.get(i - count, 8);
      s9 = sum / count;
    } else {
      s9 = (this.get(i - 1, 9) * c.avgLen - this.get(i - c.avgLen, 8) + s8) / c.avgLen;
    }
    this.put(i, 9, s9);
    let ratio = s9 > 0 ? s7 / s9 : 0;
    if (ratio > c.cap) ratio = c.cap;
    if (ratio < 1) ratio = 1;
    const power = Math.pow(ratio, c.pow);
    const band = Math.pow(c.beta / (c.beta + 1), Math.sqrt(power));
    this.put(i, 5, d72 > 0 ? x : x - band * d72);
    this.put(i, 6, d80 < 0 ? x : x - band * d80);
    const alpha = Math.pow(c.k, power);
    const s0 = x + alpha * (this.get(i - 1, 0) - x);
    const s1 = (x - s0) * (1 - c.k) + c.k * this.get(i - 1, 1);
    const s2 = s0 + c.phaseRatio * s1;
    const s3 = (s2 - this.get(i - 1, 4)) * (1 - alpha) ** 2 + alpha ** 2 * this.get(i - 1, 3);
    const s4 = this.get(i - 1, 4) + s3;
    this.put(i, 0, s0); this.put(i, 1, s1); this.put(i, 2, s2); this.put(i, 3, s3); this.put(i, 4, s4);
    return s4;
  }
}

/** Jurik smoothing of a whole series (for tests and computeIndicators). */
export function jurik(values, len = FPS_SETTINGS.smooth, phase = FPS_SETTINGS.phase) {
  const ring = new JurikRing(len, phase);
  const out = new Float64Array(values.length);
  for (let i = 0; i < values.length; i++) out[i] = ring.step(values[i], i);
  return out;
}

/**
 * Filter: +1 (up) once the smoothed close rises above the previous candle's smoothed high, -1 (down) once it
 * falls below the previous candle's smoothed low, carried over in between. 0 until the first turn.
 */
export function supremeFilter(candles, len = FPS_SETTINGS.smooth, phase = FPS_SETTINGS.phase) {
  const n = candles.length;
  const hi = jurik(candles.high.subarray(0, n), len, phase);
  const lo = jurik(candles.low.subarray(0, n), len, phase);
  const cl = jurik(candles.close.subarray(0, n), len, phase);
  const out = new Float64Array(n);
  for (let i = 0; i < n; i++) out[i] = filterState(i > 0 ? out[i - 1] : 0, cl[i], i > 0 ? hi[i - 1] : NaN, i > 0 ? lo[i - 1] : NaN);
  return out;
}

function filterState(prev, close, high, low) {
  if (close > high) return 1;
  if (close < low) return -1;
  return prev;
}

/** EMA as indicators.js has it (started from the simple average of the first n values). */
function emaInto(out, values, n, from, to) {
  const k = 2 / (n + 1);
  for (let i = from; i < to; i++) {
    if (i < n - 1) { out[i] = NaN; continue; }
    if (i === n - 1) { let sum = 0; for (let j = 0; j < n; j++) sum += values[j]; out[i] = sum / n; continue; }
    out[i] = values[i] * k + out[i - 1] * (1 - k);
  }
}

/** Dline: EMA 12 - EMA 26 of the closes, in points (MACD without its signal line). */
export function supremeDline(closes, fast = FPS_SETTINGS.macdFast, slow = FPS_SETTINGS.macdSlow) {
  const n = closes.length;
  const a = new Float64Array(n), b = new Float64Array(n), out = new Float64Array(n);
  emaInto(a, closes, fast, 0, n);
  emaInto(b, closes, slow, 0, n);
  for (let i = 0; i < n; i++) out[i] = a[i] - b[i];
  return out;
}

export const FPS_COLOURS = {
  up: "#2962ff", down: "#ef5350", // the Bars and the Filter, as the MT4 template has them: blue and red
  arrowUp: "#00e5ff", arrowDown: "#ef5350", // the Signal's aqua and red arrows
  dUp: "#00e676", dDown: "#ef5350", dCross: "#ffffff", // the Dline's dots
};

/** Colour of the Dline dot at candle i: white where it crossed zero since the candle before. */
export function dlineColour(values, i) {
  const v = values[i];
  if (!Number.isFinite(v)) return undefined;
  const p = i > 0 ? values[i - 1] : NaN;
  if (Number.isFinite(p) && (p > 0) !== (v > 0) && v !== 0) return FPS_COLOURS.dCross;
  return v > 0 ? FPS_COLOURS.dUp : FPS_COLOURS.dDown;
}

/** The lines for the switched-on parts, from the four arrays. Shared by the full and the step-by-step calculations. */
export function supremeLines(s, { signal, bars, filter, dline }) {
  const lines = [];
  if (s.bars) lines.push({ id: "fpsBars", label: `FPS Bars RSI ${FPS_SETTINGS.rsi}`, values: bars, pane: "barColour", format: (v) => (v > 0 ? "blue" : v < 0 ? "red" : "–") });
  if (s.signal) lines.push({ id: "fpsSignal", label: `FPS Signal LWMA ${FPS_SETTINGS.fast}/${FPS_SETTINGS.slow}`, values: signal, pane: "arrows", format: (v) => (v > 0 ? "up" : v < 0 ? "down" : "–") });
  if (s.filter) {
    lines.push({
      id: "fpsFilter", label: "FPS Filter", values: filter, pane: "fpsFilter", style: "histogram", precision: 0,
      plotValue: (v) => (v === 0 ? NaN : 1), colourOf: (v) => (v > 0 ? FPS_COLOURS.up : FPS_COLOURS.down),
      format: (v) => (v > 0 ? "up" : v < 0 ? "down" : "–"),
    });
  }
  if (s.dline) {
    lines.push({
      id: "fpsD", label: `FPS Dline ${FPS_SETTINGS.macdFast} ${FPS_SETTINGS.macdSlow}`, values: dline, pane: "fpsD", precision: 2,
      colourAt: (i) => dlineColour(dline, i), dots: true,
    });
  }
  return lines;
}

/** Every switched-on part, worked out on all of `candles` (as computeIndicators does). */
export function computeSupreme(candles, s) {
  const n = candles.length;
  const closes = candles.close.subarray(0, n);
  const empty = new Float64Array(n);
  return supremeLines(s, {
    signal: s.signal ? supremeSignal(closes) : empty,
    bars: s.bars ? supremeBars(closes) : empty,
    filter: s.filter ? supremeFilter(candles) : empty,
    dline: s.dline ? supremeDline(closes) : empty,
  });
}

/**
 * The same, worked out only from the first candle that changed (a replay step changes the forming candle
 * and maybe adds one). Holds each part's state per candle; the Jurik state only for the last 64 candles,
 * so a change further back than about 30 candles works everything out again from the start.
 */
export class SupremeEngine {
  constructor() {
    this.key = null;
    this.length = 0;
    this.capacity = 0;
  }

  grow(capacity) {
    if (capacity <= this.capacity) return;
    const keep = (old) => { const a = new Float64Array(capacity); if (old) a.set(old.subarray(0, this.length)); return a; };
    for (const name of ["signal", "bars", "gain", "loss", "filter", "jh", "jl", "emaFast", "emaSlow", "dline"]) this[name] = keep(this[name]);
    this.capacity = capacity;
  }

  compute(candles, s, from = null) {
    const n = candles.length;
    const key = JSON.stringify(s);
    if (from === null || key !== this.key || from > this.length || from < this.length - (RING - 31)) from = 0;
    this.key = key;
    this.grow(Math.max(n, candles.close.length));
    const c = candles.close;
    if (from === 0) this.rings = [0, 1, 2].map(() => new JurikRing(FPS_SETTINGS.smooth, FPS_SETTINGS.phase));
    for (let i = from; i < n; i++) {
      if (s.signal) this.signal[i] = signalStep(c, FPS_SETTINGS.fast, FPS_SETTINGS.slow, i, i > 0 ? this.signal[i - 1] : 0);
      if (s.bars) this.barsStep(c, i);
      if (s.filter) {
        const [rh, rl, rc] = this.rings;
        const jh = rh.step(candles.high[i], i), jl = rl.step(candles.low[i], i), jc = rc.step(c[i], i);
        this.filter[i] = filterState(i > 0 ? this.filter[i - 1] : 0, jc, i > 0 ? this.jh[i - 1] : NaN, i > 0 ? this.jl[i - 1] : NaN);
        this.jh[i] = jh; this.jl[i] = jl;
      }
    }
    if (s.dline) {
      emaInto(this.emaFast, c, FPS_SETTINGS.macdFast, from, n);
      emaInto(this.emaSlow, c, FPS_SETTINGS.macdSlow, from, n);
      for (let i = from; i < n; i++) this.dline[i] = this.emaFast[i] - this.emaSlow[i];
    }
    this.length = n;
    return supremeLines(s, {
      signal: this.signal.subarray(0, n), bars: this.bars.subarray(0, n),
      filter: this.filter.subarray(0, n), dline: this.dline.subarray(0, n),
    });
  }

  barsStep(c, i) {
    const n = FPS_SETTINGS.rsi;
    if (i < n) { this.bars[i] = 0; return; }
    if (i === n) {
      let g = 0, l = 0;
      for (let j = 1; j <= n; j++) { const ch = c[j] - c[j - 1]; if (ch > 0) g += ch; else l -= ch; }
      this.gain[i] = g / n; this.loss[i] = l / n;
    } else {
      const ch = c[i] - c[i - 1];
      this.gain[i] = (this.gain[i - 1] * (n - 1) + Math.max(ch, 0)) / n;
      this.loss[i] = (this.loss[i - 1] * (n - 1) + Math.max(-ch, 0)) / n;
    }
    this.bars[i] = barState(this.gain[i], this.loss[i], FPS_SETTINGS.rsiLevel);
  }
}
