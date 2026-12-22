import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import bm from "../../binance-map.js";

const fx = (n) => JSON.parse(fs.readFileSync(new URL("./fixtures/" + n, import.meta.url), "utf8"));
const STATIC = fx("binance-static.json"), DYNAMIC = fx("binance-dynamic.json");
const bases = (r) => r.coins.map((c) => c.s);

test("coins: only trading USDT products, never ETF, stablecoin, tokenized stock, gold token, wrapped coin or fiat", () => {
  const r = bm.buildCoins(STATIC, DYNAMIC);
  assert.deepEqual(new Set(bases(r)), new Set(["BTC", "ETH", "BNB", "XRP", "SOL", "TRX", "DOGE", "SHIB", "PEPE", "FET", "GRT", "AXS", "MANA", "AVAX", "ICP", "CHZ", "FIL", "AR", "AAVE", "UNI", "LINK", "BCH", "LTC", "ONG"]));
  for (const left of ["USDC", "COSTB", "WBTC", "XAUT", "EUR", "BREAK", "ETFUP"]) assert.ok(!bases(r).includes(left), left + " should be left out");
});

test("market cap is circulating supply times the last price; the 24 h change is last against open, in percent", () => {
  const btc = bm.buildCoins(STATIC, DYNAMIC).coins.find((c) => c.s === "BTC");
  const s = STATIC.find((x) => x.s === "BTCUSDT"), d = DYNAMIC.find((x) => x.s === "BTCUSDT");
  assert.equal(btc.p, +d.c);
  assert.ok(Math.abs(btc.mc - s.cs * +d.c) < 1);
  assert.ok(Math.abs(btc.g - ((+d.c / +d.o) - 1) * 100) < 1e-9);
  assert.equal(btc.v, +d.qv); assert.equal(btc.name, "Bitcoin");
});

test("ranked by market cap, biggest first; topN cuts the list", () => {
  const r = bm.buildCoins(STATIC, DYNAMIC);
  assert.deepEqual(bases(r).slice(0, 3), ["BTC", "ETH", "BNB"]);
  for (let i = 1; i < r.coins.length; i++) assert.ok(r.coins[i - 1].mc >= r.coins[i].mc);
  assert.equal(bm.buildCoins(STATIC, DYNAMIC, { topN: 5 }).coins.length, 5);
});

test("a product with no opening price (just listed) is still sized but has no change number", () => {
  const dyn = DYNAMIC.map((d) => (d.s === "ETHUSDT" ? { ...d, o: "0.0000" } : d));
  const eth = bm.buildCoins(STATIC, dyn).coins.find((c) => c.s === "ETH");
  assert.equal(eth.g, null);
  assert.ok(eth.mc > 0);
});

test("a product without circulating supply cannot be sized by market cap: it is counted, not guessed", () => {
  const st = STATIC.map((s) => (s.s === "SOLUSDT" ? { ...s, cs: 0 } : s));
  const r = bm.buildCoins(st, DYNAMIC);
  assert.ok(!bases(r).includes("SOL"));
  assert.equal(r.skipped.noSupply, 1);
});

test("a product missing from the dynamic list is left out, not shown with zeros", () => {
  const r = bm.buildCoins(STATIC, DYNAMIC.filter((d) => d.s !== "BNBUSDT"));
  assert.ok(!bases(r).includes("BNB"));
});

test("sectors: Binance's own tags, the most specific one wins in a fixed order", () => {
  const by = Object.fromEntries(bm.assignSectors(bm.buildCoins(STATIC, DYNAMIC).coins, { minGroup: 1 }).map((c) => [c.s, c.sector]));
  assert.equal(by.DOGE, "Meme");
  assert.equal(by.LINK, "AI");             // tags AI, RWA, defi: AI comes first in the order
  assert.equal(by.XRP, "Payments");        // tags Layer1_Layer2, Payments
  assert.equal(by.BTC, "Payments");
  assert.equal(by.ETH, "Layer 1 and 2");
  assert.equal(by.AXS, "Gaming");
  assert.equal(by.ONG, "Other");           // no tags at all
});

test("a sector with fewer than minGroup coins is folded into Other so the map has no one-tile groups", () => {
  const coins = bm.assignSectors(bm.buildCoins(STATIC, DYNAMIC).coins, { minGroup: 3 });
  const by = Object.fromEntries(coins.map((c) => [c.s, c.sector]));
  assert.equal(by.AXS, "Other");           // Gaming has only AXS and MANA here
  assert.equal(by.DOGE, "Meme");           // DOGE, SHIB, PEPE
  const counts = {};
  for (const c of coins) counts[c.sector] = (counts[c.sector] || 0) + 1;
  for (const [name, n] of Object.entries(counts)) if (name !== "Other") assert.ok(n >= 3, name);
});

