// Live market data for what is on the Market screen. Coins: order book, trades, forming candle and 24 h numbers of one coin from Binance's
// public streams. Stocks and currencies: the last prices of the whole list from Yahoo's (yahoo.js). No key, nothing about the operator is
// sent. The page gets at most four updates a second, one for a list.
const { okSymbol, LIMITS } = require("./market-data.js");
const yahoo = require("./yahoo.js");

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

// The live prices of a whole stock or currency list, of which one symbol is on the chart. Prices outside the exchange's hours are kept apart: the candles do not hold them either.
function listFeed(market, symbol) {
  const quotes = {}, outside = {}, feed = { urls: [yahoo.STREAM], slow: 4, pic: { quotes } };
  const show = (pic) => { const q = quotes[feed.symbol]; pic.price = q ? q.price : null; pic.tick = q ? { price: q.price, at: q.at } : null; pic.outside = outside[feed.symbol] || null; };
  feed.pick = (s, pic) => { feed.symbol = s; feed.hello = yahoo.hello(market, s); show(pic); };
  feed.read = (pic, text) => {
    const q = yahoo.tick(text, market), into = q && (q.regular ? quotes : outside);
    if (!q || (into[q.symbol] && into[q.symbol].at > q.at)) return false;
    into[q.symbol] = { price: q.price, at: q.at, ...(q.regular ? { changePct: q.changePct } : {}) };
    show(pic);
    return q.regular || q.symbol === feed.symbol;
  };
  feed.pick(symbol, feed.pic);
  return feed;
}

// Where a market's live data comes from: the addresses, what to say once connected, and how one message goes into the picture.
function feedOf(symbol, tf, market) {
  if (market === "stock" || market === "fx") return listFeed(market, symbol);
  return { urls: urlsFor(symbol.replace("/", ""), tf, market), slow: 1, pic: {}, read: (pic, text) => { const d = JSON.parse(text).data; return !!d && apply(pic, d); } };
}

function makeStream({ send, WS = WebSocket, now = Date.now, everyMs = 250, quietMs = 45000, log = () => {} }) {
  let cur = null; // the coin being watched; a socket that belongs to an older one is ignored
  const close = (s) => { try { s.close(); } catch {} };

  function connect(me, url, i) {
    if (me !== cur) return;
    const ws = new WS(url);
    me.socks[i] = ws; me.heard[i] = now();
    ws.onopen = () => { if (me === cur && me.socks[i] === ws) { me.up[i] = true; me.dirty = true; if (me.feed.hello) ws.send(me.feed.hello); } };
    ws.onmessage = (m) => {
      if (me !== cur || me.socks[i] !== ws) return;
      me.heard[i] = now(); me.tries[i] = 0;
      try { if (me.feed.read(me.pic, m.data)) { me.pic.at = now(); me.dirty = true; } } catch (e) { log("unreadable message: " + e.message); }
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
    if (!okSymbol(market, symbol) || !Object.hasOwn(LIMITS, tf)) throw new Error("bad coin or timeframe");
    const key = `${market}:${symbol}:${tf}`;
    if (cur && cur.key === key) { cur.dirty = true; return key; }
    if (cur && cur.market === market && cur.feed.pick) { // the line already carries the whole list: only what is on the chart changes
      cur.key = key; cur.feed.pick(symbol, cur.pic); cur.dirty = true;
      if (cur.up[0]) cur.socks[0].send(cur.feed.hello); // it may be one he typed, which the list does not hold
      return key;
    }
    stop();
    const feed = feedOf(symbol, tf, market), urls = feed.urls;
    const me = cur = { key, market, feed, urls, socks: [], up: [], heard: [], waits: [], tries: urls.map(() => 0), dirty: true, pic: { at: null, price: null, book: null, trades: [], candle: null, ticker: null, mark: null, ...feed.pic } };
    urls.forEach((u, i) => connect(me, u, i));
    me.timer = setInterval(() => beat(me), everyMs * feed.slow);
    return key;
  }
  return { watch, stop };
}

module.exports = { makeStream, apply, urlsFor };
