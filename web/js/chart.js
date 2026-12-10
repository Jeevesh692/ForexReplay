// The trading chart: a thin wrapper around TradingView Lightweight Charts.
//
// The library draws times as UTC. We want India time on the axis, so every
// timestamp handed to it is shifted by +5:30 (toChartTime) and shifted back
// when the library gives one to us (fromChartTime). Nothing else in the app
// ever sees shifted times.

import { cleanIndicators, IndicatorEngine } from "./indicators.js";
import { FPS_COLOURS, signalArrows } from "./supreme.js";
import { rgb, sessionsBetween } from "./sessions.js";
import { formatDate, formatDateTime, IST_OFFSET_SECONDS } from "./time.js";
import { indexAtOrBefore, timeframe as timeframeInfo } from "./timeframes.js";

// The chart library is handed a window of candles, not all of them. Measured 14 Oct 2026: 445,000 one-minute
// candles took about 2 seconds to load, and while the mouse is over the chart every update costs about 1 ms
// per 1,000 candles the chart holds (the library works out the crosshair again across all of them): 26 ms at
// 30,000 candles, 96 ms at 89,000, 3 ms at 2,000. So the window is small and moves as you scroll: near either
// edge it reaches further, holding at most 2 x WINDOW candles. Indicators are still worked out on every
// candle, so their values never depend on the window.
const WINDOW = 3000;
const EXTEND_AT = 300; // candles from an edge of the window that make it reach further
const FIELDS = ["time", "open", "high", "low", "close", "volume", "spread"];

/** Candles offset..end-1 of `full`, without copying: what the library, the drawing layer and the overlays see. */
function windowOf(full, offset, end) {
  const w = Object.create(Object.getPrototypeOf(full));
  w.length = end - offset;
  w.digits = full.digits;
  for (const f of FIELDS) w[f] = full[f].subarray(offset, end);
  return w;
}

const COLOURS = {
  background: "#131722",
  text: "#b2b5be",
  grid: "#1f2330",
  border: "#2a2e39",
  up: "#26a69a",
  down: "#ef5350",
  upVolume: "rgba(38, 166, 154, 0.35)",
  downVolume: "rgba(239, 83, 80, 0.35)",
  crosshair: "#758696",
};

// Indicator colours: checked for colour-blind separation and contrast on the chart background (day 13).
export const INDICATOR_COLOURS = {
  sma: "#00a7b8", ema: "#9c4fd6", vwap: "#c27c0e", rsi: "#2962ff",
  atr: "#00a7b8", adr: "#868993", adrHigh: "#868993", adrLow: "#868993", // ATR has a panel to itself; ADR levels are quiet grey
  bbUpper: "#26a69a", bbBasis: "#f57f17", bbLower: "#26a69a", // Bollinger: the two bands alike, the basis apart
  orMid: "#fdd835", orHigh: "#b39ddb", orLow: "#b39ddb", // opening range: a bright mid (the ORB stop), quiet high and low
  rvol: "#787b86", cvd: "#29b6f6", delta: "#787b86", // order flow (Phase 5): RVOL bars, the CVD line and its delta bars
  fpsBars: "#2962ff", fpsSignal: "#00e5ff", fpsFilter: "#2962ff", fpsD: "#00e676", // Forex Profit Supreme (supreme.js, decision 0042)
};
const SUB_PANES = ["rsi", "atr", "rvol", "cvd", "fpsFilter", "fpsD"]; // panels under the chart, in this order
const NOT_SERIES = ["legend", "barColour", "arrows"]; // lines shown another way: a legend value, candle colours, arrows

const DEFAULT_VISIBLE_BARS = 160;
const GRAB_PIXELS = 5; // how close the mouse must be to a line to drag it
const RIGHT_GAP_BARS = 8;
const NAV_ZOOM = 1.25; // each press of − or + shows this many times more or fewer candles
const NAV_SCROLL = 1 / 8; // each press of < or > moves the chart by this share of the candles on screen
const NAV_REPEAT_AFTER = 350; // ms: holding a button repeats it, as on TradingView
const NAV_REPEAT_EVERY = 80;

/** True for a mouse event on the zoom and scroll buttons: drawings and trade lines leave those alone. */
export const onChartNav = (event) => !!(event.target && event.target.closest && event.target.closest(".chart-nav"));

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** Axis labels. chartTime is already shifted to India time, so UTC getters read India time. */
function tickLabel(chartTime, tickType) {
  const d = new Date(chartTime * 1000);
  if (tickType === 0) return String(d.getUTCFullYear()); // year
  if (tickType === 1) return MONTHS[d.getUTCMonth()]; // month
  if (tickType === 2) return String(d.getUTCDate()); // day of month
  return `${String(d.getUTCHours()).padStart(2, "0")}:${String(d.getUTCMinutes()).padStart(2, "0")}`;
}

export const toChartTime = (utcSeconds) => utcSeconds + IST_OFFSET_SECONDS;
export const fromChartTime = (chartSeconds) => chartSeconds - IST_OFFSET_SECONDS;

/**
 * Background bands for the Asia, London and New York sessions, drawn with the
 * library's "primitive" hook (custom drawing behind the candles).
 */
class SessionBands {
  constructor(view) {
    this.view = view;
    this.enabled = true;
    const draw = (target) => target.useMediaCoordinateSpace(({ context, mediaSize }) => this.paint(context, mediaSize));
    this.views = [{ zOrder: () => "bottom", renderer: () => ({ draw }) }];
  }

