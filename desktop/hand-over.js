// The boot screen stays until the operator presses Skip (boot.html; it works after 5 seconds, so the map is seen).
// The only automatic step is a safety net: if the boot page never appears, do not leave a blank window for good.
const HARD_CAP_MS = 60000;

const giveUp = (now, startedAt, shownAt) => (shownAt === null || shownAt === undefined) && now - startedAt >= HARD_CAP_MS;

module.exports = { giveUp, HARD_CAP_MS };
