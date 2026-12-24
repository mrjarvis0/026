// The live numbers of the coin on screen, sent by the main process (desktop/stream.js) up to four times a second.
// Each part of the page listens for itself, so a new trade redraws the book and not the whole screen.
import { useState, useEffect } from "../vendor/htm-preact.js";

export const keyOf = (market, pair, tf) => `${market}:${pair}:${tf}`;
const subs = new Set();
let last = null, wired = false;
function wire() {
  if (wired || !window.api || !window.api.onStream) return;
  wired = true;
  window.api.onStream((m) => { last = m; subs.forEach((f) => f(m)); });
}

// Calls cb with every picture of this coin and timeframe; pictures of another one never arrive. Returns "stop listening".
export function onPic(key, cb) {
  wire();
  const f = (m) => { if (m.key === key) cb(m); };
  subs.add(f);
  if (last) f(last);
  return () => { subs.delete(f); };
}

export function useLivePic(key) {
  const [m, setM] = useState(null);
  useEffect(() => onPic(key, setM), [key]);
  return m && m.key === key ? m : null;
}

// Starts the stream for this coin and stops it when the screen closes or the window is hidden (nobody is looking, so no data is used).
// market null: nothing to stream (stocks and currencies come from Yahoo, which has no stream).
export function useWatch(market, pair, tf) {
  const [error, setError] = useState(null);
  useEffect(() => {
    if (!market || !window.api || !window.api.watch) return;
    wire();
    const go = async () => {
      if (document.hidden) return void window.api.unwatch();
      const r = await window.api.watch(pair, tf, market);
      setError(r.ok ? null : r.error);
    };
    go();
    document.addEventListener("visibilitychange", go);
    return () => { document.removeEventListener("visibilitychange", go); window.api.unwatch(); };
  }, [market, pair, tf]);
  return error;
}
