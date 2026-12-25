// The panels around the Market chart: order book, trades, the paper bot, the operator's own trade, and the tables below.
import { html, useState, useEffect, useRef } from "../vendor/htm-preact.js";
import { DotIcon } from "../lib/dots.js";
import { ageText } from "../lib/age.js";
import { Loading } from "../lib/states.js";
import { useLivePic } from "../lib/stream.js";
import { base, botLog, capitals, closedRows, money, planMath, todayPnl, whyFutures } from "../lib/desk.js";
import { decimalsOf, fixed, fmtPct, fmtPrice, fmtQty, fmtUsd, TURB_LEVELS } from "../lib/market.js";
import { COST, NO_LIMITS, checks, dayOf, sizeFor, unitOf } from "../lib/plan.js";
import { useSnapshot } from "../lib/useData.js";
import { SIGNALS } from "./journal.js";

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const p2 = (n) => String(n).padStart(2, "0");
export const whenOf = (t) => { const d = new Date(t); return `${d.getUTCDate()} ${MON[d.getUTCMonth()]} ${p2(d.getUTCHours())}:${p2(d.getUTCMinutes())}`; };
export const clock = (ms) => new Date(ms).toISOString().slice(11, 19);
export const tone = (n) => (n > 0 ? "buy" : n < 0 ? "sell" : "mist");
export const Tabs = ({ label, value, options, onPick, children }) => html`<div class="t-tabs"><div role="tablist" aria-label=${label}>${options.map(([id, name]) => html`<button role="tab" aria-selected=${id === value} class=${id === value ? "on" : ""} onClick=${() => onPick(id)}>${name}</button>`)}</div>${children}</div>`;
export const Seg = ({ label, value, options, onPick }) => html`<div class="t-seg" role="group" aria-label=${label}>${options.map(([id, name]) => html`<button type="button" class=${id === value ? "on" : ""} aria-pressed=${id === value} onClick=${() => onPick(id)}>${name}</button>`)}</div>`;
const Kv = ({ k, v, cls, title }) => html`<div class="t-kv" title=${title}><span class="mist">${k}</span><b class=${cls || ""}>${v}</b></div>`;
const open = (source) => { if (window.api && window.api.reveal) window.api.reveal(source); };

/* ---- order book and trades ---- */
export function Book({ streamKey, unit, onPrice, error }) {
  const pic = useLivePic(streamKey), [tab, setTab] = useState("book"), seen = useRef({ key: null, d: 0 });
  const ready = pic && (tab === "book" ? pic.book && pic.book.bids.length && pic.book.asks.length : pic.trades.length);
  if (seen.current.key !== streamKey) seen.current = { key: streamKey, d: 0 };
  if (pic && pic.book) seen.current.d = Math.max(seen.current.d, decimalsOf([...pic.book.bids, ...pic.book.asks].map((r) => r[0]))); // only grows, so the column does not jump
  const d = seen.current.d, click = (e) => { const r = e.target.closest("[data-p]"); if (r) onPrice(r.dataset.p); };
  return html`<section class="t-book" aria-label="Order book and trades"><${Tabs} label="Order book or trades" value=${tab} onPick=${setTab} options=${[["book", "Order book"], ["trades", "Trades"]]} />
    <div class="t-br t-th"><span>Price</span><span>Size${unit.length < 6 ? " " + unit : ""}</span><span>${tab === "book" ? "Total" : "Time"}</span></div>
    ${!ready ? html`<div class="t-pad mist">${error ? html`<span class="amber">${error}</span>` : pic && pic.live ? (tab === "book" ? "Waiting for the order book." : "No trade seen yet.") : html`<${Loading} />Connecting to Binance.`}</div>`
      : tab === "book" ? html`<${Levels} pic=${pic} d=${d} click=${click} />`
      : html`<div class="t-tape" onClick=${click}>${pic.trades.map((t) => html`<div class="t-br" key=${t.id} data-p=${t.p}><span class=${t.sell ? "sell" : "buy"}>${fixed(t.p, d)}</span><span>${fmtQty(t.q)}</span><span class="mist">${clock(t.t)}</span></div>`)}</div>`}
    ${ready && !pic.live ? html`<div class="t-pad amber">Line lost. This is from ${clock(pic.at)} UTC.</div>` : ""}</section>`;
}
function Levels({ pic, d, click }) {
  const run = (rows) => { let t = 0; return rows.map(([p, q]) => [p, q, (t += q)]); };
  const asks = run(pic.book.asks), bids = run(pic.book.bids), sa = asks[asks.length - 1][2], sb = bids[bids.length - 1][2], top = Math.max(sa, sb), pctB = (sb / (sa + sb)) * 100;
  const row = ([p, q, t], s) => html`<div class=${"t-br t-dp " + s} data-p=${p} style=${`--w:${((t / top) * 100).toFixed(1)}%`}><span>${fixed(p, d)}</span><span>${fmtQty(q)}</span><span>${fmtQty(t)}</span></div>`;
  const hit = pic.trades[0];
  return html`<div class="t-asks" onClick=${click}>${asks.map((r) => row(r, "ask"))}</div>
    <div class="t-mid"><b class=${hit ? (hit.sell ? "sell" : "buy") : ""}>${fixed(pic.price ?? bids[0][0], d)}</b><span class="mist">spread ${fixed(asks[0][0] - bids[0][0], d)}</span></div>
    <div class="t-bids" onClick=${click}>${bids.map((r) => row(r, "bid"))}</div>
    <div class="t-ratio" title=${`Size waiting in the first ${bids.length} levels. Orders can be cancelled at any moment.`}><span class="buy">B ${pctB.toFixed(0)}%</span><i><u style=${`width:${pctB}%`}></u></i><span class="sell">${(100 - pctB).toFixed(0)}% S</span></div>`;
}

