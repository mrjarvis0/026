import { test } from "node:test";
import assert from "node:assert/strict";
import { ageText, feedState, ago as agoLabel } from "../lib/age.js";

const NOW = Date.parse("2026-12-21T12:00:00Z");
const ago = (ms) => new Date(NOW - ms).toISOString();

test("ageText picks seconds, minutes, hours, days", () => {
  assert.equal(ageText(3000), "3 s");
  assert.equal(ageText(240000), "4 min");
  assert.equal(ageText(5 * 3600e3), "5 h");
  assert.equal(ageText(1.9 * 864e5), "1.9 d");
  assert.equal(ageText(2 * 864e5), "2 d");
});

test("feed under 60 s old is live", () => {
  const s = feedState(ago(5000), NOW);
  assert.equal(s.kind, "live");
  assert.equal(s.text, "Binance live, 5 s ago");
});

test("regression: live.json says live while as_of is 1.9 days old -> stale from the age, not the flag", () => {
  const s = feedState(ago(1.9 * 864e5), NOW);
  assert.deepEqual([s.kind, s.text], ["stale", "feed stopped, 1.9 d ago"]);
});

test("missing or unparsable as_of is 'none', never a crash", () => {
  assert.equal(feedState(null, NOW).kind, "none");
  assert.equal(feedState("garbage", NOW).kind, "none");
  assert.equal(feedState("garbage", NOW).text, "feed unreadable");
});

test("as_of in the future (clock skew) is 'ahead', never a negative age", () => {
  const s = feedState(ago(-10000), NOW);
  assert.equal(s.kind, "ahead");
  assert.equal(s.text, "clock ahead");
  assert.equal(feedState(ago(-1000), NOW).kind, "live"); // under 5 s of skew is noise
});

test("ago reads both directions: 5 h ago, in 2 d", () => {
  assert.equal(agoLabel(ago(5 * 3600e3), NOW), "5 h ago");
  assert.equal(agoLabel(ago(-2 * 864e5), NOW), "in 2 d");
});
