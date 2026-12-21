import { useState, useEffect } from "../vendor/htm-preact.js";

// Reads a main-process data source every `everyMs`. state: loading | fresh | stale (refresh failed, old copy kept) | error (nothing to show).
export function useSnapshot(name, everyMs = 30000) {
  const [s, setS] = useState({ state: "loading", data: null, error: null, fetchedAt: null });
  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const r = await window.api.get(name);
        if (alive) setS(r.ok ? { state: "fresh", data: r.data, error: null, fetchedAt: r.fetchedAt } : { state: r.data ? "stale" : "error", data: r.data, error: r.error, fetchedAt: r.fetchedAt });
      } catch (e) { if (alive) setS((p) => ({ state: p.data ? "stale" : "error", data: p.data, error: `${name}: ${e.message}`, fetchedAt: p.fetchedAt })); }
    };
    load();
    const id = setInterval(load, everyMs);
    return () => { alive = false; clearInterval(id); };
  }, [name]);
  return s;
}
