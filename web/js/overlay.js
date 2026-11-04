// What the backtester detected, drawn over the chart, and the Mark zone tool. Off unless switched on.
//
// The data comes from `python -m backtester.export_overlay`. Every item carries r, the moment it became
// knowable, and is shown only once the replay clock has passed it (visibleAt), so the overlay can never
// reveal a hidden candle. A trade appears at its entry; its partial and exit appear when they happen, and
// its lines stop at "now". Marked zones are anchored in time and price, like drawings.

import { logicalToTime, timeToLogical } from "./drawings.js";
import { timeframe as timeframeInfo } from "./timeframes.js";

export const KINDS = [
  ["asia", "Asia range"], ["swings", "Swings"], ["sweeps", "Sweeps"], ["mss", "MSS"], ["fvgs", "FVGs"],
  ["zones", "S/R zones"], ["trades", "Trades"], ["marked", "My marked zones"],
];
export const STORAGE_KEY = "forexreplay.overlay";
const COLOURS = { asia: "#c27c0e", high: "#ef9a9a", low: "#80cbc4", sweep: "#ffb74d", mss: "#ce93d8", bull: "rgba(38,166,154,0.16)", bear: "rgba(239,83,80,0.16)",
  zone: "rgba(120,144,156,0.28)", marked: "rgba(66,165,245,0.30)", entry: "#e0e3eb", sl: "#ef5350", tp: "#26a69a" };

/** Saved choices, with anything odd replaced by the defaults: off, everything ticked. */
export function cleanOverlay(raw) {
  const out = { on: false, kinds: Object.fromEntries(KINDS.map(([k]) => [k, true])) };
  if (!raw || typeof raw !== "object") return out;
  out.on = raw.on === true;
  for (const [k] of KINDS) if (raw.kinds && typeof raw.kinds[k] === "boolean") out.kinds[k] = raw.kinds[k];
  return out;
}

/** The items of a list known by moment `now`. Outside a replay now is Infinity and everything shows. */
export function visibleAt(items, now) {
  return (items || []).filter((item) => item.r <= now);
}

/** A trade as it stands at `now`: lines end at now or the exit, and later events are left out. */
export function tradeAt(t, now) {
  if (t.r > now) return null;
  const closed = t.x_t + 300 <= now;
  const partial = t.p_t !== null && t.p_t + 300 <= now;
  return { ...t, end: closed ? t.x_t : Math.min(now, t.x_t), closed, partial };
}

/** One marked zone from a drag: top and bottom in price, whichever way the mouse went. */
export function zoneFromDrag(pair, startPrice, endPrice, time) {
  return { pair, top: Math.max(startPrice, endPrice), bottom: Math.min(startPrice, endPrice), time, date: new Date(time * 1000).toISOString().slice(0, 10) };
}

/** The first setup worth jumping to: the moment it is known, less the lead-in, must still be ahead of the clock. */
export function nextSetup(setups, now, leadSeconds) {
  return (setups || []).find((s) => (s.r ?? s.t) - leadSeconds > now) || null;
}

/** A pair's setups for every strategy (backtester/setups.py). Null when they have not been made. */
export async function loadSetups(pair) {
  try {
    const response = await fetch(`data/setups/${pair}.json`);
    return response.ok ? await response.json() : null;
  } catch {
    return null;
  }
}

/** Should the replay move on by itself? Yes once a trade closed since the last jump and nothing is open or waiting. */
export function readyForNext(trades, closedAtJump) {
  const live = trades.filter((t) => t.status === "OPEN" || t.status === "PENDING").length;
  const closed = trades.filter((t) => t.status === "CLOSED").length;
  return live === 0 && closed > closedAtJump;
}

/** Marked zones: through the app's server into backtester/marked_zones.json, and kept in the browser too. */
export class MarkedZones {
  constructor() {
    this.zones = [];
    try { this.zones = JSON.parse(localStorage.getItem(`${STORAGE_KEY}.marked`) || "[]"); } catch { /* none */ }
  }

