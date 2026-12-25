import { test } from "node:test";
import assert from "node:assert/strict";
import { fmtPrice, fmtUsd, fmtPct, coinView, coinList, TURB_LEVELS, decimalsOf, fixed, typedPair, perpOf } from "../lib/market.js";

test("prices keep sensible decimals at every size", () => {
  assert.equal(fmtPrice(45083.333), "45,083.33");
  assert.equal(fmtPrice(621.2), "621.20");
  assert.equal(fmtPrice(57.35), "57.35");
  assert.equal(fmtPrice(1.23456), "1.2346");
  assert.equal(fmtPrice(0.7519), "0.7519");
  assert.deepEqual([0.00752, 0.12, 0.00000386].map(fmtPrice), ["0.007520", "0.1200", "0.00000386"]); // four digits always, so a price list does not jump about
  assert.equal(fmtPrice(null), "n/a");
  assert.equal(fmtPrice(3e-7), "0.0000003"); // regression: was "3e-7"
  assert.equal(fmtPrice(0), "0");
});

test("a coin's own decimals: neighbouring book levels stay different", () => {
  assert.equal(decimalsOf([66.24, 66.241, 66]), 3);
  assert.equal(decimalsOf([4e-7, 0.000012]), 7);
  assert.deepEqual([fixed(66.24, 3), fixed(47313.1, 2), fixed(null, 2)], ["66.240", "47,313.10", "n/a"]);
});

test("typed coin names become pairs; anything else is refused", () => {
  assert.deepEqual(["sol", " sol/usdt ", "SOLUSDT", "1000pepe", "a b", "x", "../etc", ""].map(typedPair), ["SOL/USDT", "SOL/USDT", "SOL/USDT", "1000PEPE/USDT", "AB/USDT", null, null, null]);
});

test("the perpetual's own name is used (PEPE trades as 1000PEPE)", () => {
  const l = { futures: { symbols: { "PEPE/USDT": { contract: "1000PEPEUSDT" } } } };
  assert.deepEqual([perpOf(l, "PEPE/USDT"), perpOf(l, "X/USDT"), perpOf(null, "X/USDT")], ["1000PEPE/USDT", null, null]);
});

test("money is short: $4.17B, $634M, $49.9M, $135K, $17.5K, $630", () => {
  assert.deepEqual([4.17e9, 634e6, 49.9e6, 135e3, 17485.93, 630].map(fmtUsd), ["$4.17B", "$634M", "$49.9M", "$135K", "$17.5K", "$630"]);
  assert.equal(fmtUsd(undefined), "n/a");
});

test("percent has a sign and two decimals", () => {
  assert.equal(fmtPct(1.4399), "+1.44%");
  assert.equal(fmtPct(-4.2368), "-4.24%");
  assert.equal(fmtPct(0), "0.00%");
});

const book = (p, n, step, q) => Array.from({ length: n }, (_, i) => [+(p + i * step).toFixed(2), q + i]);
const live = {
  as_of: "2026-12-21T17:38:19.179Z",
  symbols: { "ETH/USDT": {
    price: 1482.98, bid: 1482.97, ask: 1482.98, spread_bps: 0.0674, imbalance_10: -0.9,
    book: { bids: book(1482.97, 12, -0.01, 1), asks: book(1482.98, 12, 0.01, 1) }, taker_buy_ratio_10s: 0.4518,
    flow: { observed_s: 900, cvd_usd: 241482, delta_1m_usd: -76672, delta_5m_usd: -159262, large_trades: [
      { side: "buy", price: 1481.68, usd: 129999 }, { side: "sell", price: 1480.67, usd: 101500 }, { side: "buy", price: 1482.9, usd: 223258 }] },
    depth_profile: { largest_bids: [{ price: 1479.32, usd: 329376 }], largest_asks: [{ price: 1484.71, usd: 397440 }, { price: 1487.83, usd: 312125 }] },
    turbulence: { level: "normal", range_24h_pct: 6.06, move_pct: 3, ahead_h: 4, followed_pct: 11.2, any_hour_pct: 10.6 } } },
  light: { "ETH/USDT": { price: 1482.98, change_24h_pct: -4.2368, high_24h: 1559.13, low_24h: 1470, quote_volume_24h: 447699719 },
           "SOL/USDT": { price: 57.35, change_24h_pct: -4.9, high_24h: 60.65, low_24h: 57.19, quote_volume_24h: 125700533 } },
  futures: { symbols: {
    "ETH/USDT": { full: true, mark_price: 1482.3, index_price: 1482.7, basis_bps: -2.74, funding_rate: 1.395e-05, open_interest: 2843271, open_interest_usd: 4212789447, long_short_ratio: 1.7747, imbalance_10: 0.219,
      liquidations_5m: { long_usd: 2841, short_usd: 17485, observed_s: 300, lower_bound: true } },
    "SOL/USDT": { full: false, mark_price: 57.33, index_price: 57.35, basis_bps: -4.07, funding_rate: 4.125e-05 } } },
};

