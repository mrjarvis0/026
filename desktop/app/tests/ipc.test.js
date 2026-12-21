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
