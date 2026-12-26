// The macro calendar of A006 as the screens show it. Pure functions; the data is `macro` of the events snapshot.
const MIN = 60000;
const p2 = (n) => String(n).padStart(2, "0");
export const utc = (iso) => { const d = new Date(iso); return `${p2(d.getUTCHours())}:${p2(d.getUTCMinutes())} UTC`; };
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
// The operator's own clock; with the day when it is another one there (19:00 UTC is after midnight in India).
export const local = (iso) => { const d = new Date(iso); return `${d.getDate() === d.getUTCDate() ? "" : `${d.getDate()} ${MON[d.getMonth()]}, `}${p2(d.getHours())}:${p2(d.getMinutes())} your time`; };

// Time left in words that stay true: under an hour in minutes, under two days in hours, else days.
export function left(iso, now) {
  const m = Math.ceil((Date.parse(iso) - now) / MIN);
  if (m <= 0) return "now";
  return m < 60 ? `in ${m} min` : m < 2880 ? `in ${Math.floor(m / 60)} h${m < 600 && m % 60 ? ` ${m % 60} min` : ""}` : `in ${Math.floor(m / 1440)} d`;
}

// The warning on the Market screen: the quiet time that runs now, or the next release that moves prices within a day. null = nothing to say.
export function warning(macro, now) {
  if (!macro) return null;
  if (!macro.ok || macro.stale) return { tone: "mist", text: "News calendar not up to date", title: macro.error || `A006 last read its sources ${macro.asOf}` };
  const big = [...macro.past, ...macro.next].filter((e) => e.quiet).sort((a, b) => a.at.localeCompare(b.at));
  const on = big.find((e) => Date.parse(e.quiet[0]) <= now && now < Date.parse(e.quiet[1]));
  const why = (e) => `In the first 30 minutes Bitcoin moved ${e.move} times as much as on ordinary days (median since 2020). It does not say which way. T01 opens no new paper trade from ${utc(e.quiet[0])} to ${utc(e.quiet[1])}.`;
  if (on) return { tone: "amber", text: Date.parse(on.at) > now ? `${on.title} ${left(on.at, now)}` : `${on.title} came out at ${utc(on.at)}, quiet until ${utc(on.quiet[1])}`, title: why(on) };
  const next = big.find((e) => Date.parse(e.at) > now);
  return next && Date.parse(next.at) - now <= 1440 * MIN ? { tone: "mist", text: `${next.title} ${left(next.at, now)}, ${utc(next.at)}`, title: why(next) } : null;
}

// One line per figure: what came out, what was expected. A figure without a result says so.
export function figureText(f) {
  const exp = f.forecast ? `forecast ${f.forecast}` : "no forecast";
  if (!f.actual) return `${f.name}: ${exp}${f.previous ? `, last time ${f.previous}` : ""}`;
  const s = f.surprise == null ? "" : f.surprise === 0 ? ", as forecast" : f.surprise > 0 ? ", above forecast" : ", below forecast";
  return `${f.name}: ${f.actual} (${exp}${f.previous ? `, last time ${f.previous}` : ""})${s}`;
}