/* ---- right panel: the paper bot ---- */
const Result = ({ name, r }) => html`<${Kv} k=${`${name}, ${r.closed} closed, ${r.won} won`} v=${money(r.pnl)} cls=${tone(r.pnl)} />`;
export function BotPanel({ desk, rules, open: rows, pair, book, setBook }) {
  const d = desk.data;
  if (desk.state === "loading") return html`<${Loading} />`;
  if (!d) return html`<div class="t-warn"><b>The paper bot (T01) is not answering.</b><br />026 starts it with the app; if it stays away, quit 026 from the tray and open it again.</div>`;
  const st = d.status, on = st.running === true, cap = capitals(d), spot = book === "spot", b = rules && rules[book], mine = rows.filter((r) => r.book === book), closed = closedRows(d), lost = todayPnl(closed, book);
  const m = spot ? d.spotStats : d.futures && d.futures.metrics, wallet = spot ? cap.spot : cap.futures, here = mine.filter((r) => r.symbol === pair), before = rules && rules.before;
  const press = (name, text, cls, title) => html`<button class=${"t-btn " + cls} disabled=${!!desk.busy || desk.state !== "fresh"} title=${title} onClick=${() => desk.act(name)}>${desk.busy === name ? "Wait" : text}</button>`;
  return html`<div class="t-state"><b class=${st.emergency_stop ? "sell" : on ? "buy" : "amber"}>${st.emergency_stop ? "Emergency stop" : on ? "Bot is ON" : "Bot is OFF"}</b><span class="mist">paper money</span></div>
    ${desk.state === "stale" ? html`<p class="amber">T01 stopped answering ${ageText(Date.now() - desk.fetchedAt)} ago. These are its last numbers.</p>` : ""}
    <${Seg} label="Which paper book" value=${book} onPick=${setBook} options=${[["spot", "Spot"], ["futures", "Futures"]]} />
    <div class="t-go">${st.emergency_stop ? press("resume", "Clear emergency", "pri", "Lifts the stop. The bot stays off until you start it.") : on ? press("stop", "Stop bot", "", "No new trades, spot or futures. Open ones are still watched.") : press("start", "Start bot", "pri", "Starts both paper books, spot and futures")}
      ${st.emergency_stop ? "" : press("emergency", "Emergency", "red", "Stops the bot and blocks every new trade until you clear it. Open trades are not closed.")}</div>
    ${desk.problem ? html`<p class="amber" role="alert">${desk.problem}</p>` : ""}
    ${on && !st.trading_allowed ? html`<div class="t-warn"><b>No new trades now.</b><br />${st.halt_reason || "T01 gave no reason."}</div>` : ""}
    <${Kv} k="Wallet" v=${wallet == null ? "n/a" : wallet.toFixed(2) + " USDT"} title="Cash plus what the open trades hold" />
    <${Kv} k="Per trade, max" v=${b ? b.perTrade.toFixed(2) + " USDT" : "n/a"} />
    <${Kv} k="Open trades" v=${`${mine.length} / ${b ? b.slots : "?"}`} />
    <${Kv} k="Today, limit" v=${`${money(lost)} / ${b ? "-" + b.dayLossLimit.toFixed(2) : "?"}`} cls=${lost < 0 ? "sell" : ""} title="Closed trades since 00:00 UTC, and the loss at which T01 stops for the day" />
    ${b && b.minOrder && b.perTrade < b.minOrder - 1e-9 ? html`<div class="t-warn"><b>Futures cannot trade now.</b><br />Order ${+b.perTrade.toFixed(2)} USDT, minimum ${b.minOrder}. With this rule the wallet must be ${Math.ceil((b.minOrder * wallet) / b.perTrade)} USDT.</div>` : ""}
    ${here.map((r) => html`<h3>${base(r.symbol)} ${r.long ? "long" : "short"}, now</h3><${Kv} k="Profit now" v=${money(r.pnl)} cls=${tone(r.pnl)} title="Before fees" />
      <${Kv} k="If stop hits" v=${money(r.ifStop)} cls=${tone(r.ifStop)} /><${Kv} k="If target hits" v=${money(r.ifTarget)} cls=${tone(r.ifTarget)} />`)}
    <h3>Result so far <span class="mist">since the reset${before ? " of " + whenOf(before.date + "T00:00:00Z").replace(" 00:00", "") : ""}</span></h3>
    ${m ? html`<${Result} name=${spot ? "Spot" : "Futures"} r=${{ closed: m.total_trades, won: m.wins, pnl: m.total_pnl }} />` : html`<p class="amber">Not readable now.</p>`}
    ${before && before[spot ? "paper" : "paper_futures"] ? html`<h3>Before the reset</h3><${Result} name=${spot ? "Spot" : "Futures"} r=${before[spot ? "paper" : "paper_futures"]} />` : ""}`;
}

