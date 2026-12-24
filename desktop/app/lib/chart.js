// The Market chart: KLineChart (vendor/, Apache-2.0) fed by our own candles and live stream. It never talks to the network itself.
import "../vendor/klinecharts.min.js";
import { html, useState, useEffect, useRef } from "../vendor/htm-preact.js";
import { Loading, ErrorBox } from "./states.js";
import { decimalsOf, fixed, fmtCount, ticked } from "./market.js";
import { macd } from "./indicators.js";
import { keyOf, onPic } from "./stream.js";
import { around } from "./marks.js";
import { getPref, setPref } from "./prefs.js";
import { ageText } from "./age.js";

const K = globalThis.klinecharts;
const PERIOD = { "15m": { type: "minute", span: 15 }, "1h": { type: "hour", span: 1 }, "4h": { type: "hour", span: 4 }, "1d": { type: "day", span: 1 } };
export const BAR_MS = { "15m": 9e5, "1h": 36e5, "4h": 144e5, "1d": 864e5 };
const INK = "#f4f4f2", MIST = "#8a8d93", BUY = "#3ddc97", SELL = "#ff5c5c", FONT = "Bahnschrift, 'Segoe UI', sans-serif";
const RETRY = 30000;

// On the chart's own numbers: MACD's histogram is doubled inside KLineChart, so ours replaces the calculation.
export const INDICATORS = {
  VOL: { title: "Volume", make: { name: "VOL", calcParams: [], createTooltipDataSource: () => ({ name: "", calcParamsText: "", features: [], legends: [] }) }, height: 64 },
  EMA: { title: "EMA 20, 50, 200", make: { name: "EMA", paneId: "candle_pane", calcParams: [20, 50, 200] } },
  BOLL: { title: "Bollinger bands 20, 2", make: { name: "BOLL", paneId: "candle_pane", calcParams: [20, 2] } },
  RSI: { title: "RSI 14", make: { name: "RSI", calcParams: [14] }, height: 66 },
  MACD: { title: "MACD 12, 26, 9", make: { name: "MACD", calcParams: [12, 26, 9], calc: (bars, ind) => macd(bars.map((b) => b.close), ind.calcParams).map((m) => ({ dif: m.macd, dea: m.signal, macd: m.hist })) }, height: 72 },
};
export const TOOLS = { segment: "Trend line", rayLine: "Ray", horizontalStraightLine: "Horizontal line", parallelStraightLine: "Parallel lines", fibonacciLine: "Fibonacci levels", brush: "Brush" };