  attached({ requestUpdate }) { this.requestUpdate = requestUpdate; }
  detached() { this.requestUpdate = null; }
  updateAllViews() {}
  paneViews() { return this.views; }

  setEnabled(enabled) {
    this.enabled = enabled;
    if (this.requestUpdate) this.requestUpdate();
  }

  paint(ctx, size) {
    const candles = this.view.candles;
    const tf = this.view.timeframe;
    if (!this.enabled || !candles || candles.length === 0 || timeframeInfo(tf).seconds > 3600) return;

    const scale = this.view.chart.timeScale();
    const range = scale.getVisibleLogicalRange();
    if (!range) return;
    const first = Math.max(0, Math.floor(range.from));
    const last = Math.min(candles.length - 1, Math.ceil(range.to));
    if (first > last) return;
    const half = scale.options().barSpacing / 2;

    for (const { session, start, end } of sessionsBetween(candles.time[first], candles.time[last])) {
      const i0 = Math.max(first, indexAtOrBefore(candles, start - 1) + 1); // first candle at or after the open
      const i1 = Math.min(last, indexAtOrBefore(candles, end - 1));         // last candle before the close
      if (i0 > i1) continue; // weekend or holiday
      const x0 = scale.logicalToCoordinate(i0) - half;
      const x1 = scale.logicalToCoordinate(i1) + half;
      ctx.fillStyle = `rgba(${rgb(session.colour)}, 0.07)`; // the colour key is in the status bar
      ctx.fillRect(x0, 0, x1 - x0, size.height);
    }
  }
}

/**
 * Entry, partial and exit markers, drawn with the primitive hook like the session bands.
 *
 * The library's own markers plugin was measured on day 13: with it attached, updating the
 * forming candle took about 16 ms on a chart of 21,000 candles, against 0.8 ms without it,
 * because it re-indexes every candle on every update. Drawing them here costs nothing
 * per update; they are worked out only when the chart is painted, and only for candles on screen.
 */
class TradeMarkers {
  constructor(view) {
    this.view = view;
    this.markers = []; // [{ time, above, colour, shape, text }], sorted by time
    const draw = (target) => target.useMediaCoordinateSpace(({ context, mediaSize }) => this.paint(context, mediaSize.width));
    this.views = [{ zOrder: () => "top", renderer: () => ({ draw }) }];
  }

  attached({ requestUpdate }) { this.requestUpdate = requestUpdate; }
  detached() { this.requestUpdate = null; }
  updateAllViews() {}
  paneViews() { return this.views; }

  set(markers) {
    this.markers = markers;
    if (this.requestUpdate) this.requestUpdate();
  }

  paint(ctx, width = Infinity) {
    const { candles, chart, series } = this.view;
    if (!candles || candles.length === 0 || this.markers.length === 0) return;
    const scale = chart.timeScale();
    const range = scale.getVisibleLogicalRange();
    if (!range) return;
    const stacked = new Map(); // markers on the same candle and side sit one above the other
    ctx.save();
    ctx.font = '11px -apple-system, "Segoe UI", Roboto, sans-serif';
    ctx.textAlign = "center";
    for (const m of this.markers) {
      const i = indexAtOrBefore(candles, m.time);
      if (i < 0 || i < range.from - 1 || i > range.to + 1) continue;
      const x = scale.logicalToCoordinate(i);
      const edge = series.priceToCoordinate(candles.price(m.above ? candles.high[i] : candles.low[i]));
      if (x === null || edge === null) continue;
      const key = `${i}:${m.above}`;
      const n = stacked.get(key) || 0;
      stacked.set(key, n + 1);
      const dir = m.above ? -1 : 1; // away from the candle
      const y = edge + dir * (10 + n * 26);
      ctx.fillStyle = m.colour;
      ctx.beginPath();
      if (m.shape === "arrowUp" || m.shape === "arrowDown") {
        const up = m.shape === "arrowUp";
        ctx.moveTo(x, y + (up ? -5 : 5));
        ctx.lineTo(x - 5, y + (up ? 3 : -3));
        ctx.lineTo(x + 5, y + (up ? 3 : -3));
        ctx.closePath();
      } else if (m.shape === "square") { // the market state labels (order flow, Phase 4)
        ctx.rect(x - 3.5, y - 3.5, 7, 7);
      } else {
        ctx.arc(x, y, 4, 0, Math.PI * 2);
      }
      ctx.fill();
      if (m.text) { // centred on the candle, but kept inside the chart: a long label on the newest candle went under the price axis
        const half = ctx.measureText(m.text).width / 2;
        const tx = Math.max(half + 2, Math.min(x, width - half - 2));
        ctx.fillText(m.text, tx, y + dir * 13 + (dir > 0 ? 4 : 0));
      }
    }
    ctx.restore();
  }
}

