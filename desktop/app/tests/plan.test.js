import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { CHECKED, RUNS, checks, dayOf, ladder, odds, sizeFor, unitOf } from "../lib/plan.js";
import { planMath } from "../lib/desk.js";

const near = (a, b, d = 1e-6) => assert.ok(Math.abs(a - b) < d, `${a} is not ${b}`);
// a price that climbs 1 % every candle, each with the same small range
const climb = Array.from({ length: 80 }, (_, i) => { const o = 100 * 1.01 ** i, c = o * 1.01; return [i * 3600000, o, c * 1.001, o * 0.999, c, 1]; });

test("odds: a steady climb hits a long target every time and a short stop every time, costs are taken off", () => {
  const up = odds(climb, { side: "long", entry: 100, stop: 95, target: 103, cost: 0.2 }, 10, 60);
  assert.equal(up.target, 100); assert.equal(up.stop, 0); near(up.avg, 2.8); assert.equal(up.targetPm, 0);
  const dn = odds(climb, { side: "short", entry: 100, stop: 103, target: 95, cost: 0.2 }, 10, 60);
  assert.equal(dn.stop, 100); near(dn.avg, -3.2, 1e-6);
  assert.equal(up.n, 50); assert.equal(up.free, 5); // 60 candles of past hold 50 whole stretches of 10
});

test("odds: both touched in one candle counts as the stop, a jump over the stop costs more than the stop, too little past gives null", () => {
  const wild = climb.map(([t, , , , ], i) => [t, 100, 110, 90, 100, 1]);
  assert.equal(odds(wild, { side: "long", entry: 100, stop: 95, target: 105 }, 10, 60).stop, 100);
  const flat = (i) => [i * 1, 100, 100.5, 99.5, 100, 1], jump = Array.from({ length: 71 }, (_, i) => (i === 40 ? [40, 80, 100.5, 79.5, 100, 1] : flat(i)));
  const r = odds(jump, { side: "long", entry: 100, stop: 95, target: 150 }, 10, 60);
  assert.ok(r.stop > 0 && r.avg / (r.stop / 100) < -10, "the average loss is that of the jump, not 5 %");
  assert.equal(odds(climb.slice(0, 40), { side: "long", entry: 100, stop: 95, target: 103 }, 10, 60), null);
});

test("the numbers shown beside the odds are the measured ones, and every kind on offer beat knowing nothing", () => {
  const dir = new URL("../../../research/trade_test/", import.meta.url);
  for (const [cls, kinds] of Object.entries(RUNS)) for (const style of Object.keys(kinds)) {
    const r = JSON.parse(fs.readFileSync(new URL(`results_${cls}_${style}.json`, dir), "utf8"));
    assert.deepEqual(CHECKED[`${cls}_${style}`], [r.off_points.C, r.trials], cls + style);
    assert.ok(r.check.C < r.check["0"]);
  }
});

test("ladder: the same stop with other targets, his own marked, nothing on the wrong side", () => {
  assert.deepEqual(ladder({ side: "long", entry: "100", stop: "98", target: "105" }).map((x) => [x.r, x.target, !!x.own]), [[1, 102, false], [1.5, 103, false], [2, 104, false], [2.5, 105, true], [3, 106, false]]);
  assert.deepEqual(ladder({ side: "short", entry: 100, stop: 150, target: 50 }).map((x) => x.target), [50, 25]); // a price cannot fall to 0 or below
});

test("size and limits: the stop with costs loses exactly the most allowed; today's saved trades count at full loss", () => {
  const p = { side: "long", entry: 100, stop: 98, target: 106, cost: 0.2 }, limits = { wallet: "50", maxLoss: "1", dayLoss: "2", maxTrades: "2", minRr: "2" };
  const free = sizeFor({ riskPct: 2, cost: 0.2, limits, borrowed: true });
  near(planMath({ ...p, size: free }).lossNet, 1);
  assert.ok(free < 50 && sizeFor({ riskPct: 0.5, cost: 0.2, limits, borrowed: false }) === 50, "nothing borrowed: never more than the wallet");
  assert.equal(sizeFor({ riskPct: 2, cost: 0.2, limits: { ...limits, maxLoss: "" } }), null);
  const now = Date.UTC(2026, 11, 23, 12), at = now / 1000, cost = { spot: 0.2, perp: 0.1, stock: 0.05, fx: 0.02 };
  const day = dayOf([{ created_at: at - 60, market: "futures", coin: "ETH/USDT", entry: 100, stop: 95, size: 20 }, { created_at: at - 90, market: "stock", coin: "AAPL", entry: 1, stop: 2, size: 3 }, { created_at: at - 86400, market: "spot", coin: "ETH/USDT" }], "USDT", now, cost);
  assert.equal(day.n, 1); near(day.loss, 20 * 0.051); assert.equal(day.open, 0);
  const c = checks({ m: planMath({ ...p, size: free }), size: free, limits, day, unit: "USDT", borrowed: true });
  assert.deepEqual(c.map((x) => x.ok), [true, false, true, true]); // day: 1 + 1.02 is over 2; reward (6 - 0.2) / 2.2 = 2.64
  for (const k of Object.keys(limits)) assert.equal(checks({ m: planMath({ ...p, size: 5 }), size: 5, limits: { wallet: "", maxLoss: "", dayLoss: "", maxTrades: "", minRr: "", [k]: "1" }, day, unit: "USDT", borrowed: false }).length, 1, "one limit alone: " + k); // an empty wallet once froze the screen
  assert.equal(checks({ m: planMath({ ...p, size: 5 }), size: 5, limits: { dayLoss: "9" }, day: { n: 1, loss: 0, open: 1 }, unit: "USDT" })[0].ok, null);
  assert.equal(checks({ m: planMath(p), size: "", limits, day, unit: "USDT", borrowed: false })[0].ok, null);
  assert.deepEqual([unitOf("stock", "TCS.NS"), unitOf("stock", "AAPL"), unitOf("fx", "EUR/USD"), unitOf("crypto", "ETH/USDT")], ["INR", "USD", "USD", "USDT"]);
});
