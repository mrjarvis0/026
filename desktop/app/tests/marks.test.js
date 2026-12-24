import { test } from "node:test";
import assert from "node:assert/strict";
import { placeMarks, marksLayer, levelsLayer, levelsNote, tradesLayer, planLayer, wallsLayer, around } from "../lib/marks.js";

const marks = {
  symbol: "ETHUSDT", tf: "1h", trend: "up",
  candles: [0, 100, 200, 300, 400].map((t) => [t, 10, 11, 9, 10, 1]),
  zones: [{ i: 4, state: "open", dir: 1, top: 11, bottom: 10 }, { i: 3, state: "filled" }, { i: 1, state: "half", dir: -1, top: 9, bottom: 8 }],
  breakouts: [{ i: 3, from: 1, level: 11, dir: 1 }],
  swings: [{ i: 2, label: "HL", kind: "L", price: 9 }],
  fib: { from_i: 2, r50: 10, r618: 9.5 },
};

test("marks get the time of their candle; filled gaps are hidden and counted", () => {
  const p = placeMarks(marks, "ETH/USDT", "1h");
  assert.deepEqual(p.zones.map((z) => z.t), [200, 0]); // a gap starts two candles before it is known, never before the first one
  assert.equal(p.filled, 1);
  const l = marksLayer(p);
  assert.deepEqual(l.lines.map((x) => [x.t0, x.t1, x.text]), [[100, 300, "BO"], [200, undefined, "fib 50"], [200, undefined, "fib 61.8"]]);
  assert.deepEqual(l.tags.map((x) => [x.t, x.text, x.above]), [[200, "HL", false]]);
  assert.ok(l.lines.every((x) => !x.axis)); // marks never stretch the price axis
});

test("marks of another coin or timeframe are never drawn", () => {
  assert.equal(placeMarks(marks, "BTC/USDT", "1h"), null);
  assert.equal(placeMarks(marks, "ETH/USDT", "4h"), null);
  assert.equal(placeMarks(null, "ETH/USDT", "1h"), null);
});

test("spot marks are never drawn on the perpetual, nor the other way round", () => {
  assert.equal(placeMarks(marks, "ETH/USDT", "1h", "perp"), null);
  assert.equal(placeMarks({ ...marks, market: "perp" }, "ETH/USDT", "1h"), null);
  assert.equal(placeMarks({ ...marks, market: "perp" }, "ETH/USDT", "1h", "perp").trend, "up");
  assert.equal(placeMarks({ ...marks, market: "spot" }, "ETH/USDT", "1h", "spot").trend, "up");
});

test("the bot's trades: three lines for an open one, an arrow in and the result out for a closed one, on their candle", () => {
  const open = [{ symbol: "SOL/USDT", long: false, qty: 0.12345, entry: 60, stop: 61, target: 58, openedAt: "2026-12-23T07:45:14+00:00" }];
  const closed = [{ side: "buy", entry_price: 50, exit_price: 49, pnl: -0.2, opened_at: "2026-12-23T01:10:00+00:00", closed_at: "2026-12-23T02:59:00+00:00" }];
  const l = tradesLayer(open, closed, 36e5);
  assert.deepEqual(l.lines.map((x) => [x.price, x.text]), [[60, "Bot short entry, 0.123 SOL"], [61, "Stop"], [58, "Target"]]);
  assert.deepEqual(l.tags.map((x) => [new Date(x.t).toISOString().slice(11, 16), x.text]), [["07:00", "▼"], ["01:00", "▲"], ["02:00", "-0.200"]]);
});

test("a half-typed plan draws only the prices that are numbers", () => {
  assert.deepEqual(planLayer({ entry: "60", stop: "", target: "6x" }).lines.map((l) => [l.price, l.text]), [[60, "Your entry"]]);
  assert.deepEqual(wallsLayer([{ side: "ask", price: 61, usd: 5e5 }, { side: "bid", price: 0, usd: 1 }]).lines.map((l) => l.text), ["Sell wall $500K"]);
});

