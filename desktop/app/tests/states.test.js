import { test } from "node:test";
import assert from "node:assert/strict";
import { view } from "../lib/states.js";

test("view returns the branch for the state", () => {
  assert.equal(view("loading", { loading: "L", error: "E" }), "L");
  assert.equal(view("empty", { empty: "M", error: "E" }), "M");
});

test("an unknown state or a missing branch falls to error, never a blank panel", () => {
  assert.equal(view("nonsense", { fresh: "F", error: "E" }), "E");
  assert.equal(view("stale", { fresh: "F", error: "E" }), "E");
});
