import { test } from "node:test";
import assert from "node:assert/strict";
import { contextGaps, contextRows, expectedText, figureText, laptopDays, left, local, marketKey, movesText, movesTitle, wakeGap, wakeOf, warning } from "../lib/macro.js";

const at = (m) => new Date(Date.parse("2027-01-13T13:30:00Z") + m * 60000).toISOString();
const cpi = { group: "cpi", title: "US consumer prices (CPI)", at: at(0), quiet: [at(-30), at(60)], moves: { crypto: 2.1, us_stocks: 3, forex: 3, gold: 1.9 }, figures: [] };
const gdp = { group: "gdp", title: "US economic growth (GDP)", at: at(-60), quiet: null, moves: { forex: 1.8 }, figures: [] };
const rbi = { group: "rbi", title: "RBI interest rate decision", at: at(600), quiet: null, moves: {}, figures: [] };
const macro = (over) => ({ ok: true, stale: false, asOf: at(-90), next: [gdp, cpi], past: [], ...over });

test("the warning for coins: a day ahead, inside the quiet time, after it", () => {
  const say = (m, x) => warning(x || macro(), Date.parse(at(m)));
  assert.equal(say(-60 * 25), null, "more than a day ahead says nothing");
  assert.equal(say(-60 * 5).text, "US consumer prices (CPI) in 5 h, 13:30 UTC");
  assert.equal(say(-60 * 5).tone, "mist");
  assert.deepEqual([say(-20).tone, say(-20).text], ["amber", "US consumer prices (CPI) in 20 min"]);
  const out = macro({ next: [], past: [cpi] });
  assert.equal(say(10, out).text, "US consumer prices (CPI) came out at 13:30 UTC, quiet until 14:30 UTC");
  assert.equal(say(60, out), null);
  assert.match(say(10, out).title, /Bitcoin moved 2.1 times.*does not say which way.*T01 opens no new paper trade/);
});

test("each market hears of the news that moves it", () => {
  const say = (m, market) => warning(macro({ next: [gdp, cpi, rbi] }), Date.parse(at(m)), market);
  assert.equal(say(-70, "forex").text, "US economic growth (GDP) in 10 min");
  assert.equal(say(-70, "crypto").text, "US consumer prices (CPI) in 1 h 10 min, 13:30 UTC", "GDP was not shown to move coins");
  assert.match(say(-10, "us_stocks").title, /US stocks moved 3 times/);
  assert.doesNotMatch(say(-10, "us_stocks").title, /T01/);
  assert.equal(say(0, "india").text, "RBI interest rate decision in 10 h, 23:30 UTC");
  assert.equal(say(590, "india").tone, "mist", "no alarm where nothing was shown");
  assert.match(say(590, "india").title, /not wider/);
  assert.deepEqual([marketKey("crypto"), marketKey("fx"), marketKey("stock", true), marketKey("stock", false)], ["crypto", "forex", "india", "us_stocks"]);
});

test("what a release moves is said with its numbers, or not at all", () => {
  assert.equal(movesText(cpi), "moves Bitcoin, US stocks, currencies, gold");
  assert.match(movesTitle(cpi), /Bitcoin 2.1 times, US stocks 3 times/);
  assert.deepEqual([movesText(rbi), movesTitle(rbi), movesText({})], ["", "", ""]);
});

test("a calendar that is missing or old is said, never shown as a quiet day", () => {
  assert.match(warning(macro({ stale: true }), Date.parse(at(-20))).text, /not up to date/);
  assert.match(warning({ ok: false, error: "calendar.json not found" }, 0, "forex").title, /not found/);
  assert.equal(warning(undefined, 0), null, "an older snapshot without macro stays silent");
});

test("a figure says what came out against what was expected, and by whom", () => {
  assert.equal(figureText({ name: "Core CPI m/m", forecast: "0.3%", forecast_from: "Forex Factory", previous: "0.2%", actual: null }), "Core CPI m/m: forecast 0.3%, last time 0.2%");
  assert.equal(figureText({ name: "Core CPI m/m", forecast: "0.2%", forecast_from: "Kalshi", actual: null }), "Core CPI m/m: forecast 0.2% (Kalshi)");
  assert.equal(figureText({ name: "Core CPI m/m", forecast: "0.3%", previous: "0.2%", actual: "0.4%", surprise: 0.1 }), "Core CPI m/m: 0.4% (forecast 0.3%, last time 0.2%), above forecast");
  assert.equal(figureText({ name: "X", forecast: null, previous: null, actual: "1%", surprise: null }), "X: 1% (no forecast)");
  assert.equal(expectedText({ expected: { "Forex Factory": "0.3%", Kalshi: "0.2%" } }), "Forex Factory 0.3%, Kalshi 0.2%");
  assert.equal(expectedText({ expected: { Kalshi: "0.2%" } }), "");
  const t = Date.parse(at(0));
  assert.deepEqual([left(at(1), t), left(at(90), t), left(at(60 * 47), t), left(at(60 * 72), t), left(at(-1), t)], ["in 1 min", "in 1 h 30 min", "in 47 h", "in 3 d", "now"]);
});

