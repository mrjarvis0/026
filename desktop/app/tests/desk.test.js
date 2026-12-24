import { test } from "node:test";
import assert from "node:assert/strict";
import { openRows, closedRows, todayPnl, capitals, whyFutures, botLog, planMath, money } from "../lib/desk.js";
import { ema, macd } from "../lib/indicators.js";

const long = { id: 1, symbol: "DOGE/USDT", side: "buy", entry_price: 0.05, quantity: 20, stop_loss: 0.049, take_profit: 0.052, entry_context: '{"source":"a005"}' };
const short = { id: 2, symbol: "SOL/USDT", side: "sell", entry_price: 60, quantity: 0.1, stop_loss: 61, take_profit: 58, mark: 59, entry_context: '{"lev":2}' };
const desk = (over = {}) => ({ status: { running: true, trading_allowed: true }, balance: { paper_balance: 9 }, spotOpen: { positions: [long] },
  futures: { balance: 7, open: [short], settings: { net_threshold: 2 }, last_scan: { top: [] } }, spotTrades: { trades: [] }, futTrades: { trades: [] }, activity: { activity: [] }, ...over });
const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-9, `${a} is not ${b}`);

test("open trades: a short earns when the price falls, and stop and target are money", () => {
  const [d, s] = openRows(desk(), () => 0.051);
  near(d.pnl, 0.02); near(d.ifStop, -0.02); near(d.ifTarget, 0.04);
  near(s.pnl, 0.1); near(s.ifStop, -0.1); near(s.ifTarget, 0.2);
});

test("an unknown price gives no profit, never zero", () => {
  assert.deepEqual([openRows(desk(), () => null)[0].now, openRows(desk(), () => null)[0].pnl], [null, null]);
});

test("history leaves out open trades and wallet resets, newest first; today counts by UTC day and book", () => {
  const t = (id, status, exit_reason, closed_at, pnl) => ({ id, status, exit_reason, closed_at, pnl });
  const d = desk({ spotTrades: { trades: [t(1, "closed", "stop_loss", "2026-12-22T23:59:00+00:00", -0.5), t(2, "closed", "reset", "2026-12-23T01:00:00+00:00", 0), t(3, "open", null, null, null)] },
    futTrades: { trades: [t(4, "closed", "take_profit", "2026-12-23T02:00:00+00:00", 0.3)] } });
  const rows = closedRows(d);
  assert.deepEqual(rows.map((r) => [r.id, r.book]), [[4, "futures"], [1, "spot"]]);
  const now = Date.parse("2026-12-23T12:00:00Z");
  assert.deepEqual([todayPnl(rows, "spot", now), todayPnl(rows, "futures", now)], [0, 0.3]);
});

test("capital is cash plus what open trades hold (margin on futures)", () => { assert.deepEqual(capitals(desk()), { spot: 10, futures: 10 }); });

test("why no trade: the first rule that said no, in T01's words and numbers", () => {
  const rules = { priceBelowCapital: true, futures: { perTrade: 1, minOrder: 5, slots: 5 } };
  const top = [{ symbol: "XRP/USDT", action: "buy", net: 3.1 }, { symbol: "BTC/USDT", action: "sell", net: -2.5 }, { symbol: "OP/USDT", action: "hold", net: 1.9 }, { symbol: "SOL/USDT", action: "sell", net: -4 }];
  const d = desk(); d.futures.last_scan.top = top;
  const why = (r, dd = d) => whyFutures(dd, r, 10, (s) => ({ "XRP/USDT": 0.7, "BTC/USDT": 47000 }[s] ?? null));
  assert.deepEqual(why(rules).map((w) => w.why), ["Order 1 USDT, minimum is 5", "Coin costs more than your 10 USDT", "Signal too weak (needs 2.0)", "Already open"]);
  assert.equal(why(rules)[2].cheap, null); // price not known: not a yes and not a no
  const roomy = { ...rules, futures: { ...rules.futures, perTrade: 6 } };
  assert.match(why(roomy)[0].why, /^Passed these rules/);
  assert.equal(why(roomy, { ...d, status: { running: false, trading_allowed: true } })[0].why, "Bot is off");
  assert.deepEqual(whyFutures(desk({ futures: null }), rules, 10, () => 1), []);
});

test("the bot's repeated message is one line with a count and the last time", () => {
  const a = (ts, message, level = "info") => ({ ts, level, message });
  const log = botLog(desk({ activity: { activity: [a("1", "[PAPER] BUY signal — skipped (dup)"), a("2", "DOGE 0.05 · hold", "scan"), a("3", "[PAPER] BUY signal — skipped (dup)"), a("4", "feed stale", "error")] } }));
  assert.deepEqual(log.map((l) => [l.text, l.n, l.ts]), [["feed stale", 1, "4"], ["BUY signal — skipped (dup)", 2, "3"]]);
});

test("trade plan: risk, gain and ratio for both sides", () => {
  const l = planMath({ side: "long", entry: "100", stop: "98", target: "106", size: "50" });
  assert.deepEqual([l.riskPct, l.gainPct, l.risk, l.gain, l.rr], [2, 6, 1, 3, 3]);
  assert.equal(planMath({ side: "short", entry: "100", stop: "102", target: "96", size: "" }).rr, 2);
  assert.equal(planMath({ side: "short", entry: "100", stop: "102", target: "96", size: "" }).risk, null);
  assert.deepEqual(planMath({ side: "long", entry: "", stop: "", target: "", size: "" }), {});
});

test("trade plan: a stop or target on the wrong side, or a number that is not one, is refused in words", () => {
  assert.match(planMath({ side: "long", entry: 100, stop: 101 }).error, /stop of a long must be below/);
  assert.match(planMath({ side: "short", entry: 100, target: 101 }).error, /target of a short must be below/);
  assert.match(planMath({ side: "long", entry: "abc" }).error, /positive numbers/);
  assert.match(planMath({ side: "long", entry: "", stop: 5 }).error, /entry price first/);
});

test("money keeps cents of a cent on a 1 USDT trade", () => { assert.deepEqual([0.0123, -0.5, 0, -27.4202, null].map(money), ["+0.0123", "-0.5000", "0.00", "-27.42", "n/a"]); });

test("EMA starts as a simple average; MACD histogram is line minus signal, not twice that", () => {
  assert.deepEqual(ema([1, 2, 3, 4, 5], 3), [null, null, 2, 3, 4]);
  const closes = Array.from({ length: 60 }, (_, i) => 100 + Math.sin(i / 5) * 4 + i * 0.1), m = macd(closes);
  assert.deepEqual([m[24], Object.keys(m[25]), Object.keys(m[33])], [{}, ["macd"], ["macd", "signal", "hist"]]);
  near(m[59].hist, m[59].macd - m[59].signal);
});
