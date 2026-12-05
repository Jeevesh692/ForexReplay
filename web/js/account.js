// The account: turns the engine's price results into money.
//
// The trading engine (broker.js) knows only prices and R. This file adds the
// part a broker statement shows: lot size, profit and loss in dollars,
// commission, balance and equity. Keeping it separate means the fill rules
// stay small and provable, and the money rules can be read on their own.
//
// Assumptions (a US-dollar account):
//  * 1 standard lot = 100,000 units. On EURUSD and GBPUSD one point (0.00001) is worth
//    $1 per lot and one pip (0.0001) $10. On USDJPY one point (0.001) is worth 100 yen per lot,
//    which in dollars depends on the price: at 150.000 it is $0.667, so a pip is $6.67.
//    Each amount is converted at the price it happens at (the fill, the exit, the price now).
//    Gold (XAUUSD) is the exception: a lot is 100 ounces, so a $0.01 point is $1 per lot (the
//    lot size comes from the data's manifest, `contract_size`).
//  * Lots come in steps of 0.01. A size worked out from risk is rounded DOWN,
//    so the money at risk is never more than you asked for.
//  * Commission is a round-turn charge per lot, taken in full when the trade
//    opens (as MT5 raw-spread accounts do). It is not part of the risk used
//    for sizing: a full stop-out costs the risk plus the commission.
//  * Margin and leverage are not modelled.

import { Side, Status } from "./broker.js";

export const CONTRACT_SIZE = 100000;
export const LOT_UNITS = 100; // sizes are whole numbers of 0.01 lots, so they never pick up rounding errors
export const STORAGE_KEY = "forexreplay.account";

export const DEFAULT_SETTINGS = Object.freeze({
  version: 2,
  startingBalance: 10000,
  sizeMode: "risk", // "risk": size from a % of the balance; "lots": a fixed size
  riskPercent: 1,
  fixedLots: 0.1,
  commissionPerLot: 4, // $ per lot, round turn (Jeevesh's broker)
  commissionPerSide: false, // true: the $ per lot is charged on the way in and again on the way out (twice)
  minSpreadPips: 0,
  // Thin liquidity (liquidity.js, decision 0043): off unless switched on, so saved backtests rebuild as they were.
  thinFills: false,
  slipPips: 0.1, // slippage of market and stop orders at normal volume; grows as the candle gets thinner
  depthPips: 0.2, // how far the price must trade through a limit or a target at normal volume
  thinCap: 5, // the thinnest a candle counts as (5 = a fifth of the usual volume or less)
});

const LIMITS = {
  startingBalance: [1, 1000000000], // any balance you like, from $1 to $1 billion
  riskPercent: [0.01, 100],
  fixedLots: [0.01, 1000],
  commissionPerLot: [0, 1000],
  minSpreadPips: [0, 1000],
  slipPips: [0, 50],
  depthPips: [0, 50],
  thinCap: [1, 20],
};

/** Fill gaps and replace nonsense with defaults, so a damaged saved value can never break the app. */
export function cleanSettings(raw) {
  const out = { ...DEFAULT_SETTINGS };
  if (!raw || typeof raw !== "object") return out;
  // Settings saved on day 5 carried that day's guessed commission of $7. Replace the guess, keep a deliberate choice.
  if (!raw.version && Number(raw.commissionPerLot) === 7) raw = { ...raw, commissionPerLot: DEFAULT_SETTINGS.commissionPerLot };
  for (const [key, [low, high]] of Object.entries(LIMITS)) {
    const value = Number(raw[key]);
    if (raw[key] !== null && raw[key] !== "" && Number.isFinite(value) && value >= low && value <= high) out[key] = value;
  }
  if (raw.sizeMode === "risk" || raw.sizeMode === "lots") out.sizeMode = raw.sizeMode;
  if (typeof raw.commissionPerSide === "boolean") out.commissionPerSide = raw.commissionPerSide;
  if (typeof raw.thinFills === "boolean") out.thinFills = raw.thinFills;
  out.fixedLots = Math.round(out.fixedLots * LOT_UNITS) / LOT_UNITS;
  return out;
}

export function loadSettings() {
  try { return cleanSettings(JSON.parse(localStorage.getItem(STORAGE_KEY) || "null")); } catch { return cleanSettings(null); }
}

export function saveSettings(settings) {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(settings)); } catch { /* private mode: not saved */ }
}

/** Dollars per point of price movement for one lot, on a pair quoted in dollars. EURUSD with 5 digits: $1. */
export function pointValuePerLot(digits) {
  return CONTRACT_SIZE / 10 ** digits;
}

/**
 * Dollars per point per lot for a symbol: a number when it is the same at every price (quoted in dollars,
 * like EURUSD), or a function of the price in points when the profit is in another currency and has to be
 * converted (dollar first, like USDJPY: 100,000 units x 0.001 yen = 100 yen per point, / price in yen = dollars).
 */