export class ChartView {
  /**
   * @param {HTMLElement} container  element the chart fills
   * @param {object} options  { lib, symbol, digits, onHover(barInfo | null), onClick(index, points),
   *   onLineDrag(id, points) while a trade line is being dragged, onLineDrop(id, points | null) when it is let go
   *   (null = cancelled), onCrosshairTime(utc | null) when the mouse moves over this chart (for the other chart) }
   */
  constructor(container, { lib, symbol, digits, pipPoints, onHover, onClick, onLineDrag, onLineDrop, onCrosshairTime }) {
    this.container = container;
    this.onLineDrag = onLineDrag || (() => {});
    this.onLineDrop = onLineDrop || (() => {});
    this.lib = lib;
    this.symbol = symbol;
    this.digits = digits;
    this.pip = pipPoints || 10 ** (digits - 4); // points in a pip, from the data (USDJPY's 3 digits: 10)
    this.onHover = onHover || (() => {});
    this.onClick = onClick || (() => {});
    this.onCrosshairTime = onCrosshairTime || (() => {});
    this.mouseInside = false; // only the chart under the mouse tells the other where its crosshair is
    this.candles = null; // the window of the timeframe's candles handed to the library (index 0 = candle `offset`)
    this.full = null; // every candle of the timeframe on screen (as far as the replay has revealed)
    this.offset = 0; // index in `full` of the window's first candle
    this.end = 0; // one past the window's last candle; equal to full.length while the window reaches the newest candle
    this.timeframe = null;

    const minMove = 1 / 10 ** digits;
    this.chart = lib.createChart(container, {
      autoSize: true,
      layout: {
        background: { color: COLOURS.background },
        textColor: COLOURS.text,
        fontSize: 12,
        attributionLogo: true, // required credit for TradingView Lightweight Charts
      },
      grid: { vertLines: { color: COLOURS.grid }, horzLines: { color: COLOURS.grid } },
      crosshair: {
        mode: lib.CrosshairMode.Normal, // free crosshair like TradingView, not snapped to the close
        vertLine: { color: COLOURS.crosshair, labelBackgroundColor: "#363a45" },
        horzLine: { color: COLOURS.crosshair, labelBackgroundColor: "#363a45" },
      },
      rightPriceScale: { borderColor: COLOURS.border, scaleMargins: { top: 0.08, bottom: 0.22 } },
      timeScale: {
        borderColor: COLOURS.border,
        timeVisible: true,
        secondsVisible: false,
        rightOffset: RIGHT_GAP_BARS,
        barSpacing: 8,
        minBarSpacing: 0.5,
        tickMarkFormatter: (chartTime, tickType) => tickLabel(chartTime, tickType),
      },
      localization: {
        locale: "en-IN", // fixed, so number formatting never depends on the computer's language setting
        // Crosshair label at the bottom: full India-time date for the hovered candle.
        timeFormatter: (chartTime) => this.formatTime(fromChartTime(chartTime)),
      },
    });

    this.series = this.chart.addSeries(lib.CandlestickSeries, {
      upColor: COLOURS.up,
      downColor: COLOURS.down,
      wickUpColor: COLOURS.up,
      wickDownColor: COLOURS.down,
      borderVisible: false,
      priceFormat: { type: "price", precision: digits, minMove },
    });

    this.volume = this.chart.addSeries(lib.HistogramSeries, {
      priceScaleId: "volume", // its own invisible scale so it never squashes the candles
      priceFormat: { type: "volume" },
      lastValueVisible: false,
      priceLineVisible: false,
    });
    this.chart.priceScale("volume").applyOptions({ scaleMargins: { top: 0.84, bottom: 0 } });

    // Keep the lines of active trades on screen: the price scale stretches to include them, unless a line
    // is so far away (more than 1.5x the height of the candles on screen) that the candles would be squashed.
    this.series.applyOptions({
      autoscaleInfoProvider: (original) => {
        const info = original();
        if (!info || !info.priceRange || !this.lineSpecs || this.lineSpecs.length === 0) return info;
        let { minValue, maxValue } = info.priceRange;
        const reach = (maxValue - minValue) * 1.5;
        const low = minValue - reach, high = maxValue + reach;
        for (const spec of this.lineSpecs) {
          const price = spec.price / 10 ** this.digits;
          if (price < low || price > high) continue;
          minValue = Math.min(minValue, price);
          maxValue = Math.max(maxValue, price);
        }
        return { ...info, priceRange: { minValue, maxValue } };
      },
    });

    this.sessions = new SessionBands(this);
    this.series.attachPrimitive(this.sessions);

    this.chart.subscribeCrosshairMove((param) => this.handleCrosshair(param));
    this.chart.timeScale().subscribeVisibleLogicalRangeChange((range) => {
      if (!range || !this.full || this.extending) return;
      if (this.offset > 0 && range.from < EXTEND_AT) this.reach(range, -1);
      else if (this.end < this.full.length && range.to > this.candles.length - EXTEND_AT) this.reach(range, 1);
    });
    this.chart.subscribeClick((param) => {
      if (this.justDragged) return; // the click that ends a drag is not a click on the chart
      if (!this.candles || !param.point) return;
      const found = param.time === undefined ? null : indexAtOrBefore(this.candles, fromChartTime(param.time));
      const index = found === null || found < 0 ? found : found + this.offset; // callers count from the first candle
      const price = this.series.coordinateToPrice(param.point.y); // price under the mouse
      this.onClick(index, price === null ? null : Math.round(price * 10 ** this.digits));
    });

    this.indicatorSettings = cleanIndicators(null);
    this.indicatorSeries = new Map(); // indicator id -> line series
    this.seriesPane = new Map(); // indicator id -> the pane it was made in
    this.indicatorEngine = new IndicatorEngine(); // works out only what a replay step changed
    this.indicatorLines = []; // the last computed lines, for the legend
    this.flowLines = null; // (full, timeframe, from) -> extra lines from the order flow (main.js), or null
    this.priceLines = [];
    this.lineSpecs = [];
    this.drag = null; // { spec, line, startY, points, moved } while a line is being dragged
    this.deferredLines = null;
    this.justDragged = false;
    this.toolActive = false; // set by the drawing layer
    this.markers = new TradeMarkers(this);
    this.series.attachPrimitive(this.markers);

    // Dragging trade lines. The library has no draggable lines, so the mouse is watched here.
    // Listening in the capture phase lets a drag start before the library begins to pan the chart.
    container.addEventListener("mousedown", (event) => this.startDrag(event), true);
    container.addEventListener("mousemove", (event) => {
      if (!this.drag) container.classList.toggle("line-hover", !onChartNav(event) && !!this.lineAt(event));
    });
    this.buildNav(container);
    container.addEventListener("mouseleave", () => {
      if (!this.drag) container.classList.remove("line-hover");
      this.mouseInside = false;
      this.onCrosshairTime(null);
    });
    container.addEventListener("mouseenter", () => { this.mouseInside = true; });
    this.moveDrag = (event) => this.continueDrag(event);
    this.endDrag = (event) => this.finishDrag(event);
  }

