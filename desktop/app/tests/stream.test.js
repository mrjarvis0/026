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