// ---- layout ---------------------------------------------------------------------------------------------------
const mk = (s, weight, sector = "A", g = 1) => ({ s, name: s, p: 1, g, v: weight, mc: weight, hi: 2, lo: 0.5, tags: [], sector, weight });
const area = (t) => t.w * t.h;
const overlap = (a, b) => Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x) > 0.01 && Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y) > 0.01;

test("layout: every coin gets one tile inside the box, and tiles never overlap", () => {
  const coins = [mk("A1", 100), mk("A2", 60), mk("A3", 30), mk("B1", 80, "B"), mk("B2", 20, "B"), mk("B3", 10, "B"), mk("C1", 5, "C"), mk("C2", 4, "C"), mk("C3", 3, "C")];
  const { tiles } = bm.layout(coins, { w: 940, h: 372 });
  assert.deepEqual(tiles.map((t) => t.s).sort(), coins.map((c) => c.s).sort());
  for (const t of tiles) assert.ok(t.x >= -0.01 && t.y >= -0.01 && t.x + t.w <= 940.01 && t.y + t.h <= 372.01 && t.w > 0 && t.h > 0, t.s);
  for (let i = 0; i < tiles.length; i++) for (let j = i + 1; j < tiles.length; j++) assert.ok(!overlap(tiles[i], tiles[j]), tiles[i].s + " vs " + tiles[j].s);
});

test("layout: inside a group a tile's area follows its weight", () => {
  const coins = [mk("X", 400), mk("Y", 100), mk("Z", 100)];
  const t = Object.fromEntries(bm.layout(coins, { w: 600, h: 300, power: 1 }).tiles.map((x) => [x.s, x]));
  assert.ok(Math.abs(area(t.X) / area(t.Y) - 4) < 0.05);
  assert.ok(Math.abs(area(t.Y) / area(t.Z) - 1) < 0.05);
});

test("layout: a group with room gets a title strip, a tiny group does not, and the title is the sector name", () => {
  const coins = [mk("A1", 1000), mk("A2", 900), mk("A3", 800), mk("S1", 1, "Small")];
  const { groups, tiles } = bm.layout(coins, { w: 600, h: 300 });
  const big = groups.find((g) => g.name === "A"), small = groups.find((g) => g.name === "Small");
  assert.equal(big.title, true);
  assert.equal(small.title, false);
  const inBig = tiles.filter((t) => t.sector === "A");
  assert.ok(Math.min(...inBig.map((t) => t.y)) >= big.y + 14);   // the strip is left free for the name
});

test("layout: bigger weights get more room across groups too", () => {
  const coins = [mk("P1", 900, "P"), mk("P2", 900, "P"), mk("Q1", 100, "Q"), mk("Q2", 100, "Q")];
  const g = Object.fromEntries(bm.layout(coins, { w: 800, h: 400, power: 1 }).groups.map((x) => [x.name, x]));
  assert.ok(g.P.w * g.P.h > 4 * g.Q.w * g.Q.h);
});

test("layout: weights are compressed by the power, so one giant coin does not hide the rest", () => {
  const coins = [mk("BIG", 10000), mk("MID", 100), mk("SML", 1)];
  const sq = Object.fromEntries(bm.layout(coins, { w: 600, h: 300, power: 0.5 }).tiles.map((x) => [x.s, area(x)]));
  assert.ok(Math.abs(sq.BIG / sq.MID - 10) < 0.2);   // 10000 vs 100 is 100x, square root makes it 10x
  const lin = Object.fromEntries(bm.layout(coins, { w: 600, h: 300, power: 1 }).tiles.map((x) => [x.s, area(x)]));
  assert.ok(Math.abs(lin.BIG / lin.MID - 100) < 2);
});

test("layout: zero or broken weights are dropped, an empty list gives an empty map", () => {
  const out = bm.layout([mk("OK", 10), mk("ZERO", 0), mk("NAN", NaN)], { w: 300, h: 200 });
  assert.deepEqual(out.tiles.map((t) => t.s), ["OK"]);
  assert.deepEqual(bm.layout([], { w: 300, h: 200 }), { tiles: [], groups: [] });
});

