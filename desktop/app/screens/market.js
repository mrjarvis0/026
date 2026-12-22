import { html, useState, useEffect } from "../vendor/htm-preact.js";
import { DotIcon } from "../lib/dots.js";
import { ageText, feedState } from "../lib/age.js";
import { Loading, ErrorBox, view } from "../lib/states.js";
import { useSnapshot, useLive, useWidth } from "../lib/useData.js";
import { getPref, setPref } from "../lib/prefs.js";
import { layout } from "../lib/candles.js";
import { placeMarks, spread } from "../lib/marks.js";
import { coinList, coinView, fmtPrice, fmtUsd, fmtPct, TURB_LEVELS } from "../lib/market.js";

const TFS = [["15m", "15 m", "15 minute", 96, 0.25], ["1h", "1 h", "1 hour", 96, 1], ["4h", "4 h", "4 hour", 90, 4], ["1d", "1 d", "1 day", 90, 24]];
const NAMES = { BTC: "Bitcoin", ETH: "Ethereum|Ether", SOL: "Solana", XRP: "Ripple", DOGE: "Dogecoin", BNB: "Binance Coin", ADA: "Cardano", TRX: "Tron", AVAX: "Avalanche", LINK: "Chainlink" };
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const p2 = (n) => String(n).padStart(2, "0");
const utc = (ms, withTime = true) => { const d = new Date(ms); return `${p2(d.getUTCMonth() + 1)}-${p2(d.getUTCDate())}${withTime ? " " + p2(d.getUTCHours()) + ":" + p2(d.getUTCMinutes()) : ""}`; };
const whenOf = (iso) => { const d = new Date(iso); return `${d.getUTCDate()} ${MON[d.getUTCMonth()]} ${p2(d.getUTCHours())}:${p2(d.getUTCMinutes())} UTC`; };
const open = (source) => { if (window.api && window.api.reveal) window.api.reveal(source); };

// Candles for one coin and timeframe; asked again every 30 s. A coin or timeframe change drops the old picture at once.
function useKlines(sym, tf) {
  const [s, setS] = useState({ state: "loading" });
  useEffect(() => {
    let alive = true;
    setS({ state: "loading" });
    const load = async () => {
      try {
        const r = await window.api.klines(sym, tf);
        if (!alive) return;
        if (r.ok) setS({ state: r.data.stale ? "stale" : "fresh", ...r.data });
        else setS((p) => (p.candles ? { ...p, state: "stale", error: r.error } : { state: "error", error: r.error }));
      } catch (e) { if (alive) setS((p) => (p.candles ? { ...p, state: "stale", error: e.message } : { state: "error", error: e.message })); }
    };
    load();
    const id = setInterval(load, 30000);
    return () => { alive = false; clearInterval(id); };
  }, [sym, tf]);
  return s;
}

const TREND = { up: ["UP", "higher highs and higher lows", "buy"], down: ["DOWN", "lower highs and lower lows", "sell"], sideways: ["SIDEWAYS", "highs and lows disagree", "mist"] };

// A009's gaps, swings, breakouts and fib lines, drawn behind (zones) and over (lines, letters) the candles.
function zonesOf(m, L, right) {
  return m.zones.map((z) => html`<rect x=${L.bars[z.at].x} y=${L.y(z.top)} width=${Math.max(0, right - L.bars[z.at].x)} height=${Math.max(2, L.y(z.bottom) - L.y(z.top))} class=${"gap " + (z.dir > 0 ? "up" : "down")}>
    <title>${z.dir > 0 ? "Gap left by a move up" : "Gap left by a move down"}: ${fmtPrice(z.bottom)} to ${fmtPrice(z.top)}, ${z.state}</title></rect>`);
}
function linesOf(m, L, right) {
  return html`${m.breakouts.map((b) => html`<g><line x1=${L.bars[b.from].x} x2=${L.bars[b.to].x} y1=${L.y(b.level)} y2=${L.y(b.level)} class="bo" /><text x=${L.bars[b.to].x + 2} y=${L.y(b.level) + (b.dir > 0 ? -3 : 11)} class="sw bold">BO</text></g>`)}
    ${m.swings.map((s) => html`<text x=${L.bars[s.at].x} y=${L.y(s.price) + (s.kind === "H" ? -5 : 13)} text-anchor="middle" class="sw">${s.label}</text>`)}
    ${m.fib ? [m.fib.r50, m.fib.r618].map((p) => html`<line x1=${L.bars[m.fib.at].x} x2=${right} y1=${L.y(p)} y2=${L.y(p)} class="fibline" />`) : ""}`;
}
function labelsOf(m, L, live) {
  const out = [];
  if (m) {
    for (const z of m.zones) out.push({ y: (L.y(z.top) + L.y(z.bottom)) / 2, cls: z.dir > 0 ? "buy" : "sell", text: `${z.dir > 0 ? "▲" : "▼"} ${fmtPrice(z.bottom)}-${fmtPrice(z.top)} ${z.state}` });
    if (m.fib) for (const [p, name] of [[m.fib.r50, "fib 50"], [m.fib.r618, "fib 61.8"]]) out.push({ y: L.y(p), cls: "amb", text: `${name} ${fmtPrice(p)}` });
  }
  if (live != null && L.inRange(live)) out.push({ y: L.y(live), live: true, text: fmtPrice(live) });
  return spread(out, 14);
}

