import { html, useState, useEffect } from "../vendor/htm-preact.js";
import { DotIcon } from "../lib/dots.js";
import { ageText } from "../lib/age.js";
import { Loading, ErrorBox, view } from "../lib/states.js";
import { useSnapshot } from "../lib/useData.js";
import { getPref } from "../lib/prefs.js";
import { unitOf } from "../lib/plan.js";

export const SIGNALS = ["A015 delisting", "A005 volume burst", "Home: top 3 buying", "Home: top 3 selling", "A002 news", "My own idea"];
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const p2 = (n) => String(n).padStart(2, "0");
const dt = (v) => { const d = typeof v === "number" ? new Date(v * 1000) : new Date(v); return `${d.getUTCDate()} ${MON[d.getUTCMonth()]} ${p2(d.getUTCHours())}:${p2(d.getUTCMinutes())}`; };
const day = (iso) => { if (!iso) return "?"; const d = new Date(iso + "T00:00:00Z"); return `${d.getUTCDate()} ${MON[d.getUTCMonth()]}`; };
const usd = (v) => "$" + Math.abs(v).toFixed(v && Math.abs(v) < 1 ? 4 : 2); // a 1 USDT trade earns or loses about a cent
const money = (v) => (v < 0 ? "-" : "+") + usd(v);
const bigMoney = (v) => (v < 0 ? "-" : "") + usd(v);
const tone = (v) => (v > 0 ? "buy" : v < 0 ? "sell" : "mist");
const num = (v) => (v == null ? "-" : String(v));

function Stat({ label, big, sub, cls, subCls }) {
  return html`<div class="stat"><div class="mist">${label}</div><div class=${"big " + (cls || "")}>${big}</div><div class=${subCls || "mist"}>${sub}</div></div>`;
}

function TopStrip({ mine, b }) {
  const sp = b.t01Spot, fu = b.t01Futures, hb = b.holdBtc;
  const gone = (what) => html`<${Stat} label=${what} big="n/a" cls="mist" sub=${"could not be read: " + (b.errors.t01 || b.errors.t03 || "no data")} subCls="amber" />`;
  return html`<div class="strip4">
    <${Stat} label="Your trades" big=${mine.length} sub=${mine.length ? "logged by you" : "none logged yet"} subCls=${mine.length ? "mist" : "amber"} />
    ${sp ? html`<${Stat} label="T01 spot, paper" big=${bigMoney(sp.pnl)} cls=${tone(sp.pnl)} sub=${`${sp.closed} closed, ${sp.won} won. A benchmark.`} />` : gone("T01 spot, paper")}
    ${fu ? html`<${Stat} label="T01 futures, paper" big=${bigMoney(fu.pnl)} cls=${tone(fu.pnl)} sub=${`${fu.closed} closed, ${fu.won} won, ${fu.open} open`} />` : gone("T01 futures, paper")}
    ${hb ? html`<${Stat} label=${"Always hold BTC, since " + day(hb.since)} big=${(hb.pct > 0 ? "+" : "") + hb.pct.toFixed(1) + "%"} cls=${tone(hb.pct)} sub="T03 tracker, $1,000 paper" />` : gone("Always hold BTC")}
  </div>`;
}

const Seg = ({ label, value, options, onPick }) => html`<div class="fgroup"><label class="flabel">${label}</label><div class="seg" role="group" aria-label=${label}>${options.map(([v, t]) => html`<button type="button" class=${value === v ? "on" : ""} aria-pressed=${value === v} onClick=${() => onPick(v)}>${t}</button>`)}</div></div>`;
const Field = ({ label, children }) => html`<div class="fgroup"><label class="flabel">${label}</label>${children}</div>`;