const liveY = (chart, yAxis) => { const l = chart.getDataList(); return l.length ? yAxis.convertToPixel(l[l.length - 1].close) : 0; };
const label = (color, more = {}) => ({ style: "fill", color, size: 11, family: FONT, weight: "normal", backgroundColor: "transparent", borderSize: 0, paddingLeft: 0, paddingRight: 0, paddingTop: 0, paddingBottom: 0, ...more });
const OVER = { backgroundColor: "#000000b3", paddingLeft: 3, paddingRight: 3, paddingTop: 1, paddingBottom: 1 }; // readable on top of candles
K.registerOverlay({
  name: "paint", totalStep: 2, needDefaultPointFigure: false, needDefaultXAxisFigure: false, needDefaultYAxisFigure: false,
  createPointFigures({ chart, overlay, bounding: b, xAxis, yAxis }) {
    const { zones = [], lines = [], tags = [] } = overlay.extendData, x = (t) => xAxis.convertTimestampToPixel(t), y = (p) => yAxis.convertToPixel(p), out = [], left = [], right = [];
    const add = (type, attrs, styles) => out.push({ type, attrs, styles, ignoreEvent: true });
    for (const z of zones) {
      const x0 = Math.max(0, x(z.t)), top = y(z.top), h = Math.max(2, y(z.bottom) - top);
      add("rect", { x: x0, y: top, width: Math.max(0, b.width - x0), height: h }, { style: "stroke_fill", color: z.color + "26", borderColor: z.color + "80", borderSize: 1 });
      if (top + h / 2 > 0 && top + h / 2 < b.height) right.push({ y: top + h / 2, text: z.text, color: z.color });
    }
    for (const l of lines) {
      const x0 = l.t0 ? Math.max(0, x(l.t0)) : 0, x1 = l.t1 ? x(l.t1) : b.width, yy = y(l.price);
      if (x1 < 0) continue;
      add("line", { coordinates: [{ x: x0, y: yy }, { x: x1, y: yy }] }, { style: l.dash ? "dashed" : "solid", dashedValue: [5, 4], color: l.faint ? l.color + "99" : l.color, size: 1 });
      if (l.t1 && l.text) add("text", { x: x1 + 3, y: yy, text: l.text, align: "left", baseline: "middle" }, label(l.color)); else if (!l.t1 && l.text && yy > 0 && yy < b.height) (l.t0 ? right : left).push({ y: yy, text: l.text, color: l.color, axis: l.axis });
    }
    // A sweep's name stays inside the picture when its wick is at the very top or bottom of it.
    const tagY = (g, at) => (!g.far ? at + (g.above ? -5 : 5) : at < 0 || at > b.height ? at : g.above ? Math.max(16, at - 18) : Math.min(b.height - 16, at + 18));
    const taken = []; // sweeps come strongest and newest first: where two names would cover each other, the first one is written
    for (const g of tags.map((g) => ({ ...g, x: x(g.t), y: tagY(g, y(g.price)) })).filter((g) => !g.far || (!taken.some((k) => Math.abs(k.x - g.x) < 68 && Math.abs(k.y - g.y) < 14) && taken.push(g)))) add("text", { x: g.x, y: g.y, text: g.text, align: "center", baseline: g.above ? "bottom" : "top" }, label(g.color, g.far ? OVER : /\d/.test(g.text) ? { ...OVER, weight: "600" } : {}));
    // The first 64 px on the left hold the candle and EMA read-outs: a label up there goes to the right of them.
    const written = (at, align) => (g) => add("text", { x: align === "left" && g.at < 64 && b.width > 560 ? 425 : at, y: g.at, text: g.text, align, baseline: "middle" }, label(g.color, OVER));
    around(left, liveY(chart, yAxis), 15, b.height).forEach(written(4, "left"));
    around(right, liveY(chart, yAxis), 14, b.height).forEach(written(b.width - 4, "right"));
    return out;
  },
  createYAxisFigures({ chart, overlay, bounding: b, yAxis }) {
    const d = chart.getSymbol().pricePrecision;
    return around((overlay.extendData.lines || []).filter((l) => l.axis).map((l) => ({ ...l, y: yAxis.convertToPixel(l.price) })).filter((l) => l.y > 0 && l.y < b.height), liveY(chart, yAxis), 19, b.height)
      .map((l) => ({ type: "text", ignoreEvent: true, attrs: { x: 2, y: l.at, text: fixed(l.price, d), align: "left", baseline: "middle" }, styles: label(l.color, { style: "stroke_fill", backgroundColor: "#000000", borderColor: l.color, borderSize: 1, borderRadius: 3, paddingLeft: 4, paddingRight: 4, paddingTop: 2, paddingBottom: 2 }) }));
  },
});

const text = (color, size = 11) => ({ color, size, family: FONT, weight: "normal" });
const STYLES = {
  grid: { horizontal: { color: "rgba(255,255,255,.06)", style: "solid" }, vertical: { show: false } },
  candle: {
    bar: { upColor: BUY, downColor: SELL, noChangeColor: MIST, upBorderColor: BUY, downBorderColor: SELL, noChangeBorderColor: MIST, upWickColor: BUY, downWickColor: SELL, noChangeWickColor: MIST },
    priceMark: { high: text(MIST), low: text(MIST), last: { line: { color: "rgba(244,244,242,.7)", style: "dashed", dashedValue: [2, 3] }, text: { ...text("#000000"), weight: "600", backgroundColor: INK, borderRadius: 3 } } },
    tooltip: { showRule: "always", title: { ...text(INK, 12), template: "{ticker} · {period}" }, legend: { ...text(INK, 12), template: legend } },
  },
  indicator: {
    bars: [{ upColor: BUY + "66", downColor: SELL + "66", noChangeColor: MIST + "66" }], lines: [INK, "#ffb020", MIST].map((color) => ({ color, size: 1, style: "solid" })),
    lastValueMark: { show: false }, tooltip: { title: text(MIST), legend: text(MIST) },
  },
  xAxis: { axisLine: { color: "rgba(255,255,255,.11)" }, tickLine: { show: false }, tickText: text(MIST) }, yAxis: { axisLine: { show: false }, tickLine: { show: false }, tickText: text(MIST) },
  separator: { color: "rgba(255,255,255,.11)" },
  crosshair: { horizontal: { line: { color: MIST }, text: { ...text("#000000"), backgroundColor: MIST, borderColor: MIST } }, vertical: { line: { color: MIST }, text: { ...text("#000000"), backgroundColor: MIST, borderColor: MIST } } },
  overlay: { line: { color: "#ffb020", size: 1 }, point: { color: "#ffb020", borderColor: "#ffb02059", activeColor: "#ffb020", activeBorderColor: "#ffb02059" }, polygon: { color: "#ffb02026", borderColor: "#ffb020" }, text: { color: "#000000", backgroundColor: "#ffb020", family: FONT } },
};
let digits = 2;
function legend({ prev, current: c }) {
  if (!c) return [];
  const color = c.close >= c.open ? BUY : SELL, v = (title, n) => ({ title: { text: title, color: MIST }, value: { text: fixed(n, digits), color } });
  const move = prev ? ((c.close - prev.close) / prev.close) * 100 : null;
  return [v("O ", c.open), v("H ", c.high), v("L ", c.low), v("C ", c.close), ...(move === null ? [] : [{ title: { text: "", color }, value: { text: `${move >= 0 ? "+" : ""}${move.toFixed(2)}%`, color } }]), { title: { text: "Vol ", color: MIST }, value: { text: fmtCount(c.volume || 0), color: MIST } }];
}