test("labels keep apart from each other and from the live price", () => {
  const at = Object.fromEntries(around([{ y: 98, t: "a" }, { y: 95, t: "b" }, { y: 101, t: "c" }, { y: 104, t: "d" }, { y: 300, t: "e" }], 100, 15).map((l) => [l.t, l.at]));
  assert.deepEqual(at, { a: 85, b: 70, c: 115, d: 130, e: 300 });
});

test("when the pane is too low for every label, the trade lines keep theirs", () => {
  const out = around([{ y: 101, t: "wall" }, { y: 110, t: "entry", axis: true }, { y: 112, t: "wall2" }, { y: 118, t: "stop", axis: true }], 100, 15, 140);
  assert.deepEqual(out.map((l) => [l.t, l.at]), [["entry", 115], ["stop", 130]]);
});

const level = (name, price, more = {}) => ({ name, kind: /H$|^B/.test(name) ? "H" : "L", price, from: 1, touches: 1, state: "alive", at: null, dir: /H$|^B/.test(name) ? -1 : 1, ...more });
const placed = (...liquidity) => placeMarks({ ...marks, liquidity }, "ETH/USDT", "1h").levels;

test("untouched levels run to the right edge in plain words; a single swing is a faint line without a label", () => {
  const { lines } = levelsLayer(placed(level("EQH", 12, { touches: 3 }), level("PDL", 8), level("EQL", 8, { touches: 2 }), level("BSL", 11)));
  assert.deepEqual(lines.map((l) => [l.t0, l.t1, l.price, l.text]), [[100, undefined, 12, "Equal highs x3"], [100, undefined, 8, "Yesterday low + Equal lows"], [100, undefined, 11, ""]]);
  assert.ok(lines[2].faint && !lines[0].faint && lines.every((l) => !l.axis)); // levels never stretch the price axis
});

test("a sweep ends its line at the candle that closed back; its label sits beyond the wick and says which way it points", () => {
  const swept = (name, at, extreme) => level(name, 9, { state: "swept", at, extreme });
  const { lines, tags } = levelsLayer(placed(swept("PDL", 3, 8.5), swept("SSL", 3, 8.5), swept("PWH", 4, 9.4)));
  assert.deepEqual(lines.map((l) => [l.t1, l.text]), [[400, ""], [300, ""]]); // two levels swept by one close are one mark, named after the stronger
  assert.deepEqual(tags.map((g) => [g.t, g.price, g.text, g.above]), [[400, 9.4, "\u25bc week high", true], [300, 8.5, "\u25b2 day low", false]]);
  assert.notEqual(lines[0].color, lines[1].color);
});

test("only the newest sweeps are drawn: six of strong levels, three of single swings", () => {
  const many = (name) => [0, 1, 2, 3, 4].flatMap((at) => [1, -1].map((dir) => level(name, 9, { state: "swept", at, dir })));
  assert.equal(levelsLayer(placed(...many("PDL"))).lines.length, 6);
  const few = levelsLayer(placed(...many("SSL"))).lines;
  assert.equal(few.length, 3);
  assert.equal(few[0].t1, 400);
});

test("the note counts untouched levels and names the last sweep", () => {
  assert.deepEqual(levelsNote(placed(level("EQH", 12), level("BSL", 11), level("PDL", 8), level("PWL", 9, { state: "swept", at: 2 })), 5), { above: 2, below: 1, last: { name: "week low", dir: 1, ago: 2 }, testing: null });
  assert.deepEqual(levelsNote(placed(level("PDH", 10, { state: "testing", at: 4 })), 5), { above: 0, below: 0, last: null, testing: "Yesterday high" });
  assert.deepEqual(placeMarks(marks, "ETH/USDT", "1h").levels, []); // an older answer without levels is not a crash
});