export function pointValueFor(symbol, digits, contractSize = CONTRACT_SIZE, dollarsPer = null) {
  // contractSize: units in one lot, from the data (100,000 for currency pairs; 100 ounces for gold, so on
  // XAUUSD with 2 digits a point of $0.01 is worth 100 x $0.01 = $1 a lot).
  if (symbol.slice(3) === "USD") return contractSize / 10 ** digits;
  if (symbol.slice(0, 3) === "USD") return (pricePoints) => contractSize / pricePoints;
  // A pair without the dollar (decision 0045): a point is worth contract / 10^digits of the SECOND currency
  // (EURGBP: 1 pound per point per lot), turned into dollars at that currency's rate at the moment it happens.
  // dollarsPer(currency, index): dollars for one unit of the currency at candle `index` (dollarRate below).
  if (!dollarsPer) throw new Error(`${symbol}: money for a pair without the dollar needs the second currency's dollar rate.`);
  const quote = symbol.slice(3);
  const perPoint = contractSize / 10 ** digits;
  return (pricePoints, index) => {
    if (index === null || index === undefined) throw new Error(`${symbol}: money needs the moment it happens at.`);
    return perPoint * dollarsPer(quote, index);
  };
}

/** The dollar pair that prices `currency` in dollars (GBP: GBPUSD; JPY: USDJPY), from those in `symbols`, or null. */
export function dollarPairFor(currency, symbols) {
  return [`${currency}USD`, `USD${currency}`].find((s) => symbols.includes(s)) || null;
}

/**
 * dollarsPer for pointValueFor: one unit of the currency in dollars at candle `index` of `times` (the replay's
 * candles), read from its dollar pair's latest minute at or before that candle (never a later one).
 * pair: the dollar pair's symbol; candles: its candles (Candles, prices in points).
 */
export function dollarRate(times, pair, candles) {
  const scale = 10 ** candles.digits;
  return (currency, index) => {
    const t = times.time[index];
    let lo = 0, hi = candles.length;
    while (lo < hi) { const mid = (lo + hi) >> 1; if (candles.time[mid] <= t) lo = mid + 1; else hi = mid; }
    const k = Math.max(0, lo - 1); // before its first minute: its first price
    const price = candles.close[k] / scale;
    return pair.startsWith("USD") ? 1 / price : price;
  };
}

/**
 * Largest size, in units of 0.01 lots, whose loss at the stop is no more than the chosen risk.
 * Returns 0 when even 0.01 lots would risk more than that.
 */
export function unitsForRisk({ balance, riskPercent, riskPoints, pointValue }) {
  if (!(balance > 0) || !(riskPercent > 0) || !(riskPoints > 0)) return 0;
  const riskMoney = balance * riskPercent / 100;
  const perUnit = riskPoints * pointValue / LOT_UNITS; // loss at the stop for 0.01 lots
  return Math.floor(riskMoney / perUnit + 1e-9);
}

export const formatMoney = (value) => {
  const text = Math.abs(value).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return `${value < -0.004 ? "-" : ""}$${text}`;
};
export const formatSignedMoney = (value) => (value >= 0.005 ? "+" : "") + formatMoney(value);
export const formatLots = (units) => (units / LOT_UNITS).toFixed(2);

export class Account {
  /**
   * @param {object} settings  see DEFAULT_SETTINGS
   * @param {number} pointValue  dollars per point per lot
   */
  constructor(settings, pointValue) {
    this.settings = cleanSettings(settings);
    this.pointValue = pointValue; // a number, or a function of the price (and, for pairs without the dollar, the moment)
    this.now = () => null; // the candle "now" is, for money on pairs without the dollar (set by Trading)
    this.sizes = new Map(); // trade id -> { units, commissionPerLot, riskPercent | null }
  }

  /** Forget every trade (a new replay run). Settings are kept. */
  reset() {
    this.sizes.clear();
  }

  update(changes) {
    this.settings = cleanSettings({ ...this.settings, ...changes });
    return this.settings;
  }

  /**
   * Work out the size for a new order with `riskPoints` between entry and stop.
   * Returns { units, riskMoney, commission, riskPercent } or { error }.
   */
  size(riskPoints, balance, price = null) {
    const s = this.settings;
    const pointValue = this.pv(price);
    if (!(riskPoints > 0)) return { error: "The stop loss must be away from the entry." };
    let units;
    if (s.sizeMode === "lots") {
      units = Math.round(s.fixedLots * LOT_UNITS);
    } else {
      units = unitsForRisk({ balance, riskPercent: s.riskPercent, riskPoints, pointValue });
      if (units < 1) {
        const wanted = formatMoney(balance * s.riskPercent / 100);
        const smallest = formatMoney(riskPoints * pointValue / LOT_UNITS);
        return { error: `Risking ${s.riskPercent}% (${wanted}) is too little for this stop: even 0.01 lots would risk ${smallest}.` };
      }
    }
    return {
      units,
      riskMoney: this.money(units, riskPoints, price),
      commission: this.commissionFor(units, this.roundTripPerLot()),
      riskPercent: s.sizeMode === "risk" ? s.riskPercent : null,
    };
  }

