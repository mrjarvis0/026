import { test, mock } from "node:test";
import assert from "node:assert/strict";
import st from "../../stream.js";

class FakeWS {
  static all = [];
  constructor(url) { this.url = url; this.closed = false; FakeWS.all.push(this); }
  close() { this.closed = true; }
  say(data) { this.onmessage({ data: JSON.stringify({ stream: "x", data }) }); }
}
const setup = () => {
  mock.timers.enable({ apis: ["setTimeout", "setInterval", "Date"], now: 1e6 });
  FakeWS.all = [];
  const sent = [];
  return { sent, s: st.makeStream({ send: (m) => sent.push(m), WS: FakeWS }) };
};
const done = (s) => { s.stop(); mock.timers.reset(); };
const trade = (p, id = 1, m = false) => ({ e: "aggTrade", a: id, p: String(p), q: "2", T: 5, m });

test("perpetuals open two sockets, spot one, and only public addresses", () => {
  assert.deepEqual(st.urlsFor("SOLUSDT", "1h", "perp").map((u) => u.split("/stream")[0]), ["wss://fstream.binance.com/public", "wss://fstream.binance.com/market"]);
  assert.match(st.urlsFor("SOLUSDT", "1h", "spot")[0], /^wss:\/\/data-stream\.binance\.vision\/stream\?streams=solusdt@depth20@1000ms\/solusdt@aggTrade\/solusdt@kline_1h\/solusdt@ticker$/);
});

test("book, trades, candle, 24 h numbers and mark price land in one picture (spot and perpetual spellings)", () => {
  const pic = { trades: [], book: null };
  st.apply(pic, { bids: [["59.10000000", "4.5"]], asks: [["59.11", "1"]] });
  assert.deepEqual(pic.book, { bids: [[59.1, 4.5]], asks: [[59.11, 1]] });
  st.apply(pic, { e: "depthUpdate", b: [["58", "1"]], a: [["59", "2"]] });
  assert.deepEqual(pic.book.asks, [[59, 2]]);
  st.apply(pic, trade(59.2, 1, true)); st.apply(pic, trade(59.3, 2, false));
  assert.deepEqual(pic.trades.map((t) => [t.p, t.sell]), [[59.3, false], [59.2, true]]);
  st.apply(pic, { e: "kline", k: { t: 7, o: "1", h: "3", l: "0.5", c: "2", v: "9" } });
  assert.deepEqual([pic.candle, pic.price], [[7, 1, 3, 0.5, 2, 9], 2]);
  st.apply(pic, { e: "24hrTicker", P: "3.1", h: "62", l: "56", q: "1000", b: "59.1", a: "59.2" });
  assert.deepEqual(pic.ticker, { changePct: 3.1, high: 62, low: 56, volumeUsd: 1000 });
  assert.deepEqual(pic.book.bids, [[58, 1]]); // the ticker's best bid (a string) is not a book
  st.apply(pic, { e: "markPriceUpdate", p: "59", r: "0.0001", T: 99 });
  assert.deepEqual(pic.mark, { price: 59, funding: 0.0001, nextFundingMs: 99 });
  assert.equal(st.apply(pic, { e: "somethingNew" }), false);
});

const yahooMsg = (fields) => { // the same packing Yahoo uses: field number, type, value
  const vi = (n) => { const o = []; let v = BigInt(n); do { const b = Number(v & 127n); v >>= 7n; o.push(v ? b | 128 : b); } while (v); return o; }, out = [];
  const f32 = (x) => { const b = Buffer.alloc(4); b.writeFloatLE(x); return [...b]; };
  if (fields.id) out.push(10, fields.id.length, ...Buffer.from(fields.id));
  if (fields.price !== undefined) out.push(21, ...f32(fields.price));
  if (fields.at) out.push(24, ...vi(BigInt(fields.at) * 2n));
  if (fields.hours) out.push(56, fields.hours);
  if (fields.pct !== undefined) out.push(69, ...f32(fields.pct));
  return JSON.stringify({ type: "pricing", message: Buffer.from(out).toString("base64") });
};

