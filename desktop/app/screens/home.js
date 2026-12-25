import { html, useState, useEffect } from "../vendor/htm-preact.js";
import { DotIcon } from "../lib/dots.js";
import { ageText, ago, feedState } from "../lib/age.js";
import { Loading, ErrorBox } from "../lib/states.js";
import { useSnapshot, useLive, useWidth } from "../lib/useData.js";
import { homeView, flowView } from "../lib/home.js";
import { fmtPrice, fmtUsd, fmtPct } from "../lib/market.js";
import { getPref, setPref } from "../lib/prefs.js";

const WINDOWS = [["1h", "1h", "1 hour"], ["4h", "4h", "4 hours"], ["24h", "24h", "24 hours"], ["7d", "7d", "7 days"]];
const KINDS = [["pressure", "Pressure"], ["whales", "Whales"], ["both", "Both"]];
const sgn = (n, d = 1) => (n > 0 ? "+" : "") + n.toFixed(d);
const sUsd = (n) => (n > 0 ? "+" : n < 0 ? "-" : "") + fmtUsd(Math.abs(n));
const tone = (n) => (n > 0 ? "buy" : n < 0 ? "sell" : "mist");
const col = (n) => (n > 0 ? "var(--buy)" : n < 0 ? "var(--sell)" : "var(--mist)");
const clock = (iso) => { const d = new Date(iso); return `${String(d.getUTCHours()).padStart(2, "0")}:${String(d.getUTCMinutes()).padStart(2, "0")} UTC`; };
const NB = ({ children }) => html`<span class="amber"><b>Not built:</b> ${children}</span>`;
const Waiting = ({ what, why }) => html`<span class="amber"><b>${what}</b> ${why}</span>`;

function Stat({ label, big, sub, cls, subCls, side }) {
  return html`<div class="stat"><div class="mist">${label}</div><div class="bigrow"><div class=${"big " + (cls || "")}>${big}</div>${side || ""}</div><div class=${subCls || "mist"}>${sub}</div></div>`;
}

function Controls({ win, setWin, kind, setKind }) {
  return html`<div class="hctl"><div class="seg" role="group" aria-label="Time window">${WINDOWS.map(([id, t]) => html`<button class=${win === id ? "on" : ""} aria-pressed=${win === id} onClick=${() => setWin(id)}>${t}</button>`)}</div>
    <div class="seg" role="group" aria-label="Data kind">${KINDS.map(([id, t]) => html`<button class=${kind === id ? "on" : ""} aria-pressed=${kind === id} onClick=${() => setKind(id)}>${t}</button>`)}</div></div>`;
}

function Strip({ v, fv, fs, kind, win, loading }) {
  const f = fv.flow, w = f && f.win, top = fv.top, b = v.breadth, label = WINDOWS.find((x) => x[0] === win)[2];
  const age = f ? ageText(f.ageMs) + " ago" : "";
  const cell1 = kind === "whales"
    ? html`<${Stat} label=${"Whale flow onto exchanges, last " + label} big="n/a" cls="mist" sub=${html`<${Waiting} what="A001:" why="no flow recorded in this window; see the box below." />`} />`
    : w ? html`<${Stat} label=${"Net money into the top 200 coins, last " + label} big=${sUsd(w.net)} cls=${tone(w.net)}
        side=${html`<div class="cnt"><span class="buy">${w.coinsBought} coins bought</span><span class="sell">${w.coinsSold} sold</span></div>`}
        sub=${`Binance spot taker flow, data to ${clock(f.windowEnd)}. A009, ${age}`} subCls=${f.stale ? "amber" : "mist"} />`
    : html`<${Stat} label=${"Net money into the top 200 coins, last " + label} big=${loading ? "..." : "n/a"} cls="mist" sub=${loading ? "reading" : html`<${Waiting} what="Not read:" why=${fv.flowError || "no data for this window."} />`} />`;
  const pres = v.pressure[0];
  const cell2 = kind === "whales" ? html`<${Stat} label="Pressure on Binance" big="hidden" cls="mist" sub="Whales only: switch to Pressure or Both." />`
    : w && w.buyShare != null ? html`<${Stat} label="Pressure on Binance" big=${`Buyers ${(w.buyShare * 100).toFixed(0)}%`} sub=${`of taker volume over ${label}, measured from trades. A009, ${age}`} subCls=${f.stale ? "amber" : "mist"} />`
    : pres ? html`<${Stat} label="Pressure on Binance" big=${pres.pct + "% buyers"} sub=${`${pres.base} taker volume, last 10 s (A005, ${fs.kind === "live" ? ageText(fs.ageMs) + " ago" : fs.text}); the 200-coin number is not available`} />`
    : html`<${Stat} label="Pressure on Binance" big="n/a" cls="mist" sub="no taker data" />`;
  const cell3 = top ? html`<${Stat} label="Top traders on Binance" big=${top.longPct == null ? "n/a" : top.longPct.toFixed(0) + "% long"} cls=${top.longPct == null ? "mist" : "amber"} sub=${top.longPct == null ? `only ${top.coins} coins answered` : "proxy for smart money, not validated"} subCls="amber" />`
    : html`<${Stat} label="Top traders on Binance" big="n/a" cls="mist" sub=${html`<${Waiting} what="Not read:" why="the top-trader feed has no file yet." />`} />`;
  const cell4 = html`<${Stat} label="Market breadth, last 24 h" big=${b ? `${b.beating} of ${b.priced}` : "n/a"} sub=${b ? `coins beat BTC. Median coin ${fmtPct(b.medianPct)}, BTC ${fmtPct(b.btcPct)}. A005` : "no overview in the feed"} />`;
  return html`<div class="strip4">${cell1}${cell2}${cell3}${cell4}</div>`;
}