function Chart({ k, v, tf, m }) {
  const [ref, w] = useWidth();
  const H = m ? 420 : 340, VOL = 64, AX = 18, PADR = m ? 160 : 78, L = layout(k.candles, { w, h: H, volH: VOL, padL: 64, padR: PADR, padT: 10 }), right = w - PADR;
  const labelEvery = Math.max(1, Math.round(k.candles.length / 5));
  const live = v.price;
  return html`<div ref=${ref} class="chartwrap"><svg width=${w} height=${H + AX} role="img" aria-label=${v.sym + " candles"}>
    ${L.ticks.map((t) => html`<g><line x1="64" x2=${right} y1=${t.y} y2=${t.y} class="grid" /><text x="58" y=${t.y + 4} text-anchor="end" class="axis">${fmtPrice(t.price)}</text></g>`)}
    ${m ? zonesOf(m, L, right) : ""}
    ${L.bars.map((b) => html`<g><line x1=${b.x} x2=${b.x} y1=${b.wickTop} y2=${b.wickBot} class=${b.up ? "cu" : "cd"} /><rect x=${b.x - b.w / 2} y=${b.bodyTop} width=${b.w} height=${b.bodyH} class=${b.up ? "fu" : "fd"} />
      <rect x=${b.x - b.w / 2} y=${b.volTop} width=${b.w} height=${b.volH} class=${b.up ? "vu" : "vd"} /></g>`)}
    ${m ? linesOf(m, L, right) : ""}
    ${v.depth.filter((d) => L.inRange(d.price)).map((d) => html`<line x1="64" x2=${right} y1=${L.y(d.price)} y2=${L.y(d.price)} class=${"rest " + d.side}><title>${d.side === "ask" ? "Resting sell orders" : "Resting buy orders"} ${fmtUsd(d.usd)} at ${fmtPrice(d.price)}</title></line>`)}
    ${live != null && L.inRange(live) ? html`<line x1="64" x2=${right} y1=${L.y(live)} y2=${L.y(live)} class="now" />` : ""}
    ${labelsOf(m, L, live).map((l) => (l.live ? html`<g><rect x=${right + 2} y=${l.at - 10} width="74" height="20" rx="4" class="nowbox" /><text x=${right + 39} y=${l.at + 4} text-anchor="middle" class="nowtxt">${l.text}</text></g>`
      : html`<text x=${right + 4} y=${l.at + 4} class=${"mk " + l.cls}>${l.text}</text>`))}
    ${k.candles.map((c, i) => (i % labelEvery === 0 ? html`<text x=${L.bars[i].x} y=${H + 13} text-anchor="middle" class="axis">${utc(c[0], tf !== "1d")}</text>` : ""))}
  </svg></div>`;
}

// What was measured for this timeframe, said next to the marks so a zone is not read as a signal.
const signed = (x) => (x > 0 ? "+" : "") + x.toFixed(2);
function Measured({ e, tfName }) {
  if (!e || !e.gap) return html`<p class="amber small">No test results are saved for this timeframe, so treat the marks as unproven.</p>`;
  const g = e.gap, t = e.trade;
  return html`<p class="amber small">Tested on 14 coins over 2 years, ${tfName} candles: price came back to a gap within 10 candles ${g.touch10.real}% of the time, and to a fake zone with no gap ${g.touch10.fake}%. After touching it, ${g.bounce.real}% turned away (fake ${g.bounce.fake}%).${t ? ` Trading every gap (entry at the gap, stop beyond it, target 2R) averaged ${signed(t.net_real)} R a trade after fees, ${signed(t.gross_real)} R before them.` : ""} The marks are a map, not a signal.</p>`;
}

