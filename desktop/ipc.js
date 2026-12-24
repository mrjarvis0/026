// Main-process side of window.api (see preload.js). Writes: prefs, the Journal, price alerts, the coin A005 follows, and T01's paper-bot buttons.
const fs = require("fs");
const path = require("path");
const marketData = require("./market-data.js");
const yahoo = require("./yahoo.js");
const { makeAlerts } = require("./alerts.js");
const { makeStream } = require("./stream.js");
const { makeT01 } = require("./t01.js");
const { getResults } = require("./results.js");

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// A005 replaces live.json while we read it: retry once, then keep the last good copy so the age keeps counting.
// validate(json) may reject a file that parses but is not a feed.
function makeFeedReader(file, { read = fs.readFileSync, wait = sleep, validate = () => true } = {}) {
  let last = null;
  return async function readFeed() {
    let err;
    for (let i = 0; i < 2; i++) {
      try {
        const j = JSON.parse(read(file, "utf8"));
        if (!j || typeof j !== "object" || !validate(j)) throw new Error("not a feed");
        last = j;
        return { ok: true, data: j, fetchedAt: Date.now() };
      } catch (e) { err = e; if (i === 0) await wait(150); }
    }
    return { ok: false, data: last, error: `live.json unreadable: ${err.message}`, fetchedAt: Date.now() };
  };
}

// Runs `python -m snapshot <name>` (desktop/snapshot) and caches the answer. One run per name at a time; a failed or slow
// run answers {ok:false, error} together with the last good copy, so one broken panel never blanks the screen.
function makeSnapshotRunner({ python = "python", cwd, timeoutMs = 45000, ttlMs = 15000, exec = require("child_process").execFile, now = Date.now }) {
  const cache = {}, running = {};
  const run = function run(name, args) {
    const key = args ? name + JSON.stringify(args) : name;
    const c = cache[key];
    if (c && c.ok && now() - c.fetchedAt < ttlMs) return Promise.resolve(c);
    if (running[key]) return running[key];
    return (running[key] = new Promise((resolve) => {
      exec(python, ["-m", "snapshot", name, ...(args ? [JSON.stringify(args)] : [])], { cwd, timeout: timeoutMs, windowsHide: true, maxBuffer: 16 * 1024 * 1024 }, (err, stdout) => {
        delete running[key];
        let res;
        try {
          if (err) throw new Error(err.killed ? `took longer than ${timeoutMs / 1000} s` : err.message.split("\n")[0]);
          const j = JSON.parse(stdout);
          if (j && j.error) throw new Error(j.error);
          res = { ok: true, data: j, fetchedAt: now() };
        } catch (e) { res = { ok: false, data: c ? c.data : null, error: `${name}: ${e.message}`, fetchedAt: now() }; }
        cache[key] = res.ok ? res : { ...res, fetchedAt: c ? c.fetchedAt : 0 }; // a failure is never cached as fresh
        resolve(res);
      });
    }));
  };
  run.clear = (name) => { for (const k of Object.keys(cache)) if (k === name || k.startsWith(name + "{")) delete cache[k]; }; // after a write, the next read is fresh
  return run;
}

// The only thing the page may send to the journal. Python validates again; this keeps stray keys and objects out of the command line.
const TRADE_KEYS = ["coin", "market", "style", "side", "entry", "size", "stop", "target", "signal", "why"];
const cleanTrade = (t) => { const o = {}; if (t && typeof t === "object") for (const k of TRADE_KEYS) { const v = t[k]; if (typeof v === "string" || typeof v === "number" || v === null) o[k] = v; } return o; };

// Saves one trade through Python (no shell: the JSON is a single argument). Resolves {ok, id} or {ok:false, error} with the reason in plain words.
function makeJournalWriter({ python = "python", cwd, timeoutMs = 15000, exec = require("child_process").execFile }) {
  return (trade) => new Promise((resolve) => {
    exec(python, ["-m", "snapshot", "journal-add", JSON.stringify(cleanTrade(trade))], { cwd, timeout: timeoutMs, windowsHide: true }, (err, stdout) => {
      try {
        if (err) throw new Error(err.killed ? "saving took too long" : err.message.split("\n")[0]);
        const j = JSON.parse(stdout);
        if (j.error) throw new Error(j.error.replace(/^ValueError: /, ""));
        resolve({ ok: true, id: j.id });
      } catch (e) { resolve({ ok: false, error: e.message }); }
    });
  });
}

// A path the page asks to reveal must resolve inside the repository; anything else (.., absolute paths, other drives) is refused.
function insideRoot(root, rel) {
  if (typeof rel !== "string" || !rel || path.isAbsolute(rel)) return null;
  const full = path.resolve(root, rel);
  const r = path.resolve(root);
  return full.toLowerCase().startsWith((r + path.sep).toLowerCase()) ? full : null;
}

function makePrefs(file) {
  const load = () => { try { return JSON.parse(fs.readFileSync(file, "utf8")); } catch { return {}; } };
  return {
    get: (key) => load()[key],
    set(key, value) {
      const all = { ...load(), [key]: value };
      fs.mkdirSync(path.dirname(file), { recursive: true });
      fs.writeFileSync(file + ".tmp", JSON.stringify(all)); // write beside, then rename: a crash never leaves half a file
      fs.renameSync(file + ".tmp", file);
    },
  };
}