test("a full-tier coin has book, flow, turbulence, resting orders and futures rows", () => {
  const v = coinView(live, "ETH/USDT");
  assert.equal(v.full, true);
  assert.equal(v.price, 1482.98);
  assert.equal(v.volumeUsd, 447699719);
  assert.equal(v.asks.length, 8);
  assert.equal(v.bids.length, 8);
  assert.equal(Math.max(...v.asks.map((a) => a.share), ...v.bids.map((b) => b.share)), 1); // widest bar fills the row
  assert.equal(v.flow.takerBuyPct, 45);
  assert.deepEqual([v.flow.bigBuy.usd, v.flow.bigSell.usd], [223258, 101500]); // largest of each side
  assert.deepEqual(v.depth.map((d) => d.side), ["bid", "ask", "ask"]);
  assert.equal(v.turb.index, TURB_LEVELS.indexOf("normal"));
  assert.ok(v.futures.some(([k, val]) => k === "Funding rate" && val === "+0.0014%"));
  assert.ok(v.futures.some(([k]) => k === "Liquidations, 5 min"));
  assert.deepEqual(v.imbalance, { spot: -0.9, futures: 0.219 });
});

test("a light coin keeps price, change and the four futures rows, and says the rest is missing", () => {
  const v = coinView(live, "SOL/USDT");
  assert.equal(v.full, false);
  assert.equal(v.flow, null); assert.equal(v.turb, null); assert.equal(v.asks, null);
  assert.deepEqual(v.futures.map(([k]) => k), ["Mark price", "Index, basis", "Funding rate"]);
  assert.equal(v.changePct, -4.9);
});

test("crowding: the rank against the coin's own past, only for what was measured", () => {
  const with_ = structuredClone(live);
  with_.futures.symbols["SOL/USDT"].crowding = { as_of_ms: 1, funding: { value: -0.0123, above_pct: 2.1, state: "low", days: 90 }, oi_change: null, long_short: { value: 1.3987, above_pct: 60, state: "usual", days: 30 } };
  const got = coinView(with_, "SOL/USDT").crowd;
  assert.deepEqual(got.map((r) => [r.key, r.value, r.abovePct, r.state]), [["funding", "-0.0123% per 8 h", 2.1, "low"], ["long_short", "1.40", 60, "usual"]]);
  assert.equal(coinView(live, "ETH/USDT").crowd, null); // an older feed without the field
});

test("a coin nobody follows returns null, not a half-empty page", () => {
  assert.equal(coinView(live, "DOGE/USDT"), null);
  assert.equal(coinView(null, "ETH/USDT"), null);
});

test("the coin row is the futures coins in the feed's order", () => {
  assert.deepEqual(coinList(live), ["ETH/USDT", "SOL/USDT"]);
  assert.deepEqual(coinList({}), []);
});

test("turbulence with a level the screen does not know is shown as unknown, not as calm", () => {
  const odd = structuredClone(live);
  odd.symbols["ETH/USDT"].turbulence.level = "extreme";
  assert.equal(coinView(odd, "ETH/USDT").turb.index, -1);
});

test("a coin named in another script can be typed", () => {
  assert.equal(typedPair("币安人生"), "币安人生/USDT"); // T01 traded it and the app could not open it (2026-12-23)
  assert.equal(typedPair("a&b"), null);
});
