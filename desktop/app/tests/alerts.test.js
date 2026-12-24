import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { makeAlerts, look, said } from "../../alerts.js";

const M = 60000, T = Math.floor(1797950000000 / 3600000) * 3600000;
const bar = (t, h, l, c) => [t, c, h, l, c, 1];
const file = () => path.join(fs.mkdtempSync(path.join(os.tmpdir(), "al-")), "alerts.json");

test("look: a wick between two looks rings, one from before the alert was set does not", () => {
  const a = { kind: "above", price: 100, createdAt: T + 30000, seenTo: T + 30000 };
  assert.equal(look(a, [bar(T, 105, 90, 95)], T + 40000).hit, null); // the high may be older than the alert
  assert.deepEqual(look(a, [bar(T, 105, 90, 95), bar(T + M, 101, 94, 95)], T + 3 * M).hit, { t: T + M, price: 101 });
  assert.equal(look({ ...a, kind: "below" }, [bar(T + M, 101, 99.5, 101)], T + 3 * M).hit.price, 99.5);
});

test("look: 'closes above' waits for a finished candle and ignores the wick", () => {
  const h = 3600000, a = { kind: "closeAbove", tf: "1h", price: 100, createdAt: T + M, seenTo: T + M };
  assert.equal(look(a, [bar(T, 120, 90, 110)], T + h - 1).hit, null); // still open
  assert.deepEqual(look(a, [bar(T, 120, 90, 110)], T + h).hit, { t: T + h, price: 110 });
  const r = look(a, [bar(T, 120, 90, 99)], T + h);
  assert.equal(r.hit, null); assert.equal(r.seenTo, T + h);
  assert.equal(look({ ...a, seenTo: T + h, createdAt: T + 2 * h }, [bar(T, 1, 1, 110), bar(T + h, 1, 1, 110)], T + 9 * h).hit, null); // closed before it was set
});

test("alerts: rings once, survives a restart, and a touch while 026 was closed is said to be late", async () => {
  let clock = T + 30000, rows = [bar(T, 99, 98, 99)];
  const rung = [], f = file(), make = () => makeAlerts({ file: f, ring: (a) => rung.push(said(a)), fetchCandles: async () => rows, now: () => clock });
  const one = make();
  await one.add({ symbol: "ETH/USDT", market: "spot", kind: "above", price: "100" });
  await one.tick(); assert.equal(rung.length, 0);
  clock = T + 60 * M; rows = [bar(T, 99, 98, 99), bar(T + 5 * M, 101, 99, 99.5)];
  const two = make(); // 026 was closed for an hour
  await two.tick(); await two.tick();
  assert.equal(rung.length, 1); assert.equal(rung[0].title, "ETH/USDT went above 100"); assert.match(rung[0].body, /^101 at .* It happened earlier/);
  assert.equal(make().list().alerts[0].rang.price, 101);
  two.remove(two.list().alerts[0].id); assert.equal(make().list().alerts.length, 0);
});

test("alerts: nonsense and a price already passed are refused in words, a failed look is shown and tried again", async () => {
  let fail = false;
  const a = makeAlerts({ file: file(), ring: () => assert.fail("must not ring"), fetchCandles: async () => { if (fail) throw new Error("no net"); return [bar(T, 99, 98, 99)]; }, now: () => T + 1000 });
  const ask = { symbol: "AAPL", market: "stock", kind: "above", price: 200 };
  for (const [x, why] of [[{ symbol: "../x" }, /Unknown symbol/], [{ kind: "moon" }, /what to watch/], [{ price: "abc" }, /positive/], [{ price: 50 }, /already above 50 \(99\)/], [{ kind: "closeAbove", tf: "3m" }, /candle length/]]) await assert.rejects(a.add({ ...ask, ...x }), why);
  await a.add(ask); fail = true; await a.tick();
  assert.equal(a.list().alerts[0].error, "no net"); assert.equal(a.list().alerts[0].rang, null);
});

test("alerts: a broken file is kept aside and said, not silently emptied", () => {
  const f = file(); fs.writeFileSync(f, "{oops");
  assert.match(makeAlerts({ file: f, ring: () => {} }).list().problem, /could not be read/); assert.equal(fs.readFileSync(f + ".bad", "utf8"), "{oops");
});
