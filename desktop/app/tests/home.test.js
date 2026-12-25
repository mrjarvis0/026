import { test } from "node:test";
import assert from "node:assert/strict";
import { homeView } from "../lib/home.js";

const live = {
  overview: { coins: 50, priced: 49, median_change_24h_pct: -4.03, btc_change_24h_pct: -3.67, beating_btc_24h: 22 },
  light: {
    "BTC/USDT": { price: 45000, change_24h_pct: -3.67 }, "ETH/USDT": { price: 1480, change_24h_pct: -4.2 }, "HOME/USDT": { price: 0.0075, change_24h_pct: 144.2 },
    "SOL/USDT": { price: 57, change_24h_pct: -4.9 }, "XRP/USDT": { price: 0.75, change_24h_pct: -4.5 }, "ZEC/USDT": { price: 621, change_24h_pct: -6.7 },
    "ADA/USDT": { price: 0.4, change_24h_pct: 1.5 }, "DOGE/USDT": { price: 0.1, change_24h_pct: null },
  },
  symbols: { "BTC/USDT": { taker_buy_ratio_10s: 0.501 }, "ETH/USDT": { taker_buy_ratio_10s: 0.1475 } },
  futures: { symbols: {
    "BTC/USDT": { open_interest_usd: 9.1e9, funding_rate: 5.7e-05 }, "ETH/USDT": { open_interest_usd: 4.2e9, funding_rate: 1.4e-05 }, "SOL/USDT": { funding_rate: 4e-05 } } },
};

test("breadth comes from A005's own overview numbers", () => {
  const v = homeView(live);
  assert.deepEqual(v.breadth, { priced: 49, beating: 22, medianPct: -4.03, btcPct: -3.67 });
});

test("pressure is the buyers' share of taker volume for the coins A005 streams in full", () => {
  assert.deepEqual(homeView(live).pressure, [{ base: "BTC", pct: 50 }, { base: "ETH", pct: 15 }]);
});

test("movers are the three biggest risers and fallers by 24 h price change; a missing change is skipped, not read as zero", () => {
  const v = homeView(live);
  assert.deepEqual(v.gainers.map((x) => x.base), ["HOME", "ADA", "BTC"]);
  assert.deepEqual(v.losers.map((x) => x.base), ["ZEC", "SOL", "XRP"]);
  assert.ok(![...v.gainers, ...v.losers].some((x) => x.base === "DOGE"));
});

test("leverage lists only coins that have open interest, BTC first", () => {
  assert.deepEqual(homeView(live).leverage, [{ base: "BTC", oiUsd: 9.1e9, funding: 5.7e-05 }, { base: "ETH", oiUsd: 4.2e9, funding: 1.4e-05 }]);
});

test("coins far from their own usual are listed, whichever way, and nothing is said without a reading", () => {
  const c = (above, state) => ({ funding: { value: 0.01, above_pct: 50, state: "usual", days: 90 }, oi_change: { value: 31.24, above_pct: above, state, days: 29 }, long_short: null });
  const v = homeView({ futures: { symbols: { "NEAR/USDT": { crowding: c(99.1, "high") }, "BTC/USDT": { crowding: c(40, "usual") }, "SOL/USDT": {} } } });
  assert.deepEqual(v.crowded.map((r) => [r.base, r.key, r.value, r.state]), [["NEAR", "oi_change", "+31.2%", "high"]]);
  assert.deepEqual(homeView(live).crowded, []);
});

test("regression: a feed that has no prices yet shows no breadth, not 'null of 0'", () => {
  assert.equal(homeView({ overview: { priced: 0, beating_btc_24h: null } }).breadth, null);
});

test("a feed without these parts gives empty lists and null breadth, never a crash", () => {
  const v = homeView({});
  assert.equal(v.breadth, null);
  assert.deepEqual([v.pressure, v.gainers, v.losers, v.leverage], [[], [], [], []]);
  assert.equal(homeView(null), null);
});

import { flowView } from "../lib/home.js";

const NOW = Date.parse("2026-12-22T02:30:00Z");
const win = (net, tiers = {}) => ({ net, bought: 1000, sold: -400, coinsBought: 3, coinsSold: 2, coins: 5, buyShare: 0.52,
  tiers: { top20: { net: 10, bought: 500, sold: -100, coinsBought: 2, coinsSold: 1, coins: 3 }, r21_100: { net: 5, bought: 300, sold: -200, coinsBought: 1, coinsSold: 1, coins: 2 }, r101_200: { net: 0, bought: 0, sold: 0, coinsBought: 0, coinsSold: 0, coins: 0 }, ...tiers } });