const NAMED = { stock: "stock", forex: "pair" }; // a coin name left in the field is never a stock
function Form({ defaultCoin, onSaved }) {
  const blank = { coin: defaultCoin, market: "futures", style: "intraday", side: "long", entry: "", size: "", stop: "", target: "", signal: "", why: "" };
  const [f, setF] = useState(blank);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  const set = (k) => (v) => setF((p) => ({ ...p, [k]: v }));
  const input = (k, ph) => html`<input class="finput" value=${f[k]} placeholder=${ph} inputmode=${k === "coin" ? "text" : "decimal"} onInput=${(e) => set(k)(e.target.value)} />`;
  const save = async () => {
    setBusy(true); setMsg(null);
    try {
      const r = await window.api.journalAdd(f);
      if (r.ok) { setMsg({ ok: true, text: `Saved as trade ${r.id}.` }); setF({ ...blank, coin: f.coin, market: f.market, style: f.style, side: f.side }); onSaved(); }
      else setMsg({ ok: false, text: r.error });
    } catch (e) { setMsg({ ok: false, text: e.message }); }
    setBusy(false);
  };
  return html`<section id="addtrade"><h2 class="sech">Add trade <span class="mist">026 never places an order: this only records what you did on the exchange.</span></h2>
    <div class="frow3"><${Field} label="Coin, stock or pair">${input("coin", { stock: "AAPL", forex: "EUR/USD" }[f.market] || "ETH/USDT")}</${Field}>
      <${Seg} label="Market" value=${f.market} onPick=${(m) => setF((p) => ({ ...p, market: m, coin: (NAMED[m] || "coin") === (NAMED[p.market] || "coin") ? p.coin : NAMED[m] ? "" : defaultCoin }))} options=${[["spot", "Spot"], ["futures", "Futures"], ["stock", "Stock"], ["forex", "Forex"]]} />
      <${Seg} label="Style" value=${f.style} onPick=${set("style")} options=${[["intraday", "Intraday"], ["swing", "Swing"], ["position", "Position"]]} />
      <${Seg} label="Side" value=${f.side} onPick=${set("side")} options=${[["long", "Long"], ["short", "Short"]]} /></div>
    <div class="frow4"><${Field} label="Entry price">${input("entry", "0.00")}</${Field}><${Field} label=${"Size in " + unitOf(f.market === "stock" ? "stock" : f.market === "forex" ? "fx" : "crypto", f.coin.trim().toUpperCase())}>${input("size", "0.00")}</${Field}>
      <${Field} label="Stop (optional)">${input("stop", "0.00")}</${Field}><${Field} label="Target (optional)">${input("target", "0.00")}</${Field}></div>
    <div class="fgroup"><label class="flabel">What made you look?</label><div class="chips">${SIGNALS.map((s) => html`<button type="button" class=${"fchip" + (f.signal === s ? " on" : "")} aria-pressed=${f.signal === s} onClick=${() => set("signal")(s)}>${s}</button>`)}</div></div>
    <${Field} label="Why, in your words"><textarea class="finput" rows="3" value=${f.why} placeholder="For example: Binance announced the delisting, I shorted the perp." onInput=${(e) => set("why")(e.target.value)}></textarea></${Field}>
    <div class="fbtns"><button class="btn primary" disabled=${busy} onClick=${save}>${busy ? "Saving" : "Save trade"}</button><button class="btn" disabled=${busy} onClick=${() => { setF(blank); setMsg(null); }}>Clear</button>
      <span class="mist small">The signal you pick is stored with the trade, so later it can be graded against your result.</span></div>
    ${msg ? html`<p class=${msg.ok ? "buy" : "amber"} role="status">${msg.text}</p>` : ""}
    <p class="mist small">Style and signal are what the comparison needs. Everything else is optional.</p></section>`;
}

function Mine({ mine }) {
  if (!mine.length) return html`<section><h2 class="sech">Your journal</h2><div class="slot dash empty0"><${DotIcon} name="journal" size=${5} color="var(--mist)" /><div><b class="h3">No trades yet</b>
    <p class="mist">Log each trade with its style and the signal that made you look. After about 30 trades, 026 compares you with a signal against you alone.</p>
    <a class="btn primary" href="#addtrade" onClick=${(e) => { e.preventDefault(); const el = document.getElementById("addtrade"); if (el) el.scrollIntoView({ block: "start" }); }}>Add trade</a></div></div></section>`;
  return html`<section><h2 class="sech">Your journal <span class="mist">${mine.length} trade${mine.length === 1 ? "" : "s"}, newest first</span></h2>
    <div class="jt jhead mist"><span>Logged</span><span>Coin</span><span>Style</span><span>Entry</span><span>Size</span><span>Stop</span><span>Target</span><span>Signal</span></div>
    ${mine.map((t) => html`<div class="jt jrow" title=${t.why || ""}><span class="mist">${dt(t.created_at)}</span><b>${t.market === "forex" ? t.coin : t.coin.split("/")[0]}</b><span>${t.market} ${t.style} ${t.side}</span><span>${num(t.entry)}</span><span>${num(t.size)}</span><span>${num(t.stop)}</span><span>${num(t.target)}</span><span class="mist">${t.signal}</span></div>`)}</section>`;
}

