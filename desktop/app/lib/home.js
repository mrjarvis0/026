// What Home can show from A005's live.json today. Pure, so it is tested without a window.
import { crowdRows } from "./market.js";
const base = (s) => s.split("/")[0];

export function homeView(live) {
  if (!live) return null;
  const o = live.overview;
  const light = Object.entries(live.light || {}).filter(([, v]) => v && typeof v.change_24h_pct === "number");
  const byChange = [...light].sort((a, b) => b[1].change_24h_pct - a[1].change_24h_pct);
  const mover = ([s, v]) => ({ base: base(s), pct: v.change_24h_pct, price: v.price });
  const rank = (s) => (s === "BTC/USDT" ? 0 : s === "ETH/USDT" ? 1 : 2);
  return {
    breadth: o && o.priced ? { priced: o.priced, beating: o.beating_btc_24h, medianPct: o.median_change_24h_pct, btcPct: o.btc_change_24h_pct } : null,
    pressure: Object.entries(live.symbols || {}).filter(([, v]) => typeof v.taker_buy_ratio_10s === "number").sort((a, b) => rank(a[0]) - rank(b[0])).map(([s, v]) => ({ base: base(s), pct: Math.round(v.taker_buy_ratio_10s * 100) })),
    gainers: byChange.slice(0, 3).map(mover),
    losers: byChange.slice(-3).reverse().map(mover),
    crowded: Object.entries((live.futures && live.futures.symbols) || {}).flatMap(([s, v]) => (crowdRows(v) || []).filter((r) => r.state !== "usual").map((r) => ({ base: base(s), ...r }))),
    leverage: Object.entries((live.futures && live.futures.symbols) || {}).filter(([, v]) => v.open_interest_usd != null).sort((a, b) => rank(a[0]) - rank(b[0])).map(([s, v]) => ({ base: base(s), oiUsd: v.open_interest_usd, funding: v.funding_rate })),
  };
}

// The three collector feeds (flow, top traders, stablecoin supply) as the Home screen shows them for one window.
const STALE_MS = 90 * 60e3; // collectors run every 30 to 60 minutes; three missed runs is "stopped"
const TIER_RANGES = { top20: [1, 20], r21_100: [21, 100], r101_200: [101, 200] };

export function flowView(feeds, win, now = Date.now()) {
  const f = feeds && feeds.flow, t = feeds && feeds.topTraders, s = feeds && feeds.stablecoin;
  const age = (iso) => now - Date.parse(iso);
  const out = { flow: null, flowError: f && !f.ok ? f.error : null, buying: [], selling: [], ladder: [], tierCoins: { top20: { bought: [], sold: [] }, r21_100: { bought: [], sold: [] }, r101_200: { bought: [], sold: [] } }, top: null, supply: null };
  if (f && f.ok && f.data.windows && f.data.windows[win]) {
    const d = f.data, ageMs = age(d.asOf);
    out.flow = { win: d.windows[win], ageMs, stale: ageMs > STALE_MS, windowEnd: d.windowEnd, source: d.source };
    const longBy = Object.fromEntries(((t && t.ok && t.data.coins) || []).map((c) => [c.symbol, c.longPct]));
    const rows = d.coins.filter((c) => typeof c.net[win] === "number").map((c) => ({ symbol: c.symbol, rank: c.rank, net: c.net[win], buyShare: c.buyShare24h, spark: c.spark, thin: c.thin, topLong: longBy[c.symbol] ?? null }));
    const byNet = [...rows].sort((a, b) => b.net - a.net);
    out.buying = byNet.filter((c) => c.net > 0).slice(0, 3);
    out.selling = byNet.filter((c) => c.net < 0).slice(-3).reverse();
    out.ladder = rows.filter((c) => c.rank <= 20).sort((a, b) => a.rank - b.rank);
    for (const [name, [lo, hi]] of Object.entries(TIER_RANGES)) {
      const inTier = byNet.filter((c) => c.rank >= lo && c.rank <= hi);
      out.tierCoins[name] = { bought: inTier.filter((c) => c.net > 0).slice(0, 3).map((c) => c.symbol), sold: inTier.filter((c) => c.net < 0).slice(-3).reverse().map((c) => c.symbol) };
    }
  }
  if (t && t.ok && t.data.aggregate) out.top = { ...t.data.aggregate, ageMs: age(t.data.asOf), stale: age(t.data.asOf) > STALE_MS };
  if (s && s.ok) out.supply = { totalUsd: s.data.totalUsd, change24hUsd: s.data.change24hUsd, ageMs: age(s.data.asOf), stale: age(s.data.asOf) > 2 * STALE_MS };
  return out;
}
