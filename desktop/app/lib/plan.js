// The operator's own plan: what a trade with this stop and target did in the past, how big it may be, and whether it fits his limits. Pure.
export const marketOf = (cls, perp) => (cls === "crypto" ? (perp ? "perp" : "spot") : cls);
export const unitOf = (cls, pair) => (cls === "crypto" ? "USDT" : /\.(NS|BO)$/.test(pair) ? "INR" : "USD");

// Candle length, candles ahead, candles of past, and how long that is in words. The same nine that research/trade_test measured.
export const RUNS = {
  crypto: { intraday: ["15m", 96, 5760, "24 hours"], swing: ["1h", 168, 8760, "7 days"], position: ["1d", 30, 500, "30 days"] },
  stock: { intraday: ["1h", 7, 1720, "one session"], swing: ["1h", 35, 1720, "5 sessions"], position: ["1d", 21, 1250, "21 sessions"] },
  fx: { intraday: ["1h", 24, 6200, "24 hours"], swing: ["1h", 120, 6200, "5 days"], position: ["1d", 21, 1250, "21 days"] },
};
// research/trade_test/results_*.json: how many points the odds were off on average, and on how many old trades that was checked.
export const CHECKED = { crypto_intraday: [4.5, 480], crypto_swing: [2.9, 480], crypto_position: [6.4, 461], stock_intraday: [1.5, 500], stock_swing: [5.1, 500], stock_position: [2.2, 480], fx_intraday: [0.9, 480], fx_swing: [3.8, 480], fx_position: [3, 480] };

// Every past stretch of `ahead` candles, stretched or shrunk to today's volatility, and what the plan would have met in it.
// candles: finished ones only, oldest first. Stop and target in one candle count as the stop; a jump over the stop is paid at the price after the jump.
// Returns shares of target, stop and neither, the average result in % of the size after `cost` (% in and out), and how sure that is.
export function odds(candles, { side, entry, stop, target, cost = 0 }, ahead, back) {
  const x = candles.slice(-(back + ahead + 1)), n = x.length, t = n - 1, long = side === "long", dir = long ? 1 : -1;
  if (n < 4 * ahead + 2) return null;
  const S = Math.abs(Math.log(stop / entry)), T = Math.abs(Math.log(target / entry)), O = new Float64Array(n), H = new Float64Array(n), L = new Float64Array(n), C = new Float64Array(n), vol = new Float64Array(n);
  let run = 0;
  for (let i = 0; i < n; i++) {
    [O[i], H[i], L[i], C[i]] = x[i].slice(1, 5).map(Math.log);
    run += (x[i][2] - x[i][3]) / x[i][4];
    if (i >= ahead) run -= (x[i - ahead][2] - x[i - ahead][3]) / x[i - ahead][4];
    vol[i] = run / ahead;
  }
  let hit = 0, lost = 0, sum = 0, sq = 0, m = 0;
  for (let s = Math.max(ahead, t - back); s < t - ahead; s++) { // the whole stretch ends at or before the newest candle
    const f = vol[t] / vol[s], ss = S / f, tt = T / f;
    if (!(f > 0 && Number.isFinite(f))) continue;
    let move = null;
    for (let j = s + 1; j <= s + ahead && move === null; j++) {
      const worst = dir * ((long ? L[j] : H[j]) - C[s]), best = dir * ((long ? H[j] : L[j]) - C[s]);
      if (worst <= -ss) { move = Math.min(-ss, dir * (O[j] - C[s])) * f; lost++; } else if (best >= tt) { move = T; hit++; }
    }
    if (move === null) move = dir * (C[s + ahead] - C[s]) * f;
    const pct = 100 * dir * (Math.exp(dir * move) - 1) - cost;
    sum += pct; sq += pct * pct; m++;
  }
  if (!m) return null;
  const free = Math.max(1, Math.floor(m / ahead)), half = (p) => 100 * 1.96 * Math.sqrt((p * (1 - p)) / free), h = hit / m, l = lost / m, avg = sum / m; // stretches overlap: only m / ahead of them are separate
  return { target: 100 * h, stop: 100 * l, neither: 100 * (1 - h - l), targetPm: half(h), stopPm: half(l), avg, avgPm: 1.96 * Math.sqrt(Math.max(0, sq / m - avg * avg) / free), n: m, free, from: x[0][0], to: x[t][0] };
}

