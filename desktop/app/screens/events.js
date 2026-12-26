import { html, useState, useEffect } from "../vendor/htm-preact.js";
import { DotIcon } from "../lib/dots.js";
import { ageText, ago } from "../lib/age.js";
import { Loading, ErrorBox, view } from "../lib/states.js";
import { useSnapshot } from "../lib/useData.js";
import { getPref, setPref } from "../lib/prefs.js";
import { LAPTOP_RULE, contextGaps, contextRows, expectedText, figureText, laptopDays, left, local, movesText, movesTitle, wakeGap, wakeOf } from "../lib/macro.js";

const WINDOWS = [[24, "24 h"], [168, "7 d"], [720, "30 d"]];
const TYPES = [["all", "All"], ["listing", "Listings"], ["delist", "Delistings"], ["news", "News claims"], ["chain", "On-chain"], ["burst", "Market bursts"], ["arb", "Arbitrage"], ["macro", "Macro"]];
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const DAY = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const p2 = (n) => String(n).padStart(2, "0");
const dateOf = (iso) => { const d = new Date(iso); return `${d.getUTCDate()} ${MON[d.getUTCMonth()]}`; };
const clockOf = (iso) => { const d = new Date(iso); return `${p2(d.getUTCHours())}:${p2(d.getUTCMinutes())} UTC`; };
const whenOf = (iso) => `${dateOf(iso)} ${clockOf(iso)}`;
const longDay = (iso) => `${DAY[new Date(iso).getUTCDay()]} ${dateOf(iso)}, ${clockOf(iso)}`;
const cap = (s) => (s ? s[0].toUpperCase() + s.slice(1) : s);

// Which filter chip a row belongs to. A015 wallet/status/maintenance rows are in "All" only.
export const category = (r) => {
  if (r.agent === "A002") return "news";
  if (r.agent === "A001" || r.agent === "A003") return "chain";
  if (r.agent === "A005") return "burst";
  if (r.agent === "A013") return "arb";
  if (r.agent === "A015") return r.kind.includes("DELIST") ? "delist" : r.kind.includes("LISTING") ? "listing" : "other";
  return "other";
};

const Sq = ({ tone }) => html`<i class=${"sq " + tone} aria-hidden="true"></i>`;
const AgentChip = ({ id }) => html`<span class="achip">${id}</span>`;
const open = (source) => { if (window.api && window.api.reveal) window.api.reveal(source); };

function FilterBar({ win, setWin, type, setType, us, setUs, newest, now }) {
  const stale = newest && now - Date.parse(newest) > 6 * 3600e3;
  return html`<div class="fbar">
    <div class="seg" role="group" aria-label="Time window">${WINDOWS.map(([h, t]) => html`<button class=${win === h ? "on" : ""} aria-pressed=${win === h} onClick=${() => setWin(h)}>${t}</button>`)}</div>
    <div class="chips" role="group" aria-label="Event type">${TYPES.map(([k, t]) => html`<button class=${"fchip" + (type === k ? " on" : "")} aria-pressed=${type === k} onClick=${() => setType(k)}>${t}</button>`)}
      <button class=${"fchip dashed" + (us ? " on" : "")} aria-pressed=${us} onClick=${() => setUs(!us)} title="Congress and insider trades from A007">US records, ${us ? "shown" : "hidden"}</button></div>
    <div class=${"newest " + (stale ? "amber" : "mist")}>${newest ? html`<${DotIcon} name="hour" size=${1.6} color=${stale ? "var(--amb)" : "var(--mist)"} /> Newest record ${whenOf(newest)}, ${ago(newest, now)}` : "No source has a record"}</div></div>`;
}

// One announcement lists many coins and arrives as one row per coin: show it once, coins in the headline.
const groupAnnouncements = (rows) => {
  const out = [];
  for (const r of rows) { const g = out.find((x) => x.title === r.title && x.effectiveAt === r.effectiveAt); if (g) { if (!g.bases.includes(r.base)) g.bases.push(r.base); if (r.t > g.t) g.t = r.t; } else out.push({ ...r, bases: [r.base] }); }
  return out;
};

