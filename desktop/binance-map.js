// The boot screen's market map, from the two product lists Binance's own Markets page is built on (no key, no login):
//   get-product-static  -> name, circulating supply, Binance's own tags      (rarely changes: read every 6 h)
//   get-product-dynamic -> open, high, low, last price, 24 h quote volume    (read at most every 30 s)
// Market cap = circulating supply x last price. Website endpoints, not part of Binance's documented API, so they can
// change without notice: every use has a saved copy, and if neither works the caller falls back to A005's live list.
// Note: Binance's robots.txt asks crawlers to stay out of /bapi/. This is a person's own app making a handful of
// requests, not a crawler, but the operator should know; BOOT_MAP=a005 in the environment turns this source off.
const fs = require("fs");
const path = require("path");

const BASE = "https://www.binance.com/bapi/asset/v2/friendly/asset-service/product/";
const UA = "026-app/1.0 (personal desktop app; reads Binance's public market overview)";
const TOP_N = 100;
// Not "crypto market": dollars, fiat, wrapped copies of another coin, gold tokens, leveraged tokens.
// Same idea as agents/A009_Technical_Pattern_Intelligence/flow/universe.py EXCLUDED_BASES: keep the two in step.
const EXCLUDED_BASES = new Set(["USDT", "USDC", "FDUSD", "TUSD", "USDP", "DAI", "BUSD", "USDE", "USDS", "PYUSD", "USD1", "RLUSD", "BFUSD", "XUSD", "U", "UST", "USTC", "AEUR", "EURI", "EUR", "GBP", "TRY", "BRL",
  "WBTC", "WBETH", "BETH", "WBNB", "STETH", "WEETH", "CBBTC", "LSETH", "RETH", "BNSOL", "XAUT", "PAXG"]);
const EXCLUDED_TAGS = new Set(["bStocks", "stablecoin", "tCommodities"]); // tokenized stocks are not crypto price moves
// A coin with several tags sits under the first one in this list (specific before broad).
const SECTORS = [["Meme", "Meme"], ["AI", "AI"], ["Gaming", "Gaming"], ["NFT", "NFT"], ["RWA", "RWA"], ["fan_token", "Fan tokens"], ["storage-zone", "Storage"],
  ["defi", "DeFi"], ["Payments", "Payments"], ["Infrastructure", "Infrastructure"], ["Layer1_Layer2", "Layer 1 and 2"]];

const num = (v) => (v === null || v === undefined || v === "" ? NaN : Number(v));

// static + dynamic product lists -> the top `topN` coins by market cap, biggest first.
function buildCoins(staticRows, dynamicRows, { topN = TOP_N } = {}) {
  const prices = new Map(dynamicRows.map((d) => [d.s, d]));
  const coins = [];
  let noSupply = 0;
  for (const p of staticRows) {
    if (p.q !== "USDT" || (p.st && p.st !== "TRADING") || p.etf) continue;
    const tags = p.tags || [];
    if (EXCLUDED_BASES.has(p.b) || tags.some((t) => EXCLUDED_TAGS.has(t))) continue;
    const d = prices.get(p.s);
    if (!d) continue;
    const last = num(d.c), open = num(d.o), cs = num(p.cs);
    if (!(last > 0)) continue;
    if (!(cs > 0)) { noSupply++; continue; } // no supply, no market cap: left out and counted, never guessed
    coins.push({ s: p.b, pair: p.s, name: p.an || p.b, p: last, g: open > 0 ? (last / open - 1) * 100 : null, v: num(d.qv) || 0, hi: num(d.h) || null, lo: num(d.l) || null, mc: cs * last, tags, sector: null, weight: cs * last });
  }
  coins.sort((a, b) => b.mc - a.mc);
  return { coins: coins.slice(0, topN), skipped: { noSupply } };
}

// Picks each coin's sector from Binance's tags; a sector with fewer than minGroup coins is folded into "Other".
function assignSectors(coins, { minGroup = 3 } = {}) {
  const out = coins.map((c) => {
    const hit = SECTORS.find(([tag]) => c.tags.includes(tag));
    return { ...c, sector: hit ? hit[1] : "Other" };
  });
  const size = {};
  for (const c of out) size[c.sector] = (size[c.sector] || 0) + 1;
  return out.map((c) => (c.sector !== "Other" && size[c.sector] < minGroup ? { ...c, sector: "Other" } : c));
}