test("stocks and currencies: one line for the whole list, live prices by our own names, once a second", () => {
  const { sent, s } = setup();
  s.watch("USD/INR", "1h", "fx");
  const ws = FakeWS.all[0], said = []; ws.send = (x) => said.push(JSON.parse(x)); ws.onopen();
  assert.match(ws.url, /^wss:\/\/streamer\.finance\.yahoo\.com\//);
  assert.equal(said[0].subscribe[0], "INR=X"); // the stream's own name for USD/INR
  assert.ok(said[0].subscribe.includes("EURUSD=X") && said[0].subscribe.includes("BTC-USD"));
  const say = (f) => ws.onmessage({ data: yahooMsg(f) });
  say({ id: "INR=X", price: 92.7375, at: 1000, hours: 1, pct: -0.105 }); say({ id: "EURUSD=X", price: 1.06845, at: 1000, hours: 1, pct: 0.09 });
  say({ id: "BTC-USD", price: 47000, at: 1000, hours: 1 }); ws.onmessage({ data: "{broken" }); ws.onmessage({ data: JSON.stringify({ type: "pricing", message: "CgZB" }) });
  mock.timers.tick(1000);
  assert.equal(sent.length, 1);
  assert.deepEqual([sent[0].key, sent[0].live, sent[0].price, sent[0].tick], ["fx:USD/INR:1h", true, 92.738, { price: 92.738, at: 1000 }]);
  assert.deepEqual(Object.keys(sent[0].quotes).sort(), ["EUR/USD", "USD/INR"]); // bitcoin only keeps the line awake
  assert.equal(sent[0].quotes["EUR/USD"].price, 1.06845);
  say({ id: "INR=X", price: 90, at: 500, hours: 1 }); mock.timers.tick(1000);
  assert.equal(sent.length, 1); // an older price that arrives late changes nothing
  // Another pair of the same list: the same line goes on, and its price is there at once.
  assert.equal(s.watch("EUR/USD", "15m", "fx"), "fx:EUR/USD:15m"); mock.timers.tick(1000);
  assert.deepEqual([FakeWS.all.length, ws.closed, sent[1].key, sent[1].price, said.length], [1, false, "fx:EUR/USD:15m", 1.06845, 2]);
  s.watch("AAPL", "15m", "stock");
  assert.deepEqual([FakeWS.all.length, ws.closed], [2, true]); // another list is another line
  done(s);
});

test("a price outside the exchange's hours never touches the price or the candle", () => {
  const { sent, s } = setup();
  s.watch("NVDA", "1d", "stock");
  FakeWS.all[0].send = () => {}; FakeWS.all[0].onopen();
  FakeWS.all[0].onmessage({ data: yahooMsg({ id: "NVDA", price: 139.85, at: 2000, hours: 4 }) });
  FakeWS.all[0].onmessage({ data: yahooMsg({ id: "MSFT", price: 460, at: 2000 }) });
  mock.timers.tick(1000);
  assert.deepEqual([sent[0].price, sent[0].tick, sent[0].outside, sent[0].quotes], [null, null, { price: 139.85, at: 2000 }, {}]);
  assert.throws(() => s.watch("nvda; rm", "1d", "stock"), /bad coin/);
  assert.throws(() => s.watch("NVDA", "1d", "bonds"), /bad coin/);
  done(s);
});

test("a burst of trades reaches the page as one update, and 40 trades are kept", () => {
  const { sent, s } = setup();
  s.watch("SOL/USDT", "1h", "spot");
  FakeWS.all[0].onopen();
  for (let i = 0; i < 100; i++) FakeWS.all[0].say(trade(i, i));
  mock.timers.tick(250);
  assert.equal(sent.length, 1);
  assert.deepEqual([sent[0].key, sent[0].live, sent[0].trades.length, sent[0].trades[0].id], ["spot:SOL/USDT:1h", true, 40, 99]);
  mock.timers.tick(1000);
  assert.equal(sent.length, 1); // nothing new, nothing sent
  done(s);
});

test("another coin closes the old socket, and a late message of the old coin is dropped", () => {
  const { sent, s } = setup();
  s.watch("SOL/USDT", "1h", "spot");
  const old = FakeWS.all[0];
  s.watch("BTC/USDT", "1h", "spot");
  assert.equal(old.closed, true);
  old.say(trade(59)); old.onclose();
  mock.timers.tick(60000);
  assert.ok(sent.every((m) => m.key === "spot:BTC/USDT:1h" && m.price === null));
  assert.ok(!FakeWS.all.slice(1).some((w) => w.url.includes("solusdt")));
  done(s);
});

test("a lost socket is reported as not live and tried again, waiting longer each time", () => {
  const { sent, s } = setup();
  s.watch("SOL/USDT", "1h", "spot");
  FakeWS.all[0].onopen(); mock.timers.tick(250);
  FakeWS.all[0].onclose(); mock.timers.tick(250);
  assert.equal(sent.at(-1).live, false);
  mock.timers.tick(1000);
  assert.equal(FakeWS.all.length, 2);
  FakeWS.all[1].onclose(); mock.timers.tick(1000);
  assert.equal(FakeWS.all.length, 2);
  mock.timers.tick(1000);
  assert.equal(FakeWS.all.length, 3);
  done(s);
});

test("a socket that went silent (laptop slept) is replaced", () => {
  const { s } = setup();
  s.watch("SOL/USDT", "1h", "spot");
  FakeWS.all[0].onopen(); FakeWS.all[0].say(trade(1));
  mock.timers.tick(46000); // the mock clock starts nested timers at the end of a tick, so the 1 s wait needs its own
  mock.timers.tick(1000);
  assert.equal(FakeWS.all[0].closed, true);
  assert.equal(FakeWS.all.length, 2);
  done(s);
});

test("stop ends everything; a bad coin, timeframe or market never opens a socket", () => {
  const { sent, s } = setup();
  s.watch("SOL/USDT", "1h", "spot");
  s.stop(); FakeWS.all[0].onclose(); mock.timers.tick(60000);
  assert.deepEqual([FakeWS.all.length, sent.length], [1, 0]);
  for (const a of [["sol", "1h", "spot"], ["SOL/USDT", "7m", "spot"], ["SOL/USDT", "1h", "margin"]]) assert.throws(() => s.watch(...a), /bad coin/);
  assert.equal(FakeWS.all.length, 1);
  done(s);
});