function Validated({ rows, aftermath, now }) {
  return html`<section aria-label="Validated alerts">
    <h2 class="sech"><${Sq} tone="buy" /> Validated alert <span class="mist">Binance delisting announcements, the only detector with a measured error rate. It says the announcement is real, not that the price will fall.</span></h2>
    ${rows.length ? groupAnnouncements(rows).map((r) => { const eff = r.effectiveAt; const future = eff && Date.parse(eff) > now;
      return html`<button class="vrow" onClick=${() => open(r.source)} title="Show the source file in Explorer">
        <span class="vicon"><${DotIcon} name="down" size=${2} color="var(--sell)" /></span>
        <span class="vmain"><b class="vtitle">${r.bases.join("   ")}</b><span class="mist">${r.title}${eff ? " · takes effect " + whenOf(eff) : ""}</span></span>
        <span class="vside">${eff ? html`<span class=${"chip " + (future ? "buy" : "")}>${future ? "in " + ageText(Date.parse(eff) - now) : "done"}</span>` : html`<span class="chip">no time given</span>`}
          <span class="mist small">announced ${whenOf(r.t)}</span></span></button>`; })
      : html`<div class="slot">No validated alert in this window.</div>`}
    ${aftermath ? html`<p class="amber note"><${DotIcon} name="hour" size=${1.6} color="var(--amb)" /> Past Binance announcements with a measured price: median ${aftermath.median24h == null ? "unknown" : aftermath.median24h.toFixed(0) + "%"} after 24 h and ${aftermath.median7d == null ? "unknown" : aftermath.median7d.toFixed(0) + "%"} after 7 d, but only ${aftermath.n} coin${aftermath.n === 1 ? "" : "s"} ${aftermath.n === 1 ? "has" : "have"} data.${aftermath.tooFew ? " Too few to call an edge." : ""}</p>` : ""}
  </section>`;
}

// A006: when a release comes, what was expected and what came out. Official figures, so no "unvalidated"; and no side, because none was found.
const Release = ({ e, now, wake }) => html`<div class="up"><${Sq} tone=${movesText(e) && now < Date.parse(e.at) + 3600e3 && Date.parse(e.at) - now < 48 * 3600e3 ? "amber" : "grey"} /><div>
  <b>${e.title}</b>${movesText(e) ? html` <span class="chip" title=${movesTitle(e)}>${movesText(e)}</span>` : ""}
  <div class="mist">${e.timed ? `${longDay(e.at)} (${local(e.at)})` : `${longDay(e.at).split(",")[0]}, time not fixed`}${Date.parse(e.at) > now ? `, ${left(e.at, now)}` : ""}</div>
  ${e.figures.map((f) => html`<div class=${f.actual ? "" : "mist"} title=${expectedText(f)}>${figureText(f)}</div>`)}${wake ? html`<div class="mist" title=${LAPTOP_RULE}>Laptop ready from ${wake} your time</div>` : ""}${e.note ? html`<div class="amber">${cap(e.note)}</div>` : ""}</div></div>`;
const macroGap = (m) => (!m || !m.ok ? `The calendar could not be read: ${m ? m.error : "this copy has none"}` : m.stale ? `Last read ${whenOf(m.asOf)}: a date may have moved since.` : m.failed.length ? `Not read at the last look: ${m.failed.join(", ")}.` : "");

function Context({ c }) {
  const parts = contextRows(c), gaps = contextGaps(c);
  if (!parts.length) return html`<p class="mist small">Rates, yields and currencies have not been read yet.</p>`;
  return html`<h2 class="sech">Rates, bonds, currencies, India</h2>
    ${gaps.length ? html`<p class="amber">Not read at the last look, older values shown: ${gaps.join(", ")}.</p>` : ""}
    <div class="ctx">${parts.map(([title, rows, day]) => html`<table key=${title}><caption>${title}${day ? html` <span class="mist">${day}</span>` : ""}</caption><tbody>${rows.map(([n, v, note]) => html`<tr key=${n}><th scope="row">${n}</th><td>${v}</td><td class="mist">${note}</td></tr>`)}</tbody></table>`)}</div>`;
}

// When Windows wakes the laptop for a release, and what it needs for that.
function LaptopDays({ m, now, most }) {
  const all = laptopDays(m, now), days = most ? all.slice(0, most) : all, gap = wakeGap(m, now);
  if (!days.length && !gap) return "";
  return html`<h2 class="sech">Laptop must be ready</h2>
    ${gap ? html`<p class="amber">${gap}</p>` : ""}
    ${days.map((d) => html`<div class="up" key=${d.start}><${Sq} tone=${d.soon ? "amber" : "grey"} /><div><b class=${d.soon ? "amber" : ""}>${d.when} your time</b><div class="mist">${d.what}</div></div></div>`)}
    ${days.length ? html`<p class="mist small">${LAPTOP_RULE}</p>` : ""}`;
}