/* ---- right panel: the operator's own trade ---- */
const LIMITS = [["maxLoss", "Most to lose per trade"], ["dayLoss", "Most to lose per day"], ["maxTrades", "Trades per day"], ["minRr", "Least reward for 1 of risk"], ["wallet", "Wallet"]];
const JOURNAL = { spot: "spot", perp: "futures", stock: "stock", fx: "forex" };
export function MyTrade({ f, set, cls, pair, market, price, risk, setRisk, onSaved, onTest }) {
  const [busy, setBusy] = useState(false), [msg, setMsg] = useState(null), [saves, setSaves] = useState(0);
  const unit = unitOf(cls, pair), costs = { ...COST, ...risk.cost }, cost = Number(costs[market]) || 0, limits = { ...NO_LIMITS, ...(risk[unit] || {}) }, borrowed = market === "perp" || market === "fx", m = planMath({ ...f, cost });
  const book = useSnapshot("journal", 600000, { n: saves }), day = book.data ? dayOf(book.data.mine, unit, Date.now(), costs) : null; // n only asks again after a save
  const fit = sizeFor({ riskPct: m.riskPct, cost, limits, borrowed }), list = m.error || !day || !f.entry ? [] : checks({ m, size: f.size, limits, day, unit, borrowed }), some = LIMITS.some(([k]) => limits[k]);
  const type = (v) => v.replace(",", ".");
  const field = (k, name, extra) => html`<label class="t-field"><span class="mist">${name}</span><input class="finput" value=${f[k]} inputmode="decimal" placeholder="0.00" onInput=${(e) => set({ [k]: type(e.target.value) })} />${extra || ""}</label>`;
  const save = async () => {
    setBusy(true); setMsg(null);
    try {
      const r = await window.api.journalAdd({ coin: pair, market: JOURNAL[market], style: f.style, side: f.side, entry: f.entry, size: f.size, stop: f.stop, target: f.target, signal: f.signal, why: f.why });
      if (r.ok) { setMsg({ ok: true, text: `Saved in your Journal as trade ${r.id}.` }); setSaves(saves + 1); onSaved(); } else setMsg({ ok: false, text: r.error });
    } catch (e) { setMsg({ ok: false, text: e.message }); }
    setBusy(false);
  };
  return html`<p class="mist">You trade on the exchange yourself. Here you see the risk first, and keep the trade in your Journal.</p>
    <${Seg} label="Side" value=${f.side} onPick=${(side) => set({ side })} options=${[["long", "Long"], ["short", "Short"]]} />
    <div class="t-two">${field("entry", "Entry", html`<button type="button" class="t-now" disabled=${price == null} onClick=${() => set({ entry: String(price) })}>now</button>`)}${field("size", `Size, ${unit}`, html`<button type="button" class="t-now" disabled=${fit === null} title=${fit === null ? "Needs entry, stop and your most to lose per trade" : "The size at which the stop costs your most per trade"} onClick=${() => set({ size: (Math.floor(fit * 100) / 100).toFixed(2) })}>fit</button>`)}</div>
    <div class="t-two">${field("stop", "Stop")}${field("target", "Target")}</div>
    ${m.error ? html`<p class="amber" role="status">${m.error}</p>` : html`
      <${Kv} k="If stop hits" v=${m.lossPct == null ? "n/a" : (m.lossNet == null ? "" : `-${m.lossNet.toFixed(2)} ${unit}, `) + `-${m.lossPct.toFixed(2)}%`} cls=${m.lossPct == null ? "mist" : "sell"} title=${`With costs of ${cost}%`} />
      <${Kv} k="If target hits" v=${m.winPct == null ? "n/a" : (m.winNet == null ? "" : `${money(m.winNet)} ${unit}, `) + fmtPct(m.winPct)} cls=${m.winPct == null ? "mist" : tone(m.winPct)} title=${`With costs of ${cost}%`} />
      <${Kv} k="Reward for 1 of risk" v=${m.rrNet == null ? "n/a" : m.rrNet.toFixed(2)} title=${`With costs of ${cost}%; ${m.rr == null ? "n/a" : m.rr.toFixed(2)} without`} />
      ${cls === "stock" && f.size && f.entry ? html`<${Kv} k="Shares" v=${(f.size / f.entry).toFixed(2)} />` : ""}`}
    ${list.map((c) => html`<div class="t-check">${c.ok === null ? html`<span class="mist">?</span>` : html`<${Yes} ok=${c.ok} />`}<span class=${c.ok === false ? "amber" : c.ok ? "" : "mist"}>${c.text}</span></div>`)}
    ${some && !day ? html`<p class=${book.state === "error" ? "amber" : "mist"}>${book.state === "error" ? `Your Journal could not be read (${book.error}), so today's trades cannot be counted.` : "Reading today's trades from your Journal."}</p>` : ""}
    <details class="t-limits"><summary>My limits and costs${some ? "" : html` <span class="amber">none set</span>`}</summary>
      ${LIMITS.map(([k, name]) => html`<label><span class="mist">${name}${k === "maxTrades" || k === "minRr" ? "" : ", " + unit}</span><input class="finput" inputmode="decimal" value=${limits[k]} onInput=${(e) => setRisk({ ...risk, [unit]: { ...limits, [k]: type(e.target.value) } })} /></label>`)}
      <label><span class="mist">Costs in and out, %</span><input class="finput" inputmode="decimal" value=${costs[market]} onInput=${(e) => setRisk({ ...risk, cost: { ...risk.cost, [market]: type(e.target.value) } })} /></label>
      <p class="mist">${{ spot: "Binance spot takes 0.1% each way.", perp: "Binance futures take 0.05% each way, funding comes on top.", stock: "A guess: put in what your broker takes, with the spread.", fx: "A guess: put in your broker's spread. Swaps come on top." }[market]} Today's saved trades count as if each stop was hit. 026 warns; it does not stop you.</p></details>
    <button class="t-btn wide" disabled=${!!m.error || m.rr == null} title=${m.rr == null ? "Needs entry, stop and target" : ""} onClick=${onTest}>Test this trade on the past</button>
    <label class="t-field"><span class="mist">Style</span><select class="finput" value=${f.style} onChange=${(e) => set({ style: e.target.value })}>${["intraday", "swing", "position"].map((s) => html`<option value=${s}>${s}</option>`)}</select></label>
    <label class="t-field"><span class="mist">What made you look?</span><select class="finput" value=${f.signal} onChange=${(e) => set({ signal: e.target.value })}><option value="">Choose one</option>${SIGNALS.map((s) => html`<option value=${s}>${s}</option>`)}</select></label>
    <label class="t-field"><span class="mist">Why, in your words</span><textarea class="finput" rows="2" value=${f.why} onInput=${(e) => set({ why: e.target.value })}></textarea></label>
    <button class="t-btn pri" disabled=${busy || !!m.error || !f.signal} title=${f.signal ? "" : "First choose what made you look"} onClick=${save}>${busy ? "Saving" : "Save in Journal"}</button>
    ${msg ? html`<p class=${msg.ok ? "buy" : "amber"} role="status">${msg.text}</p>` : ""}
    <p class="mist">${cls === "crypto" ? "A click on a price in the order book fills the entry. " : cls === "fx" ? "The size is the whole position, not the margin. " : ""}026 never places a real order.</p>`;
}

