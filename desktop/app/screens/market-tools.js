// The operator's own tools under the chart, for coins, stocks and currencies: test a plan on the past, chart setups, price alerts.
// The ideas come from github.com/Jakeschincariol/day-trader-skill (MIT); the maths is new and measured (research/trade_test, research/setups).
import { html, useState, useEffect } from "../vendor/htm-preact.js";
import { Loading } from "../lib/states.js";
import { BAR_MS } from "../lib/chart.js";
import { fmtMoney, fmtPct, fmtPrice } from "../lib/market.js";
import { planMath } from "../lib/desk.js";
import { CHECKED, RUNS, ladder, odds } from "../lib/plan.js";
import { clock, tone, whenOf } from "./market-panels.js";

const day = (ms) => whenOf(ms).slice(0, -6) + " " + new Date(ms).getUTCFullYear();
const pct = (x) => (x > 0 ? "+" : "") + x.toFixed(2) + "%";

/* ---- trade test ---- */
const kept = new Map(); // candles already read, for ten minutes
async function past(pair, market, tf, need) {
  const key = [market, pair, tf].join(), old = kept.get(key);
  if (old && Date.now() - old.at < 6e5) return old.rows;
  let rows = [], before = null;
  for (let page = 0; page < 12 && rows.length <= need; page++) {
    const r = await window.api.klines(pair, tf, market, before);
    if (!r.ok || r.data.stale) throw new Error(r.error || r.data.error || "no fresh candles");
    if (!r.data.candles.length) break;
    rows = [...r.data.candles, ...rows]; before = rows[0][0];
  }
  rows = rows.filter((c) => c[0] + BAR_MS[tf] <= Date.now()); // the candle in progress is not the past yet
  kept.delete(kept.size > 5 ? kept.keys().next().value : null); kept.set(key, { at: Date.now(), rows });
  return rows;
}

export function TradeTest({ plan, cls, pair, market, cost, price, setTarget }) {
  const [tf, ahead, back, words] = RUNS[cls][plan.style], [s, setS] = useState({ key: null }), key = [market, pair, tf].join(), m = planMath(plan), whole = !m.error && plan.entry && plan.stop && plan.target;
  useEffect(() => {
    if (!whole) return;
    let alive = true;
    setS((p) => (p.key === key ? p : { key }));
    past(pair, market, tf, back + ahead + 1).then((rows) => alive && setS({ key, rows }), (e) => alive && setS({ key, error: e.message }));
    return () => { alive = false; };
  }, [key, !!whole]);
  if (!whole) return html`<p class="t-pad mist">${m.error ? html`<span class="amber">${m.error}</span>` : "Fill entry, stop and target under My trade. Then this shows how often such a trade reached its target first, and how often its stop."}</p>`;
  if (s.key !== key || (!s.rows && !s.error)) return html`<div class="t-pad"><${Loading} /> Reading the past of ${pair}.</div>`;
  if (s.error) return html`<p class="t-pad amber">The past of ${pair} could not be read: ${s.error}</p>`;
  const e = Number(plan.entry), stop = Number(plan.stop), run = (target) => odds(s.rows, { side: plan.side, entry: e, stop, target, cost }, ahead, back), mine = run(Number(plan.target));
  if (!mine) return html`<p class="t-pad amber">${pair} has only ${s.rows.length} candles of past at ${tf}. That is too few to say anything about ${words}.</p>`;
  const far = price ? Math.abs(e / price - 1) * 100 : 0, [off, trials] = CHECKED[`${cls}_${plan.style}`], p0 = (x) => x.toFixed(0) + "%";
  const verdict = mine.avg + mine.avgPm < 0 ? ["sell", "With no idea behind it, this trade lost money."] : mine.avg - mine.avgPm > 0 ? ["buy", `The past of ${pair} went this way on its own. That can stop at any time.`] : ["amber", "With no idea behind it, the past shows neither a clear profit nor a clear loss."];
  return html`<p class="t-pad"><b>Target first ${p0(mine.target)} <span class="mist">±${mine.targetPm.toFixed(0)}</span>, stop first ${p0(mine.stop)} <span class="mist">±${mine.stopPm.toFixed(0)}</span>, neither ${p0(mine.neither)}</b> within ${words}. <span class=${verdict[0]}>${verdict[1]}</span></p>
    <div class="t-row c-test t-th"><span>Target</span><span>Reward for 1 of risk</span><span>Target first</span><span>Stop first</span><span>Neither</span><span title="In % of the size, costs taken off">Average result</span><span></span></div>
    ${ladder(plan).map((l) => { const o = l.own ? mine : run(l.target); return html`<button key=${l.r} class=${"t-row c-test" + (l.own ? " on" : "")} title=${l.own ? "" : "Use this target"} onClick=${() => !l.own && setTarget(fmtPrice(l.target).replace(/,/g, ""))}><b>${fmtPrice(l.target)}</b><span>${l.r.toFixed(2)}</span><span class="buy">${p0(o.target)}</span><span class="sell">${p0(o.stop)}</span><span class="mist">${p0(o.neither)}</span><span class=${Math.abs(o.avg) > o.avgPm ? tone(o.avg) : ""}>${pct(o.avg)} <span class="mist">±${o.avgPm.toFixed(2)}</span></span><span class="mist">${l.own ? "your plan" : "same stop"}</span></button>`; })}
    <p class="t-pad mist">What really happened after ${mine.n.toLocaleString("en-US")} moments from ${day(mine.from)} to ${day(mine.to)}, sized to today's swings. They overlap: about ${mine.free} are separate, so ± is wide. Costs ${cost}% in and out.
      ${far > 1 ? html` <span class="amber">Your entry is ${far.toFixed(1)}% away from the price; this counts from the moment it is reached.</span>` : ""}
      <br />Checked on ${trials} old trades: the odds were ${off} points off on average. They describe a trade with no idea behind it, not what this one will do.</p>`;
}

