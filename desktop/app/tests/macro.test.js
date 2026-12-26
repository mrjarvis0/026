import { test } from "node:test";
import assert from "node:assert/strict";
import { figureText, left, local, warning } from "../lib/macro.js";

const at = (m) => new Date(Date.parse("2027-01-13T13:30:00Z") + m * 60000).toISOString();
const cpi = { title: "US consumer prices (CPI)", at: at(0), quiet: [at(-30), at(60)], move: 2.1, figures: [] };
const gdp = { title: "US economic growth (GDP)", at: at(-60), quiet: null, move: null, figures: [] };
const macro = (over) => ({ ok: true, stale: false, asOf: at(-90), next: [gdp, cpi], past: [], ...over });

test("the warning: a day ahead, inside the quiet time, after it", () => {
  const say = (m, x) => warning(x || macro(), Date.parse(at(m)));
  assert.equal(say(-60 * 25), null, "more than a day ahead says nothing");
  assert.equal(say(-60 * 5).text, "US consumer prices (CPI) in 5 h, 13:30 UTC");
  assert.equal(say(-60 * 5).tone, "mist");
  assert.deepEqual([say(-20).tone, say(-20).text], ["amber", "US consumer prices (CPI) in 20 min"]);
  const out = macro({ next: [], past: [cpi] });
  assert.equal(say(10, out).text, "US consumer prices (CPI) came out at 13:30 UTC, quiet until 14:30 UTC");
  assert.equal(say(60, out), null);
  assert.match(say(10, out).title, /does not say which way/);
});

test("a calendar that is missing or old is said, never shown as a quiet day", () => {
  assert.match(warning(macro({ stale: true }), Date.parse(at(-20))).text, /not up to date/);
  assert.match(warning({ ok: false, error: "calendar.json not found" }, 0).title, /not found/);
  assert.equal(warning(undefined, 0), null, "an older snapshot without macro stays silent");
});

test("a figure says what came out against what was expected", () => {
  assert.equal(figureText({ name: "Core CPI m/m", forecast: "0.3%", previous: "0.2%", actual: null }), "Core CPI m/m: forecast 0.3%, last time 0.2%");
  assert.equal(figureText({ name: "Core CPI m/m", forecast: "0.3%", previous: "0.2%", actual: "0.4%", surprise: 0.1 }), "Core CPI m/m: 0.4% (forecast 0.3%, last time 0.2%), above forecast");
  assert.equal(figureText({ name: "X", forecast: null, previous: null, actual: "1%", surprise: null }), "X: 1% (no forecast)");
  const t = Date.parse(at(0));
  assert.deepEqual([left(at(1), t), left(at(90), t), left(at(60 * 47), t), left(at(60 * 72), t), left(at(-1), t)], ["in 1 min", "in 1 h 30 min", "in 47 h", "in 3 d", "now"]);
});

test("the operator's own clock names the day when it is another one there", () => {
  const was = process.env.TZ;
  process.env.TZ = "Asia/Kolkata";
  assert.deepEqual([local("2026-12-30T19:00:00Z"), local("2027-01-08T13:30:00Z")], ["31 Dec, 00:30 your time", "19:00 your time"]);
  if (was === undefined) delete process.env.TZ; else process.env.TZ = was;
});
