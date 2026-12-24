// Stocks and currencies for the Market screen, from Yahoo Finance's public chart data and live price stream: no key, nothing private sent.
// It is unofficial: it can be late, change or stop without notice, so every price is shown with its own time.
const HOSTS = ["https://query2.finance.yahoo.com", "https://query1.finance.yahoo.com"];
const SYMBOL = { stock: /^[\^A-Z0-9][A-Z0-9.&=^-]{0,19}$/, fx: /^[A-Z]{3}\/[A-Z]{3}$/ };
const LISTS = require("./markets.json");
const DAY = 86400000;
// Yahoo's name, length, how far back it goes, days in one page (about 1,000 candles, so an EMA 200 is right)
const TF = { "1m": ["1m", 60000, 6.9, { stock: 6, fx: 6 }], "15m": ["15m", 900000, 59, { stock: 55, fx: 15 }], "1h": ["60m", 3600000, 728, { stock: 215, fx: 62 }], "4h": ["4h", 14400000, 728, { stock: 720, fx: 240 }], "1d": ["1d", DAY, 36500, { stock: 1500, fx: 1500 }] };

const okSymbol = (market, symbol) => Object.hasOwn(SYMBOL, market) && SYMBOL[market].test(symbol);
const ticker = (market, symbol) => (market === "fx" ? symbol.replace("/", "") + "=X" : symbol);
const digitsOf = (market, price) => (market === "fx" ? (price >= 20 ? 3 : 5) : price >= 1 ? 2 : 5);

async function getJson(url, fetchImpl) {
  const res = await fetchImpl(url, { signal: AbortSignal.timeout(10000), headers: { "User-Agent": "Mozilla/5.0" } });
  if (!res.ok) throw new Error(res.status === 404 ? "Yahoo has no such symbol" : res.status === 429 ? "Yahoo wants fewer questions, wait a few minutes" : "HTTP " + res.status);
  return res.json();
}

// Rows [open_ms, open, high, low, close, volume]. Moments Yahoo left empty are dropped, never filled in. Yahoo adds its newest price as
// a row of its own with an odd time: it belongs to the last candle.
function clean(result, market, tf) {
  const q = result.indicators.quote[0], len = TF[tf][1], out = [], times = result.timestamp || [], { regularMarketPrice: newest, regularMarketTime: at } = result.meta;
  times.forEach((t, i) => {
    // For hours after New York closes, Yahoo leaves the close of that day empty and gives it beside the candles.
    const own = tf === "1d" && i === times.length - 1 && q.close[i] == null && at >= t && at - t < 57600 ? newest : q.close[i];
    const r = [t * 1000, q.open[i], q.high[i], q.low[i], own, q.volume[i] || 0];
    if (r.slice(0, 5).some((x) => !Number.isFinite(x)) || r[3] <= 0) return;
    if (tf === "1d") r[0] = Math.floor((r[0] + (market === "fx" ? 2 * 3600000 : result.meta.gmtoffset * 1000)) / DAY) * DAY; // the trading day; a currency day opens at 23:00 or 00:00 UTC
    const p = out[out.length - 1], gap = p && r[0] - p[0];
    if (p && (gap < len || (gap === len && market === "stock" && r[2] === r[3] && !r[5]))) { p[2] = Math.max(p[2], r[2]); p[3] = Math.min(p[3], r[3]); p[4] = r[4]; p[5] += r[5]; } else out.push(r);
  });
  const d = digitsOf(market, out.length ? out[out.length - 1][4] : 1);
  return out.map((r) => [r[0], ...r.slice(1, 5).map((x) => +x.toFixed(d)), r[5]]);
}

// One page: the newest candles, those before `before`, or everything from `since` on.
async function candles(host, symbol, market, tf, { before = null, since = null, fetchImpl = fetch, now = Date.now } = {}) {
  const [name, , back, page] = TF[tf], oldest = now() - back * DAY, to = before ? before - 1000 : now() + 60000, from = Math.max(oldest, since ?? to - page[market] * DAY);
  if (from >= to) return []; // older than Yahoo keeps
  const j = await getJson(`${host}/v8/finance/chart/${encodeURIComponent(ticker(market, symbol))}?period1=${Math.floor(from / 1000)}&period2=${Math.floor(to / 1000)}&interval=${name}`, fetchImpl);
  return clean(j.chart.result[0], market, tf);
}