function Macro({ m, now }) {
  return html`<section aria-label="Macro releases"><h2 class="sech"><${Sq} tone="grey" /> Macro releases <span class="mist">Official dates and results. A forecast without a name is Forex Factory's (unofficial); others are named.</span></h2>
    ${macroGap(m) ? html`<p class="amber">${macroGap(m)}</p>` : ""}
    ${m && m.next.length ? m.next.map((e) => html`<${Release} key=${e.id} e=${e} now=${now} wake=${wakeOf(m, e.id)} />`) : html`<div class="slot">No release in the next 30 days in what was read.</div>`}
    <${LaptopDays} m=${m} now=${now} />
    <h2 class="sech">Already out in this window</h2>
    ${m && m.past.length ? m.past.map((e) => html`<${Release} key=${e.id} e=${e} now=${now} />`) : html`<div class="slot">No release in this window in what was read.</div>`}
    <${Context} c=${m && m.context} />
    <p class="mist small">"Moves" means a test showed it: range around the release against the same time of ordinary days, 2020 to 2026. No news was shown to move the Nifty's opening or the RBI's day. A CPI above forecast went with a fall of Bitcoin, below with a rise, in about 7 of 10 cases, but only in the first 30 minutes; after that nothing was left to follow.</p></section>`;
}

function Unvalidated({ rows, hiddenN }) {
  return html`<section aria-label="Unvalidated events">
    <h2 class="sech"><${Sq} tone="grey" /> Unvalidated, shown grey <span class="mist">These detectors have no measured error rate. Read each row as a fact, not an alert.</span></h2>
    ${rows.length ? rows.map((r) => html`<button class="erow" onClick=${() => open(r.source)} title=${"Show the source in Explorer: " + r.source}>
      <span class="etime">${dateOf(r.t)}<br /><span class="mist">${clockOf(r.t)}</span></span><${AgentChip} id=${r.agent} />
      <span class="emain"><b>${r.title}</b><span class="mist">${r.basis}</span></span><span class="chip amber">unvalidated</span></button>`)
      : html`<div class="slot">Nothing of this type in this window. The sources below were read.</div>`}
    ${hiddenN ? html`<p class="mist small">${hiddenN} older or repeated rows are not listed (newest 12 per source and event type).</p>` : ""}
  </section>`;
}

function Coverage({ cov, now }) {
  const names = Object.keys(cov);
  return html`<section aria-label="What was read"><h2 class="sech">What was read <span class="mist">An empty list only means something if the source was read.</span></h2>
    <div class="covs">${names.map((a) => { const c = cov[a];
      if (!c.ok) return html`<span class="chip amber" title=${c.error}>${a}: not read (${c.error})</span>`;
      const old = c.newest && now - Date.parse(c.newest) > 3 * 864e5;
      return html`<span class=${"chip " + (old ? "amber" : "")}>${a}: newest ${c.newest ? ago(c.newest, now) : "none"}${c.hidden ? ", " + c.hidden + " not listed" : ""}</span>`; })}</div></section>`;
}

