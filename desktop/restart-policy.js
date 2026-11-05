// When a service we started exits, should the launcher bring it back, and after how long?
// null = leave it dead. Exit code 0 is a clean exit ("already running" duplicate, or finished): restarting it would respawn forever.
// `crashes` is the consecutive quick-death count including this exit. Back-off: 5 s, 10 s, 20 s ... capped at 60 s.
function restartDelayMs(code, quitting, crashes) {
  if (quitting || code === 0) return null;
  return Math.min(60000, 5000 * 2 ** Math.max(0, crashes - 1));
}

module.exports = { restartDelayMs };
