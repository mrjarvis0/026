import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import ipc from "../../ipc.js";

const noWait = () => Promise.resolve();

test("half-written live.json: retries once and reads the good copy", async () => {
  let n = 0;
  const read = () => (++n === 1 ? '{"as_of": "2026-12-2' : '{"as_of":"2026-12-21T10:00:00Z"}');
  const r = await ipc.makeFeedReader("x", { read, wait: noWait })();
  assert.equal(r.ok, true);
  assert.equal(r.data.as_of, "2026-12-21T10:00:00Z");
});

test("unreadable twice: ok=false but the last good copy is kept so its age keeps counting", async () => {
  let good = true;
  const read = () => { if (good) return '{"as_of":"2026-12-21T10:00:00Z"}'; throw new Error("EBUSY"); };
  const reader = ipc.makeFeedReader("x", { read, wait: noWait });
  await reader();
  good = false;
  const r = await reader();
  assert.equal(r.ok, false);
  assert.equal(r.data.as_of, "2026-12-21T10:00:00Z");
  assert.match(r.error, /live\.json unreadable/);
});

test("a missing file on first read gives ok=false and no data, not a crash", async () => {
  const r = await ipc.makeFeedReader("x", { read: () => { throw new Error("ENOENT"); }, wait: noWait })();
  assert.deepEqual([r.ok, r.data], [false, null]);
});

test("prefs round-trip and survive a corrupt file", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "prefs-"));
  const file = path.join(dir, "prefs.json");
  const p = ipc.makePrefs(file);
  p.set("route", "agents");
  assert.equal(ipc.makePrefs(file).get("route"), "agents");
  fs.writeFileSync(file, "{broken");
  assert.equal(ipc.makePrefs(file).get("route"), undefined);
  fs.rmSync(dir, { recursive: true });
});

const fakeExec = (answers) => { const calls = []; const f = (cmd, args, opts, cb) => { calls.push(args[2]); const a = answers.shift(); setImmediate(() => cb(a.err || null, a.out || "")); }; f.calls = calls; return f; };

test("snapshot: good answer is parsed and cached for the ttl (no second process)", async () => {
  let t = 1000;
  const exec = fakeExec([{ out: '{"n":1}' }]);
  const run = ipc.makeSnapshotRunner({ cwd: ".", exec, now: () => t });
  assert.deepEqual((await run("agents")).data, { n: 1 });
  t += 5000;
  assert.equal((await run("agents")).data.n, 1);
  assert.equal(exec.calls.length, 1);
});

test("snapshot: python error or timeout -> ok=false with the last good copy and a plain message", async () => {
  let t = 0;
  const exec = fakeExec([{ out: '{"n":1}' }, { err: Object.assign(new Error("boom"), { killed: true }) }]);
  const run = ipc.makeSnapshotRunner({ cwd: ".", exec, now: () => t, ttlMs: 10 });
  await run("agents");
  t = 100;
  const r = await run("agents");
  assert.equal(r.ok, false);
  assert.match(r.error, /agents: took longer than 45 s/);
  assert.equal(r.data.n, 1);
});

test("snapshot: {error} from the reader and invalid JSON both become ok=false, not a throw", async () => {
  const run = ipc.makeSnapshotRunner({ cwd: ".", exec: fakeExec([{ out: '{"error":"KeyError: x"}' }, { out: "not json" }]), ttlMs: 0 });
  assert.match((await run("agents")).error, /KeyError: x/);
  assert.equal((await run("agents")).ok, false);
});

test("snapshot: two calls at once share one process", async () => {
  const exec = fakeExec([{ out: '{"n":2}' }]);
  const run = ipc.makeSnapshotRunner({ cwd: ".", exec });
  const [a, b] = await Promise.all([run("agents"), run("agents")]);
  assert.equal(a, b);
  assert.equal(exec.calls.length, 1);
});

test("snapshot: arguments are passed to python and cached per argument set", async () => {
  const seen = [];
  const exec = (cmd, args, opts, cb) => { seen.push(args.slice(2)); setImmediate(() => cb(null, '{"ok":1}')); };
  const run = ipc.makeSnapshotRunner({ cwd: ".", exec });
  await run("events", { windowH: 24 });
  await run("events", { windowH: 168 });
  await run("events", { windowH: 24 });
  assert.deepEqual(seen, [["events", '{"windowH":24}'], ["events", '{"windowH":168}']]);
});

test("the page cannot smuggle arguments: only 24/168/720 hours and a true/false US switch pass", () => {
  assert.deepEqual(ipc.cleanArgs("events", { windowH: 99999, includeUs: "yes", rm: "-rf" }), { windowH: 24, includeUs: false });
  assert.deepEqual(ipc.cleanArgs("events", { windowH: 168, includeUs: true }), { windowH: 168, includeUs: true });
  assert.equal(ipc.cleanArgs("agents", { windowH: 168 }), undefined);
  assert.deepEqual(ipc.cleanArgs("marks", { symbol: "ETH/USDT", tf: "1h", x: 1 }), { symbol: "ETH/USDT", tf: "1h", market: "spot" });
  assert.equal(ipc.cleanArgs("marks", { symbol: "ETH/USDT", tf: "1h", market: "perp" }).market, "perp");
  assert.equal(ipc.cleanArgs("marks", { symbol: "ETH/USDT", tf: "1h", market: "stock; rm" }).market, "spot");
  assert.equal(ipc.cleanArgs("marks", { symbol: "ETH/USDT; rm", tf: "1h" }), undefined);
  assert.deepEqual(ipc.cleanArgs("rules", { symbol: "ETH/USDT", tf: "4h", market: "perp", file: "../x" }), { symbol: "ETH/USDT", tf: "4h", market: "perp" });
  assert.equal(ipc.cleanArgs("rules", { symbol: "../../x", tf: "4h" }), undefined);
  assert.equal(ipc.cleanArgs("marks", { symbol: "ETH/USDT", tf: "7y" }), undefined);
});

