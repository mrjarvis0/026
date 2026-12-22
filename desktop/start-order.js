// The services come up one at a time, in the background while the boot map is on screen: the next starts when the one
// before is up, or after its wait runs out (one stuck service must not hold back the others). One at a time also keeps
// the slow 5400 rpm disk from being fought over.
const STEPS = [["T01", 45e3], ["A005", 45e3], ["A013", 10e3], ["supervisor", 10e3]];

async function startInOrder({ start, ready, steps = STEPS, sleep = (ms) => new Promise((r) => setTimeout(r, ms)), now = Date.now, pollMs = 1000,
  stop = () => false, onStep = () => {}, onError = () => {} }) {
  for (const [name, maxMs] of steps) {
    if (stop()) return;
    onStep(name);
    try { await start(name); } catch (e) { onError(name, e); continue; }
    const t0 = now();
    while (!stop() && now() - t0 < maxMs) {
      try { if (await ready(name)) break; } catch (e) { onError(name, e); }
      await sleep(pollMs);
    }
  }
  if (!stop()) onStep(null);
}

// The live feed counts as up only if it was written after we started it (a file left by the previous run is not) and lately.
const fedSince = (asOf, since, now = Date.now()) => { const t = Date.parse(asOf); return t > since && now - t < 30e3; };

module.exports = { startInOrder, fedSince, STEPS };