/* ---- chart setups ---- */
const SETUPS = {
  breakout: ["20-day high broken", "The day closed above the highest close of the 20 days before"], breakdown: ["20-day low broken", "The day closed below the lowest close of the 20 days before"],
  bull_flag: ["Pause after a rise", "Up more than 10% in 10 days, then five closes inside 5%"], bear_flag: ["Pause after a fall", "Down more than 10% in 10 days, then five closes inside 5%"],
  reclaim: ["Back above the 20-day average", "Closed below it the day before, above it now"], lose: ["Back below the 20-day average", "Closed above it the day before, below it now"],
  oversold: ["RSI 14 under 30", "Fell hard"], overbought: ["RSI 14 over 70", "Rose hard"], bounce: ["First rise after RSI under 30", "RSI was under 30 the day before and this day closed higher"], fade: ["First fall after RSI over 70", "RSI was over 70 the day before and this day closed lower"],
};
const THEM = { crypto: ["coin", "coins", "an average coin"], stock: ["stock", "stocks", "an average stock"], fx: ["pair", "pairs", "any other day of the pair"] };
export function Setups({ snap, cls, pair, pick }) {
  const d = snap.data, [one, many, any] = THEM[cls];
  if (!d || d.market !== cls) return snap.state === "error" ? html`<p class="t-pad amber">The setups could not be worked out: ${snap.error}</p>` : html`<div class="t-pad"><${Loading} /> Reading the daily prices of every ${one}.</div>`;
  const q = d.measured;
  return html`<p class="t-pad"><span class=${q.passed ? "" : "amber"}>${q.passed ? `${q.passed} of ${q.tests} tests` : "None of these"} did better than ${any} after costs</span>, on ${q.symbols} ${many} over ${q.years} years. A match is a fact about the chart, not a reason to trade.
      <span class="mist"> ${d.scanned} ${many}, last finished day (${[...new Set(d.days)].map((x) => whenOf(x + "T00:00:00Z").slice(0, -6)).join(" to ")})${d.missing.length ? `; too few prices for ${d.missing.join(", ")}` : ""}${d.stopped.length ? `; ${d.stopped.join(", ")} has stopped trading` : ""}.</span></p>
    <div class="t-row c-set t-th"><span>Setup</span><span>Points</span><span>Matches now</span><span title=${`Move in the direction the setup points to, more or less than ${any}, before costs. In brackets: where the true value may lie.`}>What came after, against ${any}</span></div>
    ${d.rows.map((r) => html`<div class="t-row c-set" key=${r.rule}><b title=${SETUPS[r.rule][1]}>${SETUPS[r.rule][0]}</b><span class=${r.up ? "buy" : "sell"}>${r.up ? "up" : "down"}</span>
      <span class="t-hits">${r.symbols.length ? r.symbols.map((s) => html`<button class=${s === pair ? "on" : ""} onClick=${() => pick(s)}>${cls === "crypto" ? s.split("/")[0] : s}</button>`) : html`<span class="mist">none</span>`}</span>
      <span class="mist">${r.past.map((p, i) => html`${i ? ", " : ""}${p.ahead} <b class=${p.passes ? "buy" : "mist"}>${pct(p.extra_pct)}</b> (${p.low.toFixed(1)} to ${p.high.toFixed(1)})`)}</span></div>`)}`;
}

