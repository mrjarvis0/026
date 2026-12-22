// Main-process side of the Market screen: candles from Binance's public market-data API (no key, nothing private sent)
// with a disk copy for when the network is down, and the app's only write: the coin A005 should follow in full.
const fs = require("fs");
const path = require("path");

const SYMBOL_RE = /^[A-Z0-9]{2,15}\/[A-Z0-9]{2,10}$/; // same shape A005 accepts (core/symbols.py)
const LIMITS = { "15m": 300, "1h": 300, "4h": 300, "1d": 300 }; // candles per timeframe; A009 marks the same 300
const HOSTS = ["https://data-api.binance.vision", "https://api.binance.com"];

function writeAtomic(file, text) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const tmp = file + ".tmp";
  fs.writeFileSync(tmp, text);
  fs.renameSync(tmp, file); // a reader never sees half a file
}

async function getKlines(root, symbol, tf, fetchImpl = fetch, now = Date.now) {
  if (!SYMBOL_RE.test(symbol) || !LIMITS[tf]) throw new Error("bad coin or timeframe");
  const pair = symbol.replace("/", "");
  const file = path.join(root, "data", "app", "klines", `${pair}-${tf}.json`);
  let why = "no host answered";
  for (const host of HOSTS) {
    try {
      const res = await fetchImpl(`${host}/api/v3/klines?symbol=${pair}&interval=${tf}&limit=${LIMITS[tf]}`, { signal: AbortSignal.timeout(8000) });
      if (!res.ok) throw new Error("HTTP " + res.status);
      const candles = (await res.json()).map((r) => [r[0], +r[1], +r[2], +r[3], +r[4], +r[5]]);
      if (!candles.length || candles.some((c) => c.length !== 6 || c.some((x) => !Number.isFinite(x)))) throw new Error("unexpected answer");
      const fetchedAt = now();
      writeAtomic(file, JSON.stringify({ candles, fetchedAt }));
      return { candles, stale: false, fetchedAt, error: null };
    } catch (e) { why = e.message; }
  }
  try {
    const saved = JSON.parse(fs.readFileSync(file, "utf8"));
    return { candles: saved.candles, stale: true, fetchedAt: saved.fetchedAt, error: why };
  } catch { throw new Error(`No candles: ${why}, and no saved copy`); }
}

// The app's only write besides prefs and the Journal. Not an order: it asks A005 to stream this coin in full.
function selectCoin(root, symbol) {
  if (!SYMBOL_RE.test(symbol)) throw new Error("bad coin");
  writeAtomic(path.join(root, "data", "market", "selected.json"), JSON.stringify({ symbols: [symbol] }));
  return { ok: true, note: "full data starts in about a minute" };
}

module.exports = { getKlines, selectCoin, SYMBOL_RE, LIMITS };
