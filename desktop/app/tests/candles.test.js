import { test } from "node:test";
import assert from "node:assert/strict";
import { layout, niceTicks } from "../lib/candles.js";

const C = (o, h, l, c, v) => [0, o, h, l, c, v];
const cs = [C(10, 12, 9, 11, 100), C(11, 11.5, 8, 9, 300), C(9, 9, 9, 9, 0)]; // up, down, flat with no volume
const L = layout(cs, { w: 300, h: 200, volH: 40 });

test("one bar per candle, left to right, colour by close vs open", () => {
  assert.equal(L.bars.length, 3);
  assert.ok(L.bars[0].x < L.bars[1].x && L.bars[1].x < L.bars[2].x);
  assert.deepEqual(L.bars.map((b) => b.up), [true, false, true]);
});

test("higher price is higher on the screen (smaller y); wick spans high to low", () => {
  assert.ok(L.y(12) < L.y(9));
  assert.equal(L.bars[0].wickTop, L.y(12));
  assert.equal(L.bars[0].wickBot, L.y(9));
  assert.ok(L.y(12) >= 0 && L.y(8) <= 200 - 40);
});

test("a flat candle still gets a visible body; volume bars scale to the biggest and zero stays zero", () => {
  assert.ok(L.bars[2].bodyH >= 1);
  assert.equal(L.bars[1].volH, 40 - 4); // biggest volume fills the strip minus the gap
  assert.equal(L.bars[2].volH, 0);
  assert.ok(Math.abs(L.bars[0].volH - (36 / 3)) < 1e-9);
});

test("niceTicks gives round steps (1, 2 or 5 times a power of ten) inside the range", () => {
  assert.deepEqual(niceTicks(1300, 1500, 5), [1300, 1350, 1400, 1450, 1500]);
  assert.deepEqual(niceTicks(0.7461, 0.7907, 5), [0.75, 0.76, 0.77, 0.78, 0.79]);
  assert.deepEqual(niceTicks(5, 5, 5), [5]);
});

test("extra prices (resting orders) are placed only when inside the drawn range", () => {
  assert.equal(L.inRange(10), true);
  assert.equal(L.inRange(100), false);
});

test("no candles gives null instead of a broken chart", () => {
  assert.equal(layout([], { w: 300, h: 200, volH: 40 }), null);
});

test("padT keeps the top tick label inside the picture", () => {
  const P = layout(cs, { w: 300, h: 200, volH: 40, padT: 10 });
  assert.ok(Math.min(...P.ticks.map((t) => t.y)) >= 10);
  assert.ok(P.y(12) > L.y(12));
});
