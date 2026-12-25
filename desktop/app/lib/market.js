// Turns the A005 feed (live.json) into what the Market screen shows for one coin. Pure, so it is tested without a window.
export const TURB_LEVELS = ["calm", "normal", "high", "very high"]; // core/meter.py LEVELS

export const fmtPrice = (p) => {
  if (typeof p !== "number" || !Number.isFinite(p)) return "n/a";
  if (p >= 1000) return p.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  if (p >= 10) return p.toFixed(2);
  if (p >= 1) return p.toFixed(4);
  if (!p) return "0";
  if (p < 0) return "n/a";
  const t = p.toFixed(3 - Math.floor(Math.log10(p))); // four digits, never "1e-7"
  return p < 1e-4 ? t.replace(/\.?0+$/, "") : t;
};
// Decimals the exchange really uses for a coin, read from its own numbers, so 66.241 and 66.242 are not both shown as "66.24".
export const decimalsOf = (nums) => {
  let most = 0;
  for (const n of nums) if (Number.isFinite(n)) { const [m, e] = String(n).split("e-"); most = Math.max(most, (m.split(".")[1] || "").length + (e ? +e : 0)); }
  return Math.min(most, 10);
};
export const fixed = (p, d) => (typeof p !== "number" || !Number.isFinite(p) ? "n/a" : p.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d }));
export const fmtQty = (n) => (n >= 1e4 ? fmtCount(n) : n >= 100 ? n.toFixed(0) : n >= 1 ? n.toFixed(2) : n.toFixed(4));
const scaled = (v) => (v >= 100 ? v.toFixed(0) : v >= 10 ? v.toFixed(1) : v.toFixed(2));
export const fmtUsd = (n) => {
  if (typeof n !== "number" || !Number.isFinite(n)) return "n/a";
  const a = Math.abs(n), sign = n < 0 ? "-" : "";
  return sign + "$" + (a >= 1e9 ? scaled(a / 1e9) + "B" : a >= 1e6 ? scaled(a / 1e6) + "M" : a >= 1e3 ? scaled(a / 1e3) + "K" : a.toFixed(0));
};
export const fmtCount = (n) => (n >= 1e9 ? (n / 1e9).toFixed(2) + "B" : n >= 1e6 ? (n / 1e6).toFixed(2) + "M" : n >= 1e3 ? (n / 1e3).toFixed(1) + "K" : n.toFixed(2));
export const fmtPct = (p, d = 2) => (typeof p !== "number" ? "n/a" : (p > 0 ? "+" : "") + p.toFixed(d) + "%");
const signed = (n, d) => (n >= 0 ? "+" : "") + n.toFixed(d);

// The perpetual is not always named like the coin: PEPE trades as 1000PEPE. null = A005 knows no perpetual for it.
export const perpOf = (live, sym) => { const f = live && live.futures && live.futures.symbols && live.futures.symbols[sym]; return f && f.contract ? f.contract.replace(/USDT$/, "/USDT") : null; };
// What the operator typed, as a pair Binance would know ("sol" -> SOL/USDT), or null.
export const typedPair = (text) => { const t = String(text).trim().toUpperCase().replace(/[\s/-]/g, ""); const base = t.endsWith("USDT") && t.length > 5 ? t.slice(0, -4) : t; return /^[\p{Lu}\p{Lo}\p{N}]{2,15}$/u.test(base) ? base + "/USDT" : null; };

// The same for a stock ("tcs.ns") or a currency pair ("eurusd"), as Yahoo knows them.
export const typedSymbol = (cls, text) => { const t = String(text).trim().toUpperCase(); if (cls === "crypto") return typedPair(t); if (cls === "stock") return /^[\^A-Z0-9][A-Z0-9.&=^-]{0,19}$/.test(t) ? t : null; const p = t.replace(/[^A-Z]/g, ""); return p.length === 6 ? p.slice(0, 3) + "/" + p.slice(3) : null; };

