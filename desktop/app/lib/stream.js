// The live numbers of what is on screen, sent by the main process (desktop/stream.js) up to four times a second.
// Each part of the page listens for itself, so a new trade redraws the book and not the whole screen.
import { useState, useEffect } from "../vendor/htm-preact.js";

export const keyOf = (market, pair, tf) => `${market}:${pair}:${tf}`;
const subs = new Set();
let last = null, wired = false;
const prices = {}; // the newest live price of every stock and currency seen: going to another one must not bring back older prices
function wire() {
  if (wired || !window.api || !window.api.onStream) return;
  wired = true;
  window.api.onStream((m) => { last = m; Object.assign(prices, m.quotes); subs.forEach((f) => f(m)); });
}
// A row of the stock or currency list with its live price, when that is newer than the one the list was read with.
export const newest = (row, live = prices) => (live[row.symbol] && live[row.symbol].at > (row.at || 0) ? { ...row, ...live[row.symbol] } : row);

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

// Starts the stream for this coin, stock or pair and stops it when the screen closes or the window is hidden (nobody is looking, so no data is used).
export function useWatch(market, pair, tf) {
  const [error, setError] = useState(null);
  useEffect(() => {
    if (!window.api || !window.api.watch) return;
    wire();
    const go = async () => {
      if (document.hidden) return void window.api.unwatch();
      const r = await window.api.watch(pair, tf, market);
      setError(r.ok ? null : r.error);
    };
    go();
    document.addEventListener("visibilitychange", go);
    return () => document.removeEventListener("visibilitychange", go);
  }, [market, pair, tf]);
  useEffect(() => () => { if (window.api && window.api.unwatch) window.api.unwatch(); }, []); // only when the screen closes: a new watch replaces the old one by itself
  return error;
}