// The symbols he added himself: real names that the list does not hold already.
const others = (market, extra) => { const listed = new Set(LISTS[market].map(([s]) => s)); return [...new Set(extra)].filter((s) => okSymbol(market, s) && !listed.has(s)).slice(0, 40); };

// The list of one market with its last prices. A symbol Yahoo does not answer for keeps price null: it is shown, not hidden.
async function quotes(market, extra = [], { fetchImpl = fetch } = {}) {
  if (!Object.hasOwn(SYMBOL, market)) throw new Error("bad market");
  const names = new Map(LISTS[market]), all = [...others(market, extra), ...names.keys()], groups = [];
  for (let i = 0; i < all.length; i += 20) groups.push(all.slice(i, i + 20));
  const got = await Promise.all(groups.map(async (g) => {
    let why;
    for (const host of HOSTS) try { return await getJson(`${host}/v8/finance/spark?symbols=${g.map((s) => encodeURIComponent(ticker(market, s))).join(",")}&range=1d&interval=15m`, fetchImpl); } catch (e) { why = e; }
    return { why };
  }));
  if (got.every((g) => g.why)) throw got[0].why;
  const by = Object.assign({}, ...got.filter((g) => !g.why));
  return all.map((symbol) => {
    const r = by[ticker(market, symbol)], i = r && r.close ? r.close.findLastIndex((x) => Number.isFinite(x)) : -1, row = { symbol, name: names.get(symbol) || "", price: null, changePct: null, at: null };
    if (i < 0) return row;
    const p = r.close[i], was = r.previousClose || r.chartPreviousClose;
    return { ...row, price: +p.toFixed(digitsOf(market, p)), changePct: was ? (p / was - 1) * 100 : null, at: r.timestamp[i] * 1000 };
  });
}

// ---- live prices: the stream Yahoo's own pages use. One line carries the whole list of a market.
const STREAM = "wss://streamer.finance.yahoo.com/?version=2", BEAT = "BTC-USD"; // bitcoin trades day and night, so silence always means a dead line, never a closed market
const streamName = (market, symbol) => (market === "fx" ? ticker(market, symbol).replace(/^USD(?=[A-Z]{3}=X$)/, "") : symbol); // the stream calls USD/INR "INR=X"
function symbolOf(market, id) {
  if (market !== "fx") return id;
  const m = /^([A-Z]{3})([A-Z]{3})?=X$/.exec(id);
  return m && (m[2] ? `${m[1]}/${m[2]}` : `USD/${m[1]}`);
}
const hello = (market, symbol) => JSON.stringify({ subscribe: [...new Set([symbol, ...LISTS[market].map(([s]) => s)].map((s) => streamName(market, s)).concat(BEAT))] });

// Yahoo packs a price as protobuf. Only numbers and short texts are in it, so this reads just that: field number -> value.
function unpack(buf) {
  const out = {}; let i = 0;
  const varint = () => { let v = 0n, s = 0n; for (;;) { if (i >= buf.length || s > 63n) throw new Error("cut off"); const b = buf[i++]; v |= BigInt(b & 127) << s; if (!(b & 128)) return v; s += 7n; } };
  while (i < buf.length) {
    const key = Number(varint()), f = key >> 3, type = key & 7;
    if (type === 0) out[f] = varint();
    else if (type === 5) { out[f] = buf.readFloatLE(i); i += 4; }
    else if (type === 1) { out[f] = buf.readDoubleLE(i); i += 8; }
    else if (type === 2) { const n = Number(varint()); if (i + n > buf.length) throw new Error("cut off"); out[f] = buf.toString("utf8", i, i + n); i += n; }
    else throw new Error("unknown field type " + type);
  }
  return out;
}

// One message of the stream -> { symbol, price, changePct, at, regular }, or null when it is not a price of this market. regular false: before the open, after the close or overnight.
function tick(text, market) {
  const m = JSON.parse(text);
  if (m.type !== "pricing") return null;
  const d = unpack(Buffer.from(m.message, "base64")), symbol = d[1] !== BEAT && symbolOf(market, String(d[1])), at = d[3] === undefined ? NaN : Number(d[3] >> 1n);
  if (!symbol || !okSymbol(market, symbol) || !(d[2] > 0) || !Number.isFinite(d[2]) || !Number.isFinite(at)) return null;
  return { symbol, price: +d[2].toFixed(digitsOf(market, d[2])), changePct: Number.isFinite(d[8]) ? d[8] : 0, at, regular: d[7] === 1n };
}

module.exports = { HOSTS, STREAM, okSymbol, candles, quotes, others, hello, tick, digitsOf };