function Candles({ v, tf, tfRow, on, toggle }) {
  const k = useKlines(v.sym, tf), now = Date.now();
  const snap = useSnapshot("marks", 60000, { symbol: v.sym, tf });
  const m = on && k.candles ? placeMarks(snap.data, k.candles, v.sym, tf) : null;
  if (k.state === "loading") return html`<${Loading} />`;
  if (k.state === "error") return html`<${ErrorBox} what=${"No candles for " + v.sym + "."} source="Binance public klines (data-api.binance.vision), no saved copy" next=${k.error + ". It tries again every 30 s."} />`;
  const last = k.candles[k.candles.length - 1][0];
  const depth = v.depth.filter((d) => d.price > 0);
  const fmt = (side) => depth.filter((d) => d.side === side).map((d) => `${fmtPrice(d.price)} ${fmtUsd(d.usd)}`).join(", ");
  return html`${k.state === "stale" ? html`<div class="stale amber">Candles are a saved copy from ${ageText(now - k.fetchedAt)} ago (${k.error}).</div>` : ""}
    <p class="mist small cap">${v.sym}, ${tfRow[2]} candles, last ${k.candles.length}; the newest opened ${utc(last)} UTC and is still forming.</p>
    <p class="small cap"><button class=${"fchip" + (on ? " on" : "")} aria-pressed=${on} onClick=${toggle} title="Fair value gaps, trend, breakouts and Fibonacci">FVG</button>
      ${!on ? "" : m ? html` <b class=${TREND[m.trend][2]}>Trend ${TREND[m.trend][0]}</b> <span class="mist">${TREND[m.trend][1]} · ${m.zones.length} gaps still open · ${m.filled} filled, hidden · BO means a candle closed beyond a swing</span>`
        : snap.error ? html` <span class="amber">Marks unavailable: ${snap.error}</span>` : html` <span class="mist">Marking the chart…</span>`}</p>
    <${Chart} k=${k} v=${v} tf=${tf} m=${m} />
    ${m ? html`<${Measured} e=${m.evidence} tfName=${tfRow[2]} />` : ""}
    ${depth.length ? html`<p class="mist small">Dashed lines: the biggest resting orders now. ${fmt("ask") ? "Asks " + fmt("ask") + ". " : ""}${fmt("bid") ? "Bids " + fmt("bid") + "." : ""}</p><p class="amber small">They can be cancelled at any moment, so they are not support or resistance.</p>`
      : html`<p class="mist small">No resting-order lines: they exist only for coins A005 streams in full.</p>`}`;
}

// Findings about this coin, read from the Events data (same numbers, same maturity), matched on the ticker or the coin's name.
const mentions = (row, base) => new RegExp(`\\b(${base}${NAMES[base] ? "|" + NAMES[base] : ""})\\b`, base.length < 3 ? "" : "i").test(row.title);
function Agents({ base }) {
  const snap = useSnapshot("events", 30000, { windowH: 168, includeUs: false });
  const state = snap.state === "loading-more" ? "fresh" : snap.state;
  const d = snap.data;
  const body = view(state, {
    loading: html`<${Loading} />`,
    error: html`<div class="slot err">Could not read the agents' findings (${snap.error}).</div>`,
    fresh: d && rows(d), stale: d && rows(d),
  });
  function rows(data) {
    const hits = [...data.validated, ...data.unvalidated].filter((r) => mentions(r, base)).sort((a, b) => b.t.localeCompare(a.t)).slice(0, 6);
    const read = Object.entries(data.coverage).filter(([, c]) => c.ok).map(([a]) => a).join(", ");
    if (!hits.length) return html`<div class="slot">No agent record mentions ${base} in the last 7 days. Read: ${read || "nothing"}.</div>`;
    return hits.map((r) => html`<button class="erow m" onClick=${() => open(r.source)} title=${"Show the source in Explorer: " + r.source}><span class="achip">${r.agent}</span>
      <span class="emain"><b>${r.title}</b><span class="mist">${whenOf(r.t)} · ${r.basis}</span></span><span class=${"chip " + (r.validated ? "buy" : "amber")}>${r.validated ? "validated" : "unvalidated"}</span></button>`);
  }
  return html`<section><h2 class="sech">What the agents say about ${base}</h2>${body}</section>`;
}

