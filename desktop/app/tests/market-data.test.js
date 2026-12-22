import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import md from "../../market-data.js";

const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), "md-"));
const rows = [[1797800000000, "1480.1", "1490", "1470", "1485.5", "120.5", 0, "0", 0, "0", "0", "0"], [1797803600000, "1485.5", "1495", "1480", "1490", "99", 0, "0", 0, "0", "0", "0"]];
const ok = (body) => async () => ({ ok: true, status: 200, json: async () => body });
const bad = (status) => async () => ({ ok: false, status, json: async () => ({}) });
const cacheFile = (root) => path.join(root, "data", "app", "klines", "ETHUSDT-1h.json");

test("klines: numbers are parsed, the cache is written, not stale", async () => {
  const root = tmp();
  const r = await md.getKlines(root, "ETH/USDT", "1h", ok(rows), () => 5000);
  assert.deepEqual(r.candles[0], [1797800000000, 1480.1, 1490, 1470, 1485.5, 120.5]);
  assert.equal(r.stale, false);
  assert.equal(r.fetchedAt, 5000);
  assert.equal(JSON.parse(fs.readFileSync(cacheFile(root), "utf8")).candles.length, 2);
});

test("klines: first host down, second answers", async () => {
  const urls = [];
  const f = async (u) => { urls.push(u); return urls.length === 1 ? bad(503)() : ok(rows)(); };
  const r = await md.getKlines(tmp(), "ETH/USDT", "1h", f);
  assert.equal(r.stale, false);
  assert.equal(urls.length, 2);
  assert.match(urls[0], /symbol=ETHUSDT&interval=1h&limit=300/);
});

test("klines: network fails, saved copy is returned and labelled stale with the reason", async () => {
  const root = tmp();
  await md.getKlines(root, "ETH/USDT", "1h", ok(rows), () => 5000);
  const r = await md.getKlines(root, "ETH/USDT", "1h", bad(500), () => 9000);
  assert.equal(r.stale, true);
  assert.equal(r.fetchedAt, 5000);
  assert.equal(r.candles.length, 2);
  assert.match(r.error, /HTTP 500/);
});

test("klines: no network and no saved copy rejects with a plain message", async () => {
  await assert.rejects(md.getKlines(tmp(), "ETH/USDT", "1h", bad(500)), /No candles.*no saved copy/);
});

test("klines: a garbage answer is not cached and not trusted", async () => {
  const root = tmp();
  await assert.rejects(md.getKlines(root, "ETH/USDT", "1h", ok([["x", "y"]])), /No candles/);
  assert.equal(fs.existsSync(cacheFile(root)), false);
});

test("klines: bad coin or timeframe is refused before any network call or path is built", async () => {
  let called = 0;
  const f = async () => { called++; return ok(rows)(); };
  for (const [s, tf] of [["../../x/USDT", "1h"], ["ETH/USDT", "9z"], ["eth/usdt", "1h"], ["ETHUSDT", "1h"]]) await assert.rejects(md.getKlines(tmp(), s, tf, f), /bad coin or timeframe/);
  assert.equal(called, 0);
});

test("selectCoin: writes the pick where A005 reads it, atomically, and says what happens next", () => {
  const root = tmp();
  const r = md.selectCoin(root, "SOL/USDT");
  assert.deepEqual(r, { ok: true, note: "full data starts in about a minute" });
  const dir = path.join(root, "data", "market");
  assert.deepEqual(JSON.parse(fs.readFileSync(path.join(dir, "selected.json"), "utf8")), { symbols: ["SOL/USDT"] });
  assert.deepEqual(fs.readdirSync(dir), ["selected.json"]);
  assert.throws(() => md.selectCoin(root, "SOL; rm"), /bad coin/);
});
