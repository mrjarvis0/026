// The Rules tab: what each rule of docs/rules says about the coin on screen, what its exam found, and the rule itself to read.
import { html, useState } from "../vendor/htm-preact.js";
import { Loading } from "../lib/states.js";
import { VERDICT, headline, plain, roleOf, ruleRows } from "../lib/rules.js";
import { whenOf } from "./market-panels.js";

const r2 = (x) => (x > 0 ? "+" : "") + x.toFixed(2);

export function Rules({ book, now, pair, market, tf, coin }) {
  const [only, setOnly] = useState(true), [q, setQ] = useState(""), [open, setOpen] = useState(null), at = { pair, market, tf };
  if (!coin) return html`<p class="t-pad mist">The rules are asked about coins only.</p>`;
  if (!book.data) return book.error ? html`<p class="t-pad amber">The rule book could not be read: ${book.error}</p>` : html`<div class="t-pad"><${Loading} /> Reading the rule book.</div>`;
  const h = headline(now.data, at), rows = ruleRows(book.data, now.data, { ...at, only: only && !!h, q }), n = book.data.rules.length;
  return html`<div class="t-ask"><button class=${"t-tool pill" + (only ? " on" : "")} aria-pressed=${only} onClick=${() => setOnly(true)}>Speaking now</button><button class=${"t-tool pill" + (only ? "" : " on")} aria-pressed=${!only} onClick=${() => setOnly(false)}>All ${n} rules</button>
      <input class="finput t-find" type="search" value=${q} placeholder="Find a rule" aria-label="Find a rule" onInput=${(e) => setQ(e.target.value)} />
      <span>${h ? html`<b class="buy">${h.up} up</b>, <b class="sell">${h.down} down</b> <span class="mist">of ${h.asked} asked, ${tf} candles, ${whenOf(h.asOf)} UTC${h.missing.length ? `; no ${h.missing.join(" and ")}` : ""}</span>` : now.error ? html`<span class="amber">The rules could not be asked: ${now.error}</span>` : html`<span class="mist">Asking the rules about ${pair}</span>`}</span></div>
    ${h ? html`<p class="t-pad">${h.proven.length ? html`<b>Passed their exam and speak now:</b> ${h.proven.map((p) => html`<span class=${p.side > 0 ? "buy" : "sell"}>${p.side > 0 ? "▲" : "▼"} ${p.id} ${p.name}</span> `)}` : html`<span class="amber">${book.data.examined ? "No rule that passed its exam speaks now" : "The rules have not been tested yet"}, so this count is not a reason to trade.</span>`} <span class="mist">Many rules measure the same thing.</span></p>` : ""}
    <div class="t-row c-rule t-th"><span>Rule</span><span>Name</span><span>Now</span><span title="Every rule took the same test: 200 coins, 2 years, after fees. R is the amount risked on one trade.">Exam on ${tf}</span></div>
    ${rows.map((r) => { const v = r.now ? VERDICT[r.now.verdict] : null; return html`<button class=${"t-row c-rule" + (open === r.id ? " on" : "")} key=${r.id} aria-expanded=${open === r.id} onClick=${() => setOpen(open === r.id ? null : r.id)}><b>${r.id}</b><span>${r.name} <span class="mist">${r.group}</span></span>
        <span class=${r.side > 0 ? "buy" : r.side < 0 ? "sell" : "mist"}>${r.kind === "note" && r.side ? "active" : r.side ? `${r.side > 0 ? "▲ up" : "▼ down"}${r.kind === "event" && r.ago ? `, ${r.ago} ago` : ""}` : ""}</span>
        <span>${v ? html`<span class=${v[1]}>${v[0]}</span> <span class="mist">${r2(r.now.net)} R, ${r.now.n.toLocaleString("en-US")} trades</span>` : html`<span class="mist">${roleOf(r)}</span>`}</span></button>
      ${open === r.id ? html`<div class="t-read">${r.why ? html`<p class="amber">${r.why}</p>` : ""}${plain(r.text).map((l) => html`<p>${l}</p>`)}</div>` : ""}`; })}
    ${rows.length ? "" : html`<p class="t-pad mist">${q ? "No rule has that name." : "No rule speaks on this candle."}</p>`}`;
}
