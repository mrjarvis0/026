// Age of data, always computed from the data's own timestamp (never from a "state: live" flag).
export function ageText(ms) {
  const s = ms / 1000;
  if (s < 60) return `${Math.round(s)} s`;
  if (s < 3600) return `${Math.round(s / 60)} min`;
  if (s < 86400) return `${Math.round(s / 3600)} h`;
  return `${(s / 86400).toFixed(1).replace(/\.0$/, "")} d`;
}

// asOf: ISO string from live.json. kind: live (<60 s) | stale | none (missing/unreadable) | ahead (clock skew).
export function feedState(asOf, now = Date.now()) {
  if (asOf == null) return { kind: "none", ageMs: null, text: "no feed data" };
  const t = Date.parse(asOf);
  if (!isFinite(t)) return { kind: "none", ageMs: null, text: "feed unreadable" };
  const ageMs = now - t;
  if (ageMs < -5000) return { kind: "ahead", ageMs, text: "clock ahead" };
  const age = Math.max(0, ageMs);
  if (age < 60000) return { kind: "live", ageMs: age, text: `Binance live, ${ageText(age)} ago` };
  return { kind: "stale", ageMs: age, text: `feed stopped, ${ageText(age)} ago` };
}

// "5 h ago" / "in 2 d" for an ISO time, relative to now
export const ago = (iso, now = Date.now()) => { const d = now - Date.parse(iso); return d >= 0 ? `${ageText(d)} ago` : `in ${ageText(-d)}`; };
