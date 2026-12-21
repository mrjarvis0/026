import { html } from "../vendor/htm-preact.js";
import { DotIcon } from "../lib/dots.js";
import { ageText, ago, feedState } from "../lib/age.js";
import { Loading, ErrorBox } from "../lib/states.js";
import { useSnapshot, useLive } from "../lib/useData.js";
import { homeView } from "../lib/home.js";
import { fmtPrice, fmtUsd, fmtPct } from "../lib/market.js";

const sgn = (n, d = 1) => (n > 0 ? "+" : "") + n.toFixed(d);
const NB = ({ children }) => html`<span class="amber"><b>Not built:</b> ${children}</span>`;

function Stat({ label, big, sub, cls, subCls }) {
  return html`<div class="stat"><div class="mist">${label}</div><div class=${"big " + (cls || "")}>${big}</div><div class=${subCls || "mist"}>${sub}</div></div>`;
}

function Strip({ v, feedAt, fs }) {
  const b = v.breadth, p = v.pressure[0], age = fs.kind === "live" ? ageText(fs.ageMs) + " ago" : fs.text;
  return html`<div class="strip4">
    <${Stat} label="Net money into the top 200 coins, last 24 h" big="n/a" cls="mist" sub=${html`<${NB}>the top-200 flow collector does not exist yet.</${NB}>`} />
    <${Stat} label="Pressure on Binance" big=${p ? p.pct + "% buyers" : "n/a"} sub=${p ? `${p.base} share of taker volume, last 10 s${v.pressure[1] ? "; " + v.pressure[1].base + " " + v.pressure[1].pct + "%" : ""}. A005, ${age}` : "no coin is streamed in full right now"} subCls=${fs.kind === "live" ? "mist" : "amber"} />
    <${Stat} label="Market breadth, last 24 h" big=${b ? `${b.beating} of ${b.priced}` : "n/a"} sub=${b ? `coins beat BTC. Median coin ${fmtPct(b.medianPct)}, BTC ${fmtPct(b.btcPct)}. A005` : "no overview in the feed"} />
    <${Stat} label="Top traders on Binance" big="n/a" cls="mist" sub=${html`<${NB}>no feed reads their long and short share yet.</${NB}>`} />
  </div>`;
}

function Box({ title, children, tone }) {
  return html`<div class=${"cbox" + (tone === "dash" ? " dash" : "")}><div class="mist">${title}</div>${children}</div>`;
}

function Context({ snap, v, now }) {
  const d = snap.data, wait = snap.state === "loading" ? html`<${Loading} />` : null;
  const pegs = d && d.pegs, wh = d && d.whales;
  return html`<div class="ctx">
    <${Box} title="Stablecoin supply">${wait || (pegs && pegs.ok ? html`<b>Supply: not measured</b>
      <div class="mist small">A003 holds peg prices only: ${pegs.assets.filter((a) => ["USDT", "USDC"].includes(a.asset)).map((a) => `${a.asset} ${a.price.toFixed(4)} (${sgn(a.bps)} bps)`).join(", ") || "none"}</div>
      <div class=${"small " + (now - Date.parse(pegs.newest) > 864e5 ? "amber" : "mist")}>A003 · ${ago(pegs.newest, now)}</div>` : html`<div class="amber small">A003 could not be read: ${pegs ? pegs.error : snap.error}</div>`)}</${Box}>
    <${Box} title="Whale exchange flow">${wait || (wh && wh.ok ? html`${wh.last24h ? html`<b>${Math.abs(wh.last24h.netOutflowEth).toFixed(0)} ETH net ${wh.last24h.netOutflowEth >= 0 ? "left" : "entered"} exchanges</b>` : html`<b>No flow recorded in the last 24 h</b>`}
      <div class=${"small " + (wh.newest && now - Date.parse(wh.newest) > 864e5 ? "amber" : "mist")}>A001 · newest record ${wh.newest ? ago(wh.newest, now) : "none"} · not validated</div>
      <div class="mist small">Incomplete: only captured blocks, so totals are floors.</div>` : html`<div class="amber small">A001 could not be read: ${wh ? wh.error : snap.error}</div>`)}</${Box}>
    <${Box} title="Top traders on Binance" tone="dash"><${NB}>no feed yet.</${NB}><div class="mist small">Proxy for smart money, never validated.</div></${Box}>
    <${Box} title="Leverage">${v.leverage.length ? html`${v.leverage.map((l) => html`<div><b>${l.base}</b> open interest ${fmtUsd(l.oiUsd)}, funding ${sgn(l.funding * 100, 4)}%</div>`)}<div class="mist small">A005, level only: its change over time is not stored yet.</div>`
      : html`<div class="mist small">No coin with open interest in the feed.</div>`}</${Box}>
  </div>`;
}