/* ---- the tables below the chart ---- */
const FACTOR = { trend: "trending market", chop: "choppy market" };
const Yes = ({ ok }) => (ok == null ? html`<span class="mist" title="A005 has no price for this coin">?</span>` : html`<span class=${ok ? "buy" : "sell"} aria-label=${ok ? "yes" : "no"}><${DotIcon} name=${ok ? "check" : "cross"} size=${1.3} /></span>`);
const Row = ({ cls, on, pick, children }) => html`<button class=${`t-row ${cls}${on ? " on" : ""}`} onClick=${pick}>${children}</button>`;
const sideOf = (long) => html`<span class=${long ? "buy" : "sell"}>${long ? "Long" : "Short"}</span>`;

function OpenTrades({ rows, pair, pick }) {
  if (!rows.length) return html`<p class="t-pad mist">The bot holds no paper trade. "Why no trade" shows what its last scan found and which rule stopped it.</p>`;
  return html`<div class="t-row c-open t-th"><span>Coin</span><span>Book</span><span>Side</span><span>Entry</span><span>Now</span><span>Stop</span><span>Target</span><span>Profit</span><span>Entered because</span></div>
    ${rows.map((r) => html`<${Row} key=${r.id} cls="c-open" on=${r.symbol === pair} pick=${() => pick(r.symbol, r.book)}><b>${base(r.symbol)}</b><span class="mist">${r.book}</span>${sideOf(r.long)}<span>${fmtPrice(r.entry)}</span><span>${fmtPrice(r.now)}</span><span class="sell">${fmtPrice(r.stop)}</span><span class="buy">${fmtPrice(r.target)}</span><span class=${tone(r.pnl)}>${money(r.pnl)}</span>
      <span class="mist" title=${r.reason}>${r.factor ? r.factor.toUpperCase() + " signal" : r.reason || ""}${r.regime ? ", " + (FACTOR[r.regime] || r.regime) : ""}, ${whenOf(r.openedAt)}</span></${Row}>`)}`;
}
function WhyNot({ d, book, why, pick }) {
  if (book === "futures") return !why.length ? html`<p class="t-pad mist">${d.futures ? "The futures desk has not finished a scan yet." : "T01's futures desk could not be read."}</p>`
    : html`<div class="t-row c-why t-th"><span>Coin</span><span>Side</span><span>Strength</span><span>Strong</span><span>Price fits</span><span>Order size</span><span>Bot on</span><span>What stopped it</span></div>
      ${why.map((w) => html`<${Row} key=${w.symbol} cls="c-why" pick=${() => pick(w.symbol, "futures")}><b>${base(w.symbol)}</b><span class=${w.side === "Long" ? "buy" : w.side === "Short" ? "sell" : "mist"}>${w.side}</span><span>${w.strength.toFixed(1)}</span><${Yes} ok=${w.strong} /><${Yes} ok=${w.cheap} /><${Yes} ok=${w.size} /><${Yes} ok=${w.on} /><span class="amber">${w.why}</span></${Row}>`)}`;
  const st = d.status, sig = st.last_signal, scan = st.coin_scan, log = botLog(d).slice(0, 30);
  const has = d.spotOpen && d.spotOpen.positions.some((p) => p.symbol === st.symbol);
  return html`<p class="t-pad"><b>${st.symbol} ${st.timeframe}</b> <span class=${sig ? (sig.action === "buy" ? "buy" : sig.action === "sell" ? "sell" : "mist") : "mist"}>${sig ? sig.reason : "no signal read yet"}</span>${has ? html`<span class="mist">. The bot already holds ${base(st.symbol)}, so it does not buy it again.</span>` : ""}
      ${scan ? html`<br /><span class="mist">Last scan ${whenOf(scan.ts)}: ${scan.scanned} coins, ${scan.buys} buy signals, opened ${scan.opened && scan.opened.length ? scan.opened.join(", ") : "none"}.</span>` : ""}</p>
    ${log.map((l) => html`<div class="t-row c-log"><span class="mist">${whenOf(l.ts)}</span><span class=${l.level === "error" || l.level === "warn" ? "amber" : ""}>${l.text}</span><span class="mist">${l.n > 1 ? `${l.n} times` : ""}</span></div>`)}`;
}
function History({ rows, pick }) {
  if (!rows.length) return html`<p class="t-pad mist">No paper trade has closed since the reset.</p>`;
  return html`<div class="t-row c-hist t-th"><span>Closed</span><span>Coin</span><span>Book</span><span>Side</span><span>Entry</span><span>Exit</span><span>Profit</span><span>Closed because</span></div>
    ${rows.map((t) => html`<${Row} key=${t.id} cls="c-hist" pick=${() => pick(t.symbol, t.book)}><span class="mist">${whenOf(t.closed_at)}</span><b>${base(t.symbol)}</b><span class="mist">${t.book}</span>${sideOf(t.side === "buy")}<span>${fmtPrice(t.entry_price)}</span><span>${fmtPrice(t.exit_price)}</span><span class=${tone(t.pnl)}>${money(t.pnl)}</span><span class="mist">${String(t.exit_reason || "").replace(/_/g, " ")}</span></${Row}>`)}`;
}
function Results({ d, before }) {
  const row = (name, m, old) => html`<div class="t-row c-res"><b>${name}</b>${m ? html`<span>${m.total_trades}</span><span>${m.total_trades ? m.win_rate.toFixed(0) + "%" : "n/a"}</span><span class=${tone(m.total_pnl)}>${money(m.total_pnl)}</span><span>${m.total_trades ? money(m.expectancy) : "n/a"}</span><span>${m.total_trades ? money(-m.max_drawdown) : "n/a"}</span>` : html`<span class="amber">n/a</span><span></span><span></span><span></span><span></span>`}
    <span class="mist">${old ? html`${old.closed} closed, ${old.won} won, <b class=${tone(old.pnl)}>${money(old.pnl)}</b>` : "n/a"}</span></div>`;
  const n = ((d.spotStats || {}).total_trades || 0) + ((d.futures ? d.futures.metrics : {}).total_trades || 0);
  return html`<div class="t-row c-res t-th"><span>Book</span><span>Closed</span><span>Won</span><span>Profit, USDT</span><span>Average trade</span><span title="Largest drop of the running profit from its best point">Deepest fall</span><span>Before the reset${before ? " of " + before.date : ""}</span></div>
    ${row("Spot", d.spotStats, before && before.paper)}${row("Futures", d.futures && d.futures.metrics, before && before.paper_futures)}
    <p class="t-pad amber">${n < 30 ? `${n} trades since the reset: too few to judge. About 30 per book are needed.` : "Paper results. They are not proof of an edge with real money."}</p>`;
}
function Events({ ev, hits, coin }) {
  if (!ev.data) return ev.state === "error" ? html`<p class="t-pad amber">The agents' findings could not be read (${ev.error}).</p>` : html`<${Loading} />`;
  const read = Object.entries(ev.data.coverage).filter(([, c]) => c.ok).map(([a]) => a).join(", ");
  if (!hits.length) return html`<p class="t-pad mist">No agent record names ${coin} in the last 7 days or ahead. Read: ${read || "nothing"}.</p>`;
  return hits.map((r) => html`<${Row} cls="c-ev" pick=${() => open(r.source)}><span class="mist">${whenOf(r.t)}</span><span class="achip">${r.agent}</span><b title=${r.title}>${r.title}</b><span class="mist" title=${r.basis}>${r.basis}</span><span class=${r.validated ? "buy" : "amber"}>${r.validated ? "validated" : "not validated"}</span></${Row}>`);
}
function CoinData({ v }) {
  if (!v) return html`<p class="t-pad mist">A005 does not follow this coin. The chart, book and trades come straight from Binance.</p>`;
  const f = v.flow, t = v.turb, big = (x, s) => (x ? `${s} ${fmtUsd(x.usd)} at ${fmtPrice(x.price)}` : `no ${s} that size`), im = (x) => (x == null ? "n/a" : (x > 0 ? "+" : "") + x.toFixed(2));
  const crowd = v.crowd && html`<h3>Unusual for this coin? <span class="mist">never a direction</span></h3>${v.crowd.map((r) => html`<${Kv} k=${r.name} v=${`${r.value}, ${r.state === "usual" ? "usual" : `very ${r.state}`}`} cls=${r.state === "usual" ? "" : "amber"} title=${`Above ${r.abovePct}% of its own last ${r.days} days`} />`)}
    <p class="mist">${v.crowd.some((r) => r.key === "oi_change" && r.state === "high") ? "After a jump of open interest a bigger day than usual followed in 47 of 100 cases, against 38 after any hour. Up or down: no difference." : "Against its own last 30 days (funding 90). Only a jump of open interest had a measured sequel: bigger moves, either way."}</p>`;
  const none = html`<p class="mist">${v.full ? "Not in the feed now." : "Starts about a minute after you pick the coin."}</p>`;
  return html`<div class="t-data"><div><h3>Futures</h3>${v.futures ? v.futures.map(([k, x]) => html`<${Kv} k=${k} v=${x} />`) : html`<p class="mist">No perpetual of this coin in the feed.</p>`}${v.liqLowerBound ? html`<p class="mist">Liquidations are a lower bound: only what the feed saw in the last 300 s.</p>` : ""}</div>
    <div><h3>Flow, spot</h3>${f ? html`<${Kv} k="Taker buys, last 10 s" v=${f.takerBuyPct == null ? "n/a" : f.takerBuyPct + "%"} /><${Kv} k="Net taker flow, 1 min" v=${fmtUsd(f.net1m)} cls=${tone(f.net1m)} />${f.net5m != null ? html`<${Kv} k="Net taker flow, 5 min" v=${fmtUsd(f.net5m)} cls=${tone(f.net5m)} />` : ""}
      <${Kv} k="Book lean, spot and futures" v=${`${im(v.imbalance.spot)}, ${im(v.imbalance.futures)}`} title="First 10 levels: bids minus asks over both, -1 to 1" /><p class="mist">Largest: ${big(f.bigBuy, "buy")}, ${big(f.bigSell, "sell")}. Seen for ${f.observedS} s.</p>` : none}</div>
    <div><h3>Turbulence <span class="mist">size of move, never a direction</span></h3>${t ? html`<div class="meter" role="img" aria-label=${"turbulence " + t.level}>${TURB_LEVELS.map((l, i) => html`<i class=${i === t.index ? "on" : ""}></i>`)}</div><div class="mlabels mist">${TURB_LEVELS.map((l, i) => html`<span class=${i === t.index ? "now" : ""}>${l}</span>`)}</div>
      <p class="mist">${t.index < 0 ? `Level ${t.level} is not on the scale this screen knows.` : `24 h range ${t.range24h.toFixed(1)}%.`} ${t.followedPct != null ? `A ${t.movePct}% move came within ${t.aheadH} h in ${t.followedPct}% of hours at this level, and in ${t.anyHourPct}% of all hours.` : "Too few days at this level to give a frequency."}</p>` : none}${crowd || ""}</div></div>`;
}