// ---- summary and payload ---------------------------------------------------------------------------------------
test("summary: totals, rising and falling by market cap, weighted change, median, extremes and sectors", () => {
  const coins = [
    { ...mk("U1", 600, "Up", 4), mc: 600, v: 60 }, { ...mk("U2", 200, "Up", 2), mc: 200, v: 20 },
    { ...mk("D1", 150, "Down", -3), mc: 150, v: 15 }, { ...mk("D2", 50, "Down", -5), mc: 50, v: 5 }, { ...mk("N1", 10, "Down", null), mc: 10, v: 1 }];
  const s = bm.summarise(coins);
  assert.equal(s.count, 5); assert.equal(s.mc, 1010); assert.equal(s.volume, 101);
  assert.deepEqual([s.rising.count, s.rising.mc, s.falling.count, s.falling.mc], [2, 800, 2, 200]);
  assert.ok(Math.abs(s.weightedChange - (600 * 4 + 200 * 2 - 150 * 3 - 50 * 5) / 1000) < 1e-9);   // coins with no change number are not in it
  assert.equal(s.median, 2);
  assert.equal(s.top.s, "U1"); assert.equal(s.bottom.s, "D2");
  assert.equal(s.bestSector.name, "Up"); assert.equal(s.worstSector.name, "Down");
});

test("fromLight turns A005's top-50 list into the same shape, sized by volume, in one group", () => {
  const coins = bm.fromLight({ "BTC/USDT": { price: 45000, change_24h_pct: -1.5, high_24h: 46000, low_24h: 44000, quote_volume_24h: 9e8 }, "BAD/USDT": { price: 1, change_24h_pct: NaN, quote_volume_24h: 5 }, "ZERO/USDT": { price: 1, change_24h_pct: 1, quote_volume_24h: 0 } });
  assert.equal(coins.length, 1);
  assert.deepEqual([coins[0].s, coins[0].g, coins[0].v, coins[0].sector], ["BTC", -1.5, 9e8, "All"]);
});

test("toMap: the payload carries tiles, groups, stats, the colour scale and an honest title for its source", () => {
  const coins = bm.assignSectors(bm.buildCoins(STATIC, DYNAMIC).coins, { minGroup: 3 });
  const m = bm.toMap(coins, { source: "binance-overview", fetchedAt: 1000, state: "fresh" });
  assert.equal(m.source, "binance-overview"); assert.equal(m.scale, 10); assert.match(m.title, /market cap/);
  assert.equal(m.tiles.length, coins.length); assert.ok(m.groups.length >= 2); assert.equal(m.stats.count, coins.length);
  assert.notEqual(m.version, bm.toMap(coins, { source: "binance-overview", fetchedAt: 2000, state: "fresh" }).version);
  const f = bm.toMap(bm.fromLight({ "BTC/USDT": { price: 1, change_24h_pct: 1, quote_volume_24h: 5 } }), { source: "a005", fetchedAt: 1, state: "fresh" });
  assert.equal(f.scale, 20); assert.match(f.title, /volume/); assert.equal(f.groups.length, 1); assert.equal(f.groups[0].title, false);
});

// ---- the source: fetching, caching, fallback ---------------------------------------------------------------------
const ans = (data) => ({ ok: true, status: 200, json: async () => ({ code: "000000", data }) });
function fakeFetch({ failStatic = false, failDynamic = false, garbage = false } = {}) {
  const calls = [];
  const f = async (url, opts = {}) => {
    calls.push({ url, opts });
    if (url.includes("get-product-static")) { if (failStatic) throw new Error("static down"); return garbage ? { ok: true, status: 200, json: async () => ({ code: "999", data: [] }) } : ans(STATIC.concat(Array.from({ length: 60 }, (_, i) => ({ ...STATIC[0], s: "PAD" + i + "BTC", q: "BTC" })))); }
    if (url.includes("get-product-dynamic")) { if (failDynamic) throw new Error("dynamic down"); return ans(DYNAMIC.concat(Array.from({ length: 60 }, (_, i) => ({ ...DYNAMIC[0], s: "PAD" + i + "BTC" })))); }
    throw new Error("unexpected url " + url);
  };
  f.calls = calls;
  return f;
}
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), "bm-"));
const H = 3600e3;

