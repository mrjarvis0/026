import { test } from "node:test";
import assert from "node:assert/strict";
import ho from "../../hand-over.js";

const { handOver } = ho;

test("regression: a boot page that took 22 s to appear is still shown, not cut off by a timer started with the program", () => {
  assert.equal(handOver(false, 25000, 0, 22000), false);   // 3 s on screen: stay
  assert.equal(handOver(true, 26000, 0, 22000), true);     // 4 s on screen and all services up: hand over
  assert.equal(handOver(false, 47000, 0, 22000), true);    // 25 s on screen: hand over anyway
});

test("everything up: the map is still on screen at least 4 seconds", () => {
  assert.equal(handOver(true, 3999, 0, 0), false);
  assert.equal(handOver(true, 4000, 0, 0), true);
});

test("a boot page that never appears is given up on after a minute", () => {
  assert.equal(handOver(true, 59999, 0, null), false);
  assert.equal(handOver(false, 60000, 0, null), true);
});
