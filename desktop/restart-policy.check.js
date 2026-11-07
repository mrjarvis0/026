// Plain-node check of the launcher restart policy: node desktop/restart-policy.check.js
const assert = require("assert");
const { restartDelayMs } = require("./restart-policy");

assert.strictEqual(restartDelayMs(0, false, 1), null, "clean exit is never restarted");
assert.strictEqual(restartDelayMs(1, true, 1), null, "no restart while quitting");
assert.strictEqual(restartDelayMs(1, false, 1), 5000, "first crash");
assert.strictEqual(restartDelayMs(1, false, 3), 20000, "third consecutive quick crash");
assert.strictEqual(restartDelayMs(1, false, 0), 5000, "crash count 0 still waits the base 5 s");
assert.strictEqual(restartDelayMs(1, false, 4), 40000, "fourth consecutive quick crash");
assert.strictEqual(restartDelayMs(1, false, 20), 60000, "capped at 60 s");
assert.strictEqual(restartDelayMs(4294967295, false, 1), 5000, "taskkill-ed process (0xFFFFFFFF) is restarted");
assert.strictEqual(restartDelayMs(null, false, 1), 5000, "signal death (code null) is restarted");
console.log("restart policy OK");
