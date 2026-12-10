// The Forex Profit Supreme Meter, rebuilt (decision 0042).
//
// What the MT4 meter does (ForexProfitSupreme Meter.mq4, read from the decompiled file):
//   - For each pair, today's broker-server day so far (MT4's D1 candle 0): open, high, low and the price now.
//   - The pair's number in the table, from -100 to 100:
//       a day that is up (or flat):  100 x (price - low) / (high - low)     where the price sits in the range
//       a day that is down:         -100 x (high - price) / (high - low)    how far it has fallen from the high
//   - A currency's strength, from 0 to 9: for every pair it is in, where the price sits in the day's range,
//     put into steps (above 3% is 1, 10% is 2, 25% 3, 40% 4, 50% 5, 60% 6, 75% 7, 90% 8, 97% 9), turned round
//     (9 - step) when the currency is the second of the pair; then the average over its pairs.
//
// MT4 does this for 28 pairs and eight currencies. This meter uses every currency pair the app has minutes
// for (all 28 once they are exported: decision 0045). A pair it does not have is worked out minute by minute
// from the two dollar pairs, when it has those (EURJPY = EURUSD x USDJPY), and marked as worked out: its day
// range comes from minute closes, so it can be a little narrower than the real pair's.
//
// No look-ahead: meterAt(sources, end) only reads minutes that OPENED before `end`, the close of the last
// candle the replay has revealed.

import { Candles, loadJSON } from "./data.js";
import { serverDate } from "./timeframes.js";

/** The order a pair's name puts currencies in (EURUSD, not USDEUR; GBPJPY, not JPYGBP). */
const RANK = ["EUR", "GBP", "AUD", "NZD", "USD", "CAD", "CHF", "JPY"];
const ranked = (a, b) => RANK.indexOf(a) - RANK.indexOf(b);

const isCurrency = (c) => RANK.includes(c);

/** The currency pairs the meter can use: six-letter symbols of two of the eight currencies (not gold). */
export function meterSymbols(symbols) {
  return symbols.filter((s) => /^[A-Z]{6}$/.test(s) && isCurrency(s.slice(0, 3)) && isCurrency(s.slice(3)));
}

const dollarPairs = (symbols) => meterSymbols(symbols).filter((s) => s.startsWith("USD") || s.endsWith("USD"));

/** Every currency the pairs reach, in the order pairs are named. */
export function meterCurrencies(symbols) {
  const out = new Set();
  for (const s of meterSymbols(symbols)) { out.add(s.slice(0, 3)); out.add(s.slice(3)); }
  return [...out].sort(ranked);
}

/**
 * Every pair of those currencies, named the usual way round: the ones there are minutes for first, then the
 * ones worked out from two dollar pairs ({ synthetic: true }). A pair that is neither is left out.
 */
export function meterPairs(symbols) {
  const real = meterSymbols(symbols);
  const viaDollar = new Set(["USD"]);
  for (const s of dollarPairs(symbols)) viaDollar.add(s.startsWith("USD") ? s.slice(3) : s.slice(0, 3));
  const currencies = meterCurrencies(symbols);
  const worked = [];
  for (let a = 0; a < currencies.length; a++) {
    for (let b = a + 1; b < currencies.length; b++) {
      const [x, y] = [currencies[a], currencies[b]].sort(ranked);
      if (!real.includes(x + y) && x !== "USD" && y !== "USD" && viaDollar.has(x) && viaDollar.has(y)) worked.push(x + y);
    }
  }
  return [...real.map((symbol) => ({ symbol, base: symbol.slice(0, 3), quote: symbol.slice(3), synthetic: false })),
    ...worked.map((symbol) => ({ symbol, base: symbol.slice(0, 3), quote: symbol.slice(3), synthetic: true }))];
}

/** The pair's number: where the price sits in the day's range, signed by the day's direction (MT4's formula). */
export function pairScore({ open, high, low, close }) {
  const range = high - low;
  if (!(range > 0)) return null; // MT4 skips a pair with no range yet
  return open > close ? (-100 * (high - close)) / range : (100 * (close - low)) / range;
}

/** The step (0-9) of a position in the day's range, in percent. */
export function strengthStep(percent) {
  const limits = [3, 10, 25, 40, 50, 60, 75, 90, 97];
  let step = 0;
  for (const limit of limits) if (percent > limit) step++;
  return step;
}

/** Last index in candles[0..length) whose minute opened before `end`, or -1. */
function lastBefore(candles, end) {
  let lo = 0, hi = candles.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (candles.time[mid] < end) lo = mid + 1; else hi = mid;
  }
  return lo - 1;
}

/** The value of one unit of `currency` in dollars at a minute of its dollar pair (a price in points). */
function inDollars(symbol, candles, points) {
  const price = points / 10 ** candles.digits;
  return symbol.startsWith("USD") ? 1 / price : price;
}

/** The day so far of a real pair: { open, high, low, close, day } in prices, or null with no minute yet. */
function realDay(candles, end) {
  const last = lastBefore(candles, end);
  if (last < 0) return null;
  const day = serverDate(candles.time[last]);
  let first = last;
  while (first > 0 && serverDate(candles.time[first - 1]) === day) first--;
  let high = -Infinity, low = Infinity;
  for (let i = first; i <= last; i++) { high = Math.max(high, candles.high[i]); low = Math.min(low, candles.low[i]); }
  const p = 10 ** candles.digits;
  return { open: candles.open[first] / p, high: high / p, low: low / p, close: candles.close[last] / p, day, first, last };
}

