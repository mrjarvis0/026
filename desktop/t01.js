// The app's link to T01's own web service (this machine only). It reads the PAPER bot and presses four of its buttons.
// Real trading, wallet reset and coin choice are not reachable from here on purpose: the page sends a name, never an address.
const BASE = "http://127.0.0.1:8000/api/";
const READS = {
  status: "status", futures: "futures", balance: "balance", spotOpen: "positions?mode=paper", spotStats: "metrics?mode=paper",
  spotTrades: "trades?mode=paper&limit=60", futTrades: "trades?mode=paper_futures&limit=60", activity: "activity?limit=120",
};
const ACTIONS = { start: "start", stop: "stop", emergency: "emergency-stop", resume: "resume" };

function makeT01({ fetchImpl = fetch, now = Date.now, timeoutMs = 8000 } = {}) {
  const call = async (path, method = "GET") => {
    const r = await fetchImpl(BASE + path, { method, signal: AbortSignal.timeout(timeoutMs) });
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r.json();
  };
  let last = null, running = null;

  // Everything the terminal shows about the bot, in one answer. A part that fails is null and named in `missing`.
  async function read() {
    const names = Object.keys(READS);
    const got = await Promise.allSettled(names.map((n) => call(READS[n])));
    const data = { missing: names.filter((_, i) => got[i].status === "rejected") };
    names.forEach((n, i) => { data[n] = got[i].status === "fulfilled" ? got[i].value : null; });
    if (!data.status) return { ok: false, data: last && last.data, error: "T01 (the paper bot) is not answering", fetchedAt: last ? last.fetchedAt : 0 };
    return (last = { ok: true, data, fetchedAt: now() });
  }
  const desk = () => (running = running || read().finally(() => { running = null; }));

  async function act(name) {
    if (!Object.hasOwn(ACTIONS, name)) return { ok: false, error: "no such button" };
    try {
      if (name === "start" || name === "resume") { // these two let the bot trade: never when it could be with real money
        const s = await call("status");
        if (s.real_enabled !== false || s.active_mode !== "paper") return { ok: false, error: "T01 is not in paper mode, so 026 will not start it" };
      }
      await call(ACTIONS[name], "POST");
      return { ok: true };
    } catch (e) { return { ok: false, error: /fetch failed|timeout|aborted/i.test(e.message) ? "T01 (the paper bot) is not answering" : e.message }; }
  }
  return { desk, act };
}

module.exports = { makeT01, READS, ACTIONS };
