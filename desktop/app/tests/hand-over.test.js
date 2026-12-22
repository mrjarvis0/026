import { test } from "node:test";
import assert from "node:assert/strict";
import ho from "../../hand-over.js";

const { giveUp } = ho;

test("the boot screen is never left on its own once it has appeared, however long it has been", () => {
  assert.equal(giveUp(10 * 3600e3, 0, 2000), false);
});

test("a boot page that never appears is given up on after a minute, so there is no blank window for good", () => {
  assert.equal(giveUp(59999, 0, null), false);
  assert.equal(giveUp(60000, 0, null), true);
  assert.equal(giveUp(60000, 0, undefined), true);
});
