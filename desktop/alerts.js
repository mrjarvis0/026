// Price alerts: "tell me when the price passes X" or "when a candle closes beyond X". A plain fact about the price, never advice.
// They live in one file and are checked while 026 runs. After a pause the candles in between are read first, so a touch that
// happened while 026 was closed still rings, and says so.
const fs = require("fs");
const { candlesSince, okSymbol, writeAtomic } = require("./market-data.js");

const KINDS = ["above", "below", "closeAbove", "closeBelow"], BAR = { "15m": 900000, "1h": 3600000, "4h": 14400000, "1d": 86400000 }, MIN = 60000, MAX = 30;
const isYahoo = (a) => a.market === "stock" || a.market === "fx";

// Looks at candles (oldest first) after a.seenTo. Returns { seenTo, hit: null | { t, price } }.
function look(a, candles, now) {
  const up = a.kind === "above" || a.kind === "closeAbove", closes = a.kind.startsWith("close"), len = closes ? BAR[a.tf] : MIN, past = (p) => (up ? p >= a.price : p <= a.price);
  let seenTo = a.seenTo;
  for (const [t, , high, low, close] of candles) {
    const end = t + len;
    if (closes) {
      if (end > now || end <= a.createdAt || end <= a.seenTo) continue; // still open, or closed before the alert was set or already looked at
      if (up ? close > a.price : close < a.price) return { seenTo: end, hit: { t: end, price: close } };
      seenTo = end;
    } else {
      if (end <= a.seenTo) continue;
      const half = t < a.createdAt, p = half ? close : up ? high : low; // the minute the alert was set in: only its last price counts
      if (past(p)) return { seenTo: Math.min(end, now), hit: { t: Math.max(t, a.createdAt), price: p } };
      seenTo = Math.min(end, now);
    }
  }
  return { seenTo, hit: null };
}

function makeAlerts({ file, ring, fetchCandles = candlesSince, now = Date.now }) {
  let list = [], broken = null, timer = null, busy = false, ticks = 0;
  try { list = JSON.parse(fs.readFileSync(file, "utf8")); if (!Array.isArray(list)) throw new Error("not a list"); }
  catch (e) { list = []; if (e.code !== "ENOENT") { broken = `The alerts file could not be read (${e.message}). It was kept as alerts.json.bad.`; try { fs.copyFileSync(file, file + ".bad"); } catch {} } }
  const save = () => writeAtomic(file, JSON.stringify(list));

  async function check(a) {
    const len = a.tf ? BAR[a.tf] : MIN, oldest = now() - 6.8 * 86400000; // Yahoo keeps minutes for 7 days
    let from = a.seenTo - (a.seenTo % len) - len;
    if (isYahoo(a) && !a.tf && from < oldest) { a.gap = [a.seenTo, oldest]; from = a.seenTo = oldest; }
    try {
      const r = look(a, await fetchCandles(a.symbol, a.market, a.tf || "1m", from, { now }), now());
      a.seenTo = r.seenTo; a.checkedAt = now(); a.error = null;
      if (r.hit) { a.rang = { ...r.hit, at: now(), late: now() - r.hit.t > Math.max(5 * MIN, isYahoo(a) ? 30 * MIN : 0) }; ring(a); }
    } catch (e) { a.error = e.message; }
  }
  // Coins every 20 s; Yahoo once a minute.
  async function tick() {
    if (busy) return;
    busy = true;
    const due = list.filter((a) => !a.rang && (!isYahoo(a) || ticks % 3 === 0));
    ticks++;
    for (const a of due) if (list.includes(a)) await check(a);
    if (due.length) try { save(); } catch {}
    busy = false;
  }
  return {
    tick, stop: () => clearInterval(timer),
    start() { if (!timer) { timer = setInterval(tick, 20000); tick(); } },
    list: () => ({ alerts: list, problem: broken }),
    async add(x) {
      const a = { symbol: String(x && x.symbol), market: String(x && x.market), kind: String(x && x.kind), tf: null, price: Number(x && x.price) };
      if (!okSymbol(a.market, a.symbol)) throw new Error("Unknown symbol.");
      if (!KINDS.includes(a.kind)) throw new Error("Choose what to watch for.");
      if (!(Number.isFinite(a.price) && a.price > 0)) throw new Error("The price must be a positive number.");
      if (a.kind.startsWith("close")) { a.tf = String(x.tf); if (!Object.hasOwn(BAR, a.tf)) throw new Error("Choose a candle length."); }
      if (list.filter((o) => !o.rang).length >= MAX) throw new Error(`At most ${MAX} alerts can wait at once.`);
      if (!a.tf) { // "above 100" while the price is 105 would ring at once and tell nothing
        const c = await fetchCandles(a.symbol, a.market, "1m", now() - (isYahoo(a) ? 5 * 86400000 : 5 * MIN), { now }), last = c.length ? c[c.length - 1][4] : null;
        if (last === null) throw new Error("There is no price for this now, so the alert was not set.");
        if (a.kind === "above" ? last >= a.price : last <= a.price) throw new Error(`The price is already ${a.kind} ${a.price} (${last}).`);
      }
      const t = now(), full = { id: `${t}-${Math.random().toString(36).slice(2, 7)}`, ...a, createdAt: t, seenTo: t, checkedAt: null, error: null, rang: null };
      list = [full, ...list]; save();
      return full;
    },
    remove(id) { list = list.filter((a) => a.id !== id); save(); },
  };
}

const RULE = { above: "went above", below: "went below", closeAbove: "closed above", closeBelow: "closed below" };
const plain = (p) => (p < 1e-6 ? p.toFixed(14).replace(/0+$/, "") : String(p)); // never "3.8e-7"
const said = (a) => ({ title: `${a.symbol} ${a.tf ? a.tf + " candle " : ""}${RULE[a.kind]} ${plain(a.price)}`, body: `${plain(a.rang.price)} at ${new Date(a.rang.t).toISOString().slice(5, 16).replace("T", " ")} UTC.${a.rang.late ? " It happened earlier: 026 was closed or had no data." : ""}` });

module.exports = { makeAlerts, look, said };
