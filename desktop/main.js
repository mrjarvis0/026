// 026 desktop shell: show the boot screen and, behind it, start T01, A005, A013 and the supervisor one at a time.
// The boot screen stays until the operator presses Skip; then the app (desktop/app/index.html).
// Close = hide to tray (fleet keeps running). Tray > Quit stops everything we started.
const { app, BrowserWindow, Tray, Menu, Notification, ipcMain, shell } = require("electron");
const { spawn, execFileSync } = require("child_process");
const fs = require("fs");
const net = require("net");
const path = require("path");
const { restartDelayMs } = require("./restart-policy");
const ipc = require("./ipc");
const { said } = require("./alerts.js");
const { giveUp } = require("./hand-over");
const { startInOrder, fedSince } = require("./start-order");
const binanceMap = require("./binance-map");

const ROOT = path.resolve(__dirname, "..");
const ICON = path.join(__dirname, "icon.png");
try { const lp = path.join(__dirname, "desktop.log"); if (fs.statSync(lp).size > 2 * 1024 * 1024) fs.renameSync(lp, lp + ".old"); } catch {} // keep one old copy, start a fresh log
const LOG = fs.openSync(path.join(__dirname, "desktop.log"), "a");
const SMOKE = !!process.env.SMOKE;
const AUTO_APP = !process.env.BOOT_SHOT; // BOOT_SHOT photographs the boot page, so even the safety net must not swap it away
if (process.env.USER_DATA_DIR) app.setPath("userData", process.env.USER_DATA_DIR); // tests: a private profile, so a running 026 does not block them

// [name, port to probe (null = supervisor guards itself with a lock), cmd, args, cwd]
const SERVICES = [
  ["supervisor", null, "python", ["live/supervisor.py"], ROOT],
  ["T01", 8000, "python", ["-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000", "--no-access-log"],
    path.join(ROOT, "agents", "T01_Smart_Binance_Intelligence")],
  ["A013", null, "python", ["-m", "agents.A013_Arbitrage_Detection_Intelligence.cli", "run"], ROOT], // refuses a 2nd instance ("already running", exit 0)
  ["A005", null, "python", ["-m", "agents.A005_Market_Data_Intelligence.cli", "run"], ROOT], // refuses a 2nd instance ("already running", exit 0)
];

const started = []; // pids we own; anything already running (e.g. via start-026.vbs) is left alone
const crashes = {}; // consecutive quick deaths per service, for the restart back-off
const pidByName = {}; // service name -> pid, for the boot screen
const svcState = {}; // name -> "up" | "down" (a service we started died and is waiting to restart)
const launched = new Set(), launchedAt = {}; // the boot screen shows "waiting" until a service has had its turn
let startingNow = null;
let win, tray, quitting = false, inApp = false;
const bootAt = Date.now();

const listening = (port) => new Promise((ok) => {
  const s = net.connect(port, "127.0.0.1");
  s.once("connect", () => { s.destroy(); ok(true); });
  s.once("error", () => ok(false));
});

