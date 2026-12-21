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

test("a feed without these parts gives empty lists and null breadth, never a crash", () => {
  const v = homeView({});
  assert.equal(v.breadth, null);
  assert.deepEqual([v.pressure, v.gainers, v.losers, v.leverage], [[], [], [], []]);
  assert.equal(homeView(null), null);
});