// The same stop with other targets, so he sees what a nearer or farther target does. r: reward for 1 of risk, before costs.
export function ladder({ side, entry, stop, target }) {
  const e = Number(entry), risk = e - Number(stop), own = (Number(target) - e) / risk;
  return [{ own: true, r: own, target: Number(target) }, ...[1, 1.5, 2, 3].filter((r) => Math.abs(r - own) > 0.05).map((r) => ({ r, target: e + r * risk }))].filter((x) => x.target > 0 && (side === "long") === (x.target > e)).sort((a, b) => a.r - b.r);
}

/* ---- limits ---- */
export const COST = { spot: 0.2, perp: 0.1, stock: 0.05, fx: 0.02 }; // % of the size, in and out. Binance's normal fee for coins; for the others a guess the operator can change
export const NO_LIMITS = { wallet: "", maxLoss: "", dayLoss: "", maxTrades: "", minRr: "" };
const num = (v) => { const n = Number(v); return v === "" || v == null || !(n > 0) || !Number.isFinite(n) ? null : n; };

// The size at which the stop, with costs, loses exactly the most he allows; never more than the wallet where nothing is borrowed.
export function sizeFor({ riskPct, cost, limits, borrowed }) {
  const max = num(limits.maxLoss), wallet = num(limits.wallet);
  if (max === null || !riskPct) return null;
  const s = max / ((riskPct + cost) / 100);
  return !borrowed && wallet !== null ? Math.min(s, wallet) : s;
}

// Today's trades from the Journal, in the same money. Results are not in the Journal, so each one counts as if its stop was hit.
export function dayOf(trades, unit, now, cost) {
  const day = new Date(now).toISOString().slice(0, 10), out = { n: 0, loss: 0, open: 0 };
  for (const t of trades) {
    const cls = t.market === "stock" ? "stock" : t.market === "forex" ? "fx" : "crypto", c = cost[t.market === "futures" ? "perp" : t.market === "forex" ? "fx" : t.market];
    if (new Date(t.created_at * 1000).toISOString().slice(0, 10) !== day || unitOf(cls, t.coin) !== unit) continue;
    out.n++;
    if (t.entry && t.stop && t.size) out.loss += t.size * (Math.abs(t.stop / t.entry - 1) + c / 100); else out.open++; // no stop or size: its loss is not known
  }
  return out;
}

// Each limit he has set: { ok: true | false | null (cannot be told yet), text }.
export function checks({ m, size, limits, day, unit, borrowed }) {
  const out = [], z = num(size), f = (x) => x.toFixed(2), loss = m.lossNet, all = loss == null ? null : loss + day.loss;
  const add = (key, say) => { const max = num(limits[key]); if (max !== null) { const [ok, text] = say(max); out.push({ ok, text }); } }; // say() only runs for a limit he has set
  add("maxLoss", (x) => (loss == null ? [null, "Loss for this trade: needs stop and size"] : [loss <= x * 1.0001, `Loses ${f(loss)} of ${f(x)} ${unit} allowed`]));
  if (!borrowed) add("wallet", (x) => (z === null ? [null, "Wallet: needs a size"] : [z <= x * 1.0001, `Uses ${f(z)} of ${f(x)} ${unit}`]));
  add("dayLoss", (x) => (all === null ? [null, "Loss for the day: needs stop and size"] : [all > x * 1.0001 ? false : day.open ? null : true, `Day at worst ${f(all)} of ${f(x)} ${unit}${day.open ? `, plus ${day.open} saved without a stop or size` : ""}`]));
  add("maxTrades", (x) => [day.n + 1 <= x, `Trade ${day.n + 1} of ${x} today`]);
  add("minRr", (x) => (m.rrNet == null ? [null, "Reward: needs stop and target"] : [m.rrNet >= x, `Reward ${f(m.rrNet)} for 1 of risk, you want ${x}`]));
  return out;
}