let bootReady = false, bootShownAt = null; // bootShownAt: when the boot page actually finished loading
// Services start once the map is on screen, so their start-up does not slow it down. On this laptop a cold start takes
// up to about 30 s to show the page; after 45 s they start anyway.
let markBootUp; const bootUp = new Promise((r) => { markBootUp = r; setTimeout(r, 45000); });
const bootRun = (js) => { if (!inApp && bootReady && win && !win.isDestroyed()) win.webContents.executeJavaScript(js).then((r) => { if (!bootRun.logged) { bootRun.logged = true; fs.writeSync(LOG, "[boot] first push to the page: " + r + "\n"); } }).catch((e) => fs.writeSync(LOG, "[boot] push failed: " + e.message + "\n")); };
// Real status for the boot screen: each LED turns green only when the thing is really up (port answering, feed fresh, process alive).
const bootErrs = new Set(); const bootErr = (kind, msg) => { if (!bootErrs.has(kind)) { bootErrs.add(kind); fs.writeSync(LOG, "[boot] " + kind + ": " + msg + "\n"); } };
const readFeed = ipc.makeFeedReader(path.join(ROOT, "data", "market", "live.json"), { validate: (j) => !!j.light });
// The boot map: Binance's own market overview (saved copy shows at once, then it refreshes); A005's live list if that fails.
// BOOT_MAP=a005 keeps the old source only.
// The boot screen can stay as long as the operator likes, so ask Binance at most once a minute, and only while the window is visible.
const mapSource = process.env.BOOT_MAP === "a005" ? null : binanceMap.makeMapSource({ dir: path.join(ROOT, "data", "app", "binance-map"), dynamicMinMs: 60e3, log: (m) => bootErr("market map", m) });
function bootMap(feed, ageMs) {
  const a005Fresh = !!(feed && feed.light) && ageMs !== null && ageMs < 30000;
  if (mapSource && !inApp) { // only while the boot page shows: nothing reads this map once the app has taken over
    if (win && !win.isDestroyed() && win.isVisible() && !win.isMinimized()) mapSource.refresh().catch((e) => bootErr("market map refresh", e.message));
    const cur = mapSource.current();
    const tooOld = cur.state !== "fresh" && a005Fresh && Date.now() - cur.fetchedAt > 3600e3; // a live list beats an hour-old saved map
    if (cur.coins.length && !tooOld) return binanceMap.toMap(cur.coins, { source: "binance-overview", fetchedAt: cur.fetchedAt, state: cur.state, note: cur.note });
  }
  if (!feed || !feed.light) return null;
  return binanceMap.toMap(binanceMap.fromLight(feed.light), { source: "a005", fetchedAt: Date.parse(feed.as_of), state: a005Fresh ? "fresh" : "stale" });
}
const alive = (n) => !!pidByName[n] && started.includes(pidByName[n]);
// When a service counts as up, so the next one may start.
const isUp = {
  T01: () => listening(8000),
  A005: async () => { const r = await readFeed(); return !!r.data && fedSince(r.data.as_of, launchedAt.A005); },
  A013: async () => alive("A013") && Date.now() - launchedAt.A013 > 3000,
  supervisor: async () => alive("supervisor") && Date.now() - launchedAt.supervisor > 3000,
};
async function bootStatus() {
  const ageOf = (f) => { try { return Date.now() - fs.statSync(f).mtimeMs; } catch { return Infinity; } };
  const r = await readFeed(); const feed = r.data, err = r.ok ? null : r.error; let ageMs = null;
  if (err) bootErr("live.json unreadable", err);
  if (feed) { ageMs = Date.now() - Date.parse(feed.as_of); if (!isFinite(ageMs)) ageMs = null; }
  const st = (n, ok) => (svcState[n] === "down" ? "restarting" : ok ? "online" : launched.has(n) ? "starting" : "waiting");
  const services = {
    T01: st("T01", await listening(8000)),
    A005: st("A005", !!feed && launched.has("A005") && fedSince(feed.as_of, launchedAt.A005)),
    A013: st("A013", launched.has("A013") && (alive("A013") || ageOf(path.join(ROOT, "data", "arb", "live.json")) < 600000)),
    supervisor: st("supervisor", alive("supervisor") || (launched.has("supervisor") && ageOf(path.join(ROOT, "live", "state.json")) < 120000)),
  };
  const progress = { done: Object.values(services).filter((v) => v === "online").length, total: 4, now: startingNow };
  if (!bootStatus.logged) { bootStatus.logged = true; fs.writeSync(LOG, "[boot] first status " + JSON.stringify(services) + " feed age ms " + ageMs + "\n"); }
  const map = bootMap(feed, ageMs);
  if (AUTO_APP && !inApp && giveUp(Date.now(), bootAt, bootShownAt)) showApp();
  bootRun("(window.boot ? (window.boot.update(" + JSON.stringify({ services, progress, feed: { ageMs, err: err || null }, map, overview: feed && feed.overview ? { up_1m: feed.overview.up_1m, down_1m: feed.overview.down_1m } : null }) + "), 'ok') : 'page has no boot api')");
}