test("the operator's own clock names the day when it is another one there", () => {
  const was = process.env.TZ;
  process.env.TZ = "Asia/Kolkata";
  assert.deepEqual([local("2026-12-30T19:00:00Z"), local("2027-01-08T13:30:00Z")], ["31 Dec, 00:30 your time", "19:00 your time"]);
  if (was === undefined) delete process.env.TZ; else process.env.TZ = was;
});

test("rates, yields, currencies and India beside the calendar; what was not read is named", () => {
  const part = (data, error = null) => ({ data, error, readAt: "2026-12-26T06:00:00+00:00" });
  const c = { fed: part({ bank: "Fed", low: 4, rate: 4.25 }), boj: part({ bank: "Bank of Japan", rate: 1.5 }), rbi: part({ repo: 6, bond: { due: 2036, yield: 7.2472 } }),
    us_yields: part({ as_on: "2026-12-24", us2: { yield: 4.85, d5: 0.04 }, us10: { yield: 5.04, d5: -0.05 }, gap: 0.19 }, "OSError: no line"),
    currencies: part({ as_on: "2026-12-24", pairs: { "EUR/USD": { rate: 1.0695, d1: 0.16, d20: -2.55 } } }), india: part({ "India CPI y/y": { value: "6.2%", released: "2026-12-14" } }), ecb: part(null, "x") };
  const rows = Object.fromEntries(contextRows(c).map(([t, r, day]) => [t, { r, day }]));
  assert.deepEqual(rows["Interest rates of the central banks"].r, [["Fed", "4.00 to 4.25%", ""], ["Bank of Japan", "1.50%", ""], ["RBI", "6.00%", ""]]);
  assert.deepEqual(rows["Government bond yields"].r[1], ["US 10 years", "5.04%", "-0.05 in 5 days"]);
  assert.equal(rows["Government bond yields"].day, "2026-12-24");
  assert.deepEqual(rows["Currencies, the ECB's daily fixing"].r, [["EUR/USD", "1.0695", "+0.16% in a day, -2.55% in 20 days"]]);
  assert.deepEqual(rows["India, newest figures"].r, [["CPI y/y", "6.2%", "out 2026-12-14"]]);
  assert.deepEqual(contextGaps(c), ["us_yields (last read 2026-12-26)", "ecb (last read 2026-12-26)"]);
  assert.deepEqual([contextRows(null), contextGaps(null)], [[], []]);
});

test("the days the laptop must be ready, on the operator's own clock", () => {
  const was = process.env.TZ;
  process.env.TZ = "Asia/Kolkata";
  const now = Date.parse("2027-01-07T14:00:00Z"), t = (start, ...ids) => ({ start, ids, titles: ids });
  const m = { wake: { renewedAt: "2027-01-05T00:00:00Z", error: null, times: [t("2027-01-05T14:51:00Z", "jolts"), t("2027-01-08T13:21:00Z", "jobs"), t("2027-01-27T18:51:00Z", "fomc"), t("2027-01-28T13:21:00Z", "gdp", "pce")] } };
  assert.deepEqual(laptopDays(m, now).map((d) => [d.when, d.what, d.soon]),
    [["Fri 8 Jan, 18:51", "jobs", true], ["Thu 28 Jan, 00:21", "fomc", false], ["Thu 28 Jan, 18:51", "gdp + pce", false]]);
  assert.deepEqual([wakeOf(m, "pce"), wakeOf(m, "cpi"), wakeOf({ wake: null }, "pce"), wakeOf(undefined, "pce")], ["Thu 28 Jan, 18:51", "", "", ""]);
  assert.equal(wakeGap(m, now), "");
  assert.match(wakeGap(m, now + 20 * 864e5), /renewed 22 days ago/);
  assert.match(wakeGap({ wake: { ...m.wake, error: "OSError: access denied" } }, now), /could not be renewed \(OSError: access denied\).*last time it worked/);
  assert.match(wakeGap({ wake: null }, now), /not set up/);
  assert.deepEqual([wakeGap({}, now), laptopDays(null, now)], ["", []], "an older snapshot stays silent");
  if (was === undefined) delete process.env.TZ; else process.env.TZ = was;
});
