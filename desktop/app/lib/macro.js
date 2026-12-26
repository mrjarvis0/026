// The macro calendar of A006 as the screens show it. Pure functions; the data is `macro` of the events snapshot.
const MIN = 60000;
const p2 = (n) => String(n).padStart(2, "0");
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const MARKETS = { crypto: "Bitcoin", us_stocks: "US stocks", forex: "currencies", gold: "gold" };
export const utc = (iso) => { const d = new Date(iso); return `${p2(d.getUTCHours())}:${p2(d.getUTCMinutes())} UTC`; };
// The operator's own clock; with the day when it is another one there (19:00 UTC is after midnight in India).
export const local = (iso) => { const d = new Date(iso); return `${d.getDate() === d.getUTCDate() ? "" : `${d.getDate()} ${MON[d.getMonth()]}, `}${p2(d.getHours())}:${p2(d.getMinutes())} your time`; };

// Time left in words that stay true: under an hour in minutes, under two days in hours, else days.
export function left(iso, now) {
  const m = Math.ceil((Date.parse(iso) - now) / MIN);
  if (m <= 0) return "now";
  return m < 60 ? `in ${m} min` : m < 2880 ? `in ${Math.floor(m / 60)} h${m < 600 && m % 60 ? ` ${m % 60} min` : ""}` : `in ${Math.floor(m / 1440)} d`;
}

const moves = (e) => Object.entries(e.moves || {}).filter(([k]) => MARKETS[k]);
// "moves Bitcoin, US stocks, currencies"; "" when no test showed it for any market.
export const movesText = (e) => (moves(e).length ? `moves ${moves(e).map(([k]) => MARKETS[k]).join(", ")}` : "");
export const movesTitle = (e) => (moves(e).length ? `Range around the release against the same time of ordinary days (median since 2020): ${moves(e).map(([k, x]) => `${MARKETS[k]} ${x} times`).join(", ")}. Which way is not known before.` : "");

// Which market a Market tab trades, in A006's words. India's own shares: nothing was shown to move the Nifty, so only India's and the Fed's days are named.
export const marketKey = (cls, indian) => (cls === "crypto" ? "crypto" : cls === "fx" ? "forex" : indian ? "india" : "us_stocks");
const INDIA = ["rbi", "in_cpi", "in_gdp", "fomc"];

// The warning on the Market screen: a release that is on or comes within a day and matters for this market. null = nothing to say.
export function warning(macro, now, market = "crypto") {
  if (!macro) return null;
  if (!macro.ok || macro.stale) return { tone: "mist", text: "News calendar not up to date", title: macro.error || `A006 last read its sources ${macro.asOf}` };
  const own = market === "crypto" && ((e) => e.quiet); // T01's quiet time was measured on coins; elsewhere half an hour before and an hour after
  const span = (e) => (own && e.quiet ? e.quiet.map(Date.parse) : [Date.parse(e.at) - 30 * MIN, Date.parse(e.at) + 60 * MIN]);
  const big = [...macro.past, ...macro.next].filter((e) => (market === "india" ? INDIA.includes(e.group) : (e.moves || {})[market])).sort((a, b) => a.at.localeCompare(b.at));
  const why = (e) => (market === "india" ? "News days are named here, but in the study the Nifty's opening and its day were not wider on them."
    : `${MARKETS[market]} moved ${e.moves[market]} times as much as on ordinary days (median since 2020). It does not say which way.`)
    + (own ? ` T01 opens no new paper trade from ${utc(e.quiet[0])} to ${utc(e.quiet[1])}.` : "");
  const on = big.filter((e) => span(e)[0] <= now && now < span(e)[1]).pop();
  if (on) {
    const out = Date.parse(on.at) <= now, tone = market === "india" ? "mist" : "amber";
    return { tone, text: out ? `${on.title} came out at ${utc(on.at)}${own ? `, quiet until ${utc(on.quiet[1])}` : ""}` : `${on.title} ${left(on.at, now)}`, title: why(on) };
  }
  const next = big.find((e) => Date.parse(e.at) > now);
  return next && Date.parse(next.at) - now <= 1440 * MIN ? { tone: "mist", text: `${next.title} ${left(next.at, now)}, ${utc(next.at)}`, title: why(next) } : null;
}