const bar = ([timestamp, open, high, low, close, volume]) => ({ timestamp, open, high, low, close, volume });

// One chart for one coin and timeframe. say(state) reports loading, ok or error; everything else is drawn.
function makeChart(dom, { pair, market, tf, say, onDrawn }) {
  let chart = null, dead = false, push = null, live = false, dropped = false, shown = "", busy = false, notBefore = 0, retry = null, want = { inds: [], layer: {} }, drawing = null;
  const drawKey = "market.draw." + pair;
  const ask = (before) => window.api.klines(pair, tf, market, before).catch((e) => ({ ok: false, error: e.message }));
  const report = (d) => say({ state: "ok", saved: d.stale ? d.fetchedAt : null, error: d.error });

  async function first() {
    const r = await ask(null);
    if (dead) return;
    if (!r.ok) { say({ state: "error", error: r.error }); retry = setTimeout(first, RETRY); return; }
    const rows = r.data.candles;
    digits = decimalsOf(rows.flatMap((c) => c.slice(1, 5)));
    chart = K.init(dom, { timezone: "Etc/UTC", locale: "en-US", styles: STYLES, hotkey: { enabled: false }, decimalFold: { threshold: 99 } }); // the chart must not take keys while something is typed
    chart.setSymbol({ ticker: pair, pricePrecision: digits, volumePrecision: 2 });
    chart.setPeriod(PERIOD[tf]);
    chart.setBarSpace(7);
    chart.setOffsetRightDistance(60);
    chart.setDataLoader({
      getBars: async ({ type, timestamp, callback }) => {
        if (type === "init") return callback(rows.map(bar), { forward: true, backward: false });
        if (type !== "forward") return callback([], false);
        const old = await ask(timestamp); // scrolled to the left edge: the page of candles before it
        if (!dead) callback(old.ok ? old.data.candles.map(bar) : [], { forward: old.ok && old.data.candles.length > 0, backward: false });
      },
      subscribeBar: ({ callback }) => { push = callback; }, unsubscribeBar: () => { push = null; },
    });
    chart.overrideYAxis({ paneId: "candle_pane", createRange: ({ defaultRange: r0 }) => widen(r0) });
    say({ state: "ok" }); report(r.data); apply();
    const saved = await getPref(drawKey, []);
    if (!dead) saved.forEach((o) => chart.createOverlay({ ...o, ...drawEvents }));
  }

  // Entry, stop and target stay in view when they are near the candles; a far one, or old candles on screen, must not flatten the picture.
  function widen(r) {
    if (chart.getVisibleRange().to < chart.getDataList().length) return r;
    const ps = (want.layer.lines || []).filter((l) => l.axis).map((l) => l.price).filter((p) => p > r.from - r.range && p < r.to + r.range);
    const from = Math.min(r.from, ...ps.map((p) => p - r.range * 0.03)), to = Math.max(r.to, ...ps.map((p) => p + r.range * 0.03)), range = to - from;
    return { from, to, range, realFrom: from, realTo: to, realRange: range, displayFrom: from, displayTo: to, displayRange: range };
  }

  const newest = () => { const l = chart ? chart.getDataList() : []; return l.length ? l[l.length - 1].timestamp : 0; };
  // Candles again: every 30 s without live candles (Yahoo streams a price only), and after a gap (sleep, lost line), so no candle is missing.
  async function refresh() {
    if (!chart || busy || Date.now() < notBefore) return;
    busy = true;
    const r = await ask(null);
    busy = false; notBefore = Date.now() + 5000;
    if (dead) return;
    if (!r.ok) return;
    report(r.data);
    if (!r.data.stale) { dropped = false; const from = newest(); r.data.candles.filter((c) => c[0] >= from).forEach((c) => push && push(bar(c))); }
  }
  const off = onPic(keyOf(market, pair, tf), (m) => {
    if (live && !m.live) dropped = true;
    live = m.live;
    if (!chart || !(m.candle || m.tick)) return;
    const l = chart.getDataList(), candle = m.candle || ticked(l[l.length - 1], m.tick, BAR_MS[tf]);
    if ((live && dropped) || !candle || candle[0] - newest() > BAR_MS[tf]) return void refresh();
    const now = String(candle);
    if (now !== shown && push) { shown = now; push(bar(candle)); }
  });
  const timer = setInterval(() => { if (!live || market === "stock" || market === "fx") refresh(); }, RETRY);

  function apply() {
    const have = chart.getIndicators().map((i) => i.name);
    have.filter((n) => !want.inds.includes(n)).forEach((name) => chart.removeIndicator({ name }));
    for (const n of want.inds) if (!have.includes(n) && INDICATORS[n]) {
      const { make, height } = INDICATORS[n], id = "pane_" + n;
      chart.createIndicator({ ...make, ...(n === "MACD" ? { precision: Math.min(10, digits + 1) } : {}), ...(height ? { paneId: id } : {}) }, true);
      if (height) chart.setPaneOptions({ id, height, minHeight: 40 });
    }
    chart.removeOverlay({ groupId: "paint" });
    chart.createOverlay({ name: "paint", groupId: "paint", lock: true, points: [{ value: 0 }], extendData: want.layer });
    chart.overrideYAxis({ paneId: "candle_pane" }); // makes it work out the price range again
  }

  // Drawings are the operator's own: kept per coin, on every timeframe.
  const save = () => setTimeout(() => { if (!dead && chart) setPref(drawKey, chart.getOverlays({ groupId: "draw" }).filter((o) => o.id !== drawing).map((o) => ({ name: o.name, groupId: "draw", points: o.points.map(({ timestamp, value }) => ({ timestamp, value })) }))); });
  const drawEvents = { onDrawEnd: () => { drawing = null; onDrawn(); save(); }, onPressedMoveEnd: save, onRemoved: save };
  const cancel = () => { if (drawing && chart) { const id = drawing; drawing = null; chart.removeOverlay({ id }); } };

  first();
  return {
    set(p) { want = { ...want, ...p }; if (chart) apply(); },
    draw(name) { cancel(); if (chart && name) drawing = chart.createOverlay({ name, groupId: "draw", ...drawEvents }); },
    clear() { drawing = null; if (chart) { chart.removeOverlay({ groupId: "draw" }); save(); } },
    toNow() { if (chart) chart.scrollToRealTime(200); },
    resize() { if (chart) chart.resize(); },
    retry() { clearTimeout(retry); say({ state: "loading" }); first(); },
    dispose() { dead = true; off(); clearInterval(timer); clearTimeout(retry); if (chart) K.dispose(dom); },
  };
}