/* ---- price alerts ---- */
/* ---- a company's quarterly results ---- */
export function useResults(symbol) {
  const [s, setS] = useState({ symbol: null });
  useEffect(() => {
    if (!symbol || !window.api || !window.api.results) return;
    let alive = true;
    window.api.results(symbol).then((r) => alive && setS({ symbol, ...r })).catch((e) => alive && setS({ symbol, ok: false, error: e.message }));
    return () => { alive = false; };
  }, [symbol]);
  return s.symbol === symbol ? s : { symbol: null };
}
const dayOfText = (d) => whenOf(Date.parse(d)).replace(/ \S+$/, "") + " " + d.slice(0, 4);
const against = (p) => (p === null ? html`<span class="mist">n/a</span>` : html`<span class=${tone(p)}>${fmtPct(p, 1)}</span>`);
export function Earnings({ s, pair, name }) {
  if (!s.symbol) return html`<p class="t-pad mist"><${Loading} />Reading the results of ${name || pair}.</p>`;
  if (!s.ok) return html`<p class="t-pad"><span class="amber">No results for ${pair}: ${s.error}.</span></p>`;
  const r = s.data, q = r.rows[0], old = Date.now() - Date.parse(q.end) > 200 * 864e5, money = (n) => fmtMoney(n, r.currency), moved = (what, p) => `${what} ${p >= 0 ? "up" : "down"} ${Math.abs(p).toFixed(1)}%`;
  const said = [q.yoy.revenue !== null && moved("revenue", q.yoy.revenue), q.yoy.net !== null && moved("net profit", q.yoy.net)].filter(Boolean);
  return html`<div class="t-pad"><b>Quarter to ${dayOfText(q.end)}:</b> ${said.length ? `${said.join(", ")} on the same quarter a year before.` : "no number for the same quarter a year before, so no comparison."}${q.net < 0 ? " It made a loss." : ""}
      <span class="mist"> ${r.source}, in ${r.currency}${r.report ? `. Form ${r.report.form} of ${dayOfText(r.report.filed)}` : ""}. Facts about the past, not a signal. 026 does not know the date of the next results.</span>
      ${old ? html`<div class="amber">These are old: nothing newer was found here.</div>` : ""}${r.newer ? html`<div class="amber">Newer results came out on ${dayOfText(r.newer)}. Their numbers are not in the SEC's data yet.</div>` : ""}${r.stale ? html`<div class="amber">Saved copy of ${whenOf(r.at)} UTC: ${r.note}</div>` : r.note ? html`<div class="mist">${r.note}. Yahoo's table is shown instead.</div>` : ""}</div>
    <div class="t-row t-th c-earn"><span>Quarter to</span><span>Revenue</span><span>In a year</span><span>Net profit</span><span>In a year</span><span title="Net profit out of 100 of revenue">Margin</span><span>Per share</span><span>In a year</span></div>
    ${r.rows.map((x) => html`<div class="t-row c-earn" key=${x.end}><b>${dayOfText(x.end)}</b><span>${money(x.revenue)}</span>${against(x.yoy.revenue)}<span class=${x.net < 0 ? "sell" : ""}>${money(x.net)}</span>${against(x.yoy.net)}<span>${x.margin === null ? "n/a" : x.margin.toFixed(1) + "%"}</span><span title=${x.about ? "Worked out: the yearly report gives no number for this quarter alone" : ""}>${x.eps === null ? "n/a" : (x.about ? "about " : "") + x.eps.toFixed(2)}</span>${against(x.yoy.eps)}</div>`)}`;
}

