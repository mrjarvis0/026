// Main-process side of window.api (see preload.js). Read-only except prefs.
const fs = require("fs");
const path = require("path");
const marketData = require("./market-data.js");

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
  return function run(name, args) {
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

const SNAPSHOTS = ["agents", "events"]; // grows with each screen
// The page may only ask for these arguments; anything else is dropped before it reaches Python.
const cleanArgs = (name, a) => (name === "events" && a ? { windowH: [24, 168, 720].includes(a.windowH) ? a.windowH : 24, includeUs: a.includeUs === true } : undefined);

function register(ipcMain, { ROOT, prefsFile, shell, feedReader = makeFeedReader(path.join(ROOT, "data", "market", "live.json")), snapshots = makeSnapshotRunner({ cwd: __dirname }) }) {
  const prefs = makePrefs(prefsFile);
  ipcMain.handle("data:get", async (_e, name, args) => {
    if (name === "feed") return feedReader();
    if (SNAPSHOTS.includes(name)) return snapshots(name, cleanArgs(name, args));
    return { ok: false, error: `no data source named "${name}"`, fetchedAt: Date.now() };
  });
  ipcMain.handle("open:reveal", (_e, rel) => { const p = insideRoot(ROOT, rel); if (!p || !shell) return false; shell.showItemInFolder(p); return true; });
  ipcMain.handle("klines:get", async (_e, symbol, tf) => { try { return { ok: true, data: await marketData.getKlines(ROOT, String(symbol), String(tf)) }; } catch (e) { return { ok: false, error: e.message }; } });
  ipcMain.handle("coin:select", (_e, symbol) => { try { return marketData.selectCoin(ROOT, String(symbol)); } catch (e) { return { ok: false, note: e.message }; } });
  ipcMain.handle("prefs:get", (_e, key) => prefs.get(String(key)));
  ipcMain.handle("prefs:set", (_e, key, value) => { prefs.set(String(key), value); return true; });
}

module.exports = { makeFeedReader, makeSnapshotRunner, makePrefs, cleanArgs, insideRoot, register };
