import { test } from "node:test";
import assert from "node:assert/strict";
import t from "../../t01.js";

const server = (over = {}, fail = []) => {
  const calls = [];
  const f = async (url, o) => {
    const p = url.replace("http://127.0.0.1:8000/api/", ""); calls.push(`${o.method} ${p}`);
    if (fail.some((x) => p.startsWith(x))) throw new TypeError("fetch failed");
    return { ok: true, status: 200, json: async () => (p === "status" ? { running: true, real_enabled: false, active_mode: "paper", ...over } : { path: p }) };
  };
  return { f, calls };
};

test("one read collects every part; a part that fails is named, not hidden", async () => {
  const { f } = server({}, ["futures"]);
  const r = await t.makeT01({ fetchImpl: f, now: () => 5 }).desk();
  assert.deepEqual([r.ok, r.fetchedAt, r.data.missing, r.data.futures, r.data.status.running], [true, 5, ["futures"], null, true]);
});

test("T01 off: not ok, plain words, the last good copy is kept with its own time", async () => {
  const fail = []; const { f } = server({}, fail);
  const bot = t.makeT01({ fetchImpl: f, now: () => 7 });
  await bot.desk(); fail.push("");
  const r = await bot.desk();
  assert.deepEqual([r.ok, r.fetchedAt, r.data.status.running], [false, 7, true]);
  assert.match(r.error, /not answering/);
});

test("the four buttons call exactly their own address", async () => {
  for (const [name, path] of [["start", "start"], ["stop", "stop"], ["emergency", "emergency-stop"], ["resume", "resume"]]) {
    const { f, calls } = server();
    assert.deepEqual(await t.makeT01({ fetchImpl: f }).act(name), { ok: true });
    assert.equal(calls.at(-1), "POST " + path);
  }
});

test("nothing else can be pressed: real trading, wallet reset, coin choice, object keys", async () => {
  for (const name of ["real/enable", "reset-paper", "select", "constructor", "__proto__", "../real/enable", ""]) {
    const { f, calls } = server();
    assert.equal((await t.makeT01({ fetchImpl: f }).act(name)).ok, false, name);
    assert.deepEqual(calls, []);
  }
  assert.ok(!Object.values({ ...t.READS, ...t.ACTIONS }).some((p) => /real|reset|select/.test(p)));
});

test("start and resume are refused when T01 is not plainly on paper; stop and emergency always go through", async () => {
  for (const over of [{ real_enabled: true }, { active_mode: "real" }, { real_enabled: undefined }]) {
    for (const name of ["start", "resume"]) {
      const { f, calls } = server(over);
      const r = await t.makeT01({ fetchImpl: f }).act(name);
      assert.equal(r.ok, false); assert.match(r.error, /not in paper mode/);
      assert.ok(!calls.some((c) => c.startsWith("POST")));
    }
    for (const name of ["stop", "emergency"]) assert.equal((await t.makeT01({ fetchImpl: server(over).f }).act(name)).ok, true);
  }
});