// A live price put into the newest candle: [t, o, h, l, c, v]. null = it belongs to a candle that is not on the chart yet. An older price changes nothing.
export const ticked = (last, tick, len) => (!last || !tick || tick.at >= last.timestamp + len ? null : tick.at < last.timestamp ? [last.timestamp, last.open, last.high, last.low, last.close, last.volume]
  : [last.timestamp, last.open, Math.max(last.high, tick.price), Math.min(last.low, tick.price), tick.price, last.volume]);
// Which list a stock stands in: NSE and BSE names end in .NS and .BO.
export const isIndian = (s) => /\.(NS|BO)$/.test(s);
export const fmtMoney = (n, currency) => (typeof n !== "number" || !Number.isFinite(n) ? "n/a" : currency === "INR" ? `${(n / 1e7).toLocaleString("en-IN", { maximumFractionDigits: 0 })} crore` : (n < 0 ? "-" : "") + fmtCount(Math.abs(n)));

export const coinList = (live) => (live && live.futures && live.futures.symbols ? Object.keys(live.futures.symbols) : []);

function futuresRows(f, base) {
  if (!f) return null;
  const rows = [["Mark price", fmtPrice(f.mark_price)], ["Index, basis", `${fmtPrice(f.index_price)}, ${signed(f.basis_bps, 1)} bps`], ["Funding rate", signed(f.funding_rate * 100, 4) + "%"]];
  if (f.open_interest_usd != null) rows.push(["Open interest", `${fmtUsd(f.open_interest_usd)}, ${fmtCount(f.open_interest)} ${base}`]);
  if (f.long_short_ratio != null) rows.push(["Long/short ratio", f.long_short_ratio.toFixed(2)]);
  if (f.liquidations_5m) rows.push(["Liquidations, 5 min", `${fmtUsd(f.liquidations_5m.long_usd)} long, ${fmtUsd(f.liquidations_5m.short_usd)} short`]);
  return rows;
}

// How unusual funding, open interest and the long/short ratio are for this coin (A005 crowding.py). A rank, never a direction.
const CROWD = [["funding", "Funding", (x) => signed(x, 4) + "% per 8 h"], ["oi_change", "Open interest, 24 h", (x) => signed(x, 1) + "%"], ["long_short", "Long/short ratio", (x) => x.toFixed(2)]];
export function crowdRows(f) {
  const c = f && f.crowding;
  if (!c) return null;
  const rows = CROWD.filter(([k]) => c[k]).map(([k, name, show]) => ({ key: k, name, value: show(c[k].value), abovePct: c[k].above_pct, state: c[k].state, days: c[k].days }));
  return rows.length ? rows : null;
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
    futures: futuresRows(fut, base), crowd: crowdRows(fut), oiUsd: (fut && fut.open_interest_usd) || null,
    liqLowerBound: !!(fut && fut.liquidations_5m && fut.liquidations_5m.lower_bound),
    flow: full && full.flow ? { observedS: full.flow.observed_s, takerBuyPct: full.taker_buy_ratio_10s == null ? null : Math.round(full.taker_buy_ratio_10s * 100), net1m: full.flow.delta_1m_usd, net5m: full.flow.observed_s >= 300 ? full.flow.delta_5m_usd : null, bigBuy: big("buy"), bigSell: big("sell") } : null,
    depth: dp ? [...(dp.largest_bids || []).map((d) => ({ side: "bid", price: d.price, usd: d.usd })), ...(dp.largest_asks || []).map((d) => ({ side: "ask", price: d.price, usd: d.usd }))] : [],
    turb: tb ? { level: tb.level, index: TURB_LEVELS.indexOf(tb.level), range24h: tb.range_24h_pct, movePct: tb.move_pct, aheadH: tb.ahead_h, followedPct: tb.followed_pct, anyHourPct: tb.any_hour_pct } : null,
  };
}
