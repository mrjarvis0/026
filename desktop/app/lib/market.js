// Turns the A005 feed (live.json) into what the Market screen shows for one coin. Pure, so it is tested without a window.
export const TURB_LEVELS = ["calm", "normal", "high", "very high"]; // core/meter.py LEVELS

export const fmtPrice = (p) => {
  if (typeof p !== "number" || !Number.isFinite(p)) return "n/a";
  if (p >= 1000) return p.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  if (p >= 10) return p.toFixed(2);
  if (p >= 1) return p.toFixed(4);
  return String(+p.toPrecision(4));
};
const scaled = (v) => (v >= 100 ? v.toFixed(0) : v >= 10 ? v.toFixed(1) : v.toFixed(2));
export const fmtUsd = (n) => {
  if (typeof n !== "number" || !Number.isFinite(n)) return "n/a";
  const a = Math.abs(n), sign = n < 0 ? "-" : "";
  return sign + "$" + (a >= 1e9 ? scaled(a / 1e9) + "B" : a >= 1e6 ? scaled(a / 1e6) + "M" : a >= 1e3 ? scaled(a / 1e3) + "K" : a.toFixed(0));
};
const fmtCount = (n) => (n >= 1e9 ? (n / 1e9).toFixed(2) + "B" : n >= 1e6 ? (n / 1e6).toFixed(2) + "M" : n >= 1e3 ? (n / 1e3).toFixed(1) + "K" : n.toFixed(2));
export const fmtPct = (p, d = 2) => (typeof p !== "number" ? "n/a" : (p > 0 ? "+" : "") + p.toFixed(d) + "%");
const signed = (n, d) => (n >= 0 ? "+" : "") + n.toFixed(d);

export const coinList = (live) => (live && live.futures && live.futures.symbols ? Object.keys(live.futures.symbols) : []);

function futuresRows(f, base) {
  if (!f) return null;
  const rows = [["Mark price", fmtPrice(f.mark_price)], ["Index, basis", `${fmtPrice(f.index_price)}, ${signed(f.basis_bps, 1)} bps`], ["Funding rate", signed(f.funding_rate * 100, 4) + "%"]];
  if (f.open_interest_usd != null) rows.push(["Open interest", `${fmtUsd(f.open_interest_usd)}, ${fmtCount(f.open_interest)} ${base}`]);
  if (f.long_short_ratio != null) rows.push(["Long/short ratio", f.long_short_ratio.toFixed(2)]);
  if (f.liquidations_5m) rows.push(["Liquidations, 5 min", `${fmtUsd(f.liquidations_5m.long_usd)} long, ${fmtUsd(f.liquidations_5m.short_usd)} short`]);
  return rows;
}

export function coinView(live, sym) {
  if (!live) return null;
  const full = live.symbols && live.symbols[sym], light = (live.light && live.light[sym]) || null, fut = (live.futures && live.futures.symbols && live.futures.symbols[sym]) || null;
  if (!full && !light && !fut) return null;
  const base = sym.split("/")[0], book = full && full.book;
  let asks = null, bids = null;
  if (book) {
    const a = book.asks.slice(0, 8), b = book.bids.slice(0, 8), top = Math.max(...a.map((x) => x[1]), ...b.map((x) => x[1]));
    asks = a.map(([p, q]) => ({ p, q, share: q / top })); bids = b.map(([p, q]) => ({ p, q, share: q / top }));
  }
  const big = (side) => { const t = ((full && full.flow && full.flow.large_trades) || []).filter((x) => x.side === side).sort((x, y) => y.usd - x.usd)[0]; return t || null; };
  const dp = (full && full.depth_profile) || null, tb = full && full.turbulence;
  return {
    sym, base, full: !!full,
    price: full ? full.price : light && light.price, changePct: light ? light.change_24h_pct : null, high: light ? light.high_24h : null, low: light ? light.low_24h : null,
    volumeUsd: light ? light.quote_volume_24h : null, spreadBps: full ? full.spread_bps : null,
    asks, bids, imbalance: full ? { spot: full.imbalance_10 ?? null, futures: fut && fut.imbalance_10 != null ? fut.imbalance_10 : null } : null,
    futures: futuresRows(fut, base),
    liqLowerBound: !!(fut && fut.liquidations_5m && fut.liquidations_5m.lower_bound),
    flow: full && full.flow ? { observedS: full.flow.observed_s, takerBuyPct: full.taker_buy_ratio_10s == null ? null : Math.round(full.taker_buy_ratio_10s * 100), net1m: full.flow.delta_1m_usd, net5m: full.flow.observed_s >= 300 ? full.flow.delta_5m_usd : null, bigBuy: big("buy"), bigSell: big("sell") } : null,
    depth: dp ? [...(dp.largest_bids || []).map((d) => ({ side: "bid", price: d.price, usd: d.usd })), ...(dp.largest_asks || []).map((d) => ({ side: "ask", price: d.price, usd: d.usd }))] : [],
    turb: tb ? { level: tb.level, index: TURB_LEVELS.indexOf(tb.level), range24h: tb.range_24h_pct, movePct: tb.move_pct, aheadH: tb.ahead_h, followedPct: tb.followed_pct, anyHourPct: tb.any_hour_pct } : null,
  };
}
