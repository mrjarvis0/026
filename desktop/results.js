// Quarterly results of one company for the Market screen: revenue, net profit and earnings per share, against the same quarter a year before.
// US companies: the numbers they filed themselves, from the SEC's public data (official, no key). Everyone else: Yahoo's table (unofficial, often with holes).
// The SEC asks programs to name themselves: this one does, and sends nothing about the operator. Its list of tickers and the filings
// refuse a caller without a contact address, so the company numbers are in companies.json, and each is checked against the SEC's own ticker before use.
const fs = require("fs");
const path = require("path");
const yahoo = require("./yahoo.js");
const { writeAtomic } = require("./market-data.js");
const COMPANIES = require("./companies.json"); // ticker -> SEC company number

const DAY = 86400000, KEEP = 6 * 3600000, NAMES = ["revenue", "net", "eps"];
// What each line is called in the filings, the whole company's figure first. The first name that has the newest quarter and the one a year before it is used for all quarters: two names must never be compared.
const TAGS = {
  revenue: ["Revenues", "RevenuesNetOfInterestExpense", "RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet"],
  net: ["NetIncomeLoss", "ProfitLoss"], eps: ["EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted", "EarningsPerShareBasic"],
};
const YAHOO = { revenue: ["quarterlyTotalRevenue", "quarterlyOperatingRevenue"], net: ["quarterlyNetIncome"], eps: ["quarterlyDilutedEPS", "quarterlyBasicEPS"] };

const days = (a, b) => Math.round((Date.parse(b) - Date.parse(a)) / DAY);
// end of quarter -> value, from quarterly and yearly reports only: proxy statements reuse the same names for other sums. The newest filing of a number wins: it carries corrections and share splits. A year's report holds no fourth quarter: it is
// the year less its first nine months, as they stood when the year was filed (a later correction of the nine months is not in the year's number).
function quarters(facts) {
  const spans = new Map(), usable = (facts || []).filter((f) => f.start && Number.isFinite(f.val) && /^10-[QK]/.test(f.form)).map((f) => ({ ...f, len: days(f.start, f.end) }));
  for (const f of usable) { const k = f.start + f.end, old = spans.get(k); if (!old || f.filed >= old.filed) spans.set(k, f); }
  const all = [...spans.values()], out = new Map();
  for (const f of all) if (f.len >= 75 && f.len <= 118) out.set(f.end, f.val);
  for (const y of all) if (y.len >= 350 && y.len <= 380 && !out.has(y.end)) { const nine = usable.filter((f) => f.start === y.start && f.len >= 245 && f.len <= 290 && f.filed <= y.filed).sort((a, b) => a.filed.localeCompare(b.filed)).pop(); if (nine) out.set(y.end, y.val - nine.val); }
  return { out, years: new Map(all.filter((f) => f.len >= 350 && f.len <= 380).map((f) => [f.end, f.val])) };
}
const yearBefore = (map, end) => [...map.keys()].find((e) => Math.abs(days(e, end) - 365) <= 12);
const growth = (now, was) => (Number.isFinite(now) && was > 0 ? (now / was - 1) * 100 : null); // from a loss, a percentage means nothing

// Three maps (end -> value) into rows, newest quarter first.
function table(maps, about = new Set()) {
  const ends = [...new Set([...maps.revenue.keys(), ...maps.net.keys()])].sort().reverse().slice(0, 6);
  return ends.map((end) => {
    const row = { end, about: about.has(end), yoy: {} };
    for (const n of NAMES) { row[n] = maps[n].has(end) ? maps[n].get(end) : null; const was = yearBefore(maps[n], end); row.yoy[n] = row[n] === null || was === undefined ? null : growth(row[n], maps[n].get(was)); }
    const before = yearBefore(maps.net, end), sold = before && maps.revenue.get(before);
    row.margin = row.revenue > 0 && row.net !== null ? (row.net / row.revenue) * 100 : null; row.marginBefore = sold > 0 ? (maps.net.get(before) / sold) * 100 : null;
    return row;
  });
}

async function getJson(url, agent, fetchImpl) {
  const res = await fetchImpl(url, { headers: { "User-Agent": agent }, signal: AbortSignal.timeout(20000) });
  if (!res.ok) throw new Error("HTTP " + res.status);
  return res.json();
}

