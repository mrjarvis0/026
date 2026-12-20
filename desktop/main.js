// 026 desktop shell: start supervisor + T01 + dashboard (hidden), show the dashboard in a window.
// Close = hide to tray (fleet keeps running). Tray > Quit stops everything we started.
const { app, BrowserWindow, Tray, Menu, nativeImage } = require("electron");
const { spawn, execFileSync } = require("child_process");
const fs = require("fs");
const http = require("http");
const net = require("net");
const path = require("path");
const { restartDelayMs } = require("./restart-policy");

const ROOT = path.resolve(__dirname, "..");
const FRONT = path.join(ROOT, "dashboard", "frontend");
const URL = "http://127.0.0.1:3000";
const ICON = path.join(__dirname, "icon.png");
const LOG = fs.openSync(path.join(__dirname, "desktop.log"), "a");
const SMOKE = !!process.env.SMOKE;

// [name, port to probe (null = supervisor guards itself with a lock), cmd, args, cwd]
const SERVICES = [
  ["supervisor", null, "python", ["live/supervisor.py"], ROOT],
  ["T01", 8000, "python", ["-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000"],
    path.join(ROOT, "agents", "T01_Smart_Binance_Intelligence")],
  ["A013", null, "python", ["-m", "agents.A013_Arbitrage_Detection_Intelligence.cli", "run"], ROOT], // refuses a 2nd instance ("already running", exit 0)
  ["A005", null, "python", ["-m", "agents.A005_Market_Data_Intelligence.cli", "run"], ROOT], // refuses a 2nd instance ("already running", exit 0)
  ["dashboard", 3000, "node", [path.join(FRONT, "node_modules", "next", "dist", "bin", "next"), "start", "-H", "127.0.0.1", "-p", "3000"], FRONT],
];

const started = []; // pids we own; anything already running (e.g. via start-026.vbs) is left alone
const crashes = {}; // consecutive quick deaths per service, for the restart back-off
const pidByName = {}; // service name -> pid, for the boot screen
let win, tray, quitting = false;

const listening = (port) => new Promise((ok) => {
  const s = net.connect(port, "127.0.0.1");
  s.once("connect", () => { s.destroy(); ok(true); });
  s.once("error", () => ok(false));
});

let bootReady = false;
const bootRun = (js) => { if (bootReady && win && !win.isDestroyed()) win.webContents.executeJavaScript(js).then((r) => { if (!bootRun.logged) { bootRun.logged = true; fs.writeSync(LOG, "[boot] first push to the page: " + r + "\n"); } }).catch((e) => fs.writeSync(LOG, "[boot] push failed: " + e.message + "\n")); };
// Real status for the boot screen: each LED turns green only when the thing is really up (port answering, feed fresh, process alive).
async function bootStatus() {
  const ageOf = (f) => { try { return Date.now() - fs.statSync(f).mtimeMs; } catch { return Infinity; } };
  let feed = null, ageMs = null;
  try { feed = JSON.parse(fs.readFileSync(path.join(ROOT, "data", "market", "live.json"), "utf8")); ageMs = Date.now() - Date.parse(feed.as_of); } catch {}
  const alive = (n) => !!pidByName[n] && started.includes(pidByName[n]);
  const services = {
    T01: (await listening(8000)) ? "online" : "starting",
    A005: ageMs !== null && ageMs < 30000 ? "online" : "starting",
    A013: alive("A013") || ageOf(path.join(ROOT, "data", "arb", "live.json")) < 600000 ? "online" : "starting",
    supervisor: alive("supervisor") ? "online" : "starting",
  };
  if (!bootStatus.logged) { bootStatus.logged = true; fs.writeSync(LOG, "[boot] first status " + JSON.stringify(services) + " feed age ms " + ageMs + "\n"); }
  const quote = (s) => (feed && feed.light && feed.light[s]) ? { price: feed.light[s].price, chg: feed.light[s].change_24h_pct } : null;
  bootRun("(window.boot ? (window.boot.update(" + JSON.stringify({ services, ticker: { btc: quote("BTC/USDT"), eth: quote("ETH/USDT"), ageMs } }) + "), 'ok') : 'page has no boot api')");
}

