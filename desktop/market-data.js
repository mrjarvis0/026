// Main-process side of the Market screen: candles from Binance's public market-data APIs, spot and perpetual (no key, nothing private sent),
// and of stocks and currencies from Yahoo (yahoo.js), with a disk copy for when the network is down, and the app's only write: the coin A005 should follow in full.
const fs = require("fs");
const path = require("path");
const yahoo = require("./yahoo.js");

const SYMBOL_RE = /^[\p{Lu}\p{Lo}\p{N}]{2,15}\/[A-Z0-9]{2,10}$/u; // same shape A005 accepts (core/symbols.py)
const LIMITS = { "15m": 1, "1h": 1, "4h": 1, "1d": 1 }; // the timeframes. A page is 1,000 candles: with 300, an EMA 200 was still far from its true value
const HOSTS = { spot: ["https://data-api.binance.vision/api/v3", "https://api.binance.com/api/v3"], perp: ["https://fapi.binance.com/fapi/v1"] };

function writeAtomic(file, text) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const tmp = file + ".tmp";
  fs.writeFileSync(tmp, text);
  fs.renameSync(tmp, file); // a reader never sees half a file
}

const okSymbol = (market, symbol) => (Object.hasOwn(HOSTS, market) ? SYMBOL_RE.test(symbol) : yahoo.okSymbol(market, symbol));

async function binance(host, symbol, tf, query, fetchImpl) {
  const res = await fetchImpl(`${host}/klines?symbol=${encodeURIComponent(symbol.replace("/", ""))}&interval=${tf}&limit=1000${query}`, { signal: AbortSignal.timeout(8000) });
  if (!res.ok) throw new Error(res.status === 400 ? "Binance has no such coin" : "HTTP " + res.status);
  return (await res.json()).map((r) => [r[0], +r[1], +r[2], +r[3], +r[4], +r[5]]);
}

// market: "spot" | "perp" (USDT-M perpetual) | "stock" | "fx". before: open time (ms) of the oldest candle on screen; asks for the page of
// candles before it, which is never saved: only the newest page has a disk copy.
async function getKlines(root, symbol, tf, { market = "spot", before = null, fetchImpl = fetch, now = Date.now } = {}) {
  if (!okSymbol(market, symbol) || !Object.hasOwn(LIMITS, tf)) throw new Error("bad coin or timeframe");
  if (before !== null && !(Number.isSafeInteger(before) && before > 0)) throw new Error("bad time");
  const file = path.join(root, "data", "app", "klines", `${symbol.replace("/", "")}${market === "spot" ? "" : "-" + market}-${tf}.json`);
  let why = "no host answered";
  for (const host of HOSTS[market] || yahoo.HOSTS) {
    try {
      const candles = HOSTS[market] ? await binance(host, symbol, tf, before ? "&endTime=" + (before - 1) : "", fetchImpl) : await yahoo.candles(host, symbol, market, tf, { before, fetchImpl, now });
      if ((!candles.length && !before) || candles.some((c) => c.length !== 6 || c.some((x) => !Number.isFinite(x)))) throw new Error("unexpected answer");
      const fetchedAt = now();
      if (!before) try { writeAtomic(file, JSON.stringify({ candles, fetchedAt })); } catch {} // a locked or full disk must not throw away good candles
      return { candles, stale: false, fetchedAt, error: null };
    } catch (e) { why = e.message; }
  }
  if (before) throw new Error(why);
  try {
    const saved = JSON.parse(fs.readFileSync(file, "utf8"));
    return { candles: saved.candles, stale: true, fetchedAt: saved.fetchedAt, error: why };
  } catch { throw new Error(`No candles: ${why}, and no saved copy`); }
}

// Every candle from `since` on, at most 1,000, oldest first: what the price alerts look at.
async function candlesSince(symbol, market, tf, since, { fetchImpl = fetch, now = Date.now } = {}) {
  let why;
  for (const host of HOSTS[market] || yahoo.HOSTS) {
    try { return HOSTS[market] ? await binance(host, symbol, tf, "&startTime=" + since, fetchImpl) : await yahoo.candles(host, symbol, market, tf, { since, fetchImpl, now }); } catch (e) { why = e; }
  }
  throw why;
}

// The app's only write besides prefs and the Journal. Not an order: it asks A005 to stream this coin in full.
function selectCoin(root, symbol) {
  if (!SYMBOL_RE.test(symbol)) throw new Error("bad coin");
  writeAtomic(path.join(root, "data", "market", "selected.json"), JSON.stringify({ symbols: [symbol] }));
  return { ok: true, note: "full data starts in about a minute" };
}

module.exports = { getKlines, candlesSince, okSymbol, writeAtomic, selectCoin, SYMBOL_RE, LIMITS };