// tools: { test, setups, alerts } = [tab name, body]. bot: false for stocks and currencies, which the paper bot and A005 do not know.
export function Bottom({ desk, rules, rows, pair, coin, v, ev, hits, book, priceOf, pick, low, setLow, tab, setTab, tools, bot }) {
  const d = desk.data, closed = d ? closedRows(d) : [], cap = d ? capitals(d) : {};
  const why = d ? whyFutures(d, rules, cap.futures, priceOf) : [], scan = d && d.futures && d.futures.last_scan, sum = rows.reduce((s, r) => s + (r.pnl || 0), 0);
  const need = (body) => (d ? body() : desk.state === "loading" ? html`<${Loading} />` : html`<p class="t-pad amber">The paper bot (T01) is not answering.</p>`);
  const mine = Object.entries(tools).map(([id, [name]]) => [id, name]), events = ["ev", `${coin} events${ev.data ? ` (${hits.length})` : ""}`];
  const all = bot ? [["open", `Open trades${d ? ` (${rows.length})` : ""}`], ["why", "Why no trade"], ["hist", "History"], ["res", "Results"], ...mine, events, ["data", "Coin data"]] : [...mine, events], at = all.some(([id]) => id === tab) ? tab : all[0][0];
  return html`<section class="t-bottom"><${Tabs} label="Below the chart" value=${low ? null : at} onPick=${(t) => { setTab(t); setLow(false); }} options=${all}>
      <span class="t-side">${at === "why" ? html`<span class="mist">${book === "futures" ? (scan ? `scan of ${whenOf(scan.ts)}` : "") : "spot bot"}</span>` : bot && rows.length ? html`Open <b class=${tone(sum)}>${money(sum)} USDT</b>` : ""}<button title=${low ? "Show the tables" : "Hide the tables for a taller chart"} onClick=${() => setLow(!low)}>${low ? "Show ▴" : "Hide ▾"}</button></span></${Tabs}>
    <div class="t-rows">${tools[at] ? tools[at][1] : at === "open" ? need(() => html`<${OpenTrades} rows=${rows} pair=${pair} pick=${pick} />`) : at === "why" ? need(() => html`<${WhyNot} d=${d} book=${book} why=${why} pick=${pick} />`)
      : at === "hist" ? need(() => html`<${History} rows=${closed} pick=${pick} />`) : at === "res" ? need(() => html`<${Results} d=${d} before=${rules && rules.before} />`)
      : at === "ev" ? html`<${Events} ev=${ev} hits=${hits} coin=${coin} />` : html`<${CoinData} v=${v} />`}</div></section>`;
}