const coin = (symbol, rank, net24, extra = {}) => ({ symbol, rank, mcRank: rank, quoteVolume24h: 5e8, thin: false, net: { "1h": 1, "4h": 2, "24h": net24, "7d": 3 }, buyShare24h: 0.5, spark: [1, 2, 3], ...extra });
const feeds = {
  flow: { ok: true, data: { asOf: "2026-12-22T02:00:00+00:00", windowEnd: "2026-12-22T02:00:00+00:00", source: { rank: "market_cap", universe: 5, ok: 5, mcRanked: 4, failed: [] },
    windows: { "1h": win(1), "4h": win(2), "24h": win(-149), "7d": win(3) },
    coins: [coin("BTC", 1, -87), coin("ETH", 2, 40), coin("XRP", 3, 30), coin("SOL", 4, null), coin("DOGE", 5, -20), coin("ADA", 6, 10), coin("LINK", 7, -5)] } },
  topTraders: { ok: true, data: { asOf: "2026-12-22T02:00:00+00:00", aggregate: { longPct: 62, coins: 20 }, coins: [{ symbol: "BTC", longPct: 67.1 }, { symbol: "ETH", longPct: 40.2 }] } },
  stablecoin: { ok: true, data: { asOf: "2026-12-22T02:20:00+00:00", totalUsd: 280.9e9, change24hUsd: 6e8, topMinted: [], topBurned: [] } },
};

test("the chosen window's numbers are used, and its age comes from the collector's own asOf", () => {
  const v = flowView(feeds, "24h", NOW);
  assert.equal(v.flow.win.net, -149);
  assert.equal(v.flow.ageMs, 30 * 60e3);
  assert.equal(v.flow.stale, false);
  assert.equal(flowView(feeds, "1h", NOW).flow.win.net, 1);
});

test("a collector that stopped for over 90 minutes is stale, not hidden", () => {
  assert.equal(flowView(feeds, "24h", NOW + 2 * 3600e3).flow.stale, true);
});

test("top 3 buying and selling skip coins without a number and keep each side's own sign", () => {
  const v = flowView(feeds, "24h", NOW);
  assert.deepEqual(v.buying.map((c) => c.symbol), ["ETH", "XRP", "ADA"]);
  assert.deepEqual(v.selling.map((c) => c.symbol), ["BTC", "DOGE", "LINK"]);
  assert.ok(v.buying.every((c) => c.net > 0) && v.selling.every((c) => c.net < 0));
});

test("top-trader share joins by symbol; a coin without a perpetual has none", () => {
  const v = flowView(feeds, "24h", NOW);
  assert.equal(v.selling[0].topLong, 67.1);
  assert.equal(v.buying[1].topLong, null);
});

test("the ladder is the top 20 by rank, in rank order, without coins that have no number", () => {
  const v = flowView(feeds, "24h", NOW);
  assert.deepEqual(v.ladder.map((c) => c.symbol), ["BTC", "ETH", "XRP", "DOGE", "ADA", "LINK"]);
});

test("a feed that is missing or broken gives null and its reason, never zeros", () => {
  const v = flowView({ flow: { ok: false, error: "flow.json not found: its collector has not run yet" }, topTraders: { ok: false, error: "x" }, stablecoin: { ok: false, error: "y" } }, "24h", NOW);
  assert.equal(v.flow, null); assert.equal(v.flowError, "flow.json not found: its collector has not run yet");
  assert.deepEqual([v.buying, v.selling, v.ladder], [[], [], []]);
  assert.equal(v.top, null); assert.equal(v.supply, null);
});

test("supply and top-trader aggregate carry their own ages", () => {
  const v = flowView(feeds, "24h", NOW);
  assert.equal(v.supply.change24hUsd, 6e8); assert.equal(v.supply.ageMs, 10 * 60e3);
  assert.deepEqual([v.top.longPct, v.top.coins], [62, 20]);
});

test("tier boxes name the biggest coins on each side", () => {
  const f = structuredClone(feeds);
  f.flow.data.coins = [coin("BTC", 1, 50), coin("ETH", 2, 40), coin("XRP", 3, 30), coin("DOGE", 4, 20), coin("AAA", 30, -9), coin("BBB", 31, -3)];
  const v = flowView(f, "24h", NOW);
  assert.deepEqual(v.tierCoins.top20.bought, ["BTC", "ETH", "XRP"]);
  assert.deepEqual(v.tierCoins.r21_100.sold, ["AAA", "BBB"]);
  assert.deepEqual(v.tierCoins.r101_200.bought, []);
});