  // ----- dragging trade lines ------------------------------------------------
  /** Mouse position inside the price pane, or null when it is over an axis. */
  panePoint(event) {
    const box = this.container.getBoundingClientRect();
    const x = event.clientX - box.left;
    const y = event.clientY - box.top;
    const paneWidth = box.width - this.chart.priceScale("right").width();
    const paneHeight = box.height - this.chart.timeScale().height();
    return x >= 0 && x <= paneWidth && y >= 0 && y <= paneHeight ? { x, y } : null;
  }

  /** The draggable line under the mouse (the nearest within a few pixels), or null. */
  lineAt(event) {
    const point = this.panePoint(event);
    if (!point) return null;
    let best = null;
    this.lineSpecs.forEach((spec, i) => {
      if (!spec.draggable) return;
      const y = this.series.priceToCoordinate(spec.price / 10 ** this.digits);
      if (y === null) return;
      const distance = Math.abs(y - point.y);
      if (distance <= GRAB_PIXELS && (!best || distance < best.distance)) best = { spec, line: this.priceLines[i], distance };
    });
    return best;
  }

  startDrag(event) {
    if (event.button !== 0 || this.drag || this.toolActive || onChartNav(event)) return; // a drawing tool is waiting for its clicks
    const hit = this.lineAt(event);
    if (!hit) return;
    event.preventDefault();
    event.stopPropagation(); // the chart must not start panning
    this.drag = { spec: hit.spec, line: hit.line, startY: event.clientY, points: hit.spec.price, moved: false };
    this.chart.applyOptions({ handleScroll: false, handleScale: false });
    window.addEventListener("mousemove", this.moveDrag, true);
    window.addEventListener("mouseup", this.endDrag, true);
  }

  continueDrag(event) {
    const drag = this.drag;
    if (!drag) return;
    if (!drag.moved && Math.abs(event.clientY - drag.startY) < 3) return; // a click, not a drag (yet)
    drag.moved = true;
    const y = event.clientY - this.container.getBoundingClientRect().top;
    const price = this.series.coordinateToPrice(y);
    if (price === null) return;
    drag.points = Math.round(price * 10 ** this.digits);
    drag.line.applyOptions({ price: drag.points / 10 ** this.digits });
    this.onLineDrag(drag.spec.id, drag.points);
  }

  finishDrag(event, cancelled = false) {
    const drag = this.drag;
    if (!drag) return;
    this.drag = null;
    window.removeEventListener("mousemove", this.moveDrag, true);
    window.removeEventListener("mouseup", this.endDrag, true);
    this.chart.applyOptions({ handleScroll: true, handleScale: true });
    this.container.classList.remove("line-hover");
    if (drag.moved) {
      this.justDragged = true;
      setTimeout(() => { this.justDragged = false; }, 0);
    }
    const lines = this.deferredLines || this.lineSpecs; // put every line back where the trades say it is
    this.deferredLines = null;
    this.setTradeLines(lines);
    this.onLineDrop(drag.spec.id, drag.moved && !cancelled ? drag.points : null);
  }

  /** Abandon a drag in progress (Esc). Returns true if there was one. */
  cancelDrag() {
    if (!this.drag) return false;
    this.finishDrag(null, true);
    return true;
  }

  /**
   * Horizontal lines for active trades.
   * lines = [{ id, price (points), colour, dashed, title, draggable }]
   */
  setTradeLines(lines) {
    if (this.drag) { // do not pull the line out from under the mouse; redraw when the drag ends
      this.deferredLines = lines;
      return;
    }
    this.lineSpecs = lines;
    for (const line of this.priceLines) this.series.removePriceLine(line);
    this.priceLines = lines.map((line) => this.series.createPriceLine({
      price: line.price / 10 ** this.digits,
      color: line.colour,
      lineWidth: 1,
      lineStyle: line.dashed ? this.lib.LineStyle.Dashed : this.lib.LineStyle.Solid,
      axisLabelVisible: true,
      title: line.title,
    }));
  }

  /**
   * Entry and exit markers. markers = [{ time (UTC s of a candle on screen), above, colour, shape, text }]
   */
  setTradeMarkers(markers) {
    this.tradeMarkers = markers;
    this.showMarkers();
  }

  /** Trade markers and the Supreme Signal's arrows, together (the painter takes one list). */
  showMarkers() {
    this.markers.set([...(this.tradeMarkers || []), ...(this.signalMarkers || [])].sort((a, b) => a.time - b.time));
  }

  candlePoint(i) {
    const c = this.candles;
    const point = {
      time: toChartTime(c.time[i]),
      open: c.price(c.open[i]), high: c.price(c.high[i]), low: c.price(c.low[i]), close: c.price(c.close[i]),
    };
    const state = this.barColours ? this.barColours[i + this.offset] : 0; // the Supreme Bars: blue or red by RSI 21
    if (state > 0) point.color = point.wickColor = FPS_COLOURS.up;
    else if (state < 0) point.color = point.wickColor = FPS_COLOURS.down;
    return point;
  }

