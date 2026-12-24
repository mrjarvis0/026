// The rule book on the Market screen, as plain data (screens/market-rules.js draws it). Pure.

// What the exam said about one rule on this timeframe, in words.
export const VERDICT = { passed: ["Passed", "buy"], loses: ["Loses after fees", "sell"], "no edge": ["No proven gain", "mist"], "too few": ["Too few cases", "mist"], "not tested": ["Not tested", "mist"] };
const ROLE = { chart: "Drawn on the chart", target: "A target or a measure", safety: "A safety rule", same: "Done by another rule", judgement: "No code: too loose to test", no_data: "No code: we lack the data", no_proof: "No code: no real evidence", method: "How we test", event: "Speaks on a candle", state: "Always takes a side", note: "Describes the market, no side" };
export const roleOf = (r) => ROLE[r.kind] || "";

// Rule files are Markdown; the screen shows their words only. Nothing from a file ever becomes HTML.
export const plain = (md) => md.split("\n").map((l) => l.replace(/\*\*(.+?)\*\*/g, "$1").replace(/\[([^\]]+)\]\([^)]*\)/g, "$1").replace(/[`*]/g, "").trim()).filter((l) => l && !/^\|?[-| ]+\|?$/.test(l));

const same = (now, pair, market, tf) => now && now.rules && now.symbol === pair.replace("/", "") && now.market === market && now.tf === tf;

// The rows to show: every rule of the book with what it says about this coin now. An old answer never speaks for a new coin.
export function ruleRows(book, now, { pair, market, tf, only, q = "" }) {
  const said = new Map(same(now, pair, market, tf) ? now.rules.map((r) => [r.id, r]) : []), find = q.trim().toLowerCase();
  const rows = book.rules.map((r) => { const s = said.get(r.id); return { ...r, side: s ? s.side : 0, ago: s ? s.ago : null, now: (r.exam || {})[tf] || null }; });
  return rows.filter((r) => (find ? `${r.id} ${r.name} ${r.group}`.toLowerCase().includes(find) : only ? r.side !== 0 : true));
}

// The line on top. Counting rules is not a signal: most of them measure the same thing.
export function headline(now, { pair, market, tf }) {
  if (!same(now, pair, market, tf)) return null;
  const c = now.count, proven = now.rules.filter((r) => r.side && r.verdict === "passed");
  return { up: c.up, down: c.down, asked: c.asked, proven: proven.map((r) => ({ id: r.id, name: r.name, side: r.side })), missing: now.missing || [], asOf: now.as_of };
}
