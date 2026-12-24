import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import ipc from "../../ipc.js";
import yahoo from "../../yahoo.js";

test("bridge: quotes are asked once in 20 s, a failed refresh keeps the old prices, alerts answer in words", async () => {
  const h = {}, real = yahoo.quotes, dir = fs.mkdtempSync(path.join(os.tmpdir(), "q-"));
  let n = 0;
  yahoo.quotes = async (m, more) => { n++; if (more.includes("FAIL")) throw new Error("no net"); return [{ symbol: m, more }]; };
  try {
    const { alerts } = ipc.register({ handle: (k, f) => { h[k] = f; } }, { ROOT: dir, prefsFile: path.join(dir, "prefs.json"), t01: {}, streamOf: () => ({}) });
    assert.deepEqual((await h["quotes:get"]({}, "stock", ["AAPL", "ibm", "IBM"])).data, [{ symbol: "stock", more: ["IBM"] }]); // listed names and nonsense are not extras
    await h["quotes:get"]({}, "stock", ["IBM", "MSFT"]); assert.equal(n, 1);
    const r = await h["quotes:get"]({}, "stock", ["FAIL"]); assert.equal(r.ok, false); assert.equal(r.data[0].symbol, "stock"); assert.equal(r.error, "no net");
    assert.deepEqual(await h["alerts:add"]({}, { symbol: "x" }), { ok: false, error: "Unknown symbol." });
    assert.deepEqual(h["alerts:list"]({}), { alerts: [], problem: null }); alerts.stop();
  } finally { yahoo.quotes = real; }
});