  volumePoint(i) {
    const c = this.candles;
    return {
      time: toChartTime(c.time[i]),
      value: c.volume[i],
      color: c.close[i] >= c.open[i] ? COLOURS.upVolume : COLOURS.downVolume,
    };
  }

  /**
   * Fast path for replay: candles `from`..`to` changed or were added at the end.
   * The library can update its last candle or append newer ones, which is all replay needs going forward.
   */
  updateBars(from, to) {
    if (this.end < from) return; // looking at older history: the window does not reach the newest candles
    this.end = this.full.length; // the replay has revealed more candles
    this.candles = windowOf(this.full, this.offset, this.end);
    const start = Math.max(from, this.offset);
    for (let i = start; i <= to; i++) {
      this.series.update(this.candlePoint(i - this.offset));
      this.volume.update(this.volumePoint(i - this.offset));
    }
    this.drawIndicators(start, to);
    this.onHover(this.barInfo(this.candles.length - 1));
  }

  /** Hand the library the window from `offset` on (candles and indicators). */
  loadWindow() {
    this.candles = windowOf(this.full, this.offset, this.end);
    const n = this.candles.length;
    const candleData = new Array(n);
    const volumeData = new Array(n);
    for (let i = 0; i < n; i++) {
      candleData[i] = this.candlePoint(i);
      volumeData[i] = this.volumePoint(i);
    }
    this.volume.setData([]); // the library merges every series' times: emptying one first halves the work
    this.series.setData(candleData);
    this.volume.setData(volumeData);
    this.drawIndicators();
  }

  /** You scrolled near an edge of the window (side -1: left, 1: right): move it that way, keeping the view where it is. */
  reach(range, side) {
    const n = this.full.length;
    const before = this.offset;
    if (side < 0) {
      this.offset = Math.max(0, this.offset - WINDOW);
      this.end = Math.min(this.end, this.offset + 2 * WINDOW);
    } else {
      this.end = Math.min(n, this.end + WINDOW);
      this.offset = Math.max(this.offset, this.end - 2 * WINDOW);
    }
    const shift = before - this.offset;
    this.showWindow(() => this.chart.timeScale().setVisibleLogicalRange({ from: range.from + shift, to: range.to + shift }));
  }

  /** Load the window and place the view, without the move counting as you scrolling. */
  showWindow(place) {
    this.extending = true;
    try {
      this.loadWindow();
      place();
    } finally {
      this.extending = false;
    }
  }

  /** Put the window around candle `index` of `full` (or at the newest candles when it is the last). */
  centreWindow(index) {
    const n = this.full.length;
    this.offset = Math.max(0, Math.min(n - WINDOW, index - WINDOW / 2));
    this.end = Math.min(n, this.offset + 2 * WINDOW);
    if (index >= n - WINDOW) this.end = n; // near the newest candles: reach them, so the replay keeps drawing
  }

  // ----- indicators -----------------------------------------------------------
  /** Which indicators to show (see indicators.js). Redraws them on the candles on screen. */
  setIndicators(settings) {
    this.indicatorSettings = cleanIndicators(settings);
    if (!this.candles) return;
    this.drawIndicators();
    this.onHover(this.barInfo(this.candles.length - 1)); // the legend shows the new set straight away
  }

  get pipPoints() { return this.pip; }

  /**
   * Lines that do not come from the candles (the order flow's RVOL, CVD and delta, Phase 5): a function
   * (full, timeframeId, from) -> [{ id, label, pane, values (one per candle of `full`), style: "histogram"?,
   * colourOf(v)?, precision?, overlay?, format(v)?, redraw? }]. Redraws them now.
   */
  setFlowLines(fn) {
    this.flowLines = fn;
    if (this.candles) { this.drawIndicators(); this.onHover(this.barInfo(this.candles.length - 1)); }
  }

  /** Indicator point for window candle i (its value is at i + offset in the line, worked out on every candle). */
  indicatorPoint(line, i) {
    const v = line.values[i + this.offset];
    const time = toChartTime(this.candles.time[i]);
    if (!Number.isFinite(v)) return { time }; // not worked out yet: a gap in the line
    if (line.pane === "rsi") return { time, value: v };
    if (line.pane === "rvol" || line.pane === "cvd") return line.colourOf ? { time, value: v, color: line.colourOf(v) } : { time, value: v };
    if (line.pane === "atr") return { time, value: v / this.pipPoints }; // ATR is shown in pips
    if (line.pane === "fpsFilter" || line.pane === "fpsD") { // the Supreme's panels: a value and a colour per candle
      const value = line.plotValue ? line.plotValue(v) : line.pane === "fpsD" ? v / this.pipPoints : v; // the Dline in pips
      if (!Number.isFinite(value)) return { time };
      const color = line.colourAt ? line.colourAt(i + this.offset) : line.colourOf ? line.colourOf(v) : undefined;
      return color ? { time, value, color } : { time, value };
    }
    return { time, value: v / 10 ** this.digits };
  }

