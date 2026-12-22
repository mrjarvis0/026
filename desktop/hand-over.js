// When the boot screen gives way to the app. Everything is timed from the moment the boot page is actually on screen:
// on a cold, slow laptop it can take 20 s to appear, and a timer started with the program cut it off before anyone saw it.
const MIN_SHOW_MS = 4000;      // everything up: still let the map be seen this long
const MAX_SHOW_MS = 25000;     // not everything up: do not wait longer than this on the boot page
const HARD_CAP_MS = 60000;     // the page never appeared: never leave a blank window for good

function handOver(allOnline, now, startedAt, shownAt) {
  if (shownAt === null || shownAt === undefined) return now - startedAt >= HARD_CAP_MS;
  const seen = now - shownAt;
  return (allOnline && seen >= MIN_SHOW_MS) || seen >= MAX_SHOW_MS;
}

module.exports = { handOver, MIN_SHOW_MS, MAX_SHOW_MS, HARD_CAP_MS };
