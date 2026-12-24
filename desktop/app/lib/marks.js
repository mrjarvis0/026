// What is drawn over the candles, as plain data: {zones, lines, tags}. lib/chart.js draws it. Pure.
import { fmtPrice, fmtUsd } from "./market.js";

const BUY = "#3ddc97", SELL = "#ff5c5c", INK = "#f4f4f2", AMB = "#ffb020", MIST = "#8a8d93";
const side = (up) => (up ? BUY : SELL);

// A009's marks point at its own finished candles by index; the chart wants times.
export function placeMarks(m, pair, tf, market = "spot") {
  if (!m || !m.candles || m.symbol !== pair.replace("/", "") || m.tf !== tf || (m.market || "spot") !== market) return null; // old marks are never drawn on a new coin, nor spot marks on its perpetual
  const t = (i) => m.candles[Math.max(0, i)][0];
  const zones = m.zones.filter((z) => z.state !== "filled").map((z) => ({ ...z, t: t(z.i - 2) })); // a gap starts two candles before it is known
  return {
    trend: m.trend, zones, filled: m.zones.length - zones.length, evidence: m.evidence,
    breakouts: m.breakouts.map((b) => ({ ...b, from: t(b.from), to: t(b.i) })),
    swings: m.swings.map((w) => ({ ...w, t: t(w.i) })),
    fib: m.fib ? { ...m.fib, t: t(m.fib.from_i) } : null,
    levels: (m.liquidity || []).map((v) => ({ ...v, t0: t(v.from), t1: v.at === null ? undefined : t(v.at) })), levelsNote: m.liquidity_note || null, count: m.candles.length,
  };
}

export const marksLayer = (p) => ({
  zones: p.zones.map((z) => ({ t: z.t, top: z.top, bottom: z.bottom, color: side(z.dir > 0), text: `${z.dir > 0 ? "▲" : "▼"} ${fmtPrice(z.bottom)}-${fmtPrice(z.top)} ${z.state}` })),
  lines: [...p.breakouts.map((b) => ({ t0: b.from, t1: b.to, price: b.level, color: INK, text: "BO" })),
    ...(p.fib ? [["fib 50", p.fib.r50], ["fib 61.8", p.fib.r618]].map(([text, price]) => ({ t0: p.fib.t, price, color: AMB, dash: true, text })) : [])],
  tags: p.swings.map((s) => ({ t: s.t, price: s.price, text: s.label, above: s.kind === "H", color: INK })),
});

// Liquidity (docs/rules/02-liquidity.md): [name while untouched, name once swept].
const LEVEL = { EQH: ["Equal highs", "equal highs"], EQL: ["Equal lows", "equal lows"], PDH: ["Yesterday high", "day high"], PDL: ["Yesterday low", "day low"], PWH: ["Last week high", "week high"], PWL: ["Last week low", "week low"],
  BSL: ["Swing high", "swing high"], SSL: ["Swing low", "swing low"] };
const RANK = ["PWH", "PWL", "PDH", "PDL", "EQH", "EQL", "BSL", "SSL"], single = (v) => v.name === "BSL" || v.name === "SSL";
// One close can sweep several levels: one event, named after the strongest, newest first.
const sweepsOf = (levels) => [...new Map(levels.filter((v) => v.state === "swept").sort((a, b) => RANK.indexOf(b.name) - RANK.indexOf(a.name)).map((v) => [v.at + " " + v.dir, v])).values()].sort((a, b) => b.at - a.at);

export function levelsLayer(levels) {
  const open = levels.filter((v) => v.state !== "swept"), swept = sweepsOf(levels), named = new Map();
  for (const v of open.filter((v) => !single(v))) named.set(v.price, [...(named.get(v.price) || []), v]); // yesterday's low is often one of two equal lows
  const drawn = [...swept.filter((v) => !single(v)).slice(0, 6), ...swept.filter(single).slice(0, 3)], arrow = (v) => (v.dir > 0 ? "▲" : "▼");
  return { tags: drawn.map((v) => ({ t: v.t1, price: v.extreme, text: `${arrow(v)} ${LEVEL[v.name][1]}`, above: v.dir < 0, color: side(v.dir > 0), far: true })), lines: [
    ...[...named.values()].map((vs) => ({ t0: Math.min(...vs.map((v) => v.t0)), t1: undefined, price: vs[0].price, color: INK, dash: true, text: vs.map((v) => LEVEL[v.name][0] + (v.touches > 2 ? ` x${v.touches}` : "")).join(" + ") })),
    ...open.filter(single).map((v) => ({ t0: v.t0, t1: undefined, price: v.price, color: MIST, dash: true, faint: true, text: "" })),
    ...drawn.map((v) => ({ t0: v.t0, t1: v.t1, price: v.price, color: side(v.dir > 0), dash: true, faint: true, text: "" }))] };
}