/* ---- the line at the bottom ---- */
export function Foot({ desk, ev, live }) {
  const d = desk.data, on = d && d.status.running && desk.state === "fresh", next = ev.data ? ev.data.upcoming.filter((u) => u.kind === "DELISTING_ANNOUNCED" && u.exchange && u.base) : [];
  const same = next.length ? next.filter((u) => u.exchange === next[0].exchange && u.t.slice(0, 10) === next[0].t.slice(0, 10)) : [], names = [...new Set(same.map((u) => u.base))];
  return html`<footer class="t-foot"><span><i class=${"led " + (on ? "green" : "amber")}></i> ${!d ? "Bot not answering" : on ? "Bot on" : "Bot off"}</span>
    ${same.length ? html`<button class="amber" title=${same[0].basis} onClick=${() => { location.hash = "#/events"; }}>${same[0].exchange[0].toUpperCase() + same[0].exchange.slice(1)} delists ${names.slice(0, 4).join(", ")}${names.length > 4 ? ` and ${names.length - 4} more` : ""} on ${whenOf(same[0].t)} UTC${same[0].validated ? "" : " (not validated)"}</button>` : html`<span class="mist">${ev.data ? "No delisting ahead in A015's calendar" : ev.state === "error" ? "Events not readable" : "Reading events"}</span>`}
    <span class="t-tick">${["BTC", "ETH"].map((c) => { const l = live && live.light && live.light[c + "/USDT"]; return l ? html`<span>${c} <b class=${tone(l.change_24h_pct)}>${fmtPrice(l.price)} ${fmtPct(l.change_24h_pct, 1)}</b></span>` : ""; })}</span></footer>`;
}