const SNAPSHOTS = ["agents", "events", "journal", "home", "marks", "t01rules", "setups", "rules", "rulebook"]; // grows with each screen
// The page may only ask for these arguments; anything else is dropped before it reaches Python.
const cleanArgs = (name, a) => {
  if (name === "events" && a) return { windowH: [24, 168, 720].includes(a.windowH) ? a.windowH : 24, includeUs: a.includeUs === true };
  if ((name === "marks" || name === "rules") && a && marketData.SYMBOL_RE.test(a.symbol) && Object.hasOwn(marketData.LIMITS, a.tf)) return { symbol: a.symbol, tf: a.tf, market: a.market === "perp" ? "perp" : "spot" };
  if (name === "setups" && a) return { market: ["stock", "fx"].includes(a.market) ? a.market : "crypto" };
  if (name === "t01rules" && a) { const n = (v) => (Number.isFinite(v) && v >= 0 ? v : 0); return { spot: n(a.spot), spotWins: n(a.spotWins), futures: n(a.futures), futuresWins: n(a.futuresWins) }; }
  return undefined;
};

function register(ipcMain, { ROOT, prefsFile, shell, feedReader = makeFeedReader(path.join(ROOT, "data", "market", "live.json")), snapshots = makeSnapshotRunner({ cwd: __dirname }), journalWriter = makeJournalWriter({ cwd: __dirname }), t01 = makeT01(), streamOf = makeStream, ring = () => {}, alerts = makeAlerts({ file: path.join(path.dirname(prefsFile), "alerts.json"), ring }) }) {
  const prefs = makePrefs(prefsFile);
  ipcMain.handle("data:get", async (_e, name, args) => {
    if (name === "feed") return feedReader();
    if (name === "desk") return t01.desk();
    if (SNAPSHOTS.includes(name)) return snapshots(name, cleanArgs(name, args));
    return { ok: false, error: `no data source named "${name}"`, fetchedAt: Date.now() };
  });
  ipcMain.handle("open:reveal", (_e, rel) => { const p = insideRoot(ROOT, rel); if (!p || !shell) return false; shell.showItemInFolder(p); return true; });
  ipcMain.handle("klines:get", async (_e, symbol, tf, market = "spot", before = null) => { try { return { ok: true, data: await marketData.getKlines(ROOT, String(symbol), String(tf), { market: String(market), before }) }; } catch (e) { return { ok: false, error: e.message }; } });
  const last = {}; // the last good list of each market: it answers for 20 s, and a failed refresh keeps it while its times get older on screen
  ipcMain.handle("quotes:get", async (_e, market, extra) => {
    const m = market === "fx" ? "fx" : "stock", more = yahoo.others(m, Array.isArray(extra) ? extra.map(String) : []), key = more.join(), old = last[m];
    if (old && old.key === key && Date.now() - old.at < 20000) return { ok: true, data: old.rows };
    try { const rows = await yahoo.quotes(m, more); last[m] = { key, at: Date.now(), rows }; return { ok: true, data: rows }; } catch (e) { return { ok: false, data: old ? old.rows : null, error: e.message }; }
  });
  ipcMain.handle("results:get", async (_e, symbol) => { try { return { ok: true, data: await getResults(ROOT, String(symbol)) }; } catch (e) { return { ok: false, error: e.message }; } });
  ipcMain.handle("alerts:list", () => alerts.list());
  ipcMain.handle("alerts:add", async (_e, x) => { try { return { ok: true, alert: await alerts.add(x) }; } catch (e) { return { ok: false, error: e.message }; } });
  ipcMain.handle("alerts:remove", (_e, id) => { alerts.remove(String(id)); return true; });
  ipcMain.handle("coin:select", (_e, symbol) => { try { return marketData.selectCoin(ROOT, String(symbol)); } catch (e) { return { ok: false, note: e.message }; } });
  // Live data goes to the page that asked for it, and stops when that page goes away or reloads.
  let page = null;
  const stream = streamOf({ send: (m) => { if (page && !page.isDestroyed()) page.send("stream:data", m); } });
  const known = new WeakSet();
  ipcMain.handle("stream:watch", (e, symbol, tf, market) => {
    page = e.sender;
    if (!known.has(page)) { known.add(page); page.on("did-start-loading", stream.stop); page.on("render-process-gone", stream.stop); page.on("destroyed", stream.stop); }
    try { return { ok: true, key: stream.watch(String(symbol), String(tf), String(market)) }; } catch (err) { return { ok: false, error: err.message }; }
  });
  ipcMain.handle("stream:stop", () => { stream.stop(); return true; });
  ipcMain.handle("bot:act", (_e, name) => t01.act(String(name)));
  ipcMain.handle("journal:add", async (_e, trade) => { const r = await journalWriter(trade); if (r.ok && snapshots.clear) snapshots.clear("journal"); return r; });
  ipcMain.handle("prefs:get", (_e, key) => prefs.get(String(key)));
  ipcMain.handle("prefs:set", (_e, key, value) => { prefs.set(String(key), value); return true; });
  return { alerts };
}

module.exports = { makeFeedReader, makeSnapshotRunner, makePrefs, makeJournalWriter, cleanTrade, cleanArgs, insideRoot, register };