async function startServices(names) {
  for (const [name, port, cmd, args, cwd] of SERVICES) {
    if (!names.includes(name) || (port && await listening(port))) continue;
    const p = spawn(cmd, args, { cwd, windowsHide: true, stdio: ["ignore", LOG, LOG] });
    p.on("error", (e) => fs.writeSync(LOG, `[${name}] spawn failed: ${e.message}\n`));
    if (p.pid) { started.push(p.pid); pidByName[name] = p.pid; svcState[name] = "up"; }
    const at = Date.now();
    p.on("exit", (code) => {
      svcState[name] = "down";
      const i = started.indexOf(p.pid);
      if (i >= 0) started.splice(i, 1); // a dead pid may be reused: never taskkill it on quit
      // A service we started died (crash, or killed on this low-RAM box): bring it back, backing off if it keeps dying at once.
      // Exit code 0 is not a death ("already running" / finished): restartDelayMs says leave it.
      if (code !== 0) crashes[name] = Date.now() - at > 60000 ? 0 : (crashes[name] ?? 0) + 1; // a clean exit is not a crash
      const wait = restartDelayMs(code, quitting, crashes[name]);
      if (wait === null) { if (!quitting) fs.writeSync(LOG, `[${name}] exited cleanly (${code}); not restarting\n`); return; }
      fs.writeSync(LOG, `[${name}] exited (${code}); restarting in ${wait / 1000} s\n`);
      setTimeout(async () => {
        if (quitting) return;
        await startServices([name]);
      }, wait);
    });
  }
}

const stopServices = () => started.splice(0).forEach((pid) => {
  try { execFileSync("taskkill", ["/pid", String(pid), "/T", "/F"], { stdio: "ignore" }); } catch {}
});

const winSize = () => { const m = /^(\d+)x(\d+)$/.exec(process.env.APP_SIZE || ""); return m ? { width: +m[1], height: +m[2], useContentSize: true } : { width: 1500, height: 950 }; }; // APP_SIZE=1366x768 for layout checks

// Boot page -> app: the operator pressed Skip (or the boot page never appeared).
function showApp() {
  if (inApp || !win || win.isDestroyed()) return;
  inApp = true; bootReady = false;
  fs.writeSync(LOG, "[app] showing the app\n");
  win.loadFile(path.join(__dirname, "app", "index.html"), process.env.APP_ROUTE ? { hash: "/" + process.env.APP_ROUTE } : undefined);
}

function createWindow() {
  win = new BrowserWindow({
    ...winSize(), title: "026", icon: ICON, backgroundColor: "#000000",
    autoHideMenuBar: true, show: !SMOKE,
    webPreferences: { preload: path.join(__dirname, "preload.js"), contextIsolation: true, sandbox: true },
  });
  win.on("close", (e) => { if (!quitting) { e.preventDefault(); win.hide(); } });
  win.webContents.on("did-finish-load", () => {
    if (inApp) return appLoaded();
    bootReady = true; bootShownAt = Date.now(); markBootUp(); fs.writeSync(LOG, `[boot] page loaded after ${((bootShownAt - bootAt) / 1000).toFixed(1)} s\n`);
    if (process.env.BOOT_SHOT && !createWindow.shot) { createWindow.shot = true; setTimeout(() => win.webContents.capturePage().then((img) => { fs.writeFileSync(process.env.BOOT_SHOT, img.toPNG()); fs.writeSync(LOG, "[boot] screenshot saved\n"); }).catch((e) => fs.writeSync(LOG, "[boot] screenshot failed: " + e.message + "\n")), 35000); } });
  win.webContents.on("console-message", (...a) => { const e = a[0] && a[0].message !== undefined ? a[0] : { level: a[1], message: a[2] }; if (e.level === "error" || e.level === "warning" || e.level >= 2) fs.writeSync(LOG, "[boot] page " + e.level + ": " + e.message + "\n"); });
  win.webContents.on("did-fail-load", (e, code, desc) => fs.writeSync(LOG, `[boot] page failed to load: ${desc}\n`));
  win.loadFile(path.join(__dirname, "boot.html"));
}