const Movers = ({ title, list, side }) => html`<h3 class="h3">${title}</h3>${list.map((m) => html`<div class="mv"><b>${m.base}</b><span class="mist">${fmtPrice(m.price)}</span><span class=${side === "up" ? "buy" : "sell"}>${fmtPct(m.pct, 1)}</span></div>`)}`;

export function HomeScreen() {
  const live = useLive();
  const snap = useSnapshot("home", 60000);
  if (live.state === "loading") return html`<main class="screen home"><${Loading} /></main>`;
  if (live.state === "error") return html`<main class="screen home"><${ErrorBox} what="Could not read the market feed." source="data/market/live.json (A005)" next=${(live.error || "") + " It tries again every 2 s."} /></main>`;
  const v = homeView(live.data), now = Date.now(), fs = feedState(live.data.as_of, now);
  return html`<main class="screen home">
    <${Strip} v=${v} feedAt=${live.data.as_of} fs=${fs} />
    <p class="mist small hint">The 1 h to 7 d chips and the Pressure | Whales | Both switch come back when the flow collector exists.</p>
    <div class="esplit"><div class="emain-col">
      <h2 class="sech">Where the money moves <span class="mist">Left to right: what is measured beside the market, the top 200 total, bought or sold, then by market-cap tier.</span></h2>
      <div class="flowgrid"><div><div class="mist small colh">Measured separately</div><${Context} snap=${snap} v=${v} now=${now} /></div>
        <div class="slot dash bigslot"><b class="mist">Top 200 coins: net taker dollars, bought and sold, by market-cap tier</b>
          <p class="mist">This is the picture the screen is built around: one total, how much of it was buying and selling, then top 20, rank 21 to 100 and rank 101 to 200.</p>
          <p class="amber"><b>Not built:</b> nothing reads taker buy volume for 200 coins yet (A009 flow view, plan Task 11b). No number is shown rather than a made-up one.</p></div></div>
      <p class="mist small">Context is shown beside the flow and never merged into it: no data says which source bought which coin.</p>
      <h2 class="sech">Top 20 by market cap <span class="mist">Above the line is net buying, below is net selling.</span></h2>
      <div class="slot dash"><span class="amber"><b>Not built:</b></span> <span class="mist">needs the same collector, plus a market-cap ranking Binance does not provide.</span></div></div>
      <aside class="eside"><h2 class="sech"><${DotIcon} name="up" size=${1.8} color="var(--buy)" /> Top 3 buying and selling</h2>
        <div class="slot dash"><span class="amber"><b>Not built:</b></span> <span class="mist">sorted by net taker dollars, which needs the flow collector.</span></div>
        <h2 class="sech">24 h movers <span class="mist">A005's 50 coins by volume. Price change, not buying.</span></h2>
        ${v.gainers.length ? html`<${Movers} title="Biggest risers" list=${v.gainers} side="up" /><${Movers} title="Biggest fallers" list=${v.losers} side="down" />` : html`<div class="slot">No 24 h changes in the feed.</div>`}
        <p class="mist small">Prices and changes are Binance spot, read from A005's feed.</p></aside></div>
  </main>`;
}
