import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import md from "../../market-data.js";
import yahoo from "../../yahoo.js";
import { typedSymbol } from "../lib/market.js";

const H = 3600, T0 = 1797949800; // 22 Dec 2026, 14:30 UTC: New York opens
const chart = (times, rows, meta = {}) => ({ chart: { result: [{ meta: { gmtoffset: -18000, ...meta }, timestamp: times, indicators: { quote: [{ open: rows.map((r) => r[0]), high: rows.map((r) => r[1]), low: rows.map((r) => r[2]), close: rows.map((r) => r[3]), volume: rows.map((r) => r[4]) }] } }] } });
const ok = (body, seen = []) => async (u) => { seen.push(u); return { ok: true, status: 200, json: async () => body }; };
const now = () => (T0 + 8 * H) * 1000, tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), "yh-"));

test("yahoo: empty moments are dropped, the odd last row belongs to the last candle, prices are rounded", async () => {
  const seen = [], body = chart([T0, T0 + H, T0 + 2 * H, T0 + 2 * H + 1800], [[100.004999, 101, 99, 100.5, 10], [null, null, null, null, null], [100.5, 102, 100, 101, 20], [103, 103, 103, 103, 0]]);
  const r = await md.getKlines(tmp(), "AAPL", "1h", { market: "stock", fetchImpl: ok(body, seen), now });
  assert.deepEqual(r.candles, [[T0 * 1000, 100, 101, 99, 100.5, 10], [(T0 + 2 * H) * 1000, 100.5, 103, 100, 103, 20]]);
  assert.match(seen[0], /chart\/AAPL\?period1=\d+&period2=\d+&interval=60m/);
});

test("yahoo: a day is the trading day, also for a currency that opens at 23:00 UTC", async () => {
  const day = 86400, d0 = Math.floor(T0 / day) * day;
  const s = await yahoo.candles("h", "AAPL", "stock", "1d", { fetchImpl: ok(chart([T0], [[1, 1, 1, 1, 1]])), now });
  const f = await yahoo.candles("h", "EUR/USD", "fx", "1d", { fetchImpl: ok(chart([d0 - H], [[1.0681234, 1.07, 1.06, 1.065, null]])), now });
  assert.equal(s[0][0], d0 * 1000); assert.equal(f[0][0], d0 * 1000); assert.equal(f[0][1], 1.06812);
});

test("yahoo: the empty close of a day that just ended is Yahoo's own last price, never one from another day", async () => {
  const day = (at) => chart([T0 - 86400, T0], [[10, 11, 9, 10.5, 1], [10, 12, 9, null, 1]], { regularMarketPrice: 11.5, regularMarketTime: at });
  assert.deepEqual((await yahoo.candles("h", "NVDA", "stock", "1d", { fetchImpl: ok(day(T0 + 23400)), now })).map((r) => r[4]), [10.5, 11.5]);
  assert.equal((await yahoo.candles("h", "NVDA", "stock", "1d", { fetchImpl: ok(day(T0 - 3600)), now })).length, 1);
});

test("yahoo: older than it keeps gives an empty page without asking, wrong names never reach the network", async () => {
  const seen = [];
  const r = await md.getKlines(tmp(), "AAPL", "15m", { market: "stock", before: now() - 70 * 86400000, fetchImpl: ok({}, seen), now });
  assert.deepEqual(r.candles, []);
  for (const [m, s] of [["stock", "../x"], ["stock", "aapl"], ["fx", "EURUSD"], ["bond", "X"], ["stock", ""]]) await assert.rejects(md.getKlines(tmp(), s, "1h", { market: m, fetchImpl: ok({}, seen), now }), /bad coin or timeframe/);
  assert.equal(seen.length, 0);
});

test("yahoo: quotes give price, change and time; a symbol without an answer stays in the list without a price", async () => {
  const q = await yahoo.quotes("fx", ["EUR/TRY", "bad"], { fetchImpl: ok({ "EURUSD=X": { timestamp: [10, 20, 30], close: [1.05, 1.1, null], previousClose: 1 } }) });
  const by = Object.fromEntries(q.map((r) => [r.symbol, r]));
  assert.equal(by["EUR/USD"].price, 1.1); assert.ok(Math.abs(by["EUR/USD"].changePct - 10) < 1e-9); assert.equal(by["EUR/USD"].at, 20000);
  assert.equal(q[0].symbol, "EUR/TRY"); assert.equal(by["EUR/TRY"].price, null); assert.equal(by.bad, undefined);
  await assert.rejects(yahoo.quotes("fx", [], { fetchImpl: async () => ({ ok: false, status: 429 }) }), /fewer questions/);
});

test("what he types becomes a name Yahoo knows", () => {
  assert.equal(typedSymbol("stock", " tcs.ns "), "TCS.NS"); assert.equal(typedSymbol("stock", "a b"), null);
  assert.equal(typedSymbol("fx", "eurusd"), "EUR/USD"); assert.equal(typedSymbol("fx", "eur"), null); assert.equal(typedSymbol("crypto", "sol"), "SOL/USDT");
});