test("source: the first refresh reads the two product lists with an honest user agent and builds a fresh map", async () => {
  const f = fakeFetch(), src = bm.makeMapSource({ dir: tmp(), fetchImpl: f, now: () => 1000 });
  const cur = await src.refresh();
  assert.equal(cur.state, "fresh");
  assert.ok(cur.coins.length >= 20 && cur.coins[0].s === "BTC");
  assert.deepEqual(f.calls.map((c) => c.url.replace(/^.*product\//, "")), ["get-product-static?includeEtf=true", "get-product-dynamic?includeEtf=true"]);
  for (const c of f.calls) { assert.ok(!c.opts.method || c.opts.method === "GET"); assert.match(c.opts.headers["User-Agent"], /^026-app\//); assert.ok(c.opts.signal); }
});

test("source: asking again within the minimum interval does not call Binance again", async () => {
  let t = 1000; const f = fakeFetch(), src = bm.makeMapSource({ dir: tmp(), fetchImpl: f, now: () => t, dynamicMinMs: 30000 });
  await src.refresh(); t += 10000; await src.refresh();
  assert.equal(f.calls.length, 2);
  t += 25000; await src.refresh();                                    // 35 s after the first: prices again, supply and sectors are still good
  assert.deepEqual(f.calls.map((c) => c.url.includes("static") ? "S" : "D"), ["S", "D", "D"]);
});

test("source: supply and sector data is read again only after its time to live", async () => {
  let t = 1000; const f = fakeFetch(), src = bm.makeMapSource({ dir: tmp(), fetchImpl: f, now: () => t, staticTtlMs: 6 * H });
  await src.refresh(); t += 7 * H; await src.refresh();
  assert.equal(f.calls.filter((c) => c.url.includes("static")).length, 2);
});

test("source: if the supply list cannot be read, the saved one is used and the note says so", async () => {
  const dir = tmp(); let t = 1000;
  await bm.makeMapSource({ dir, fetchImpl: fakeFetch(), now: () => t }).refresh();
  t += 7 * H;
  const cur = await bm.makeMapSource({ dir, fetchImpl: fakeFetch({ failStatic: true }), now: () => t }).refresh();
  assert.equal(cur.state, "fresh");
  assert.match(cur.note, /saved/);
});

test("source: if prices cannot be read after a good read, the last map is kept and marked stale", async () => {
  let t = 1000; const f = fakeFetch(), src = bm.makeMapSource({ dir: tmp(), fetchImpl: f, now: () => t, dynamicMinMs: 1000 });
  await src.refresh(); const good = src.current().coins.length;
  t += 5000;
  const bad = bm.makeMapSource({ dir: tmp(), fetchImpl: fakeFetch({ failDynamic: true }), now: () => t });
  assert.equal((await bad.refresh()).state, "none");                  // never had a good read: nothing to show
  const f2 = async (url, o) => { if (url.includes("dynamic") && t > 2000) throw new Error("down"); return f(url, o); };
  const s2 = bm.makeMapSource({ dir: tmp(), fetchImpl: f2, now: () => t, dynamicMinMs: 1000 });
  t = 1000; await s2.refresh(); t = 9000;
  const cur = await s2.refresh();
  assert.equal(cur.state, "stale"); assert.equal(cur.coins.length, good); assert.equal(cur.fetchedAt, 1000);
});

test("source: a new session shows the saved map at once, before it has asked Binance anything", async () => {
  const dir = tmp();
  await bm.makeMapSource({ dir, fetchImpl: fakeFetch(), now: () => 5000 }).refresh();
  const f = fakeFetch(), again = bm.makeMapSource({ dir, fetchImpl: f, now: () => 9000 });
  const cur = again.current();
  assert.equal(cur.state, "cached"); assert.equal(cur.fetchedAt, 5000); assert.ok(cur.coins.length >= 20);
  assert.equal(f.calls.length, 0);
});

test("source: an answer that is not a product list is refused and never saved", async () => {
  const dir = tmp(), src = bm.makeMapSource({ dir, fetchImpl: fakeFetch({ garbage: true }), now: () => 1000 });
  assert.equal((await src.refresh()).state, "none");
  assert.deepEqual(fs.existsSync(dir) ? fs.readdirSync(dir) : [], []);
});

test("source: nothing saved and nothing readable gives no map, so the caller falls back to A005's list", () => {
  assert.equal(bm.makeMapSource({ dir: tmp(), fetchImpl: fakeFetch(), now: () => 1 }).current().state, "none");
});

test("source: after a failed read it waits before trying again, so an outage is not hammered every two seconds", async () => {
  let t = 1000; const f = fakeFetch({ failDynamic: true }), src = bm.makeMapSource({ dir: tmp(), fetchImpl: f, now: () => t, retryMinMs: 10000 });
  await src.refresh();
  const calls = f.calls.length;
  for (let i = 0; i < 4; i++) { t += 2000; await src.refresh(); }     // the boot page asks every 2 s
  assert.equal(f.calls.length, calls);
  t += 5000; await src.refresh();
  assert.ok(f.calls.length > calls);
});