/**
 * The day so far of a cross base/quote, built minute by minute from the two dollar pairs: the minutes of the
 * base's pair today, each with the quote's pair at its latest minute at or before it.
 */
function crossDay(legs, base, quote, end) {
  const value = (ccy, i, field) => (ccy === "USD" ? 1 : inDollars(legs[ccy].symbol, legs[ccy].candles, legs[ccy].candles[field][i]));
  const lead = base === "USD" ? quote : base; // the pair whose minutes set the clock
  const other = lead === base ? quote : base;
  const L = legs[lead].candles;
  const d = realDay(L, end);
  if (!d) return null;
  const O = other === "USD" ? null : legs[other].candles;
  let k = O ? lastBefore(O, L.time[d.first] + 1) : 0;
  if (O && k < 0) return null;
  const at = (i, field) => {
    if (O) while (k + 1 < O.length && O.time[k + 1] <= L.time[i]) k++;
    const v = (ccy) => (ccy === lead ? value(ccy, i, field) : ccy === "USD" ? 1 : value(ccy, k, "close"));
    return v(base) / v(quote);
  };
  const open = at(d.first, "open");
  let high = open, low = open, close = open;
  for (let i = d.first; i <= d.last; i++) {
    close = at(i, "close");
    high = Math.max(high, close); low = Math.min(low, close);
  }
  return { open, high, low, close, day: d.day };
}

/**
 * The meter at the moment `end` (UTC seconds; only minutes that opened before it are read).
 * sources: { SYMBOL: Candles of 1-minute candles } for the dollar pairs available.
 * Returns { pairs: [{ symbol, cross, score }] sorted strongest first, currencies: [{ currency, strength, pairs }]
 * sorted strongest first }. A pair with no data or no range yet has score null and is listed last.
 */
export function meterAt(sources, end) {
  const symbols = Object.keys(sources);
  const legs = {};
  for (const symbol of dollarPairs(symbols)) {
    const ccy = symbol.startsWith("USD") ? symbol.slice(3) : symbol.slice(0, 3);
    legs[ccy] = { symbol, candles: sources[symbol] };
  }
  const pairs = meterPairs(symbols).map((p) => {
    const d = p.synthetic ? crossDay(legs, p.base, p.quote, end) : realDay(sources[p.symbol], end);
    return { ...p, day: d, score: d ? pairScore(d) : null };
  });
  const currencies = meterCurrencies(symbols).map((currency) => {
    let sum = 0, count = 0;
    for (const p of pairs) {
      if (!p.day || (p.base !== currency && p.quote !== currency)) continue;
      const range = p.day.high - p.day.low;
      if (!(range > 0)) continue;
      const step = strengthStep((100 * (p.day.close - p.day.low)) / range);
      sum += p.quote === currency ? 9 - step : step;
      count++;
    }
    return { currency, strength: count ? sum / count : null, pairs: count };
  });
  const order = (a, b, key) => (a[key] === null) - (b[key] === null) || (b[key] ?? 0) - (a[key] ?? 0);
  return {
    pairs: pairs.map(({ symbol, synthetic, score }) => ({ symbol, synthetic, score })).sort((a, b) => order(a, b, "score")),
    currencies: currencies.sort((a, b) => order(a, b, "strength")),
  };
}

/**
 * The meter needs only today's minutes of each pair, so with 28 pairs it loads just the month files around the
 * moment (about 1 MB a pair) instead of whole histories. get(symbol, time) returns the minutes of the months
 * covering the three days up to `time`, or null while they load; onReady() is called when a load finishes.
 */
export class MinuteMonths {
  constructor({ base = "data", fetchFn = (url) => fetch(url), onReady = () => {} } = {}) {
    this.base = base;
    this.fetchFn = fetchFn;
    this.onReady = onReady;
    this.manifests = new Map(); // symbol -> manifest, or a promise while loading
    this.sets = new Map(); // "symbol|file,file" -> Candles, or a promise while loading
    this.failed = new Set();
  }

  get(symbol, time) {
    if (this.failed.has(symbol)) return null;
    const manifest = this.manifests.get(symbol);
    if (!manifest) {
      this.manifests.set(symbol, loadJSON(`${this.base}/${symbol}/manifest.json`, this.fetchFn)
        .then((m) => { this.manifests.set(symbol, m); this.onReady(); }, () => { this.failed.add(symbol); this.onReady(); }));
      return null;
    }
    if (manifest instanceof Promise) return null;
    const months = manifest.months.filter((m) => m.first <= time && m.last >= time - 3 * 86400);
    if (!months.length) return null;
    const key = `${symbol}|${months.map((m) => m.file).join(",")}`;
    const set = this.sets.get(key);
    if (set && !(set instanceof Promise)) return set;
    if (!set) {
      this.sets.set(key, Promise.all(months.map(async (m) => {
        const response = await this.fetchFn(`${this.base}/${m.file}`);
        if (!response.ok) throw new Error(`${m.file}: HTTP ${response.status}`);
        return Candles.fromBuffer(await response.arrayBuffer(), manifest.digits);
      })).then((list) => { this.sets.set(key, Candles.concat(list, manifest.digits)); this.onReady(); },
        () => { this.sets.delete(key); this.failed.add(symbol); this.onReady(); }));
    }
    return null;
  }
}

/** Seconds until the chart's newest candle closes: the MT4 Clock, on the replay clock. */
export function secondsToClose(candleOpen, tfSeconds, now) {
  return Math.max(0, candleOpen + tfSeconds - now);
}
