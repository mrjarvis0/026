// What Home can show from A005's live.json today. Pure, so it is tested without a window.
const base = (s) => s.split("/")[0];

export function homeView(live) {
  if (!live) return null;
  const o = live.overview;
  const light = Object.entries(live.light || {}).filter(([, v]) => v && typeof v.change_24h_pct === "number");
  const byChange = [...light].sort((a, b) => b[1].change_24h_pct - a[1].change_24h_pct);
  const mover = ([s, v]) => ({ base: base(s), pct: v.change_24h_pct, price: v.price });
  const rank = (s) => (s === "BTC/USDT" ? 0 : s === "ETH/USDT" ? 1 : 2);
  return {
    breadth: o ? { priced: o.priced, beating: o.beating_btc_24h, medianPct: o.median_change_24h_pct, btcPct: o.btc_change_24h_pct } : null,
    pressure: Object.entries(live.symbols || {}).filter(([, v]) => typeof v.taker_buy_ratio_10s === "number").sort((a, b) => rank(a[0]) - rank(b[0])).map(([s, v]) => ({ base: base(s), pct: Math.round(v.taker_buy_ratio_10s * 100) })),
    gainers: byChange.slice(0, 3).map(mover),
    losers: byChange.slice(-3).reverse().map(mover),
    leverage: Object.entries((live.futures && live.futures.symbols) || {}).filter(([, v]) => v.open_interest_usd != null).sort((a, b) => rank(a[0]) - rank(b[0])).map(([s, v]) => ({ base: base(s), oiUsd: v.open_interest_usd, funding: v.funding_rate })),
  };
}
