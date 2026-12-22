import { test } from "node:test";
import assert from "node:assert/strict";
import { placeMarks, spread } from "../lib/marks.js";

const c = (t) => [t, 10, 11, 9, 10, 1];
const chart = [100, 200, 300, 400, 500].map(c); // the newest candle (500) is still forming
const marks = {
  symbol: "ETHUSDT", tf: "1h", trend: "up",
  candles: [0, 100, 200, 300, 400].map(c), // finished candles only; the first is older than the chart
  zones: [{ i: 4, state: "open" }, { i: 3, state: "filled" }, { i: 1, state: "half" }],
  breakouts: [{ i: 3, from: 1, level: 11, dir: 1 }, { i: 0, from: 0, level: 9, dir: -1 }],
  swings: [{ i: 0, label: "H" }, { i: 2, label: "HL" }],
  fib: { from_i: 2, r50: 10, r618: 9.5 },
};

test("marks are placed by candle time, filled gaps are hidden and counted", () => {
  const p = placeMarks(marks, chart, "ETH/USDT", "1h");
  assert.deepEqual(p.zones.map((z) => z.at), [1, 0]); // a gap starts two candles before it is known; older than the chart means the left edge
  assert.equal(p.filled, 1);
  assert.deepEqual(p.breakouts.map((b) => [b.from, b.to]), [[0, 2]]);
  assert.deepEqual(p.swings.map((w) => [w.label, w.at]), [["HL", 1]]);
  assert.equal(p.fib.at, 1);
  assert.equal(p.trend, "up");
});

test("marks of another coin or timeframe are never drawn", () => {
  assert.equal(placeMarks(marks, chart, "BTC/USDT", "1h"), null);
  assert.equal(placeMarks(marks, chart, "ETH/USDT", "4h"), null);
  assert.equal(placeMarks(null, chart, "ETH/USDT", "1h"), null);
});

test("labels are pushed apart, in price order", () => {
  assert.deepEqual(spread([{ y: 50, t: "b" }, { y: 48, t: "a" }, { y: 100, t: "c" }], 13).map((l) => [l.t, l.at]), [["a", 48], ["b", 61], ["c", 100]]);
});