// The line of words above the chart (A009 liquidity). count: candles in the picture.
export function levelsNote(levels, count) {
  const alive = (kind) => levels.filter((v) => v.state === "alive" && v.kind === kind).length, [s] = sweepsOf(levels), now = levels.find((v) => v.state === "testing");
  return { above: alive("H"), below: alive("L"), last: s ? { name: LEVEL[s.name][1], dir: s.dir, ago: count - 1 - s.at } : null, testing: now ? LEVEL[now.name][0] : null };
}

// T01's paper trades of this coin: open ones as entry, stop and target lines, closed ones as an arrow in and the result out.
export function tradesLayer(open, closed, barMs) {
  const at = (iso) => Math.floor(Date.parse(iso) / barMs) * barMs, base = (s) => s.split("/")[0];
  const arrow = (t, long, price) => ({ t, price, text: long ? "▲" : "▼", above: !long, color: AMB });
  return {
    lines: open.flatMap((p) => [
      { price: p.entry, color: INK, dash: true, axis: true, text: `Bot ${p.long ? "long" : "short"} entry, ${+p.qty.toPrecision(3)} ${base(p.symbol)}` },
      ...(p.stop ? [{ price: p.stop, color: SELL, dash: true, axis: true, text: "Stop" }] : []), ...(p.target ? [{ price: p.target, color: BUY, dash: true, axis: true, text: "Target" }] : [])]),
    tags: [...open.map((p) => arrow(at(p.openedAt), p.long, p.entry)), ...closed.slice(0, 30).flatMap((c) => [arrow(at(c.opened_at), c.side === "buy", c.entry_price),
      { t: at(c.closed_at), price: c.exit_price, text: `${c.pnl > 0 ? "+" : ""}${(c.pnl || 0).toFixed(3)}`, above: c.side === "buy", color: side(c.pnl > 0) }])],
  };
}

// The operator's own plan while he is typing it.
export const planLayer = (f) => ({ lines: [["Your entry", f.entry, INK], ["Your stop", f.stop, SELL], ["Your target", f.target, BUY]].filter(([, p]) => Number(p) > 0).map(([text, p, color]) => ({ price: Number(p), color, axis: true, text })) });

// The alerts that are still waiting for this price.
export const alertsLayer = (alerts) => ({ lines: alerts.map((a) => ({ price: a.price, color: "#ffb020", dash: true, text: "Alert" })) });

// The biggest resting orders now. They can be cancelled at any moment, so they are not support or resistance.
export const wallsLayer = (depth) => ({ lines: depth.filter((d) => d.price > 0).map((d) => ({ price: d.price, color: d.side === "ask" ? SELL : BUY, dash: true, faint: true, text: `${d.side === "ask" ? "Sell" : "Buy"} wall ${fmtUsd(d.usd)}` })) });

// Where to write labels so they stay `gap` pixels apart and clear of the live price at y0: pushed up above it, down below it.
// h: the height there is. When not all fit, trade lines (axis) are written and the others give way.
export function around(labels, y0, gap, h = Infinity) {
  const lay = (part, dir) => {
    let prev = y0;
    const out = part.sort((a, b) => dir * (a.y - b.y)).map((l) => ({ ...l, at: (prev = dir > 0 ? Math.max(l.y, prev + gap) : Math.min(l.y, prev - gap)) }));
    const off = out.some((l) => l.at < gap / 2 || l.at > h - gap / 2), least = part.findLastIndex((l) => !l.axis);
    return off && least >= 0 ? lay(part.filter((_, i) => i !== least), dir) : out;
  };
  return [...lay(labels.filter((l) => l.y < y0), -1), ...lay(labels.filter((l) => l.y >= y0), 1)];
}
