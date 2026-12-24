import { test } from "node:test";
import assert from "node:assert/strict";
import { headline, plain, roleOf, ruleRows } from "../lib/rules.js";

const book = { rules: [{ id: "S03", name: "Trend", group: "Structure", kind: "state", exam: { "1h": { verdict: "loses", net: -.1, n: 900 } } }, { id: "R01", name: "1R", group: "Risk", kind: "safety", exam: {} }] };
const now = { symbol: "ETHUSDT", market: "spot", tf: "1h", as_of: 5, missing: ["BTC prices"], count: { up: 0, down: 1, asked: 250 }, rules: [{ id: "S03", name: "Trend", side: -1, ago: 0, verdict: "loses" }] };
const at = { pair: "ETH/USDT", market: "spot", tf: "1h" };

test("a rule shows its side now and its exam on this timeframe", () => {
  const rows = ruleRows(book, now, at);
  assert.deepEqual(rows.map((r) => [r.id, r.side, r.now && r.now.verdict]), [["S03", -1, "loses"], ["R01", 0, null]]);
  assert.deepEqual(ruleRows(book, now, { ...at, only: true }).map((r) => r.id), ["S03"]);
  assert.deepEqual(ruleRows(book, now, { ...at, only: true, q: "1r" }).map((r) => r.id), ["R01"]); // a search looks in the whole book
  assert.equal(roleOf(rows[1]), "A safety rule");
});

test("an answer for another coin, side or timeframe says nothing here", () => {
  for (const other of [{ pair: "BTC/USDT" }, { market: "perp" }, { tf: "4h" }]) {
    assert.equal(headline(now, { ...at, ...other }), null);
    assert.ok(ruleRows(book, now, { ...at, ...other }).every((r) => r.side === 0));
  }
  assert.equal(headline(null, at), null);
});

test("the headline names proven rules only when they passed", () => {
  assert.deepEqual(headline(now, at).proven, []);
  assert.deepEqual(headline({ ...now, rules: [{ ...now.rules[0], verdict: "passed" }] }, at).proven, [{ id: "S03", name: "Trend", side: -1 }]);
});

test("a rule file's marks and links become plain words", () => {
  assert.deepEqual(plain("**Kya hai:** ek `line`.\n\n1. Close **upar**\n| a | b |\n|---|---|\n[Source](https://x.y/z)\n---"), ["Kya hai: ek line.", "1. Close upar", "| a | b |", "Source"]);
});