  /**
   * Work the indicators out again from the candles on screen. With `from`, only points from..to
   * are sent to the chart (a replay step); otherwise every point (new candles or new settings).
   */
  drawIndicators(from = null, to = null) {
    let lines = this.indicatorEngine.compute(this.full, this.indicatorSettings, from); // every candle: the window never changes a value
    if (this.flowLines) lines = lines.concat(this.flowLines(this.full, this.timeframe, from));
    // ADR levels are for intraday charts: on D1 a day is one candle, so they say nothing (lines and legend alike).
    if (this.timeframe === "D1") lines = lines.filter((l) => l.id !== "adrHigh" && l.id !== "adrLow");
    this.indicatorLines = lines; // the legend shows every value, ADR included
    this.drawSupremeCandles(lines, from, to);
    lines = lines.filter((l) => !NOT_SERIES.includes(l.pane)); // ADR itself is a number in the legend, not a line
    // Panels under the chart are numbered in order. When the set changes (RSI switched off while ATR stays),
    // the panel lines are made again so each lands in the right panel.
    const panes = SUB_PANES.filter((p) => lines.some((l) => l.pane === p));
    const paneKey = panes.join(",");
    const wanted = new Set(lines.map((l) => l.id));
    for (const [id, series] of this.indicatorSeries) {
      const inPanel = SUB_PANES.includes(this.seriesPane.get(id) ?? id); // by the panel it sits in (the delta bars share the CVD's)
      if (!wanted.has(id) || (inPanel && paneKey !== this.paneKey)) { this.chart.removeSeries(series); this.indicatorSeries.delete(id); }
    }
    this.paneKey = paneKey;
    for (const line of lines) {
      let series = this.indicatorSeries.get(line.id);
      const fresh = !series;
      if (fresh) {
        const panel = SUB_PANES.includes(line.pane);
        const level = line.id === "adrHigh" || line.id === "adrLow" || line.id === "orHigh" || line.id === "orLow";
        const precision = line.precision ?? (panel ? 1 : this.digits);
        series = this.chart.addSeries(line.style === "histogram" ? this.lib.HistogramSeries : this.lib.LineSeries, {
          color: line.colour || INDICATOR_COLOURS[line.id], lineWidth: panel || line.id === "orMid" ? 2 : 1, priceLineVisible: false,
          lineStyle: level ? this.lib.LineStyle.Dashed : this.lib.LineStyle.Solid,
          crosshairMarkerVisible: false, lastValueVisible: line.pane !== "fpsFilter", title: line.label,
          priceFormat: { type: "price", precision, minMove: 1 / 10 ** precision },
          autoscaleInfoProvider: line.pane === "rsi" ? () => ({ priceRange: { minValue: 0, maxValue: 100 } })
            : line.pane === "fpsFilter" ? () => ({ priceRange: { minValue: 0, maxValue: 1 } }) : undefined,
          ...(line.dots ? { lineVisible: false, pointMarkersVisible: true, pointMarkersRadius: 2 } : {}), // the Dline is drawn as dots
          ...(line.overlay ? { priceScaleId: line.id } : {}), // its own scale, low in the panel (the delta bars under the CVD line)
        }, panel ? panes.indexOf(line.pane) + 1 : 0);
        if (line.overlay) series.priceScale().applyOptions({ scaleMargins: { top: 0.6, bottom: 0 } });
        if (line.pane === "rsi") {
          for (const value of [70, 30]) {
            series.createPriceLine({ price: value, color: "#4a4e5a", lineWidth: 1, lineStyle: this.lib.LineStyle.Dashed, axisLabelVisible: true, title: "" });
          }
        }
        if (line.pane === "fpsD") {
          series.createPriceLine({ price: 0, color: "#4a4e5a", lineWidth: 1, lineStyle: this.lib.LineStyle.Dashed, axisLabelVisible: false, title: "" });
        }
        if (panel) {
          const pane = this.chart.panes()[panes.indexOf(line.pane) + 1];
          if (pane) pane.setHeight(line.pane === "fpsFilter" ? 50 : 110);
        }
        this.indicatorSeries.set(line.id, series);
        this.seriesPane.set(line.id, line.pane);
      }
      const colour = line.colour || INDICATOR_COLOURS[line.id];
      if (series.options().title !== line.label || series.options().color !== colour) {
        series.applyOptions({ title: line.label, color: colour }); // only when changed: changing options redoes the chart's layout
      }
      if (fresh || from === null || line.redraw) { // redraw: earlier points changed (a new opening range blanks the old)
        series.setData(Array.from({ length: this.candles.length }, (_, i) => this.indicatorPoint(line, i)));
      } else {
        for (let i = Math.max(from, this.offset); i <= to; i++) series.update(this.indicatorPoint(line, i - this.offset));
      }
    }
  }

  /**
   * The Supreme Bars and Signal (supreme.js): candle colours and arrows rather than lines. Candles get their
   * colour in candlePoint, so the ones that changed are sent again; arrows are made for the window on screen
   * only (a 1-minute chart has thousands of crosses), and sent when they change.
   */
  drawSupremeCandles(lines, from, to) {
    const bars = lines.find((l) => l.pane === "barColour");
    const had = !!this.barColours;
    this.barColours = bars ? bars.values : null;
    if (bars || had) {
      if (from === null || !bars || !had) this.series.setData(Array.from({ length: this.candles.length }, (_, i) => this.candlePoint(i)));
      else for (let i = Math.max(from, this.offset); i <= to; i++) this.series.update(this.candlePoint(i - this.offset));
    }
    const signal = lines.find((l) => l.pane === "arrows");
    const arrows = signal ? signalArrows(signal.values, this.offset, this.offset + this.candles.length).map(({ index, up }) => ({
      time: this.full.time[index], above: !up, colour: up ? FPS_COLOURS.arrowUp : FPS_COLOURS.arrowDown, shape: up ? "arrowUp" : "arrowDown", text: "",
    })) : [];
    const key = arrows.length ? `${arrows.length}:${arrows[0].time}:${arrows[arrows.length - 1].time}:${arrows[arrows.length - 1].above}` : "";
    if (key !== this.arrowKey) { this.arrowKey = key; this.signalMarkers = arrows; this.showMarkers(); }
  }

