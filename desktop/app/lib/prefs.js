// Preferences persist in the main process (userData/prefs.json). Without the bridge (plain browser) they are in memory only.
const mem = {};
export const getPref = async (key, fallback = null) => {
  const v = window.api ? await window.api.prefs.get(key) : mem[key];
  return v === undefined || v === null ? fallback : v;
};
export const setPref = async (key, value) => { if (window.api) await window.api.prefs.set(key, value); else mem[key] = value; };