function Bench({ b }) {
  const fu = b.t01Futures, t3 = b.t03;
  return html`<aside class="eside bench"><div class="rhead"><h2 class="sech">Benchmarks</h2><span class="mist small">Bots trading on paper beside you. Not advice, and not proof of an edge.</span></div>
    ${fu ? html`<h3 class="h3">T01 futures paper, latest closed trades</h3>
      <div class="bt bhead mist"><span>Coin</span><span>Side</span><span class="r">P&L</span><span>Exit</span><span class="r">Closed</span></div>
      ${fu.latest.map((t) => html`<div class="bt brow2"><b>${t.coin}</b><span class="mist">${t.side}</span><span class=${"r " + tone(t.pnl)}>${money(t.pnl)}</span><span class="mist">${String(t.exit || "").replace("_", "-")}</span><span class="r mist">${dt(t.closed)}</span></div>`)}
      ${fu.warnings.map((w) => html`<p class="amber small note"><${DotIcon} name="hour" size=${1.5} color="var(--amb)" /> ${w}</p>`)}
      <p class="mist small">Verdicts from the study scoreboard: T01 spot "${b.t01Spot ? b.t01Spot.verdict || "no verdict" : "n/a"}", T01 futures "${fu.verdict || "no verdict"}".</p>`
      : html`<div class="slot err">T01 trades could not be read (${b.errors.t01}). Source: agents/T01.../data/trades.db.</div>`}
    ${t3 ? html`<h3 class="h3">T03 trend tracker, $1,000 paper per coin</h3>
      <div class="tt thead mist"><span>Coin</span><span>Always hold</span><span>SMA50 rule</span><span>MOM28 rule</span></div>
      ${t3.rows.map((r) => html`<div class="tt trow"><b>${r.coin}</b><span>${r.hold ? html`<span class=${tone(r.hold.pct)}>$${r.hold.value.toFixed(0)} ${(r.hold.pct > 0 ? "+" : "") + r.hold.pct.toFixed(1)}%</span>` : "n/a"}</span><span class="mist">${r.sma50}</span><span class="mist">${r.mom28}</span></div>`)}
      <p class="amber small note">${t3.note}</p>`
      : html`<div class="slot err">T03 tracker could not be read (${b.errors.t03}). Source: agents/T03.../data/trend_paper.</div>`}
  </aside>`;
}

function Versus({ n }) {
  const dots = Array.from({ length: 30 }, (_, i) => html`<i class=${i < n ? "on" : ""}></i>`);
  return html`<div class="slot dash vs"><div class="rhead"><b>You versus the signal</b><span class="amber">${Math.min(n, 30)} of 30 trades</span></div>
    <p class="mist">After about 30 of your trades, per style: you with a signal against you alone.</p><div class="dots30">${dots}</div>
    ${n >= 30 ? html`<p class="amber"><b>Not built:</b> the comparison needs the signal outcomes graded, and that grading does not exist yet. No result is shown.</p>` : html`<p class="amber">Until then nothing is compared, and no result is shown.</p>`}</div>`;
}

export function JournalScreen() {
  const [n, setN] = useState(0);
  const [coin, setCoin] = useState(null);
  useEffect(() => { getPref("market.coin", "ETH/USDT").then(setCoin); }, []);
  const snap = useSnapshot("journal", 30000, { n });
  const d = snap.data;
  const state = snap.state === "loading-more" ? "fresh" : snap.state;
  const body = (data) => html`<${TopStrip} mine=${data.mine} b=${data.bench} />
    <div class="esplit jr"><div class="emain-col"><${Mine} mine=${data.mine} />${coin ? html`<${Form} defaultCoin=${coin} onSaved=${() => setN((x) => x + 1)} />` : ""}</div>
      <div><${Bench} b=${data.bench} /><${Versus} n=${data.mine.length} /></div></div>`;
  const main = view(state, {
    loading: html`<${Loading} />`,
    error: html`<${ErrorBox} what="Could not read the journal." source="python snapshot (desktop/snapshot, journal)" next="It tries again every 30 s." />`,
    fresh: d && body(d),
    stale: d && html`<div class="stale amber">Could not refresh (${snap.error}). Showing the copy from ${ageText(Date.now() - snap.fetchedAt)} ago.</div>${body(d)}`,
  });
  return html`<main class="screen journal">${main}</main>`;
}
