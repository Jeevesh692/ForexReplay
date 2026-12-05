// Thin liquidity: how much worse fills get on a quiet candle (decision 0043).
//
// The engine (broker.js) takes two numbers per candle, in points:
//   slip   market and stop entries, and stop-loss exits, fill this much worse
//   depth  limit entries and take-profit exits need the price to trade this far THROUGH them
// This file works them out from the data, the same way every time, so a saved backtest rebuilds the same.
//
// How thin a candle is: its tick volume against the normal volume for that time of day, the average of the
// same minute (or hour, in 1-hour mode) over the previous 20 trading days that had one. Only earlier days
// count, so it never looks ahead. Thinness = normal / this candle's volume, between 1 (normal or busier) and
// the cap: a candle with a fifth of the usual volume is 5x thin.
//
//   slip  = slippage at normal volume x thinness      (0.1 pip normal -> 0.5 pip at 5x thin)
//   depth = trade-through at normal volume x thinness  (0.2 pip normal -> 1.0 pip at 5x thin)
//
// Tick volume is MT5's count of price changes, not traded size (no one sees spot forex size), but it rises and
// falls with activity, and it is what the data has. The spread is already in every fill (the data's own).

import { serverOffsetSeconds } from "./timeframes.js";

export const LOOKBACK_DAYS = 20;

/** Normal volume for each candle: the mean of the same time of day over the previous LOOKBACK_DAYS days that had it. */
export function normalVolume(candles, barSeconds = 60) {
  const n = candles.length;
  const out = new Float64Array(n).fill(NaN);
  const history = new Map(); // slot of the day -> { values: last LOOKBACK_DAYS volumes, sum }
  for (let i = 0; i < n; i++) {
    const t = candles.time[i];
    const slot = Math.floor(((t + serverOffsetSeconds(t)) % 86400) / barSeconds);
    let h = history.get(slot);
    if (!h) history.set(slot, (h = { values: [], sum: 0 }));
    if (h.values.length) out[i] = h.sum / h.values.length; // earlier days only
    h.values.push(candles.volume[i]);
    h.sum += candles.volume[i];
    if (h.values.length > LOOKBACK_DAYS) h.sum -= h.values.shift();
  }
  return out;
}

/** How thin candle i is: normal / volume, from 1 to `cap`. 1 when there is no history yet. */
export function thinness(volume, normal, cap) {
  if (!Number.isFinite(normal) || normal <= 0) return 1;
  return Math.min(cap, Math.max(1, normal / Math.max(volume, 1)));
}

/**
 * The slip and depth (whole points) for every candle of `candles` under account settings `s`
 * ({ thinFills, slipPips, depthPips, thinCap }). Returns null when thin fills are off: then every fill is exact.
 */
export class Liquidity {
  constructor(candles, pipPoints, barSeconds = 60) {
    this.candles = candles;
    this.pipPoints = pipPoints;
    this.barSeconds = barSeconds;
    this.normal = null; // worked out the first time it is needed
  }

  /** [slip, depth] in points at candle i, for settings s; [0, 0] when thin fills are off. */
  at(i, s) {
    if (!s.thinFills) return [0, 0];
    if (!this.normal) this.normal = normalVolume(this.candles, this.barSeconds);
    const k = thinness(this.candles.volume[i], this.normal[i], s.thinCap);
    return [Math.round(s.slipPips * this.pipPoints * k), Math.round(s.depthPips * this.pipPoints * k)];
  }

  /** The thinness at candle i (for the panel's words), or 1 with no history. */
  thinness(i, cap) {
    if (!this.normal) this.normal = normalVolume(this.candles, this.barSeconds);
    return thinness(this.candles.volume[i], this.normal[i], cap);
  }
}
