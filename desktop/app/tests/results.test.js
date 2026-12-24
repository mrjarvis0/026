import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import R from "../../results.js";
import { fmtMoney, isIndian, ticked } from "../lib/market.js";
import { newest } from "../lib/stream.js";

const f = (start, end, val, filed = "2026-11-01", form = "10-Q") => ({ start, end, val, filed, form });
const root = () => fs.mkdtempSync(path.join(os.tmpdir(), "res-"));

test("the fourth quarter is the year less nine months as they stood then, and proxy statements are left out", () => {
  const q = R.quarters([f("2025-01-01", "2025-03-31", 10, "2025-04-20"), f("2025-01-01", "2025-09-30", 30, "2025-10-20"), f("2025-01-01", "2025-09-30", 33, "2026-10-20"),
    f("2025-01-01", "2025-12-31", 45, "2026-01-29", "10-K"), f("2025-01-01", "2025-12-31", 99, "2026-10-19", "DEF 14A")]).out;
  assert.deepEqual([...q], [["2025-03-31", 10], ["2025-12-31", 15]]);
});

test("a corrected quarter replaces the first number; a comparison needs the same quarter a year before and no loss", () => {
  const revenue = R.quarters([f("2025-07-01", "2025-09-27", 90, "2025-10-30"), f("2025-07-01", "2025-09-27", 100, "2026-10-30"), f("2026-06-28", "2026-09-26", 110)]).out;
  const [now, was] = R.table({ revenue, net: new Map([["2026-09-26", 11], ["2025-09-27", -4]]), eps: new Map() });
  assert.deepEqual([now.end, Math.round(now.yoy.revenue), now.yoy.net, now.eps, now.margin], ["2026-09-26", 10, null, null, 10]);
  assert.equal(was.yoy.revenue, null);
});

const sec = (tickers, form = "10-Q") => async (url) => ({ ok: true, json: async () => (url.includes("submissions")
  ? { tickers, filings: { recent: { form: ["8-K", form], items: ["2.02,9.01", ""], filingDate: ["2026-12-17", "2026-10-02"], reportDate: ["2026-12-17", "2026-09-30"], accessionNumber: ["1-2-3", "0000320193-26-000123"], primaryDocument: ["a.htm", "b.htm"] } } }
  : url.includes("companyfacts") ? { facts: { "us-gaap": { Revenues: { units: { USD: [f("2026-07-01", "2026-09-30", 200)] } }, NetIncomeLoss: { units: { USD: [f("2026-07-01", "2026-09-30", 20)] } } } } }
  : { timeseries: { result: [{ meta: { type: ["quarterlyNetIncome"] }, quarterlyNetIncome: [null, { asOfDate: "2026-09-30", currencyCode: "INR", reportedValue: { raw: 5e10 } }] }, { meta: { type: ["quarterlyTotalRevenue"] } }] } }) });

test("a US company comes from the SEC, says when newer results are out, and is kept for six hours", async () => {
  const dir = root(); let calls = 0; const fetchImpl = (u, o) => { calls++; assert.doesNotMatch(o.headers["User-Agent"], /@/); return sec(["NKE"])(u); };
  const r = await R.getResults(dir, "NKE", { fetchImpl, now: () => 1e12 });
  assert.deepEqual([r.source, r.rows[0].revenue, r.newer, r.report.url], ["SEC filings", 200, "2026-12-17", "https://www.sec.gov/Archives/edgar/data/320187/000032019326000123/b.htm"]);
  await R.getResults(dir, "NKE", { fetchImpl, now: () => 1e12 + 3600000 });
  assert.equal(calls, 2);
  const late = await R.getResults(dir, "NKE", { fetchImpl: async () => { throw new Error("offline"); }, now: () => 1e12 + 9e7 });
  assert.deepEqual([late.stale, late.rows[0].net, late.note], [true, 20, "offline; offline"]);
});

test("a company number that now belongs to someone else is refused, and Yahoo answers instead", async () => {
  const r = await R.getResults(root(), "NKE", { fetchImpl: sec(["OTHER"]) });
  assert.deepEqual([r.source, r.currency, r.rows[0].net, r.rows[0].revenue], ["Yahoo, unofficial", "INR", 5e10, null]);
  assert.match(r.note, /no longer NKE/);
  await assert.rejects(R.getResults(root(), "../../x", { fetchImpl: sec([]) }), /bad symbol/);
});

test("a live price moves the newest candle only; one for a later candle asks for candles again", () => {
  const last = { timestamp: 1000, open: 5, high: 6, low: 4, close: 5, volume: 9 };
  assert.deepEqual(ticked(last, { price: 7, at: 1500 }, 1000), [1000, 5, 7, 4, 7, 9]);
  assert.deepEqual(ticked(last, { price: 1, at: 900 }, 1000), [1000, 5, 6, 4, 5, 9]);
  assert.equal(ticked(last, { price: 7, at: 2000 }, 1000), null);
});

test("the list shows the newer of the read and the live price; money is written the way the country does", () => {
  const row = { symbol: "TCS.NS", price: 1, at: 10, name: "TCS" };
  assert.deepEqual(newest(row, { "TCS.NS": { price: 2, at: 11 } }), { ...row, price: 2, at: 11 });
  assert.equal(newest(row, { "TCS.NS": { price: 2, at: 9 } }), row);
  assert.deepEqual([fmtMoney(731880000000, "INR"), fmtMoney(-114500000000, "USD"), fmtMoney(null, "USD")], ["73,188 crore", "-114.50B", "n/a"]);
  assert.deepEqual([isIndian("TCS.NS"), isIndian("AAPL")], [true, false]);
});
