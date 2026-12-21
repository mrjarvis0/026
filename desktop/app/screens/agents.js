import { html, useState, useEffect } from "../vendor/htm-preact.js";
import { DotIcon } from "../lib/dots.js";
import { ageText } from "../lib/age.js";
import { FlowRow } from "../lib/flow.js";
import { Loading, ErrorBox, view } from "../lib/states.js";
import { useSnapshot } from "../lib/useData.js";
import { getPref, setPref } from "../lib/prefs.js";

const short = (n) => String(n).replace(/ Intelligence$/, "");
const ageOf = (r) => (r.freshAgeS == null ? "none" : ageText(r.freshAgeS * 1000));
const LED_LABEL = { green: "data under 1 day old", amber: "data 1 to 3 days old", red: "data over 3 days old", hollow: "no data file" };

const Led = ({ kind }) => html`<i class=${"led " + kind} title=${LED_LABEL[kind]} aria-label=${LED_LABEL[kind]}></i>`;
const Pips = ({ dets }) => html`<span class="pips">${dets.length ? dets.map((d) => html`<i class=${d.maturity === "validated" ? "v" : ""} title=${d.id + ": " + d.maturity}></i>`) : html`<span class="mist">none</span>`}</span>`;
const Chip = ({ tone, children }) => html`<span class=${"chip " + (tone || "")}>${children}</span>`;

function Stat({ label, big, sub, tone }) {
  return html`<div class="stat"><div class="mist">${label}</div><div class=${"big " + (tone || "")}>${big}</div><div class=${tone === "amber" ? "amber" : "mist"}>${sub}</div></div>`;
}

function Roster({ rows, empty, selected, onPick }) {
  const group = (title, note, list) => html`<h2>${title} <span class="mist">${note}</span></h2>
    <div class="rosthead mist"><span></span><span>Agent</span><span>Data</span><span class="rstatus">Status</span><span>Detectors</span></div>
    ${list.map((r) => html`<button class=${"rrow" + (r.id === selected ? " on" : "")} onClick=${() => onPick(r.id)} aria-pressed=${r.id === selected}>
      <${Led} kind=${r.led} /><span class="rname" title=${r.id + " " + r.name}><b>${r.id}</b> ${short(r.name)} ${r.executionEnabled ? html`<${DotIcon} name="lock" size=${1.5} color="var(--amb)" />` : ""}</span>
      <span class="mist">${ageOf(r)}</span><span class=${"rstatus " + (r.status === "scaffold" ? "amber" : "mist")}>${r.status}</span><${Pips} dets=${r.detectors} /></button>`)}`;
  return html`<aside class="roster">
    ${group("Intelligence agents", "read-only, report deviations", rows.filter((r) => r.group === "intelligence"))}
    ${group("Trading and simulation", "paper first", rows.filter((r) => r.group === "trading"))}
    <h2>Empty folders, not built yet <span class="mist">${empty.length}</span></h2>
    <div class="emptylist">${empty.map((e) => html`<span><span class="mist">${e.id}</span> ${e.name}</span>`)}</div>
    <p class="legend mist"><${Led} kind="green" /> Under 1 day <${Led} kind="amber" /> 1 to 3 days <${Led} kind="red" /> Over 3 days <${Led} kind="hollow" /> No data file</p>
    <p class="mist small">Data age is the newest file the agent wrote (A001: its newest block). It shows the agent ran, not that its numbers are right.</p></aside>`;
}

const Detectors = ({ dets }) => dets.length ? html`<div class="dtable">
  <div class="dhead mist"><span>Detector</span><span>What it finds</span><span>Built</span><span>Labelled test</span><span>Real data</span><span>Alert</span></div>
  ${dets.map((d) => { const v = d.maturity === "validated"; return html`<div class="drow"><b>${d.id}</b><span class="mist">${d.note || "no description in its manifest"}</span>
    <span class="buy"><${DotIcon} name="check" size=${1.8} color="var(--buy)" /></span>
    <span>${v ? html`<${DotIcon} name="check" size=${1.8} color="var(--buy)" />` : html`<${DotIcon} name="hour" size=${1.8} color="var(--amb)" />`}</span>
    <span>${v ? html`<${DotIcon} name="check" size=${1.8} color="var(--buy)" />` : html`<${DotIcon} name="cross" size=${1.8} color="var(--mist)" />`}</span>
    <${Chip} tone=${v ? "buy" : "amber"}>${v ? "May alert" : "Muted"}</${Chip}></div>`; })}</div>`
  : html`<div class="slot">No detectors declared. This agent cannot alert.</div>`;