// tool: the drawing tool in hand (or null). handle.current gets { clear, toNow } for the toolbar.
export function KChart({ pair, market, tf, inds, layer, tool, onTool, handle, onSpot }) {
  const box = useRef(null), c = useRef(null), [s, say] = useState({ state: "loading" });
  useEffect(() => {
    say({ state: "loading" });
    const me = c.current = makeChart(box.current, { pair, market, tf, say, onDrawn: () => onTool(null) });
    if (handle) handle.current = me;
    const ro = new ResizeObserver(() => me.resize());
    ro.observe(box.current);
    return () => { ro.disconnect(); me.dispose(); c.current = null; };
  }, [pair, market, tf]);
  useEffect(() => { c.current.set({ inds, layer }); }, [pair, market, tf, JSON.stringify([inds, layer])]);
  useEffect(() => {
    c.current.draw(tool);
    if (!tool) return;
    const esc = (e) => { if (e.key === "Escape") onTool(null); };
    addEventListener("keydown", esc);
    return () => removeEventListener("keydown", esc);
  }, [tool]);
  return html`<div class="t-canvas"><div ref=${box} class="t-kline" role="img" aria-label=${`${pair} ${tf} candles`}></div>
    ${s.state === "loading" ? html`<div class="t-over"><${Loading} /></div>` : ""}
    ${s.state === "error" ? html`<div class="t-over"><${ErrorBox} what=${`No candles for ${pair}.`} source=${market === "stock" || market === "fx" ? "Yahoo Finance (free, unofficial)" : `Binance public ${market === "perp" ? "futures" : "spot"} candles`} next=${s.error + ". It tries again every 30 s."} />
      <div class="t-go"><button class="t-btn" onClick=${() => c.current.retry()}>Try now</button>${market === "perp" ? html`<button class="t-btn" onClick=${onSpot}>Show the spot chart</button>` : ""}</div></div>` : ""}
    ${s.state === "ok" && s.saved ? html`<div class="t-saved amber">Saved candles from ${ageText(Date.now() - s.saved)} ago: ${s.error}</div>` : ""}
    ${tool ? html`<div class="t-saved amber" role="status">Drawing: ${TOOLS[tool]}. Click on the chart; Esc stops.</div>` : ""}</div>`;
}