  async load() {
    try {
      const response = await fetch("/api/marked-zones");
      if (response.ok) {
        const saved = (await response.json()).zones;
        if (saved.length || !this.zones.length) this.zones = saved;
      }
    } catch { /* offline website: the browser's copy stands */ }
  }

  async add(zone) {
    this.zones.push(zone);
    await this.save();
  }

  async removeLast() {
    this.zones.pop();
    await this.save();
  }

  async save() {
    try { localStorage.setItem(`${STORAGE_KEY}.marked`, JSON.stringify(this.zones)); } catch { /* private mode */ }
    try {
      await fetch("/api/marked-zones", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ zones: this.zones }) });
    } catch { /* the browser's copy stands */ }
  }

  toJSON() { return { zones: this.zones }; }
}

export class ChartOverlay {
  /** @param view a ChartView  @param shared { settings, data, marked, now(), onMarked(zone) } */
  constructor(view, shared) {
    this.view = view;
    this.shared = shared;
    this.marking = false;
    this.drag = null;
    const draw = (target) => target.useMediaCoordinateSpace(({ context, mediaSize }) => this.paint(context, mediaSize));
    const paneView = { zOrder: () => "normal", renderer: () => ({ draw }) };
    view.series.attachPrimitive({
      attached: ({ requestUpdate }) => { this.requestUpdate = requestUpdate; },
      detached: () => { this.requestUpdate = null; },
      updateAllViews: () => {},
      paneViews: () => [paneView],
    });
    view.container.addEventListener("mousedown", (event) => this.down(event), true); // capture: before the chart pans
  }

  redraw() { if (this.requestUpdate) this.requestUpdate(); }

  setMarking(on) {
    this.marking = on;
    this.view.container.style.cursor = on ? "crosshair" : "";
  }

  down(event) {
    if (!this.marking || event.button !== 0) return;
    const point = this.view.panePoint(event);
    if (!point) return;
    event.preventDefault();
    event.stopPropagation();
    const start = this.view.series.coordinateToPrice(point.y);
    this.drag = { start, end: start };
    const move = (e) => {
      const p = this.view.panePoint(e);
      if (p) { this.drag.end = this.view.series.coordinateToPrice(p.y); this.redraw(); }
    };
    const up = () => {
      window.removeEventListener("mousemove", move, true);
      window.removeEventListener("mouseup", up, true);
      const { start: a, end: b } = this.drag;
      this.drag = null;
      if (a !== null && b !== null && a !== b) this.shared.onMarked(a, b);
      this.redraw();
    };
    window.addEventListener("mousemove", move, true);
    window.addEventListener("mouseup", up, true);
  }