// The app page finished loading: SMOKE checks the bar rendered; APP_SHOT=<png> photographs the real window.
function appLoaded() {
  fs.writeSync(LOG, "[app] page loaded\n");
  setTimeout(async () => {
    try {
      const sel = process.env.SMOKE_SELECTOR; // SMOKE_SELECTOR=".apanel": also wait (up to 60 s) for a data-driven element, e.g. a Python snapshot answering through the bridge
      let found = !sel;
      for (let i = 0; sel && !found && i < 60; i++) { found = await win.webContents.executeJavaScript(`!!document.querySelector(${JSON.stringify(sel)})`); if (!found) await new Promise((r) => setTimeout(r, 1000)); }
      const strip = await win.webContents.executeJavaScript("document.querySelectorAll('nav a').length === 5 ? document.querySelector('.strip span').textContent : null");
      const ok = found && strip !== null && !/^(checking|feed unreadable)/.test(strip); // the bar rendered AND the feed came through the bridge
      if (SMOKE) { console.log(ok ? "SMOKE OK: " + strip : "SMOKE FAIL: " + strip); app.exit(ok ? 0 : 1); return; }
      if (process.env.APP_SHOT) { // the compositor may not have a frame yet ("UnknownVizError"): try again a few times
        for (let i = 0; i < 6; i++) {
          try { fs.writeFileSync(process.env.APP_SHOT, (await win.webContents.capturePage()).toPNG()); fs.writeSync(LOG, "[app] screenshot saved\n"); break; }
          catch (e) { if (i === 5) throw e; await new Promise((r) => setTimeout(r, 2000)); }
        }
      }
    } catch (e) { fs.writeSync(LOG, "[app] check failed: " + e.message + "\n"); if (SMOKE) app.exit(1); }
  }, 3500);
}

function createTray() {
  tray = new Tray(path.join(__dirname, "icon.ico")); // the ICO has a hand-rendered 16 px frame; resizing the 256 px PNG looked soft
  tray.setToolTip("026");
  tray.setContextMenu(Menu.buildFromTemplate([
    { label: "Open 026", click: () => { win.show(); win.focus(); } },
    { label: "Quit (stops supervisor, T01, A005, A013)", click: () => { quitting = true; app.quit(); } },
  ]));
  tray.on("click", () => { win.show(); win.focus(); });
}

// A price alert the operator set himself: a Windows notification, a beep and a flashing taskbar button.
function ringAlert(a) {
  const { title, body } = said(a), n = new Notification({ title, body, icon: ICON });
  n.on("click", () => { win.show(); win.focus(); });
  n.on("show", () => fs.writeSync(LOG, "[alert] Windows showed it\n"));
  n.on("failed", (_e, err) => fs.writeSync(LOG, `[alert] Windows did not show it: ${err}\n`));
  n.show(); shell.beep();
  if (win && !win.isDestroyed() && !win.isFocused()) win.flashFrame(true);
  fs.writeSync(LOG, `[alert] ${title}. ${body}\n`);
}

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) app.exit(SMOKE ? 2 : 0); // a second launch must not start services; exit 2 = smoke can't run
app.on("second-instance", () => { if (win) { win.show(); win.focus(); } });
app.on("before-quit", () => { quitting = true; stopServices(); });
app.on("window-all-closed", () => {}); // stay alive in the tray

app.whenReady().then(async () => {
  if (!gotLock) return;
  const { alerts } = ipc.register(ipcMain, { ROOT, shell, prefsFile: path.join(app.getPath("userData"), "prefs.json"), ring: ringAlert });
  ipcMain.handle("boot:skip", () => showApp()); // the Skip button on the boot screen
  createWindow();
  createTray();
  if (!SMOKE) alerts.start();
  if (SMOKE || process.env.APP_SHOT) { showApp(); return; } // UI checks: no services, straight to the app
  bootStatus(); setInterval(bootStatus, 2000); // the window already shows boot.html
  if (process.env.NO_SERVICES) return; // UI check of the boot page only (with BOOT_SHOT)
  // Behind the boot screen, one at a time. T01 first (its bot starts trading on paper), then the live feed, then the rest.
  await bootUp;
  await startInOrder({
    start: async (name) => { launched.add(name); launchedAt[name] = Date.now(); fs.writeSync(LOG, `[boot] starting ${name}\n`); await startServices([name]); },
    ready: (name) => isUp[name](),
    stop: () => quitting,
    onStep: (name) => { startingNow = name; if (!name) fs.writeSync(LOG, "[boot] all services started\n"); },
    onError: (name, e) => bootErr("start " + name, e.message),
  });
});