// One line per figure: what came out, what was expected and by whom. A figure without a result says so.
export function figureText(f) {
  const who = f.forecast_from && f.forecast_from !== "Forex Factory" ? ` (${f.forecast_from})` : "";
  const exp = f.forecast ? `forecast ${f.forecast}${who}` : "no forecast", last = f.previous ? `, last time ${f.previous}` : "";
  if (!f.actual) return `${f.name}: ${exp}${last}`;
  const s = f.surprise == null ? "" : f.surprise === 0 ? ", as forecast" : f.surprise > 0 ? ", above forecast" : ", below forecast";
  return `${f.name}: ${f.actual} (${exp}${last})${s}`;
}
// Every expectation side by side, for the tooltip. "" when there are not two.
export const expectedText = (f) => (Object.keys(f.expected || {}).length > 1 ? Object.entries(f.expected).map(([who, v]) => `${who} ${v}`).join(", ") : "");

// The days Windows wakes the laptop for a release, on the operator's own clock and calendar (the Fed's evening is already tomorrow in India).
const DAY = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
export const ownDay = (iso) => { const d = new Date(iso); return `${DAY[d.getDay()]} ${d.getDate()} ${MON[d.getMonth()]}, ${p2(d.getHours())}:${p2(d.getMinutes())}`; };
export const laptopDays = (macro, now) => ((macro && macro.wake && macro.wake.times) || []).filter((t) => Date.parse(t.start) > now - 45 * MIN)
  .map((t) => ({ start: t.start, when: ownDay(t.start), what: t.titles.join(" + "), soon: Date.parse(t.start) - now < 1440 * MIN }));
export const wakeOf = (macro, id) => { const t = ((macro && macro.wake && macro.wake.times) || []).find((x) => x.ids.includes(id)); return t ? ownDay(t.start) : ""; };
export const LAPTOP_RULE = "On the charger. Asleep or locked is fine; shut down or signed out is not.";
// What is wrong with it; "" when all is well.
export function wakeGap(macro, now) {
  if (!macro || macro.wake === undefined) return "";
  if (macro.wake === null) return "Windows does not wake the laptop for news: that task is not set up. While 026 is open the results are read all the same.";
  const { renewedAt, error } = macro.wake, days = renewedAt ? Math.floor((now - Date.parse(renewedAt)) / 864e5) : null;
  if (error) return `The Windows task could not be renewed (${error}). ${days == null ? "Its days are not known." : "The days below are from the last time it worked."}`;
  return days > 14 ? `The Windows task was last renewed ${days} days ago; it should be every 7. A date may have moved since.` : "";
}

const sign = (x, unit) => (x == null ? "" : `${x > 0 ? "+" : ""}${x}${unit}`);
// The table beside the calendar: [title, [[name, value, note], ...], day]. Parts that were never read are left out; a part that failed keeps its day.
export function contextRows(c) {
  if (!c) return [];
  const d = (k) => (c[k] && c[k].data) || null, out = [];
  const banks = ["fed", "ecb", "boe", "boj"].map(d).filter(Boolean).map((b) => [b.bank, `${b.low == null ? "" : `${b.low.toFixed(2)} to `}${b.rate.toFixed(2)}%`, ""]);
  if (d("rbi")) banks.push(["RBI", `${d("rbi").repo.toFixed(2)}%`, ""]);
  if (banks.length) out.push(["Interest rates of the central banks", banks, null]);
  const y = d("us_yields"), rbi = d("rbi"), bonds = [];
  if (y) bonds.push(["US 2 years", `${y.us2.yield.toFixed(2)}%`, `${sign(y.us2.d5, "")} in 5 days`], ["US 10 years", `${y.us10.yield.toFixed(2)}%`, `${sign(y.us10.d5, "")} in 5 days`], ["10 years less 2", sign(y.gap, ""), ""]);
  if (rbi) bonds.push([`India, due ${rbi.bond.due}`, `${rbi.bond.yield.toFixed(2)}%`, ""]);
  if (bonds.length) out.push(["Government bond yields", bonds, y && y.as_on]);
  const fx = d("currencies");
  if (fx) out.push(["Currencies, the ECB's daily fixing", Object.entries(fx.pairs).map(([n, p]) => [n, String(p.rate), [p.d1 == null ? "" : `${sign(p.d1, "%")} in a day`, p.d20 == null ? "" : `${sign(p.d20, "%")} in 20 days`].filter(Boolean).join(", ")]), fx.as_on]);
  const india = d("india");
  if (india) out.push(["India, newest figures", Object.entries(india).map(([n, v]) => [n.replace(/^India /, ""), v.value, `out ${v.released}`]), null]);
  return out;
}
export const contextGaps = (c) => (c ? Object.entries(c).filter(([, v]) => v.error).map(([k, v]) => `${k}${v.readAt ? ` (last read ${v.readAt.slice(0, 10)})` : ""}`) : []);