async function fromSec(symbol, cik, fetchImpl) {
  const id = String(cik).padStart(10, "0"), ask = (p) => getJson("https://data.sec.gov/" + p, "026 desktop app", fetchImpl);
  const firm = await ask(`submissions/CIK${id}.json`);
  if (!firm.tickers.includes(symbol)) throw new Error(`the SEC's company ${cik} is no longer ${symbol}`);
  const gaap = (await ask(`api/xbrl/companyfacts/CIK${id}.json`)).facts["us-gaap"], maps = {}, years = {};
  for (const n of NAMES) {
    const found = TAGS[n].filter((t) => gaap[t]).map((t) => quarters(gaap[t].units[n === "eps" ? "USD/shares" : "USD"])).filter((q) => q.out.size), last = (q) => [...q.out.keys()].sort().pop();
    const newest = found.map(last).sort().pop(), full = found.filter((q) => last(q) === newest), best = full.find((q) => yearBefore(q.out, newest)) || full[0];
    maps[n] = best ? best.out : new Map(); years[n] = best ? best.years : new Map();
  }
  // Earnings per share of a fourth quarter cannot be had by taking away: its profit is divided by the year's own number of shares instead.
  const about = new Set();
  for (const [end, y] of years.eps) if (Math.abs(y) >= 0.1 && years.net.get(end) && maps.net.has(end)) { const filed = (gaap[TAGS.eps[0]] || { units: {} }).units["USD/shares"]; if (!(filed || []).some((f) => f.end === end && f.start && days(f.start, f.end) < 119)) { maps.eps.set(end, +((maps.net.get(end) * y) / years.net.get(end)).toFixed(2)); about.add(end); } }
  const rows = table(maps, about), r = firm.filings.recent, at = r.form.findIndex((f) => /^10-[QK]$/.test(f)), told = r.form.findIndex((f, i) => f === "8-K" && r.items[i].includes("2.02"));
  if (!rows.length) throw new Error("the SEC has no quarterly numbers for it");
  return {
    source: "SEC filings", currency: "USD", rows, report: at < 0 ? null : { form: r.form[at], filed: r.filingDate[at], url: `https://www.sec.gov/Archives/edgar/data/${cik}/${r.accessionNumber[at].replaceAll("-", "")}/${r.primaryDocument[at]}` },
    // Results are announced before the full report is filed; until then the SEC's numbers are those of the quarter before.
    newer: at >= 0 && days(rows[0].end, r.reportDate[at]) > 10 ? r.filingDate[at] : at >= 0 && told >= 0 && r.filingDate[told] > r.filingDate[at] ? r.filingDate[told] : null,
  };
}

async function fromYahoo(symbol, fetchImpl, now) {
  const types = Object.values(YAHOO).flat(), s = encodeURIComponent(symbol);
  const j = await getJson(`${yahoo.HOSTS[0]}/ws/fundamentals-timeseries/v1/finance/timeseries/${s}?symbol=${s}&type=${types.join(",")}&period1=${Math.floor(now / 1000) - 1000 * 86400}&period2=${Math.floor(now / 1000)}`, "Mozilla/5.0", fetchImpl);
  const by = {}, maps = {}; let currency = null;
  for (const r of j.timeseries.result || []) { const t = r.meta.type[0]; by[t] = new Map((r[t] || []).filter((x) => x && x.reportedValue && Number.isFinite(x.reportedValue.raw)).map((x) => { currency = currency || x.currencyCode; return [x.asOfDate, x.reportedValue.raw]; })); }
  for (const n of NAMES) maps[n] = YAHOO[n].map((t) => by[t]).find((m) => m && m.size) || new Map();
  const rows = table(maps);
  if (!rows.length) throw new Error("no quarterly results found. Funds and indexes have none");
  return { source: "Yahoo, unofficial", currency, rows, report: null, newer: null };
}

// Kept for six hours; when nobody answers, the saved copy is shown with its age.
async function getResults(root, symbol, { fetchImpl = fetch, now = Date.now } = {}) {
  if (!yahoo.okSymbol("stock", symbol)) throw new Error("bad symbol");
  const file = path.join(root, "data", "app", "results", symbol + ".json");
  let saved = null, why;
  try { saved = JSON.parse(fs.readFileSync(file, "utf8")); } catch {}
  if (saved && now() - saved.at < KEEP) return { ...saved, stale: false };
  for (const from of [Object.hasOwn(COMPANIES, symbol) && (() => fromSec(symbol, COMPANIES[symbol], fetchImpl)), () => fromYahoo(symbol, fetchImpl, now())].filter(Boolean)) {
    try {
      const got = { symbol, ...(await from()), at: now(), note: why ? `SEC: ${why}` : null };
      try { writeAtomic(file, JSON.stringify(got)); } catch {}
      return { ...got, stale: false };
    } catch (e) { why = why ? `${why}; ${e.message}` : e.message; }
  }
  if (saved) return { ...saved, stale: true, note: why };
  throw new Error(why);
}

module.exports = { getResults, quarters, table };