export function useAlerts() {
  const [s, setS] = useState({ alerts: [], problem: null }), load = async () => { if (window.api && window.api.alerts) try { setS(await window.api.alerts.list()); } catch (e) { setS((p) => ({ ...p, problem: e.message })); } };
  useEffect(() => { load(); const id = setInterval(() => { if (!document.hidden) load(); }, 5000); return () => clearInterval(id); }, []);
  return { ...s, load };
}
const ASK = [["above", "Price goes above"], ["below", "Price goes below"], ["closeAbove", "A candle closes above"], ["closeBelow", "A candle closes below"]];
const ruleOf = (a) => `${ASK.find(([k]) => k === a.kind)[1].replace("A candle", `A ${a.tf} candle`)} ${a.price < 1 ? fmtPrice(a.price) : a.price}`;
export function Alerts({ box, pair, market, price, tf, pick }) {
  const [f, setF] = useState({ kind: "above", tf, price: "" }), [msg, setMsg] = useState(null), [busy, setBusy] = useState(false), closes = f.kind.startsWith("close");
  const add = async (e) => {
    e.preventDefault(); setBusy(true); setMsg(null);
    try { const r = await window.api.alerts.add({ symbol: pair, market, kind: f.kind, tf: closes ? f.tf : null, price: f.price }); if (r.ok) setF({ ...f, price: "" }); else setMsg(r.error); await box.load(); } catch (err) { setMsg(err.message); }
    setBusy(false);
  };
  const state = (a) => {
    if (a.rang) return html`<b class="buy">Rang: ${fmtPrice(a.rang.price)} at ${whenOf(a.rang.t)}</b>${a.rang.late ? html`<span class="mist"> (026 was closed or had no data then)</span>` : ""}`;
    const old = a.checkedAt && Date.now() - a.checkedAt > 180000;
    return html`<span class=${a.error || old ? "amber" : "mist"}>${a.error ? `Not checked now: ${a.error}` : a.checkedAt ? `Waiting, looked at ${clock(a.checkedAt)}` : "Waiting for its first look"}</span>${a.gap ? html`<span class="amber"> No minutes from ${whenOf(a.gap[0])} to ${whenOf(a.gap[1])}</span>` : ""}`;
  };
  return html`<form class="t-ask" onSubmit=${add}><b>${pair}</b><select class="finput" aria-label="What to watch for" value=${f.kind} onChange=${(e) => setF({ ...f, kind: e.target.value })}>${ASK.map(([k, n]) => html`<option value=${k}>${n}</option>`)}</select>
      ${closes ? html`<select class="finput" aria-label="Candle length" value=${f.tf} onChange=${(e) => setF({ ...f, tf: e.target.value })}>${Object.keys(BAR_MS).map((x) => html`<option value=${x}>${x}</option>`)}</select>` : ""}
      <input class="finput" aria-label="Price" inputmode="decimal" placeholder=${price == null ? "0.00" : String(price)} value=${f.price} onInput=${(e) => setF({ ...f, price: e.target.value.replace(",", ".") })} /><button class="t-btn" disabled=${busy || !f.price}>${busy ? "Setting" : "Set alert"}</button>
      ${msg ? html`<span class="amber" role="alert">${msg}</span>` : html`<span class="mist">Rings once, also from the tray. Not when 026 is quit: then it reads the missed minutes on the next start.</span>`}</form>
    ${box.problem ? html`<p class="t-pad amber">${box.problem}</p>` : ""}
    ${box.alerts.length ? box.alerts.map((a) => html`<div class="t-row c-alert" key=${a.id}><button onClick=${() => pick(a.symbol, a.market)}><b>${a.symbol}</b>${a.market === "perp" ? html`<span class="mist"> perp</span>` : ""}</button><span>${ruleOf(a)}</span><span>${state(a)}</span><button class="mist" aria-label=${`Delete the alert ${a.symbol} ${ruleOf(a)}`} onClick=${async () => { await window.api.alerts.remove(a.id); box.load(); }}>Delete</button></div>`)
      : html`<p class="t-pad mist">No alerts set.</p>`}`;
}