  paint(ctx, size) {
    const { settings, data } = this.shared;
    const v = this.view;
    if (this.drag) this.band(ctx, 0, size.width, this.drag.start, this.drag.end, COLOURS.marked);
    if (!settings.on || !v.candles || v.candles.length === 0) return;
    const scale = v.chart.timeScale();
    const range = scale.getVisibleLogicalRange();
    if (!range) return;
    const tf = timeframeInfo(v.timeframe).seconds;
    const first = logicalToTime(v.candles, tf, Math.floor(range.from));
    const last = logicalToTime(v.candles, tf, Math.ceil(range.to));
    const now = this.shared.now();
    const x = (time) => scale.logicalToCoordinate(timeToLogical(v.candles, tf, time)) ?? 0;
    const inView = (a, b) => b >= first && a <= last;
    const on = settings.kinds;
    ctx.save();
    ctx.lineWidth = 1;
    ctx.font = "10px sans-serif";
    if (on.marked) {
      for (const z of this.shared.marked.zones) {
        if (z.pair === v.symbol && z.time <= now) this.band(ctx, x(z.time) - 40, size.width, z.bottom, z.top, COLOURS.marked);
      }
    }
    if (data) {
      if (on.zones) for (const z of visibleAt(data.zones, now)) if (inView(z.t0, z.t1)) this.band(ctx, x(z.t0), x(Math.min(z.t1, now)), z.b, z.h, COLOURS.zone);
      if (on.fvgs) for (const f of visibleAt(data.fvgs, now)) if (inView(f.t, f.t3 + 3600)) this.band(ctx, x(f.t), x(Math.min(f.t3 + 3600, now)), f.b, f.h, COLOURS[f.d]);
      if (on.asia) for (const a of visibleAt(data.asia, now)) if (inView(a.t0, a.t1)) this.box(ctx, x(a.t0), x(a.t1), a.h, a.l, COLOURS.asia);
      if (on.swings) for (const s of visibleAt(data.swings, now)) if (inView(s.t, s.t)) this.dot(ctx, x(s.t), s.p, COLOURS[s.k]);
      if (on.sweeps) for (const s of visibleAt(data.sweeps, now)) if (inView(s.t, s.t)) this.label(ctx, x(s.t), s.p, "sweep", COLOURS.sweep);
      if (on.mss) {
        for (const m of visibleAt(data.mss, now)) {
          if (inView(m.pt, m.t)) { this.line(ctx, x(m.pt), x(m.t), m.p, COLOURS.mss); this.label(ctx, x(m.t), m.p, "MSS", COLOURS.mss); }
        }
      }
      if (on.trades) {
        for (const raw of data.trades) {
          const t = tradeAt(raw, now);
          if (t && inView(t.e_t, t.end)) this.trade(ctx, t, x);
        }
      }
    }
    ctx.restore();
  }

  y(price) { return this.view.series.priceToCoordinate(price) ?? 0; }

  band(ctx, x0, x1, a, b, colour) {
    ctx.fillStyle = colour;
    ctx.fillRect(x0, Math.min(this.y(a), this.y(b)), Math.max(x1 - x0, 1), Math.abs(this.y(a) - this.y(b)) || 1);
  }

  box(ctx, x0, x1, high, low, colour) {
    ctx.strokeStyle = colour;
    ctx.strokeRect(x0, this.y(high), x1 - x0, this.y(low) - this.y(high));
  }

  line(ctx, x0, x1, price, colour, dash = []) {
    ctx.strokeStyle = colour;
    ctx.setLineDash(dash);
    ctx.beginPath();
    ctx.moveTo(x0, this.y(price));
    ctx.lineTo(x1, this.y(price));
    ctx.stroke();
    ctx.setLineDash([]);
  }

  dot(ctx, x, price, colour) {
    ctx.fillStyle = colour;
    ctx.beginPath();
    ctx.arc(x, this.y(price), 2, 0, 2 * Math.PI);
    ctx.fill();
  }

  label(ctx, x, price, text, colour) {
    ctx.fillStyle = colour;
    ctx.fillText(text, x + 3, this.y(price) - 3);
  }

  trade(ctx, t, x) {
    const a = x(t.e_t), b = x(t.end);
    this.line(ctx, a, b, t.e, COLOURS.entry);
    this.line(ctx, a, b, t.sl, COLOURS.sl, [4, 3]);
    this.line(ctx, a, b, t.tp, COLOURS.tp, [4, 3]);
    this.label(ctx, a, t.e, t.s === "short" ? "sell" : "buy", COLOURS.entry);
    if (t.partial) this.label(ctx, x(t.p_t), t.p, "partial", COLOURS.tp);
    if (t.closed) this.label(ctx, x(t.x_t), t.x, `${t.why} ${t.rn >= 0 ? "+" : ""}${t.rn}R`, t.rn >= 0 ? COLOURS.tp : COLOURS.sl);
  }
}

/** Fetch one pair's export. Null when it has not been made yet. */
export async function loadOverlay(pair, strategy = "asia_sweep") {
  try {
    const response = await fetch(`data/overlays/${pair}_${strategy}.json`);
    return response.ok ? await response.json() : null;
  } catch {
    return null;
  }
}