function Box({ title, children, dash }) {
  return html`<div class=${"cbox" + (dash ? " dash" : "")}><div class="mist">${title}</div>${children}</div>`;
}

function Context({ snap, fv, v, kind, now }) {
  const d = snap.data, wait = snap.state === "loading" ? html`<${Loading} />` : null, pegs = d && d.pegs, wh = d && d.whales, sup = fv.supply;
  const pegLine = pegs && pegs.ok ? pegs.assets.filter((a) => ["USDT", "USDC"].includes(a.asset)).map((a) => `${a.asset} ${a.price.toFixed(4)} (${sgn(a.bps)} bps)`).join(", ") : "";
  return html`<div class="ctx">
    <${Box} title="Stablecoin supply">${wait || (sup ? html`<b class=${tone(sup.change24hUsd)}>${sUsd(sup.change24hUsd)} in 24 h</b>
      <div class="mist small">Supply ${fmtUsd(sup.totalUsd)}. A mint is not a purchase.</div><div class=${"small " + (sup.stale ? "amber" : "mist")}>A003 · ${ageText(sup.ageMs)} old${pegLine ? " · pegs " + pegLine : ""}</div>`
      : html`<b>Supply: not read</b><div class="amber small">${d && d.stablecoin ? d.stablecoin.error : "no data"}</div>${pegLine ? html`<div class="mist small">Pegs only: ${pegLine}</div>` : ""}`)}</${Box}>
    ${kind === "pressure" ? "" : html`<${Box} title="Whale exchange flow">${wait || (wh && wh.ok ? html`${wh.last24h ? html`<b>${Math.abs(wh.last24h.netOutflowEth).toFixed(0)} ETH net ${wh.last24h.netOutflowEth >= 0 ? "left" : "entered"} exchanges</b>` : html`<b>No flow recorded in the last 24 h</b>`}
      <div class=${"small " + (wh.newest && now - Date.parse(wh.newest) > 864e5 ? "amber" : "mist")}>A001 · newest record ${wh.newest ? ago(wh.newest, now) : "none"} · not validated</div>
      <div class="mist small">Incomplete: only captured blocks, so totals are floors.</div>` : html`<div class="amber small">A001 could not be read: ${wh ? wh.error : snap.error}</div>`)}</${Box}>`}
    <${Box} title="Top traders on Binance">${fv.top && fv.top.longPct != null ? html`<b class="amber">${fv.top.longPct.toFixed(0)}% long</b><div class="mist small">Mean of the top 20 coins, last hour. Proxy: Binance picks the accounts, nobody can check it.</div><div class=${"small " + (fv.top.stale ? "amber" : "mist")}>A009 · ${ageText(fv.top.ageMs)} old · never validated</div>`
      : html`<b>Not read</b><div class="amber small">${d && d.topTraders && !d.topTraders.ok ? d.topTraders.error : "too few coins answered"}</div>`}</${Box}>
    <${Box} title="Leverage">${v.leverage.length ? html`${v.leverage.map((l) => html`<div><b class="inl">${l.base}</b> open interest ${fmtUsd(l.oiUsd)}, funding ${sgn(l.funding * 100, 4)}%</div>`)}<div class="mist small">${v.crowded.length ? `Unusual for the coin itself: ${v.crowded.slice(0, 4).map((r) => `${r.base} ${r.name.toLowerCase()} ${r.value} (${r.state})`).join("; ")}${v.crowded.length > 4 ? ` and ${v.crowded.length - 4} more` : ""}.` : "No coin of the Top 50 is far from its own usual, or not measured yet."}</div><div class="mist small">A005, against each coin's own past. Not a direction.</div>` : html`<div class="mist small">No coin with open interest in the feed.</div>`}</${Box}>
  </div>`;
}

// Top 200 -> bought / sold -> tiers. Boxes are drawn from the numbers; the small dots travel only on lines that carry a measured flow.
function FlowChart({ fv, win }) {
  const f = fv.flow, w = f.win, tiers = [["top20", "Top 20"], ["r21_100", "Rank 21 to 100"], ["r101_200", "Rank 101 to 200"]];
  const path = (x1, y1, x2, y2) => `M${x1},${y1} C${(x1 + x2) / 2},${y1} ${(x1 + x2) / 2},${y2} ${x2},${y2}`;
  const lines = [["buy", path(190, 170, 300, 92)], ["sell", path(190, 170, 300, 248)], ...tiers.flatMap((_, i) => [["buy", path(450, 92, 540, 25 + 54 * i)], ["sell", path(450, 248, 540, 207 + 54 * i)]])];
  const tier = (side, name, label, i) => {
    const t = w.tiers[name], y = (side === "buy" ? 2 : 184) + 54 * i, val = side === "buy" ? t.bought : t.sold, n = side === "buy" ? t.coinsBought : t.coinsSold, names = fv.tierCoins[name][side === "buy" ? "bought" : "sold"];
    return html`<g><rect x="540" y=${y} width="220" height="46" rx="7" class="cb" /><text x="552" y=${y + 19} class="t14 b">${label}</text><text x="748" y=${y + 19} text-anchor="end" class=${"t14 b " + (side === "buy" ? "buy" : "sell")}>${sUsd(val)}</text>
      <text x="552" y=${y + 37} class="t12 mist">${`${n} coin${n === 1 ? "" : "s"}${names.length ? " · " + names.join(", ") : ""}`.slice(0, 30)}</text></g>`;
  };
  return html`<svg viewBox="0 0 760 340" class="flowsvg" role="img" aria-label="Where the money moves">
    ${lines.map(([s, d]) => html`<path d=${d} class=${"fl " + s} />`)}
    ${lines.map(([s, d], i) => html`<circle r="2.6" class=${"fdot " + s} style=${`offset-path:path('${d}');animation-delay:${(i % 5) * 0.3}s`} />`)}
    <rect x="0" y="115" width="190" height="110" rx="8" class="cb big" /><text x="14" y="140" class="t14 mist">Top 200 coins</text><text x="14" y="182" class=${"t34 " + tone(w.net)}>${sUsd(w.net)}</text>
    <text x="14" y="204" class="t12 mist">net taker dollars, ${win}</text><text x="14" y="219" class="t12 mist">Binance spot · to ${clock(f.windowEnd)}</text>
    <rect x="300" y="50" width="150" height="84" rx="8" class="cb bought" /><text x="314" y="75" class="t14 buy">Bought</text><text x="314" y="105" class="t26 buy">${sUsd(w.bought)}</text><text x="314" y="124" class="t12 mist">${w.coinsBought} coins</text>
    <rect x="300" y="206" width="150" height="84" rx="8" class="cb sold" /><text x="314" y="231" class="t14 sell">Sold</text><text x="314" y="261" class="t26 sell">${sUsd(w.sold)}</text><text x="314" y="280" class="t12 mist">${w.coinsSold} coins</text>
    ${tiers.map(([n, l], i) => tier("buy", n, l, i))}${tiers.map(([n, l], i) => tier("sell", n, l, i))}
  </svg>`;
}

function Ladder({ fv, win }) {
  const [ref, w] = useWidth(), rows = fv.ladder, src = fv.flow.source;
  if (!rows.length) return html`<div class="slot">No top-20 coin has a number for this window.</div>`;
  const H = 262, mid = 116, half = 80, pad = 6, slot = (w - pad * 2) / rows.length, max = Math.max(...rows.map((r) => Math.abs(r.net)), 1);
  const m = (n) => (n >= 0 ? "+" : "-") + (Math.abs(n) / 1e6 >= 10 ? Math.round(Math.abs(n) / 1e6) : (Math.abs(n) / 1e6).toFixed(1));
  return html`<div ref=${ref} class="chartwrap"><svg width=${w} height=${H} role="img" aria-label="Top 20 net taker flow"><line x1="0" x2=${w} y1=${mid} y2=${mid} class="base" />
    ${rows.map((r, i) => { const x = pad + slot * i + slot / 2, h = (Math.abs(r.net) / max) * half, up = r.net >= 0, bw = Math.min(26, slot * 0.6);
      return html`<g><rect x=${x - bw / 2} y=${up ? mid - h : mid} width=${bw} height=${Math.max(1, h)} class=${up ? "fu" : "fd"} /><text x=${x} y=${up ? mid - h - 5 : mid + h + 13} text-anchor="middle" class="t12 mist">${m(r.net)}</text>
        <text x=${x} y="232" text-anchor="middle" class=${"t13 b"}>${r.symbol}${r.thin ? "*" : ""}</text>${r.topLong == null ? "" : html`<circle cx=${x} cy="248" r="4" class=${r.topLong > 50 ? "dotf" : "dote"}><title>${"Top traders " + r.topLong.toFixed(0) + "% long (proxy)"}</title></circle>`}</g>`; })}</svg></div>
    <p class="mist small">${win} taker flow in $M. Dot under a coin: filled when top traders lean long, hollow when short (proxy, not validated). ${rows.some((r) => r.thin) ? "* Under $100M traded in 24 h: the buy and sell ratio is noise." : ""}${src.rank === "volume" ? " Ranked by volume because the market-cap list did not answer." : ` Market-cap rank: CoinGecko (${src.mcRanked} of ${src.universe} coins; the rest are placed after them by volume).`}</p>`;
}

const Spark = ({ pts, side }) => {
  if (!pts || pts.length < 2) return html`<span class="mist small">no history</span>`;
  const lo = Math.min(...pts), hi = Math.max(...pts), span = hi - lo || 1, d = pts.map((p, i) => `${(i / (pts.length - 1)) * 200},${26 - ((p - lo) / span) * 24}`).join(" ");
  return html`<svg width="200" height="28" class="spark"><polyline points=${d} fill="none" stroke=${side === "buy" ? "var(--buy)" : "var(--sell)"} stroke-width="1.5" /></svg>`;
};
const Bar = ({ pct, color }) => html`<span class="pbar"><i style=${`width:${Math.max(0, Math.min(100, pct))}%;background:${color}`}></i></span>`;

function Top3({ list, side, title }) {
  return html`<h2 class="sech"><${DotIcon} name=${side === "buy" ? "up" : "down"} size=${1.8} color=${col(side === "buy" ? 1 : -1)} /> ${title} <span class="mist small">Sorted by net taker dollars</span></h2>
    ${list.length ? list.map((c, i) => html`<div class="t3"><span class="mist n">${i + 1}</span><b class="sym">${c.symbol}</b><${Spark} pts=${c.spark} side=${side} /><span class=${"net " + tone(c.net)}>${sUsd(c.net)}</span>
      <div class="t3b"><span class="mist">Pressure</span><${Bar} pct=${(c.buyShare ?? 0.5) * 100} color=${col(side === "buy" ? 1 : -1)} /><span>${c.buyShare == null ? "n/a" : (c.buyShare * 100).toFixed(0) + "% buying"}</span>
        <span class="mist">Top traders</span>${c.topLong == null ? html`<span class="mist">no perpetual</span>` : html`<${Bar} pct=${c.topLong} color="var(--amb)" /><span class="amber">${c.topLong.toFixed(0)}% long</span>`}</div></div>`)
      : html`<div class="slot">No coin ${side === "buy" ? "net bought" : "net sold"} in this window.</div>`}`;
}

const Movers = ({ title, list, side }) => html`<h3 class="h3">${title}</h3>${list.map((m) => html`<div class="mv"><b>${m.base}</b><span class="mist">${fmtPrice(m.price)}</span><span class=${side === "up" ? "buy" : "sell"}>${fmtPct(m.pct, 1)}</span></div>`)}`;

export function HomeScreen() {
  const live = useLive();
  const snap = useSnapshot("home", 60000);
  const [prefs, setPrefs] = useState(null);
  useEffect(() => { Promise.all([getPref("home.window", "24h"), getPref("home.kind", "both")]).then(([win, kind]) => setPrefs({ win, kind })); }, []);
  if (live.state === "loading" || !prefs) return html`<main class="screen home"><${Loading} /></main>`;
  if (live.state === "error") return html`<main class="screen home"><${ErrorBox} what="Could not read the market feed." source="data/market/live.json (A005)" next=${(live.error || "") + " It tries again every 2 s."} /></main>`;
  return html`<${HomeBody} live=${live.data} snap=${snap} init=${prefs} />`;
}

function HomeBody({ live, snap, init }) {
  const [win, setWinS] = useState(WINDOWS.some((w) => w[0] === init.win) ? init.win : "24h"), [kind, setKindS] = useState(KINDS.some((k) => k[0] === init.kind) ? init.kind : "both");
  const setWin = (x) => { setWinS(x); setPref("home.window", x); }, setKind = (x) => { setKindS(x); setPref("home.kind", x); };
  const v = homeView(live), now = Date.now(), fs = feedState(live.as_of, now), loading = snap.state === "loading";
  const fv = flowView(snap.data, win, now);
  const showFlow = kind !== "whales";
  const why = loading ? html`<${Loading} />` : html`<div class="slot dash"><${Waiting} what="Not read:" why=${(fv.flowError || "the flow collector has no numbers for this window") + ". A009 runs every 30 minutes; the first run takes about 90 seconds."} /></div>`;
  return html`<main class="screen home">
    <${Strip} v=${v} fv=${fv} fs=${fs} kind=${kind} win=${win} loading=${loading} />
    <${Controls} win=${win} setWin=${setWin} kind=${kind} setKind=${setKind} />
    <div class="esplit"><div class="emain-col">
      <h2 class="sech">Where the money moves <span class="mist">Left to right: what is measured beside the market, the top 200 total, bought or sold, then by market-cap tier.</span></h2>
      <div class="flowgrid"><div><div class="mist small colh">Measured separately</div><${Context} snap=${snap} fv=${fv} v=${v} kind=${kind} now=${now} /></div>
        <div>${!showFlow ? html`<div class="slot dash"><span class="mist">Whales only. Switch to Pressure or Both to see the Binance taker flow.</span></div>` : fv.flow ? html`${fv.flow.stale ? html`<p class="amber small">Collector stopped: data is ${ageText(fv.flow.ageMs)} old.</p>` : ""}<${FlowChart} fv=${fv} win=${win} />` : why}</div></div>
      <p class="mist small">Context is shown beside the flow and never merged into it: no data says which source bought which coin. Taker flow is partly caused by the price move itself.${fv.flow && fv.flow.source.rank === "market_cap" ? " Market-cap tiers use CoinGecko's ranking." : ""}</p>
      <h2 class="sech">${fv.flow && fv.flow.source.rank === "volume" ? "Top 20 by 24 h volume" : "Top 20 by market cap"} <span class="mist">Above the line is net buying, below is net selling.</span></h2>
      ${!showFlow ? html`<div class="slot dash"><span class="mist">Whales only.</span></div>` : fv.flow ? html`<${Ladder} fv=${fv} win=${win} />` : why}</div>
      <aside class="eside">${!showFlow ? html`<div class="slot dash"><span class="mist">Top 3 buying and selling need the Binance flow: switch to Pressure or Both.</span></div>` : fv.flow ? html`<${Top3} list=${fv.buying} side="buy" title="Top 3 buying" /><${Top3} list=${fv.selling} side="sell" title="Top 3 selling" />
        <p class="amber small">Top-trader numbers are amber: a Binance proxy with no measured error rate yet. The pressure bar is the coin's buyers' share of taker volume over 24 h.</p>` : html`<h2 class="sech">Top 3 buying and selling</h2>${why}`}
        <h2 class="sech">24 h movers <span class="mist">A005's 50 coins by volume. Price change, not buying.</span></h2>
        ${v.gainers.length ? html`<${Movers} title="Biggest risers" list=${v.gainers} side="up" /><${Movers} title="Biggest fallers" list=${v.losers} side="down" />` : html`<div class="slot">No 24 h changes in the feed.</div>`}</aside></div>
  </main>`;
}