function Side({ upcoming, macro, goMacro, us, usCov, goUs, now }) {
  const groups = [];
  for (const r of upcoming) { const g = groups.find((x) => x.t === r.t && x.exchange === r.exchange); g ? g.bases.push(r.base) : groups.push({ t: r.t, exchange: r.exchange, bases: [r.base], validated: r.validated }); }
  const usOld = usCov && usCov.ok && usCov.newest && now - Date.parse(usCov.newest) > 7 * 864e5;
  return html`<aside class="eside">
    <h2 class="sech">Coming up</h2>
    ${groups.length ? groups.map((g) => html`<div class="up"><${Sq} tone=${g.validated && Date.parse(g.t) - now < 48 * 3600e3 ? "buy" : "grey"} /><div><b>${longDay(g.t)}</b><div class="mist">${cap(g.exchange)} delists ${g.bases.join(", ")}</div></div></div>`)
      : html`<div class="mist small">No delisting with a future time in the exchange records.</div>`}
    <h2 class="sech">Macro calendar</h2>
    ${macroGap(macro) ? html`<p class="amber">${macroGap(macro)}</p>` : ""}
    ${macro ? macro.next.filter((e) => e.group !== "claims").slice(0, 5).map((e) => html`<${Release} key=${e.id} e=${e} now=${now} />`) : ""}
    <button class="chip linkchip" onClick=${goMacro}>all releases and results</button>
    <${LaptopDays} m=${macro} now=${now} most=${3} />
    <div class="slot dash"><b class="mist">US records, ${us ? "shown" : "hidden"}</b><p class="mist">Congress and insider trades (A007) ${us ? "are listed with the other rows." : "are off by default."}</p>
      ${us ? (usCov && !usCov.ok ? html`<p class="amber">A007 could not be read: ${usCov.error}</p>` : html`<p class=${usOld ? "amber" : "mist"}>Newest record filed ${usCov && usCov.newest ? whenOf(usCov.newest) : "unknown"}${usOld ? ", so they read as history." : "."}</p>`)
        : html`<button class="chip linkchip" onClick=${goUs}>turn on in the filter bar</button>`}</div>
    <h2 class="sech">How to read a row</h2>
    <ul class="howto">
      <li><${Sq} tone="buy" /> green square: validated, may alert</li><li><${Sq} tone="grey" /> grey square: unvalidated, a fact only</li>
      <li><${AgentChip} id="A015" /> which agent saw it</li><li><${DotIcon} name="hour" size=${1.6} color="var(--amb)" /> amber: old data or a known gap</li></ul>
    <p class="mist small">Every row opens its source in Explorer. Times are UTC. Nothing here is advice.</p>
  </aside>`;
}

export function EventsScreen() {
  const [prefs, setPrefs] = useState(null);
  useEffect(() => { Promise.all([getPref("events.windowH", 168), getPref("events.type", "all"), getPref("events.includeUs", false)]).then(([win, type, us]) => setPrefs({ win, type, us })); }, []);
  if (!prefs) return html`<main class="screen events"><${Loading} /></main>`;
  return html`<${Loaded} init=${prefs} />`;
}

function Loaded({ init }) {
  const [win, setWinS] = useState(init.win), [type, setTypeS] = useState(init.type), [us, setUsS] = useState(init.us);
  const set = (key, setter) => (v) => { setter(v); setPref(key, v); };
  const snap = useSnapshot("events", 30000, { windowH: win, includeUs: us });
  const d = snap.data, now = Date.now();
  const state = snap.state === "loading-more" ? "fresh" : snap.state;
  const pick = (rows) => rows.filter((r) => type === "all" || category(r) === type);
  const newest = d && Object.values(d.coverage).filter((c) => c.ok && c.newest).map((c) => c.newest).sort().pop();
  const bar = html`<${FilterBar} win=${win} setWin=${set("events.windowH", setWinS)} type=${type} setType=${set("events.type", setTypeS)} us=${us} setUs=${set("events.includeUs", setUsS)} newest=${newest} now=${now} />`;
  const body = (data) => {
    const un = pick(data.unvalidated);
    const hiddenN = Object.values(data.coverage).reduce((n, c) => n + (c.hidden || 0), 0);
    return html`<div class="esplit"><div class="emain-col">${snap.state === "loading-more" ? html`<${Loading} />` : ""}
      ${type === "all" || type === "delist" ? html`<${Validated} rows=${data.validated} aftermath=${data.aftermath} now=${now} />` : ""}
      ${type === "macro" ? html`<${Macro} m=${data.macro} now=${now} />` : html`<${Unvalidated} rows=${un} hiddenN=${type === "all" ? hiddenN : 0} />`}<${Coverage} cov=${data.coverage} now=${now} /></div>
      <${Side} upcoming=${data.upcoming} macro=${data.macro} goMacro=${() => set("events.type", setTypeS)("macro")} us=${us} usCov=${data.coverage.A007} goUs=${() => set("events.includeUs", setUsS)(true)} now=${now} /></div>`;
  };
  const main = view(state, {
    loading: html`<${Loading} />`,
    error: html`<${ErrorBox} what="Could not read the events." source="python snapshot (desktop/snapshot, events)" next="It tries again every 30 s; the first read after a start can take about 30 s on this laptop." />`,
    fresh: d && body(d),
    stale: d && html`<div class="stale amber">Could not refresh (${snap.error}). Showing the copy from ${ageText(Date.now() - snap.fetchedAt)} ago.</div>${body(d)}`,
  });
  return html`<main class="screen events">${bar}${main}</main>`;
}