function Book({ v }) {
  if (!v.full) return html`<div class="slot dash"><b class="mist">Order book, spot</b><p class="mist">Starts when A005 streams this coin in full.</p></div>`;
  const row = (r, side) => html`<div class=${"brow " + side}><span>${fmtPrice(r.p)}</span><span class="bq" style=${`--w:${(r.share * 100).toFixed(1)}%`}>${r.q.toFixed(r.q >= 100 ? 1 : 4)}</span></div>`;
  const im = v.imbalance;
  const f = (x) => (x == null ? "n/a" : (x > 0 ? "+" : "") + x.toFixed(2));
  return html`<div><div class="rhead"><h2 class="sech">Order book, spot</h2><span class="chip">spread ${v.spreadBps == null ? "n/a" : v.spreadBps.toFixed(2)} bps</span></div>
    <div class="book">${[...v.asks].reverse().map((r) => row(r, "ask"))}<hr />${v.bids.map((r) => row(r, "bid"))}</div>
    <p class="mist small">Size in ${v.base}. Top 10 levels, bids minus asks over both (-1 to 1): spot ${f(im.spot)}, futures ${f(im.futures)}.</p></div>`;
}

const Futures = ({ v }) => html`<div><h2 class="sech">Futures, ${v.base}USDT</h2>${v.futures ? html`<div class="ftable">${v.futures.map(([k, x]) => html`<div class="frow"><span class="mist">${k}</span><b>${x}</b></div>`)}</div>
  ${v.liqLowerBound ? html`<p class="mist small">Liquidations are a lower bound: only what the feed saw in the last 300 s.</p>` : ""}` : html`<div class="slot dash mist">No perpetual contract for this coin in the feed.</div>`}</div>`;

function Flow({ v }) {
  if (!v.flow) return html`<div class="slot dash"><b class="mist">Flow</b><p class="mist">Starts when A005 streams this coin in full.</p></div>`;
  const f = v.flow, big = (t, side) => (t ? `${side} ${fmtUsd(t.usd)} at ${fmtPrice(t.price)}` : `no ${side} that size`);
  return html`<div><h2 class="sech">Flow, last ${f.observedS} s</h2>
    <p><b>Taker buys, last 10 s: ${f.takerBuyPct == null ? "n/a" : f.takerBuyPct + "%"}</b></p>
    <p class="mist small">Net taker flow: 1 min ${fmtUsd(f.net1m)}${f.net5m != null ? ", 5 min " + fmtUsd(f.net5m) : ""}. Largest: ${big(f.bigBuy, "buy")}, ${big(f.bigSell, "sell")}.</p></div>`;
}

function Turbulence({ v }) {
  if (!v.turb) return html`<div class="slot dash"><b class="mist">Turbulence meter</b><p class="mist">Starts when A005 streams this coin in full.</p></div>`;
  const t = v.turb;
  return html`<div><div class="rhead"><h2 class="sech">Turbulence meter</h2><span class="mist small">size of move, never a direction</span></div>
    <div class="meter" role="img" aria-label=${"turbulence " + t.level}>${TURB_LEVELS.map((l, i) => html`<i class=${i === t.index ? "on" : ""}></i>`)}</div>
    <div class="mlabels mist">${TURB_LEVELS.map((l, i) => html`<span class=${i === t.index ? "now" : ""}>${l}</span>`)}</div>
    <p class="amber small"><${DotIcon} name="hour" size=${1.5} color="var(--amb)" /> ${t.index < 0 ? "Level " + t.level + " is not on the scale this screen knows." : `24 h range ${t.range24h.toFixed(1)}%.`}${t.followedPct != null ? ` A ${t.movePct}% move came within ${t.aheadH} h in ${t.followedPct}% of hours at this level, and in ${t.anyHourPct}% of all hours.` : " Too few days at this level to give a frequency."}</p></div>`;
}

function Header({ v, tf, setTf }) {
  const up = v.changePct != null && v.changePct >= 0;
  return html`<div class="mhead"><h1>${v.sym}</h1><span class="price">${fmtPrice(v.price)}</span>
    <div class=${"chg " + (v.changePct == null ? "mist" : up ? "buy" : "sell")}><b>${v.changePct == null ? "n/a" : fmtPct(v.changePct) + " in 24 h"}</b><span class="mist small">${v.low != null ? `range ${fmtPrice(v.low)} to ${fmtPrice(v.high)}` : ""}</span></div>
    <div><div class="mist small">Spot volume 24 h</div><b class="big2">${fmtUsd(v.volumeUsd)}</b></div>
    <div><div class="mist small">Spread</div><b class="big2">${v.spreadBps == null ? "n/a" : v.spreadBps.toFixed(2) + " bps"}</b></div>
    <div class="seg tfseg" role="group" aria-label="Timeframe">${TFS.map(([id, t]) => html`<button class=${tf === id ? "on" : ""} aria-pressed=${tf === id} onClick=${() => setTf(id)}>${t}</button>`)}</div></div>`;
}

