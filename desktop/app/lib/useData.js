import { useState, useEffect, useRef } from "../vendor/htm-preact.js";

// Reads a main-process data source every `everyMs`. state: loading | fresh | stale (refresh failed, old copy kept) | error (nothing to show).
export function useSnapshot(name, everyMs = 30000, args) {
  const [s, setS] = useState({ state: "loading", data: null, error: null, fetchedAt: null });
  useEffect(() => {
    let alive = true;
    setS((p) => (p.state === "fresh" || p.state === "stale" ? { ...p, state: "loading-more" } : p)); // new arguments: keep the old rows, say so
    const load = async () => {
      try {
        const r = await window.api.get(name, args);
        if (alive) setS(r.ok ? { state: "fresh", data: r.data, error: null, fetchedAt: r.fetchedAt } : { state: r.data ? "stale" : "error", data: r.data, error: r.error, fetchedAt: r.fetchedAt });
      } catch (e) { if (alive) setS((p) => ({ state: p.data ? "stale" : "error", data: p.data, error: `${name}: ${e.message}`, fetchedAt: p.fetchedAt })); }
    };
    load();
    const id = setInterval(load, everyMs);
    return () => { alive = false; clearInterval(id); };
  }, [name, JSON.stringify(args)]);
  return s;
}

// The A005 feed (live.json), read again every 2 s. state: loading | ok | error; a failed read after a good one keeps the old copy, and its age keeps counting.
export function useLive() {
  const [s, setS] = useState({ state: "loading" });
  useEffect(() => {
    let alive = true;
    const tick = async () => {
      try { const r = await window.api.get("feed"); if (alive) setS(r.data ? { state: "ok", data: r.data } : (p) => (p.data ? p : { state: "error", error: r.error || "unreadable" })); }
      catch (e) { if (alive) setS((p) => (p.data ? p : { state: "error", error: e.message })); }
    };
    tick();
    const id = setInterval(tick, 2000);
    return () => { alive = false; clearInterval(id); };
  }, []);
  return s;
}

// Width of the element the returned ref is attached to, kept current: charts are drawn at the pixel width they get.
export function useWidth(initial = 900) {
  const ref = useRef(null);
  const [w, setW] = useState(initial);
  useEffect(() => {
    if (!ref.current || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(320, Math.floor(e.contentRect.width))));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);
  return [ref, w];
}