function Panel({ r, others }) {
  const approval = r.requiresApproval.length ? r.requiresApproval.join(", ") : "nothing declared";
  return html`<section class="apanel" aria-label=${r.id}>
    <div class="ahead"><h1><span>${r.id}</span> ${short(r.name)}</h1>
      <${Chip}>${r.status}</${Chip}><${Chip}>trust ${r.trust ?? "?"} of 3</${Chip}>
      ${r.executionEnabled ? html`<${Chip} tone="amber">carries order code, declared in its manifest</${Chip}>` : html`<${Chip} tone="buy">no order code</${Chip}>`}</div>
    ${r.error ? html`<${ErrorBox} what=${"Its " + r.error + "."} source=${"agents/" + r.id + " manifest"} next="Shown from the registry only." />` : ""}
    <p class="mist">${r.role || "No role written in its manifest."}</p>
    <h2>How its data travels <span class="mist">Dashed box means nothing was found</span></h2>
    <${FlowRow} boxes=${r.path} />
    <h2>Can you trust its detectors? <span class="mist">Built, tested on labelled cases, then checked on real data. Only a validated detector may alert.</span></h2>
    <${Detectors} dets=${r.detectors} />
    <h2>Tools and memory <span class="mist">declared in the manifest; real usage is not logged yet</span></h2>
    <div class="tools">${r.tools.length ? r.tools.map((t) => html`<span class="chip"><b>${t.name}</b> <span class="mist">${t.words}</span></span>`) : html`<span class="mist">No tools declared.</span>`}</div>
    <p class="mist small">Reads brain: ${r.memory.reads.join(", ") || "nothing"} · Writes brain: ${r.memory.writes.join(", ") || "nothing"} · Needs your approval: ${approval}</p>
    <h2>Fleet map: agents never call each other <span class="amber">Orders stop at the sentinel and stay locked</span></h2>
    <div class="fleet"><span class="fb me">${r.id} and ${others} others</span><i class="edge moving"></i><span class="fb">Message bus</span><i class="edge moving"></i><span class="fb">Shared brain</span><i class="edge moving"></i><span class="fb">Orchestrator</span><i class="edge moving"></i><span class="fb amber">Sentinel</span><i class="edge moving"></i><span class="fb">You</span></div>
  </section>`;
}

export function AgentsScreen() {
  const snap = useSnapshot("agents", 30000);
  const [sel, setSel] = useState(null);
  useEffect(() => { getPref("agents.selected", null).then(setSel); }, []);
  const pick = (id) => { setSel(id); setPref("agents.selected", id); };
  const d = snap.data;
  const body = view(snap.state, {
    loading: html`<${Loading} />`,
    error: html`<${ErrorBox} what="Could not read the agent list." source="python snapshot (desktop/snapshot)" next="It tries again every 30 s." />`,
    fresh: d && html`<${Body} d=${d} sel=${sel} pick=${pick} />`,
    stale: d && html`<div class="stale amber">Could not refresh (${snap.error}). Showing the copy from ${ageText(Date.now() - snap.fetchedAt)} ago.</div><${Body} d=${d} sel=${sel} pick=${pick} />`,
  });
  return html`<main class="screen agents">${body}</main>`;
}

function Body({ d, sel, pick }) {
  const s = d.summary;
  const r = d.registered.find((x) => x.id === sel) || d.registered[0];
  return html`<div class="strip4">
      <${Stat} label="Agents registered" big=${s.registered} sub=${s.empty + " more folders are still empty"} />
      <${Stat} label="Detectors in total" big=${s.detectors} tone="amber" sub=${s.validated + " validated, " + (s.detectors - s.validated) + " muted until measured"} />
      <${Stat} label="Wrote data in the last day" big=${s.wroteLastDay.length + " of " + s.registered} sub=${s.wroteLastDay.join(", ") || "none"} />
      <${Stat} label="Real orders" big="Locked" tone="amber" sub=${s.orderCode.join(" and ") + " carry order code; this app places none"} />
    </div>
    <div class="split"><${Roster} rows=${d.registered} empty=${d.empty} selected=${r && r.id} onPick=${pick} />${r ? html`<${Panel} r=${r} others=${d.registered.length - 1} />` : html`<div class="slot">No agents are registered.</div>`}</div>`;
}