function Loaded({ live, init, feedAt }) {
  const coins = coinList(live), shown = coins.slice(0, 14), rest = coins.slice(14);
  const [sym, setSym] = useState(coins.includes(init.sym) ? init.sym : coins[0]);
  const [tf, setTfS] = useState(init.tf);
  const [marksOn, setMarksOn] = useState(init.marks);
  const toggleMarks = () => { setMarksOn(!marksOn); setPref("market.marks", !marksOn); };
  const [note, setNote] = useState(null);
  const chipSyms = rest.includes(sym) ? [...shown, sym] : shown;
  const v = coinView(live, sym);
  const pick = async (s) => {
    setSym(s); setPref("market.coin", s); setNote(null);
    const cv = coinView(live, s);
    if (cv && !cv.full && window.api && window.api.selectCoin) { const r = await window.api.selectCoin(s); setNote(r.ok ? r.note : r.note || "could not ask A005"); }
  };
  const setTf = (t) => { setTfS(t); setPref("market.tf", t); };
  const fs = feedState(feedAt);
  if (!v) return html`<div class="slot">No coin in the feed.</div>`;
  const tfRow = TFS.find((t) => t[0] === tf) || TFS[1];
  return html`<div class="mcoins"><div class="chips" role="group" aria-label="Coin">${chipSyms.map((s) => html`<button class=${"fchip" + (s === sym ? " on" : "")} aria-pressed=${s === sym} onClick=${() => pick(s)}>${s.split("/")[0]}</button>`)}
        ${rest.length ? html`<select class="fchip more" aria-label="More coins" value="" onChange=${(e) => e.target.value && pick(e.target.value)}><option value="">More coins (${rest.length})</option>${rest.map((s) => html`<option value=${s}>${s.split("/")[0]}</option>`)}</select>` : ""}</div>
      <div class=${"newest " + (fs.kind === "live" ? "mist" : "amber")}>${fs.kind === "live" ? "Snapshot " + whenOf(feedAt) + ", " + ageText(fs.ageMs) + " old" : html`<${DotIcon} name="hour" size=${1.6} color="var(--amb)" /> Snapshot ${feedAt ? whenOf(feedAt) : "unknown"}, ${fs.text}`}</div></div>
    ${note ? html`<p class="amber small">${v.base}: ${note}.</p>` : v.full ? "" : html`<p class="amber small">${v.base} has light data only (price, change, volume, futures basics). Full data starts in about a minute after you pick it.</p>`}
    <${Header} v=${v} tf=${tf} setTf=${setTf} />
    <div class="esplit mk"><div class="emain-col"><${Candles} v=${v} tf=${tf} tfRow=${tfRow} on=${marksOn} toggle=${toggleMarks} /><${Agents} base=${v.base} />
      <div class="slot dash"><b class="mist">Order blocks and liquidity levels</b><p class="mist">Not built. The gaps, swings and breakouts on the chart come from A009; no order block is drawn.</p></div></div>
      <aside class="eside"><${Book} v=${v} /><${Futures} v=${v} /><${Flow} v=${v} /><${Turbulence} v=${v} /></aside></div>`;
}

export function MarketScreen() {
  const [init, setInit] = useState(null);
  useEffect(() => { Promise.all([getPref("market.coin", "ETH/USDT"), getPref("market.tf", "1h"), getPref("market.marks", true)]).then(([sym, tf, marks]) => setInit({ sym, tf, marks })); }, []);
  const feed = useLive();
  let body;
  if (!init || feed.state === "loading") body = html`<${Loading} />`;
  else if (feed.state === "error") body = html`<${ErrorBox} what="Could not read the market feed." source="data/market/live.json (A005)" next=${(feed.error || "") + " It tries again every 2 s."} />`;
  else body = html`<${Loaded} live=${feed.data} init=${init} feedAt=${feed.data.as_of} />`;
  return html`<main class="screen market">${body}</main>`;
}