  /** The indicators' values at candle i, for the legend: [{ id, label, value text, colour }]. */
  indicatorValues(i) {
    i += this.offset; // window candle -> every candle
    return this.indicatorLines.map((l) => ({
      id: l.id, label: l.label, colour: l.colour || INDICATOR_COLOURS[l.id],
      text: !Number.isFinite(l.values[i]) ? "–" : l.format ? l.format(l.values[i]) : l.pane === "rsi" ? l.values[i].toFixed(1)
        : l.id === "atr" || l.id === "adr" ? `${(l.values[i] / this.pipPoints).toFixed(1)} pips`
          : l.id === "fpsD" ? `${(l.values[i] / this.pipPoints).toFixed(2)} pips`
          : (l.values[i] / 10 ** this.digits).toFixed(this.digits),
    }));
  }

  /** Is the newest candle on screen? (Then the chart follows the replay.) */
  latestVisible() {
    const range = this.chart.timeScale().getVisibleLogicalRange();
    return !!range && !!this.candles && this.end === this.full.length && range.to >= this.candles.length - 1;
  }

  formatTime(utcSeconds) {
    return this.timeframe === "D1" ? formatDate(utcSeconds) : formatDateTime(utcSeconds);
  }

  /** Everything the legend needs for candle i of the current timeframe. */
  barInfo(i) {
    const c = this.candles;
    if (!c || i < 0 || i >= c.length) return null;
    const previousClose = i > 0 ? c.close[i - 1] : c.open[i];
    return {
      index: i + this.offset, // counted from the first candle, as the replay counts
      time: c.time[i],
      timeText: this.formatTime(c.time[i]),
      open: c.price(c.open[i]),
      high: c.price(c.high[i]),
      low: c.price(c.low[i]),
      close: c.price(c.close[i]),
      volume: c.volume[i],
      indicators: this.indicatorValues(i),
      change: c.price(c.close[i] - previousClose),
      changePercent: ((c.close[i] - previousClose) / previousClose) * 100,
      rising: c.close[i] >= c.open[i],
    };
  }

  handleCrosshair(param) {
    if (!this.candles || param.time === undefined) {
      this.onHover(this.barInfo(this.candles ? this.candles.length - 1 : -1)); // fall back to the latest candle
      if (this.mouseInside) this.onCrosshairTime(null);
      return;
    }
    this.onHover(this.barInfo(indexAtOrBefore(this.candles, fromChartTime(param.time))));
    if (this.mouseInside) this.onCrosshairTime(fromChartTime(param.time));
  }

  /**
   * Put the crosshair on the candle containing `utcSeconds` (the other chart is hovering that moment).
   * On a higher timeframe that is the candle the moment falls in; past the last candle, the last one.
   */
  showCrosshairAt(utcSeconds) {
    if (!this.candles || this.candles.length === 0 || this.mouseInside) return;
    const i = indexAtOrBefore(this.candles, utcSeconds);
    if (i < 0) { this.hideCrosshair(); return; }
    this.chart.setCrosshairPosition(this.candles.price(this.candles.close[i]), toChartTime(this.candles.time[i]), this.series);
    this.onHover(this.barInfo(i)); // the library sends no hover event for a crosshair placed by code
  }

  hideCrosshair() {
    if (this.mouseInside || !this.candles) return;
    this.chart.clearCrosshairPosition();
    this.onHover(this.barInfo(this.candles.length - 1)); // back to the newest candle, as when the mouse leaves
  }

  /** UTC time of the candle at the right edge of the screen (used to keep your place). */
  rightEdgeTime() {
    const range = this.chart.timeScale().getVisibleLogicalRange();
    if (!range || !this.candles || this.candles.length === 0) return null;
    const i = Math.max(0, Math.min(this.candles.length - 1, Math.floor(range.to) - RIGHT_GAP_BARS));
    return this.candles.time[i];
  }

  visibleBarCount() {
    const range = this.chart.timeScale().getVisibleLogicalRange();
    return range ? Math.max(20, Math.round(range.to - range.from)) : DEFAULT_VISIBLE_BARS;
  }

  /**
   * Show candles of a timeframe. keepTime (UTC seconds) puts that moment at the
   * right edge, so switching timeframe keeps you at the same place in history.
   */
  setCandles(timeframeId, candles, { keepTime = null, bars = null, preserveView = false } = {}) {
    const range = preserveView ? this.chart.timeScale().getVisibleLogicalRange() : null;
    const sameSet = preserveView && this.full === candles && this.offset < candles.length;
    const wasAtEnd = !this.full || this.end === this.full.length;
    this.timeframe = timeframeId;
    this.full = candles;
    const n = candles.length;
    if (sameSet) {
      this.end = wasAtEnd ? n : Math.min(this.end, n);
    } else { // the newest candles, or a window around the moment to keep on screen
      this.centreWindow(keepTime === null ? n - 1 : Math.max(0, indexAtOrBefore(candles, keepTime)));
    }
    this.showWindow(() => {
      if (range && sameSet) {
        this.chart.timeScale().setVisibleLogicalRange(range); // same candles stay under the same pixels
      } else {
        const last = keepTime === null ? this.candles.length - 1 : Math.max(0, indexAtOrBefore(this.candles, keepTime));
        this.showEndingAt(last, bars || DEFAULT_VISIBLE_BARS);
      }
    });
    this.onHover(this.barInfo(this.candles.length - 1));
  }

