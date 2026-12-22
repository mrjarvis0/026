import { test } from "node:test";
import assert from "node:assert/strict";
import so from "../../start-order.js";

const { startInOrder, STEPS } = so;

// a fake clock: sleeping moves time, nothing really waits
function world(readyAt) {
  let t = 0;
  const log = [];
  return {
    log,
    now: () => t,
    sleep: async (ms) => { t += ms; },
    start: async (name) => { log.push(`start ${name} @${t}`); },
    ready: async (name) => t >= (readyAt[name] ?? 0),
  };
}

test("the four services are started one at a time, each only once the one before is up", async () => {
  const w = world({ T01: 8000, A005: 12000, A013: 13000, supervisor: 14000 });
  await startInOrder(w);
  assert.deepEqual(w.log, ["start T01 @0", "start A005 @8000", "start A013 @12000", "start supervisor @13000"]);
  assert.deepEqual(STEPS.map((s) => s[0]), ["T01", "A005", "A013", "supervisor"]);
});

test("a service that never comes up is waited for only so long, then the next one starts", async () => {
  const w = world({ T01: Infinity });
  await startInOrder({ ...w, steps: [["T01", 45000], ["A005", 45000]] });
  assert.deepEqual(w.log, ["start T01 @0", "start A005 @45000"]);
});

test("a start or a readiness check that throws does not stop the others", async () => {
  const w = world({});
  const errors = [];
  await startInOrder({
    ...w,
    steps: [["A", 3000], ["B", 3000], ["C", 3000]],
    start: async (n) => { if (n === "A") throw new Error("no python"); w.log.push("start " + n); },
    ready: async (n) => { if (n === "B") throw new Error("probe broke"); return true; },
    onError: (n, e) => errors.push(`${n}: ${e.message}`),
  });
  assert.deepEqual(w.log, ["start B", "start C"]);
  assert.ok(errors.includes("A: no python") && errors.includes("B: probe broke"));
});

test("quitting stops the chain: nothing more is started", async () => {
  const w = world({ T01: 5000 });
  let quitting = false;
  await startInOrder({ ...w, stop: () => quitting, sleep: async (ms) => { await w.sleep(ms); quitting = true; } });
  assert.deepEqual(w.log, ["start T01 @0"]);
});

test("the caller is told which service is being brought up, and when all are done", async () => {
  const seen = [];
  await startInOrder({ ...world({}), onStep: (n) => seen.push(n) });
  assert.deepEqual(seen, ["T01", "A005", "A013", "supervisor", null]);
});

test("regression: a live file left over from before the restart does not count as the feed being up", () => {
  const start = Date.parse("2026-12-22T14:00:00Z");
  const at = (s) => new Date(start + s * 1000).toISOString();
  assert.equal(so.fedSince(at(-14), start, start + 1000), false);   // written by the old instance, 14 s before
  assert.equal(so.fedSince(at(3), start, start + 5000), true);      // written after we started it
  assert.equal(so.fedSince(at(3), start, start + 60000), false);    // written after, but stopped since
  assert.equal(so.fedSince("garbage", start, start), false);
});
