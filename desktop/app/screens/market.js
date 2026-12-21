import { html, useState, useEffect, useRef } from "../vendor/htm-preact.js";
import { DotIcon } from "../lib/dots.js";
import { ageText, feedState } from "../lib/age.js";
import { Loading, ErrorBox, view } from "../lib/states.js";
import { useSnapshot } from "../lib/useData.js";
import { getPref, setPref } from "../lib/prefs.js";
import { layout } from "../lib/candles.js";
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

function useWidth() {
  const ref = useRef(null);
  const [w, setW] = useState(900);
  useEffect(() => {
    if (!ref.current || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(320, Math.floor(e.contentRect.width))));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);
  return [ref, w];
}

function Chart({ k, v, tf }) {
  const [ref, w] = useWidth();
  const H = 340, VOL = 64, AX = 18, L = layout(k.candles, { w, h: H, volH: VOL, padL: 64, padR: 78, padT: 10 });
  const labelEvery = Math.max(1, Math.round(k.candles.length / 5));
  const live = v.price;
  return html`<div ref=${ref} class="chartwrap"><svg width=${w} height=${H + AX} role="img" aria-label=${v.sym + " candles"}>
    ${L.ticks.map((t) => html`<g><line x1="64" x2=${w - 78} y1=${t.y} y2=${t.y} class="grid" /><text x="58" y=${t.y + 4} text-anchor="end" class="axis">${fmtPrice(t.price)}</text></g>`)}
    ${L.bars.map((b) => html`<g><line x1=${b.x} x2=${b.x} y1=${b.wickTop} y2=${b.wickBot} class=${b.up ? "cu" : "cd"} /><rect x=${b.x - b.w / 2} y=${b.bodyTop} width=${b.w} height=${b.bodyH} class=${b.up ? "fu" : "fd"} />
      <rect x=${b.x - b.w / 2} y=${b.volTop} width=${b.w} height=${b.volH} class=${b.up ? "vu" : "vd"} /></g>`)}
    ${v.depth.filter((d) => L.inRange(d.price)).map((d) => html`<line x1="64" x2=${w - 78} y1=${L.y(d.price)} y2=${L.y(d.price)} class=${"rest " + d.side}><title>${d.side === "ask" ? "Resting sell orders" : "Resting buy orders"} ${fmtUsd(d.usd)} at ${fmtPrice(d.price)}</title></line>`)}
    ${live != null && L.inRange(live) ? html`<g><line x1="64" x2=${w - 78} y1=${L.y(live)} y2=${L.y(live)} class="now" /><rect x=${w - 76} y=${L.y(live) - 10} width="74" height="20" rx="4" class="nowbox" /><text x=${w - 39} y=${L.y(live) + 4} text-anchor="middle" class="nowtxt">${fmtPrice(live)}</text></g>` : ""}
    ${k.candles.map((c, i) => (i % labelEvery === 0 ? html`<text x=${L.bars[i].x} y=${H + 13} text-anchor="middle" class="axis">${utc(c[0], tf !== "1d")}</text>` : ""))}
  </svg></div>`;
}

function Candles({ v, tf, tfRow }) {
  const k = useKlines(v.sym, tf), now = Date.now();
  if (k.state === "loading") return html`<${Loading} />`;
  if (k.state === "error") return html`<${ErrorBox} what=${"No candles for " + v.sym + "."} source="Binance public klines (data-api.binance.vision), no saved copy" next=${k.error + ". It tries again every 30 s."} />`;
  const last = k.candles[k.candles.length - 1][0];
  const depth = v.depth.filter((d) => d.price > 0);
  const fmt = (side) => depth.filter((d) => d.side === side).map((d) => `${fmtPrice(d.price)} ${fmtUsd(d.usd)}`).join(", ");
  return html`${k.state === "stale" ? html`<div class="stale amber">Candles are a saved copy from ${ageText(now - k.fetchedAt)} ago (${k.error}).</div>` : ""}
    <p class="mist small cap">${v.sym}, ${tfRow[2]} candles, last ${k.candles.length}; the newest opened ${utc(last)} UTC and is still forming.</p>
    <${Chart} k=${k} v=${v} tf=${tf} />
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
    <div class="esplit mk"><div class="emain-col"><${Candles} v=${v} tf=${tf} tfRow=${tfRow} /><${Agents} base=${v.base} />
      <div class="slot dash"><b class="mist">Order blocks and liquidity levels</b><p class="mist">A009 is not built. Its plan would draw the origin zone and the next levels on this chart.</p><p class="amber">Until then no zone is drawn. Nothing is guessed.</p></div></div>
      <aside class="eside"><${Book} v=${v} /><${Futures} v=${v} /><${Flow} v=${v} /><${Turbulence} v=${v} /></aside></div>`;
}

export function MarketScreen() {
  const [init, setInit] = useState(null);
  const [feed, setFeed] = useState({ state: "loading" });
  useEffect(() => { Promise.all([getPref("market.coin", "ETH/USDT"), getPref("market.tf", "1h")]).then(([sym, tf]) => setInit({ sym, tf })); }, []);
  useEffect(() => {
    let alive = true;
    const tick = async () => { try { const r = await window.api.get("feed"); if (alive) setFeed(r.data ? { state: "ok", data: r.data } : { state: "error", error: r.error }); } catch (e) { if (alive) setFeed((p) => (p.data ? p : { state: "error", error: e.message })); } };
    tick(); const id = setInterval(tick, 2000);
    return () => { alive = false; clearInterval(id); };
  }, []);
  let body;
  if (!init || feed.state === "loading") body = html`<${Loading} />`;
  else if (feed.state === "error") body = html`<${ErrorBox} what="Could not read the market feed." source="data/market/live.json (A005)" next=${(feed.error || "") + " It tries again every 2 s."} />`;
  else body = html`<${Loaded} live=${feed.data} init=${init} feedAt=${feed.data.as_of} />`;
  return html`<main class="screen market">${body}</main>`;
}