  setSessionsVisible(visible) {
    this.sessions.setEnabled(visible);
  }

  /** Redraw the session bands after the session settings changed. */
  refreshSessions() {
    this.sessions.setEnabled(this.sessions.enabled);
  }

  /** Put candle index `last` at the right edge with `bars` candles on screen. */
  showEndingAt(last, bars) {
    this.chart.timeScale().setVisibleLogicalRange({ from: last - bars + RIGHT_GAP_BARS, to: last + RIGHT_GAP_BARS });
  }

  /** Centre the chart on a moment in time (UTC seconds). */
  goTo(utcSeconds) {
    if (!this.candles) return null;
    const wanted = Math.max(0, indexAtOrBefore(this.full, utcSeconds));
    if (wanted < this.offset + EXTEND_AT || wanted >= this.end - EXTEND_AT) { // outside the window: move it there
      this.centreWindow(wanted);
      this.showWindow(() => {});
    }
    const i = wanted - this.offset;
    const bars = this.visibleBarCount();
    const half = Math.floor(bars / 2);
    this.chart.timeScale().setVisibleLogicalRange({ from: i - half, to: i + half });
    return this.candles.time[i];
  }

  /**
   * The zoom and scroll buttons at the bottom of the chart, as on TradingView: − and + zoom out and in
   * (keeping the right edge where it is), < and > scroll, and ↻ resets the view (the price scale back to
   * automatic, the usual zoom, the newest candle at the right). Holding a button repeats it. They show while
   * the mouse is over the chart, at the bottom of the candle pane (above RSI or ATR panels).
   */
  buildNav(container) {
    const nav = document.createElement("div");
    nav.className = "chart-nav";
    const button = (act, label, title) => `<button type="button" data-nav="${act}" title="${title}" aria-label="${title}">${label}</button>`;
    nav.innerHTML = `<span>${button("out", "&minus;", "Zoom out")}${button("in", "+", "Zoom in")}</span>` +
      `<span>${button("left", "&#8249;", "Scroll left")}${button("right", "&#8250;", "Scroll right")}</span>` +
      `<span>${button("reset", "&#8635;", "Reset the chart view")}</span>`;
    container.appendChild(nav);
    this.nav = nav;
    let timer = null;
    const stop = () => { clearTimeout(timer); clearInterval(timer); timer = null; };
    nav.addEventListener("mousedown", (event) => {
      const b = event.target.closest("button[data-nav]");
      if (!b || event.button !== 0) return;
      event.preventDefault(); // no text selection, no focus ring left behind
      stop();
      this.navigate(b.dataset.nav);
      if (b.dataset.nav !== "reset") timer = setTimeout(() => { timer = setInterval(() => this.navigate(b.dataset.nav), NAV_REPEAT_EVERY); }, NAV_REPEAT_AFTER);
    });
    window.addEventListener("mouseup", stop);
    nav.addEventListener("mouseleave", stop);
    container.addEventListener("mouseenter", () => this.placeNav());
  }

  /** Sit just above the bottom of the candle pane, so the buttons never cover an RSI or ATR panel. */
  placeNav() {
    const panes = this.chart.panes ? this.chart.panes() : [];
    const height = panes.length ? panes[0].getHeight() : null;
    this.nav.style.top = height ? `${Math.max(0, height - 44)}px` : "";
    this.nav.style.bottom = height ? "auto" : "";
  }

  /** One press of a navigation button: "in", "out", "left", "right" or "reset". */
  navigate(action) {
    if (!this.candles || this.candles.length === 0) return;
    const scale = this.chart.timeScale();
    const r = scale.getVisibleLogicalRange();
    if (action === "reset" || !r) {
      this.chart.priceScale("right").applyOptions({ autoScale: true }); // undo a dragged price scale
      if (this.end < this.full.length) { this.centreWindow(this.full.length - 1); this.showWindow(() => {}); }
      this.showEndingAt(this.candles.length - 1, DEFAULT_VISIBLE_BARS);
      return;
    }
    const width = r.to - r.from;
    if (action === "in" || action === "out") {
      const w = action === "in" ? Math.max(10, width / NAV_ZOOM) : width * NAV_ZOOM;
      scale.setVisibleLogicalRange({ from: r.to - w, to: r.to }); // the right edge stays put
      return;
    }
    const step = Math.max(1, Math.round(width * NAV_SCROLL)) * (action === "left" ? -1 : 1);
    let from = r.from + step, to = r.to + step;
    const newest = this.candles.length - 1 + RIGHT_GAP_BARS;
    if (step > 0 && this.end === this.full.length && to > newest) { to = Math.max(r.to, newest); from = to - width; } // not off into the future
    if (step < 0 && this.offset === 0 && from < -RIGHT_GAP_BARS) { from = Math.min(r.from, -RIGHT_GAP_BARS); to = from + width; } // nor before the first candle
    scale.setVisibleLogicalRange({ from, to }); // the window reaches further on its own when an edge comes near
  }

  goToLatest() {
    if (!this.candles) return;
    if (this.end < this.full.length) { // looking at older history: bring the window back to the newest candles
      this.centreWindow(this.full.length - 1);
      this.showWindow(() => {});
    }
    this.showEndingAt(this.candles.length - 1, this.visibleBarCount());
  }
}
