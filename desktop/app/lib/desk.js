// The paper bot (T01) and the operator's own trade plan, turned into rows and numbers for the terminal. Pure, so it is tested without a window.
const ctx = (p) => { try { return JSON.parse(p.entry_context || "{}") || {}; } catch { return {}; } };
const gross = (side, entry, price, qty) => (side === "buy" ? price - entry : entry - price) * qty;
const trades = (part) => (part && part.trades) || [];
export const base = (sym) => sym.split("/")[0];

// Open paper trades of both books. priceOf(symbol, book) -> number | null. Profit is before fees, as T01 reports it.
export function openRows(d, priceOf) {
  const spot = (d.spotOpen ? d.spotOpen.positions : []).map((p) => [p, "spot"]), fut = (d.futures ? d.futures.open : []).map((p) => [p, "futures"]);
  return [...spot, ...fut].map(([p, book]) => {
    const now = book === "futures" && p.mark ? p.mark : priceOf(p.symbol, book), at = (x) => (x ? gross(p.side, p.entry_price, x, p.quantity) : null);
    return { id: p.id, book, symbol: p.symbol, long: p.side === "buy", qty: p.quantity, entry: p.entry_price, now: now ?? null, stop: p.stop_loss, target: p.take_profit,
      pnl: at(now), ifStop: at(p.stop_loss), ifTarget: at(p.take_profit), openedAt: p.opened_at, factor: p.entry_factor, regime: p.entry_regime, reason: p.entry_reason };
  });
}

export function closedRows(d) {
  return [...trades(d.spotTrades).map((t) => ({ ...t, book: "spot" })), ...trades(d.futTrades).map((t) => ({ ...t, book: "futures" }))]
    .filter((t) => t.status === "closed" && t.exit_reason !== "reset" && t.closed_at).sort((a, b) => (a.closed_at < b.closed_at ? 1 : -1));
}

// Money the bot lost (or won) today, UTC, the day T01's own loss limit counts.
export const todayPnl = (closed, book, now = Date.now()) => { const day = new Date(now).toISOString().slice(0, 10); return closed.filter((t) => t.book === book && t.closed_at.startsWith(day)).reduce((s, t) => s + (t.pnl || 0), 0); };

// The capital T01's size rules work with: cash plus what the open trades hold. It changes only when a trade opens or closes.
export function capitals(d) {
  const held = (ps, lev) => ps.reduce((s, p) => s + (p.quantity * p.entry_price) / (lev ? ctx(p).lev || 1 : 1), 0), r = (x) => Math.round(x * 100) / 100;
  return { spot: d.balance ? r(d.balance.paper_balance + held(d.spotOpen ? d.spotOpen.positions : [], false)) : null, futures: d.futures ? r(d.futures.balance + held(d.futures.open, true)) : null };
}

// Why the futures desk did not open the strongest signals of its last scan. true | false | null (not known) per rule; `why` is the first rule that said no.
export function whyFutures(d, rules, capital, priceOf) {
  const f = d.futures, scan = f && f.last_scan;
  if (!scan || !scan.top || !rules) return [];
  const thr = f.settings.net_threshold, b = rules.futures, held = new Set(f.open.map((p) => p.symbol)), on = !!(d.status.running && d.status.trading_allowed);
  return scan.top.map((s) => {
    const price = priceOf(s.symbol, "futures"), strong = s.action !== "hold" && Math.abs(s.net || 0) >= thr;
    const cheap = !rules.priceBelowCapital ? true : price == null ? null : price < capital, size = b.perTrade >= b.minOrder - 1e-9;
    const why = held.has(s.symbol) ? "Already open" : !strong ? `Signal too weak (needs ${thr.toFixed(1)})` : cheap === false ? `Coin costs more than your ${capital.toFixed(0)} USDT`
      : !size ? `Order ${+b.perTrade.toFixed(2)} USDT, minimum is ${+b.minOrder.toFixed(2)}` : !on ? d.status.halt_reason || "Bot is off" : f.open.length >= b.slots ? "All trade slots are full" : "Passed these rules; T01 checks fees, stop distance and paused coins after them";
    return { symbol: s.symbol, side: s.action === "buy" ? "Long" : s.action === "sell" ? "Short" : "None", strength: Math.abs(s.net || 0), strong, cheap, size, on, why };
  });
}

// The spot bot says the same thing every 14 s: one line per message, with how often and when last. Newest first.
export function botLog(d) {
  const seen = new Map();
  for (const a of (d.activity ? d.activity.activity : [])) {
    if (a.level === "scan" && !a.message.startsWith("SCAN ")) continue;
    const text = a.message.replace(/^\[PAPER\]\s*/, ""), g = seen.get(text);
    if (g) { g.n++; if (a.ts > g.ts) g.ts = a.ts; } else seen.set(text, { text, level: a.level, ts: a.ts, n: 1 });
  }
  return [...seen.values()].sort((a, b) => (a.ts < b.ts ? 1 : -1));
}

// The operator's own plan: what the stop costs and the target pays, bare and with costs (% of the size, in and out). Returns {error} in plain words when the prices cannot belong together.
export function planMath({ side, entry, stop, target, size, cost = 0 }) {
  const n = (v) => (v === "" || v == null ? null : Number(v)), [e, s, t, z] = [entry, stop, target, size].map(n), long = side === "long";
  if ([e, s, t, z].some((v) => v !== null && !(Number.isFinite(v) && v > 0))) return { error: "Prices and size must be positive numbers." };
  if (e === null) return s !== null || t !== null ? { error: "Fill the entry price first." } : {};
  if (s !== null && (long ? s >= e : s <= e)) return { error: `The stop of a ${side} must be ${long ? "below" : "above"} the entry.` };
  if (t !== null && (long ? t <= e : t >= e)) return { error: `The target of a ${side} must be ${long ? "above" : "below"} the entry.` };
  const pct = (x) => (x === null ? null : (Math.abs(x - e) / e) * 100), riskPct = pct(s), gainPct = pct(t), usd = (p) => (p === null || z === null ? null : (z * p) / 100);
  const loss = riskPct === null ? null : riskPct + cost, win = gainPct === null ? null : gainPct - cost;
  return { riskPct, gainPct, risk: usd(riskPct), gain: usd(gainPct), rr: riskPct && gainPct ? gainPct / riskPct : null, lossPct: loss, winPct: win, lossNet: usd(loss), winNet: usd(win), rrNet: loss && win !== null ? win / loss : null };
}

// Cents matter on a 1 USDT trade: four decimals below 1.
export const money = (v) => (v == null ? "n/a" : (v > 0 ? "+" : v < 0 ? "-" : "") + Math.abs(v).toFixed(v && Math.abs(v) < 1 ? 4 : 2));