async function startServices(names) {
  for (const [name, port, cmd, args, cwd] of SERVICES) {
    if (!names.includes(name) || (port && await listening(port))) continue;
    const p = spawn(cmd, args, { cwd, windowsHide: true, stdio: ["ignore", LOG, LOG] });
    p.on("error", (e) => fs.writeSync(LOG, `[${name}] spawn failed: ${e.message}\n`));
    if (p.pid) { started.push(p.pid); pidByName[name] = p.pid; }
    const at = Date.now();
    p.on("exit", (code) => {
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
        if (name === "dashboard" && (await waitForDashboard())) win.loadURL(URL); // the window was left on an error page
      }, wait);
    });
  }
}

const stopServices = () => started.splice(0).forEach((pid) => {
  try { execFileSync("taskkill", ["/pid", String(pid), "/T", "/F"], { stdio: "ignore" }); } catch {}
});

const dashboardUp = () => new Promise((ok) =>
  http.get(URL, (r) => { r.resume(); ok(r.statusCode < 500); }).on("error", () => ok(false)));

async function waitForDashboard(ms = 90000) {
  for (let t = 0; t < ms; t += 500) {
    if (await dashboardUp()) return true;
    await new Promise((r) => setTimeout(r, 500));
  }
  return false;
}

const page = (msg) => "data:text/html;charset=utf-8," + encodeURIComponent(
  `<body style="background:#06070a;color:#a6e1ff;font:16px Consolas,monospace;display:grid;place-items:center;height:100vh;margin:0"><div>${msg}</div></body>`);

function createWindow() {
  win = new BrowserWindow({
    width: 1500, height: 950, title: "026", icon: ICON, backgroundColor: "#06070a",
    autoHideMenuBar: true, show: !SMOKE,
  });
  win.on("close", (e) => { if (!quitting) { e.preventDefault(); win.hide(); } });
  win.webContents.on("did-finish-load", () => { bootReady = true; fs.writeSync(LOG, "[boot] page loaded\n"); });
  win.webContents.on("did-fail-load", (e, code, desc) => fs.writeSync(LOG, `[boot] page failed to load: ${desc}\n`));
  win.loadFile(path.join(__dirname, "boot.html"));
}

function createTray() {
  tray = new Tray(path.join(__dirname, "icon.ico")); // the ICO has a hand-rendered 16 px frame; resizing the 256 px PNG looked soft
  tray.setToolTip("026");
  tray.setContextMenu(Menu.buildFromTemplate([
    { label: "Open 026", click: () => { win.show(); win.focus(); } },
    { label: "Quit (stops supervisor, T01, A005, A013, dashboard)", click: () => { quitting = true; app.quit(); } },
  ]));
  tray.on("click", () => { win.show(); win.focus(); });
}

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) app.exit(SMOKE ? 2 : 0); // a second launch must not start services; exit 2 = smoke can't run
app.on("second-instance", () => { if (win) { win.show(); win.focus(); } });
app.on("before-quit", () => { quitting = true; stopServices(); });
app.on("window-all-closed", () => {}); // stay alive in the tray

app.whenReady().then(async () => {
  if (!gotLock) return;
  createWindow();
  createTray();
  if (!fs.existsSync(path.join(FRONT, ".next", "BUILD_ID"))) {
    // The old dashboard was removed (2026-12-16) and the new app is not built yet. The fleet must still run: start the data services and show a status page.
    if (SMOKE) { win.loadURL(page("Dashboard not built.")); app.exit(1); return; }
    bootStatus(); setInterval(bootStatus, 2000); // the window already shows boot.html
    await startServices(["T01", "A005", "A013"]);
    await startServices(["supervisor"]);
    return;
  }
  // T01 first: it auto-starts its bot, so signals flow before the dashboard is even up; A005 right after it (T01 falls back to REST until the live feed is fresh). The dashboard follows at once;
  // only the heavy supervisor jobs wait for the window so the (slow, 5400 rpm) disk is not fought over.
  await startServices(["T01", "A005", "A013", "dashboard"]);
  const up = await waitForDashboard();
  if (!up) win.loadURL(page("Dashboard did not start in 90 s.<br>See F:\\026\\desktop\\desktop.log"));
  else await win.loadURL(URL);
  await startServices(["supervisor"]);
  if (SMOKE) {
    await new Promise((r) => setTimeout(r, 5000)); // let the late services spawn so the quit-cleanup is exercised
    console.log(up ? "SMOKE OK" : "SMOKE FAIL");
    app.quit();
    process.exitCode = up ? 0 : 1;
  }
});
