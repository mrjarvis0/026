// Live market data for the one coin on the Market screen: order book, trades, forming candle, 24 h numbers.
// Binance's public streams only (no key, nothing about the operator is sent). One coin at a time; the page gets at most four updates a second.
const { SYMBOL_RE, LIMITS } = require("./market-data.js");

// Perpetuals need two addresses: the old single one delivers the order book only (checked 2026-12-23).
const urlsFor = (pair, tf, market) => {
  const s = pair.toLowerCase();
  if (market === "perp") return [`wss://fstream.binance.com/public/stream?streams=${s}@depth20@500ms`, `wss://fstream.binance.com/market/stream?streams=${s}@aggTrade/${s}@kline_${tf}/${s}@ticker/${s}@markPrice@1s`];
  return [`wss://data-stream.binance.vision/stream?streams=${s}@depth20@1000ms/${s}@aggTrade/${s}@kline_${tf}/${s}@ticker`];
};
const levels = (rows) => (rows || []).slice(0, 20).map(([p, q]) => [+p, +q]);
const TRADES = 40;

// One Binance message into the picture the page draws. Unknown messages change nothing.
function apply(pic, d) {
  if (d.bids || d.b instanceof Array) pic.book = { bids: levels(d.bids || d.b), asks: levels(d.asks || d.a) };
  else if (d.e === "aggTrade") { pic.trades = [{ id: d.a, p: +d.p, q: +d.q, t: d.T, sell: d.m === true }, ...pic.trades].slice(0, TRADES); pic.price = +d.p; } // m: the buyer was waiting, so a seller hit
  else if (d.e === "kline") { const k = d.k; pic.candle = [k.t, +k.o, +k.h, +k.l, +k.c, +k.v]; pic.price = +k.c; }
  else if (d.e === "24hrTicker") pic.ticker = { changePct: +d.P, high: +d.h, low: +d.l, volumeUsd: +d.q };
  else if (d.e === "markPriceUpdate") pic.mark = { price: +d.p, funding: +d.r, nextFundingMs: d.T };
  else return false;
  return true;
}

function makeStream({ send, WS = WebSocket, now = Date.now, everyMs = 250, quietMs = 45000, log = () => {} }) {
  let cur = null; // the coin being watched; a socket that belongs to an older one is ignored
  const close = (s) => { try { s.close(); } catch {} };

  function connect(me, url, i) {
    if (me !== cur) return;
    const ws = new WS(url);
    me.socks[i] = ws; me.heard[i] = now();
    ws.onopen = () => { if (me === cur && me.socks[i] === ws) { me.up[i] = true; me.dirty = true; } };
    ws.onmessage = (m) => {
      if (me !== cur || me.socks[i] !== ws) return;
      me.heard[i] = now(); me.tries[i] = 0;
      try { const d = JSON.parse(m.data).data; if (d && apply(me.pic, d)) { me.pic.at = now(); me.dirty = true; } } catch (e) { log("unreadable message: " + e.message); }
    };
    ws.onerror = () => {}; // a close always follows
    ws.onclose = () => { if (me === cur && me.socks[i] === ws) again(me, url, i); };
  }
  // Lost: say so at once, then try again after 1, 2, 4 ... 30 s.
  function again(me, url, i) {
    me.socks[i] = null; me.up[i] = false; me.dirty = true;
    me.waits[i] = setTimeout(() => connect(me, url, i), Math.min(30000, 1000 * 2 ** me.tries[i]++));
  }
  function beat(me) {
    me.urls.forEach((url, i) => { if (me.socks[i] && now() - me.heard[i] > quietMs) { const s = me.socks[i]; me.socks[i] = null; close(s); again(me, url, i); } }); // a laptop that slept leaves a dead socket that never closes
    if (!me.dirty) return;
    me.dirty = false;
    send({ key: me.key, live: me.urls.every((_, i) => me.up[i]), ...me.pic });
  }

  function stop() {
    if (!cur) return;
    const me = cur; cur = null;
    clearInterval(me.timer); me.waits.forEach(clearTimeout); me.socks.forEach((s) => s && close(s));
  }
  function watch(symbol, tf, market) {
    if (!SYMBOL_RE.test(symbol) || !Object.hasOwn(LIMITS, tf) || !["spot", "perp"].includes(market)) throw new Error("bad coin or timeframe");
    const key = `${market}:${symbol}:${tf}`;
    if (cur && cur.key === key) { cur.dirty = true; return key; }
    stop();
    const urls = urlsFor(symbol.replace("/", ""), tf, market);
    const me = cur = { key, urls, socks: [], up: [], heard: [], waits: [], tries: urls.map(() => 0), dirty: true, pic: { at: null, price: null, book: null, trades: [], candle: null, ticker: null, mark: null } };
    urls.forEach((u, i) => connect(me, u, i));
    me.timer = setInterval(() => beat(me), everyMs);
    return key;
  }
  return { watch, stop };
}

module.exports = { makeStream, apply, urlsFor };