// Squarified treemap: items [{a: area}] sorted biggest first, packed into the box without overlap.
function squarify(items, x, y, w, h) {
  const out = [];
  let rest = items.slice(), rx = x, ry = y, rw = w, rh = h;
  const sum = (r) => r.reduce((t, v) => t + v.a, 0);
  const worst = (r, side) => { const sm = sum(r), mx = Math.max(...r.map((v) => v.a)), mn = Math.min(...r.map((v) => v.a)); return Math.max((side * side * mx) / (sm * sm), (sm * sm) / (side * side * mn)); };
  while (rest.length && rw > 0.5 && rh > 0.5) {
    const side = Math.min(rw, rh);
    let row = [rest[0]], i = 1;
    while (i < rest.length && worst(row.concat(rest[i]), side) <= worst(row, side)) row.push(rest[i++]);
    const sm = sum(row);
    if (rw >= rh) { const cw = sm / rh; let cy = ry; for (const r of row) { const ch = r.a / cw; out.push({ ...r, x: rx, y: cy, w: cw, h: ch }); cy += ch; } rx += cw; rw -= cw; }
    else { const hh = sm / rw; let cx = rx; for (const r of row) { const w2 = r.a / hh; out.push({ ...r, x: cx, y: ry, w: w2, h: hh }); cx += w2; } ry += hh; rh -= hh; }
    rest = rest.slice(row.length);
  }
  return out;
}

// Two levels: sectors share the box by their total weight, coins share their sector. Weights are compressed by
// `power` (0.5 = square root) so the biggest coin does not crowd out the rest. A sector with room gets a title strip.
function layout(coins, { w, h, power = 0.5, header = 16 } = {}) {
  const items = coins.filter((c) => c.weight > 0 && Number.isFinite(c.weight)).map((c) => ({ c, size: Math.pow(c.weight, power) }));
  if (!items.length) return { tiles: [], groups: [] };
  const bySector = new Map();
  for (const it of items) { const k = it.c.sector || "All"; if (!bySector.has(k)) bySector.set(k, []); bySector.get(k).push(it); }
  const total = items.reduce((t, i) => t + i.size, 0);
  const sectors = [...bySector].map(([name, list]) => ({ name, list: list.sort((a, b) => b.size - a.size), size: list.reduce((t, i) => t + i.size, 0) })).sort((a, b) => b.size - a.size);
  const boxes = squarify(sectors.map((s) => ({ ...s, a: (s.size / total) * w * h })), 0, 0, w, h);
  const tiles = [], groups = [];
  const titled = sectors.length > 1;
  for (const g of boxes) {
    const title = titled && g.w > 70 && g.h > header + 26;
    const inner = title ? { x: g.x, y: g.y + header, w: g.w, h: g.h - header } : g;
    groups.push({ name: g.name, x: g.x, y: g.y, w: g.w, h: g.h, title });
    for (const t of squarify(g.list.map((i) => ({ c: i.c, a: (i.size / g.size) * inner.w * inner.h })), inner.x, inner.y, inner.w, inner.h)) tiles.push({ ...t.c, x: t.x, y: t.y, w: t.w, h: t.h });
  }
  return { tiles, groups };
}

function summarise(coins) {
  const sum = (list, k) => list.reduce((t, c) => t + (c[k] || 0), 0);
  const moved = coins.filter((c) => typeof c.g === "number");
  const up = moved.filter((c) => c.g > 0), down = moved.filter((c) => c.g <= 0);
  const weighted = (list) => { const m = sum(list, "mc"); return m > 0 ? list.reduce((t, c) => t + c.g * c.mc, 0) / m : null; };
  const sorted = moved.map((c) => c.g).sort((a, b) => a - b);
  const sectors = {};
  for (const c of moved) (sectors[c.sector] = sectors[c.sector] || []).push(c);
  const ranked = Object.entries(sectors).filter(([n]) => n !== "Other" && n !== "All").map(([name, list]) => ({ name, change: weighted(list), count: list.length })).sort((a, b) => b.change - a.change);
  const extreme = (dir) => moved.slice().sort((a, b) => dir * (b.g - a.g))[0];
  return {
    count: coins.length, mc: sum(coins, "mc"), volume: sum(coins, "v"),
    rising: { count: up.length, mc: sum(up, "mc"), volume: sum(up, "v") }, falling: { count: down.length, mc: sum(down, "mc"), volume: sum(down, "v") },
    weightedChange: weighted(moved), median: sorted.length ? sorted[Math.floor(sorted.length / 2)] : null,
    top: moved.length ? (({ s, g }) => ({ s, g }))(extreme(1)) : null, bottom: moved.length ? (({ s, g }) => ({ s, g }))(extreme(-1)) : null,
    bestSector: ranked[0] || null, worstSector: ranked.length > 1 ? ranked[ranked.length - 1] : null,
  };
}

