// Main-process side of window.api (see preload.js). Read-only except prefs.
const fs = require("fs");
const path = require("path");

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

function register(ipcMain, { ROOT, prefsFile, feedReader = makeFeedReader(path.join(ROOT, "data", "market", "live.json")) }) {
  const prefs = makePrefs(prefsFile);
  ipcMain.handle("data:get", async (_e, name) => {
    if (name === "feed") return feedReader();
    return { ok: false, error: `no data source named "${name}"`, fetchedAt: Date.now() };
  });
  ipcMain.handle("prefs:get", (_e, key) => prefs.get(String(key)));
  ipcMain.handle("prefs:set", (_e, key, value) => { prefs.set(String(key), value); return true; });
}

module.exports = { makeFeedReader, makePrefs, register };