test("reveal: only paths inside the repository are allowed (no .., no absolute paths, no sibling-prefix trick)", () => {
  const root = path.resolve(os.tmpdir(), "repo");
  assert.equal(ipc.insideRoot(root, "data/arb/arb.db"), path.resolve(root, "data/arb/arb.db"));
  assert.equal(ipc.insideRoot(root, "../secret.txt"), null);
  assert.equal(ipc.insideRoot(root, "data/../../secret.txt"), null);
  assert.equal(ipc.insideRoot(root, path.resolve(os.tmpdir(), "x.txt")), null);
  assert.equal(ipc.insideRoot(root, "..\\repo2\\x"), null);
  assert.equal(ipc.insideRoot(root, ""), null);
  assert.equal(ipc.insideRoot(root, 5), null);
});

test("journal: only the form's own fields, as strings or numbers, reach the command line", () => {
  const t = ipc.cleanTrade({ coin: "ETH/USDT", entry: 5, why: "x", evil: "y", stop: { a: 1 }, size: undefined, target: null });
  assert.deepEqual(t, { coin: "ETH/USDT", entry: 5, why: "x", target: null });
  assert.deepEqual(ipc.cleanTrade(null), {});
});

test("journal writer: passes one JSON argument, returns the id, and shows Python's reason without the class name", async () => {
  const calls = [];
  const exec = (cmd, args, opts, cb) => { calls.push(args); setImmediate(() => cb(null, calls.length === 1 ? '{"id": 7}' : '{"error": "ValueError: signal (what made you look) is required"}')); };
  const w = ipc.makeJournalWriter({ cwd: ".", exec });
  assert.deepEqual(await w({ coin: "ETH/USDT", junk: 1 }), { ok: true, id: 7 });
  assert.deepEqual(calls[0], ["-m", "snapshot", "journal-add", '{"coin":"ETH/USDT"}']);
  assert.deepEqual(await w({}), { ok: false, error: "signal (what made you look) is required" });
});

test("journal writer: a killed process says it took too long", async () => {
  const exec = (cmd, args, opts, cb) => setImmediate(() => cb(Object.assign(new Error("x"), { killed: true }), ""));
  assert.deepEqual(await ipc.makeJournalWriter({ cwd: ".", exec })({}), { ok: false, error: "saving took too long" });
});

test("snapshot runner: clear() makes the next read run Python again", async () => {
  let n = 0;
  const exec = (cmd, args, opts, cb) => { n++; setImmediate(() => cb(null, "{}")); };
  const run = ipc.makeSnapshotRunner({ cwd: ".", exec });
  await run("journal"); await run("journal");
  assert.equal(n, 1);
  run.clear("journal");
  await run("journal");
  assert.equal(n, 2);
});

// A stand-in for Electron: handlers by name, and a page that can go away.
const wired = (over = {}) => {
  const h = {}, on = {}, got = [], log = [];
  const page = { isDestroyed: () => false, send: (ch, m) => got.push([ch, m]), on: (ev, f) => { (on[ev] = on[ev] || []).push(f); } };
  let push;
  const streamOf = ({ send }) => { push = send; return { watch: (...a) => { log.push(a); return a.join("|"); }, stop: () => log.push("stop") }; };
  const t01 = { desk: async () => ({ ok: true, data: "desk" }), act: async (n) => ({ ok: true, n }) };
  ipc.register({ handle: (n, f) => { h[n] = f; } }, { ROOT: ".", prefsFile: "x", shell: null, t01, streamOf, ...over });
  return { h, on, got, log, page, push: (m) => push(m) };
};

test("live stream: goes to the page that asked, and stops when that page reloads, crashes or closes", async () => {
  const w = wired();
  w.push({ key: "early" }); // nobody asked yet
  assert.deepEqual(await w.h["stream:watch"]({ sender: w.page }, "SOL/USDT", "1h", "perp"), { ok: true, key: "SOL/USDT|1h|perp" });
  await w.h["stream:watch"]({ sender: w.page }, "BTC/USDT", "1h", "spot");
  w.push({ key: "k" });
  assert.deepEqual(w.got, [["stream:data", { key: "k" }]]);
  for (const ev of ["did-start-loading", "render-process-gone", "destroyed"]) { assert.equal(w.on[ev].length, 1); w.on[ev][0](); assert.equal(w.log.at(-1), "stop"); }
});

test("the paper bot's data and buttons have their own channels, and a bad coin is an answer, not a crash", async () => {
  const w = wired({ streamOf: undefined });
  assert.equal((await w.h["data:get"]({}, "desk")).data, "desk");
  assert.deepEqual(await w.h["bot:act"]({}, "stop"), { ok: true, n: "stop" });
  assert.match((await w.h["stream:watch"]({ sender: w.page }, "nope", "1h", "spot")).error, /bad coin/);
  assert.match((await w.h["klines:get"]({}, "ETH/USDT", "1h", "spot", "1;x")).error, /bad time/);
});

test("rules of the bot: only four numbers reach the command line", () => {
  assert.deepEqual(ipc.cleanArgs("t01rules", { spot: 10, spotWins: "3", futures: -1, futuresWins: NaN, x: 1 }), { spot: 10, spotWins: 0, futures: 0, futuresWins: 0 });
});