// A005's live.json `light` map in the same shape, sized by 24 h volume, one group: the fallback when Binance's lists fail.
function fromLight(light) {
  return Object.entries(light || {})
    .filter(([, v]) => v && Number.isFinite(v.change_24h_pct) && v.quote_volume_24h > 0)
    .map(([s, v]) => ({ s: s.split("/")[0], name: s, p: v.price, g: v.change_24h_pct, v: v.quote_volume_24h, hi: v.high_24h, lo: v.low_24h, mc: v.quote_volume_24h, tags: [], sector: "All", weight: v.quote_volume_24h }))
    .sort((a, b) => b.v - a.v);
}

const TITLES = { "binance-overview": "Binance top coins by market cap, grouped by sector", a005: "Binance top 50 by volume (A005's live list)" };

// Everything the boot page needs to draw, in one plain object.
function toMap(coins, { source, fetchedAt, state, note = null, w = 940, h = 372 }) {
  const { tiles, groups } = layout(coins, { w, h });
  return { version: `${source}:${fetchedAt}:${state}`, source, state, fetchedAt, note, title: TITLES[source], scale: source === "a005" ? 20 : 10, tiles, groups, stats: summarise(coins) };
}

// ---- reading, caching --------------------------------------------------------------------------------------------
function makeMapSource({ dir, fetchImpl = fetch, now = Date.now, topN = TOP_N, staticTtlMs = 6 * 3600e3, dynamicMinMs = 30e3, retryMinMs = 10e3, timeoutMs = 10e3, log = () => {} }) {
  const files = { static: path.join(dir, "static.json"), map: path.join(dir, "map.json") };
  const read = (f) => { try { return JSON.parse(fs.readFileSync(f, "utf8")); } catch { return null; } };
  const write = (f, obj) => { fs.mkdirSync(dir, { recursive: true }); fs.writeFileSync(f + ".tmp", JSON.stringify(obj)); fs.renameSync(f + ".tmp", f); };
  let supply = read(files.static); // {fetchedAt, rows}
  const saved = read(files.map); // {fetchedAt, coins}: last session's map, for an instant first paint
  let result = saved && saved.coins ? { state: "cached", coins: saved.coins, fetchedAt: saved.fetchedAt, note: null } : { state: "none", coins: [], fetchedAt: null, note: null };
  let lastAttempt = -Infinity, running = null;

  async function get(name) {
    const res = await fetchImpl(`${BASE}${name}?includeEtf=true`, { headers: { "User-Agent": UA, Accept: "application/json" }, signal: AbortSignal.timeout(timeoutMs) });
    if (!res.ok) throw new Error(`${name}: HTTP ${res.status}`);
    const j = await res.json();
    if (!j || j.code !== "000000" || !Array.isArray(j.data) || j.data.length < 50) throw new Error(`${name}: not a product list`);
    return j.data;
  }

  async function doRefresh() {
    const t = now();
    let note = null;
    if (!supply || t - supply.fetchedAt >= staticTtlMs) {
      try {
        const rows = (await get("get-product-static")).filter((p) => p.q === "USDT").map(({ s, b, an, cs, tags, st, etf, q }) => ({ s, b, an, cs, tags, st, etf, q }));
        supply = { fetchedAt: t, rows };
        write(files.static, supply);
      } catch (e) {
        log("static list failed: " + e.message);
        if (!supply) return fail();
        note = `supply and sector data saved ${new Date(supply.fetchedAt).toISOString().slice(0, 16).replace("T", " ")} UTC (Binance not answering)`;
      }
    } else if (result.note) note = result.note;
    try {
      const { coins } = buildCoins(supply.rows, await get("get-product-dynamic"), { topN });
      if (!coins.length) throw new Error("no coins");
      result = { state: "fresh", coins: assignSectors(coins), fetchedAt: t, note };
      write(files.map, { fetchedAt: t, coins: result.coins });
    } catch (e) {
      log("price list failed: " + e.message);
      return fail();
    }
    return result;
  }

  // a failed read keeps what we have: a map from this session turns "stale", a saved one stays "cached"
  function fail() {
    if (result.state === "fresh") result = { ...result, state: "stale" };
    return result;
  }

  return {
    current: () => result,
    // reads only when something is due (after a failure it waits retryMinMs, it does not hammer); concurrent callers share one read
    refresh() {
      if (running) return running;
      if (now() - lastAttempt < (result.state === "fresh" ? dynamicMinMs : retryMinMs)) return Promise.resolve(result);
      lastAttempt = now();
      running = doRefresh().finally(() => { running = null; });
      return running;
    },
  };
}

module.exports = { buildCoins, assignSectors, squarify, layout, summarise, fromLight, toMap, makeMapSource, SECTORS, EXCLUDED_BASES, TOP_N };
