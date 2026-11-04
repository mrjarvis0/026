// Run: node lib/indicators.check.ts   (exits non-zero if an indicator is wrong)
import assert from "node:assert/strict";
import { bollinger, emaPts, macd, rsi, sma, vwap } from "./indicators.ts";

const bars = (cl: number[], volume = 1) =>
  cl.map((close, i) => ({ time: 86400 + i * 60, open: close, high: close, low: close, close, volume }));
const near = (a: number, b: number) => assert.ok(Math.abs(a - b) < 1e-9, `${a} != ${b}`);

near(sma(bars([1, 2, 3, 4, 5]), 3).at(-1)!.value, 4);
assert.equal(sma(bars([1, 2, 3, 4, 5]), 3).length, 3); // no point before the window is full

near(emaPts(bars([1, 2, 3, 4, 5]), 3)[0].value, 2); // seed = SMA of the first n
near(emaPts(bars([1, 2, 3, 4, 5]), 3).at(-1)!.value, 4); // k = 0.5: 2 -> 3 -> 4

near(rsi(bars(Array.from({ length: 30 }, (_, i) => i + 1))).at(-1)!.value, 100); // only gains
near(rsi(bars(Array.from({ length: 30 }, (_, i) => 30 - i))).at(-1)!.value, 0); // only losses

const flat = bollinger(bars(Array(25).fill(7)));
near(flat.up.at(-1)!.value, 7); // zero deviation: bands collapse onto the mean
near(flat.lo.at(-1)!.value, 7);

near(vwap(bars([10, 20], 1)).at(-1)!.value, 15);

const m = macd(bars(Array.from({ length: 80 }, (_, i) => 100 + i)));
assert.ok(m.line.at(-1)!.value > 0, "MACD is positive in an uptrend");
near(m.hist.at(-1)!.value, m.line.at(-1)!.value - m.signal.at(-1)!.value);

console.log("indicators OK");