  /** Dollars per point per lot at a price (points); the same at every price on a pair quoted in dollars. */
  pv(price, index = null) {
    if (typeof this.pointValue !== "function") return this.pointValue;
    if (!(price > 0)) throw new Error("This pair's money needs the price it happens at.");
    return this.pointValue(price, index ?? this.now());
  }

  /** Dollars for `points` of price movement on `units` x 0.01 lots, converted at `price` when the pair needs it. */
  money(units, points, price = null, index = null) {
    return units * points * this.pv(price, index) / LOT_UNITS;
  }

  /** Commission for a round trip of one lot: the setting, twice when it is charged per side. */
  roundTripPerLot() {
    return this.settings.commissionPerLot * (this.settings.commissionPerSide ? 2 : 1);
  }

  commissionFor(units, perLot) {
    return units * perLot / LOT_UNITS;
  }

  /** Remember the size of a trade the engine has just accepted. */
  attach(trade, sized) {
    this.sizes.set(trade.id, {
      units: sized.units, commissionPerLot: this.roundTripPerLot(), riskPercent: sized.riskPercent, // kept with the trade: a later change does not rewrite it
    });
  }

  sizeOf(trade) {
    return this.sizes.get(trade.id) || { units: 0, commissionPerLot: 0, riskPercent: null };
  }

  units(trade) { return this.sizeOf(trade).units; }

  /** Units still open (whole 0.01 lots). */
  openUnits(trade) { return Math.round(this.units(trade) * trade.remaining); }

  /** A trade that never filled pays nothing. */
  commission(trade) {
    const size = this.sizeOf(trade);
    return trade.entryPrice === null ? 0 : this.commissionFor(size.units, size.commissionPerLot);
  }

  /** Money at risk between the planned entry and the stop that defines 1R. */
  riskMoney(trade) {
    return this.money(this.units(trade), trade.plannedRisk, trade.plannedEntry, trade.placedTime);
  }

  /** Money already banked: closed parts (or the whole trade once closed), minus commission. */
  realized(trade) {
    if (trade.entryPrice === null) return 0;
    if (typeof this.pointValue !== "function") {
      const points = trade.status === Status.CLOSED ? trade.pnl : trade.realized;
      return this.money(this.units(trade), points) - this.commission(trade);
    }
    // Each part is converted at the price it was closed at.
    const direction = trade.side === Side.BUY ? 1 : -1;
    const units = this.units(trade);
    let total = 0;
    for (const part of trade.partials) total += this.money(units, part.fraction * (part.price - trade.entryPrice) * direction, part.price, part.time);
    if (trade.status === Status.CLOSED) {
      total += this.money(units, trade.remaining * (trade.exitPrice - trade.entryPrice) * direction, trade.exitPrice, trade.exitTime);
    }
    return total - this.commission(trade);
  }

  /** Profit or loss of the part still open, at the current price. */
  unrealized(trade, bid, spread, index = null) {
    if (trade.status !== Status.OPEN) return 0;
    const exit = trade.side === Side.BUY ? bid : bid + spread;
    const direction = trade.side === Side.BUY ? 1 : -1;
    return this.money(this.units(trade), trade.remaining * ((exit - trade.entryPrice) * direction), exit, index);
  }

  /** What the trade is worth in total right now (or was worth when it closed), after commission. */
  net(trade, bid, spread) {
    return this.realized(trade) + this.unrealized(trade, bid, spread);
  }

  balance(trades) {
    let total = this.settings.startingBalance;
    for (const trade of trades) total += this.realized(trade);
    return total;
  }

  equity(trades, bid, spread) {
    let total = this.balance(trades);
    for (const trade of trades) total += this.unrealized(trade, bid, spread);
    return total;
  }

  /**
   * Turn "close this % of what is open" into a share of the original size, in whole 0.01 lots.
   * Returns { fraction, units } or { error }.
   */
  partial(trade, percent) {
    const open = this.openUnits(trade);
    const closing = Math.round(open * percent / 100);
    if (closing < 1 || closing >= open) {
      return { error: `${formatLots(open)} lots is too small to close ${percent}% of. Use Close to close all of it.` };
    }
    return { fraction: closing / this.units(trade), units: closing };
  }
}
