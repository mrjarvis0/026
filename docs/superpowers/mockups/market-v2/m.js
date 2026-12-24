import { html, render } from "./vendor/htm-preact.js";
import { DotIcon, Mark026 } from "./lib/dots.js";

const which = location.hash.slice(1) || "a";
const live = which !== "b", wide = which === "c";
const N = D.now, O = D.old, T = D.T;
const tone = (n) => (n > 0 ? "buy" : n < 0 ? "sell" : "mist");
const sg = (n, d = 2) => (n > 0 ? "+" : "") + n.toFixed(d);
const px = (p) => p >= 1000 ? p.toLocaleString("en-US", { maximumFractionDigits: 1 }) : p >= 10 ? p.toFixed(2) : p >= 1 ? p.toFixed(3) : p.toPrecision(4);
const big = (n) => n >= 1e9 ? (n / 1e9).toFixed(2) + "B" : n >= 1e6 ? (n / 1e6).toFixed(1) + "M" : n >= 1e3 ? (n / 1e3).toFixed(1) + "K" : n.toFixed(1);
const clock = (ms) => new Date(ms).toISOString().slice(11, 19);
const k = live ? N.k : O.k, last = k[k.length - 1][3];
const chg = live ? Number(N.sol.priceChangePercent) : O.watch.find((w) => w[0] === "SOL")[2];
const sol = T.open.find((p) => p.symbol === "SOL/USDT");
const DESK = "desk";

const AppBar = () => html`<header class="bar"><${Mark026} pitch=${3.2} />
  <nav>${[["home", "Home"], ["market", "Market"], ["events", "Events"], ["journal", "Journal"], ["agents", "Agents"]].map(([i, n]) => html`<a class=${i === "market" ? "on" : ""}><${DotIcon} name=${i} size=${1.8} />${n}</a>`)}</nav>
  <div class="st amber"><${DotIcon} name="lock" size=${1.8} />Real orders locked</div></header>`;

const SymBar = () => { const hi = live ? Number(N.sol.highPrice) : O.hi, lo = live ? Number(N.sol.lowPrice) : O.lo, vol = live ? Number(N.sol.quoteVolume) : O.vol;
  const stat = (l, v, c) => html`<div class="sx"><span>${l}</span><b class=${c || ""}>${v}</b></div>`;
  return html`<div class="sym"><div class="pick">★ <b>SOL/USDT</b> <small>Perp</small> ▾</div>
    <div class=${"lp " + tone(chg)}><b>${px(last)}</b><span>${sg(chg)}%</span></div>
    ${stat("Mark", px(live ? Number(N.prem.markPrice) : O.mark))}${stat("Funding / 8h", (Number(live ? N.prem.lastFundingRate : O.funding) * 100).toFixed(4) + "%", "amber")}
    ${stat("24h High", px(hi))}${stat("24h Low", px(lo))}${stat("24h Volume", big(vol) + " USDT")}${stat("Open interest", big(live ? Number(N.oi.openInterest) : O.oi) + " SOL")}
    <div class="sx age"><span>Data</span><b class=${live ? "" : "amber"}>${live ? N.at + " UTC" : "22 Dec 16:15 UTC"}</b></div></div>`; };

const Watch = () => { const rows = live ? N.watch : O.watch;
  return html`<div class="watch"><div class="search">Search coin</div><div class="tabs sm"><a class="on">All</a><a>★ Mine</a><a>With events</a></div>
    <div class="wr th"><span>Coin</span><span class="r">Price</span><span class="r">24h</span></div>
    ${rows.slice(0, 16).map(([s, p, c]) => html`<div class=${"wr" + (s === "SOL" ? " on" : "")}><b>${s}${!live && T.open.some((x) => x.symbol === s + "/USDT") ? html`<i class="dot"></i>` : ""}</b><span class="r">${px(p)}</span><span class=${"r " + tone(c)}>${sg(c, 1)}%</span></div>`)}</div>`; };

const Chart = ({ w, h }) => { const lines = live ? [] : [["Stop", sol.stop_loss, "#ff5c5c"], ["Entry", sol.entry_price, "#f4f4f2"], ["Target", sol.take_profit, "#3ddc97"]];
  const hi = Math.max(...k.map((c) => c[1]), ...lines.map((l) => l[1])), lo = Math.min(...k.map((c) => c[2]), ...lines.map((l) => l[1])), sp = hi - lo, W = w - 62, VH = 62, PH = h - VH - 18, slot = W / k.length, y = (v) => 8 + (1 - (v - lo) / sp) * (PH - 14), vm = Math.max(...k.map((c) => c[4]));
  const at = live ? -1 : k.findIndex((c) => c[5] >= Date.parse(sol.opened_at) - 900000);
  return html`<svg width=${w} height=${h}>${[0, .2, .4, .6, .8, 1].map((f) => html`<line x1="0" x2=${W} y1=${y(lo + sp * f)} y2=${y(lo + sp * f)} class="gr" /><text x=${W + 6} y=${y(lo + sp * f) + 4} class="ax">${[last, ...lines.map((l) => l[1])].some((v) => Math.abs(y(v) - y(lo + sp * f)) < 14) ? "" : px(lo + sp * f)}</text>`)}
    ${k.map((c, i) => { const x = slot * i + slot / 2, up = c[3] >= c[0], col = up ? "#3ddc97" : "#ff5c5c"; return html`<line x1=${x} x2=${x} y1=${y(c[1])} y2=${y(c[2])} stroke=${col} /><rect x=${x - slot * .34} width=${slot * .68} y=${y(Math.max(c[0], c[3]))} height=${Math.max(1, Math.abs(y(c[0]) - y(c[3])))} fill=${col} />
      <rect x=${x - slot * .34} width=${slot * .68} y=${h - 16 - (c[4] / vm) * (VH - 6)} height=${(c[4] / vm) * (VH - 6)} fill=${col} opacity=".38" />`; })}
    ${[.0, .25, .5, .75].map((f) => { const i = Math.floor(k.length * f) + 4; return html`<text x=${slot * i} y=${h - 3} class="ax">${new Date(k[i][5]).toISOString().slice(8, 10)} Dec ${new Date(k[i][5]).toISOString().slice(11, 16)}</text>`; })}
    <line x1="0" x2=${W} y1=${y(last)} y2=${y(last)} stroke="#f4f4f2" stroke-dasharray="2 3" opacity=".7" /><rect x=${W + 2} y=${y(last) - 9} width="56" height="18" fill="#f4f4f2" rx="3" /><text x=${W + 6} y=${y(last) + 4} font-size="11.5" font-weight="600" fill="#000">${px(last)}</text>
    ${lines.map(([n, v, col]) => html`<line x1="0" x2=${W} y1=${y(v)} y2=${y(v)} stroke=${col} stroke-dasharray="6 4" /><text x="4" y=${y(v) - 4} font-size="11.5" font-weight="600" fill=${col} stroke="#000" stroke-width="3" paint-order="stroke">${n === "Entry" ? "Short entry, 3.63 SOL" : n}</text><rect x=${W + 2} y=${y(v) - 9} width="56" height="18" rx="3" fill="#000" stroke=${col} /><text x=${W + 6} y=${y(v) + 4} font-size="11.5" fill=${col}>${px(v)}</text>`)}
    ${at >= 0 ? html`<path d=${`M${slot * at + slot / 2},${y(k[at][1]) - 4} l-6,-10 h12 z`} fill="#ffb020" />` : ""}</svg>`; };

const ChartBox = ({ w }) => { const c = k[k.length - 1]; return html`<div class="chart"><div class="ctool"><span class="tf"><em class=${live ? "" : "on"}>15m</em><em class=${live ? "on" : ""}>1h</em><em>4h</em><em>1d</em></span>
  <span class="ind">Indicators ▾</span><span class="tg">FVG zones</span><span class="tg on">Volume</span><span class="tg on">My trades</span><span class="tg">Book walls</span></div>
  <div class="legend">SOL/USDT · ${live ? "1h" : "15m"} <span>O <b class=${tone(c[3] - c[0])}>${px(c[0])}</b> H <b class=${tone(c[3] - c[0])}>${px(c[1])}</b> L <b class=${tone(c[3] - c[0])}>${px(c[2])}</b> C <b class=${tone(c[3] - c[0])}>${px(c[3])}</b></span></div>
  <${Chart} w=${w - 12} h=${348} /></div>`; };

const Book = () => { if (!live) return html`<div class="book"><div class="tabs"><a>Order book</a><a class="on">Trades</a></div><div class="br th"><span>Price</span><span class="r">Size SOL</span><span class="r">Time</span></div>
    ${[...O.trades].reverse().slice(0, 19).map(([p, q, t, sellerHit]) => html`<div class="br"><span class=${sellerHit ? "sell" : "buy"}>${px(p)}</span><span class="r">${q.toFixed(2)}</span><span class="r mist">${clock(t)}</span></div>`)}</div>`;
  const side = (rows) => { let t = 0; return rows.slice(0, 8).map(([p, q]) => [Number(p), Number(q), (t += Number(q))]); };
  const a = side(N.book.asks), b = side(N.book.bids), mx = Math.max(a[a.length - 1][2], b[b.length - 1][2]), bp = (b[b.length - 1][2] / (a[a.length - 1][2] + b[b.length - 1][2])) * 100;
  const row = ([p, q, t], c) => html`<div class=${"br dp " + c} style=${`--w:${(t / mx) * 100}%`}><span class=${c === "a" ? "sell" : "buy"}>${p.toFixed(2)}</span><span class="r">${big(q)}</span><span class="r">${big(t)}</span></div>`;
  return html`<div class="book"><div class="tabs"><a class="on">Order book</a><a>Trades</a></div><div class="br th"><span>Price</span><span class="r">Size SOL</span><span class="r">Total</span></div>
    ${[...a].reverse().map((r) => row(r, "a"))}<div class=${"mid " + tone(chg)}>${px(last)} <small class="mist">spread ${(a[0][0] - b[0][0]).toFixed(2)}</small></div>${b.map((r) => row(r, "b"))}
    <div class="ratio"><span class="buy">B ${bp.toFixed(0)}%</span><i><u style=${`width:${bp}%`}></u></i><span class="sell">${(100 - bp).toFixed(0)}% S</span></div></div>`; };

const gate = (s) => { const p = T.px[s.symbol], strong = Math.abs(s.net) >= 2 && s.action !== "hold", cheap = p < 10;
  return { strong, cheap, why: !strong ? "Signal too weak (needs 2.0)" : !cheap ? "Coin costs more than your 10 USDT" : "Order 1 USDT, minimum is 5" }; };
const Ok = ({ ok }) => html`<span class=${ok ? "buy" : "sell"}><${DotIcon} name=${ok ? "check" : "cross"} size=${1.3} /></span>`;
const unreal = (p) => (p.side === "buy" ? 1 : -1) * (T.marks[p.symbol] - p.entry_price) * p.quantity;

const Bottom = () => html`<div class="bottom"><div class="tabs big"><a class=${live ? "" : "on"}>Open trades (${live ? 0 : 5})</a><a class=${live ? "on" : ""}>Why no trade (${live ? 8 : 0})</a><a>History</a><a>Results</a><a>SOL events</a>${live ? html`<span class="mist sm">bot's last scan 22 Dec 18:11 UTC</span>` : html`<span class="sm">Open profit <b class="buy">+${T.open.reduce((s, p) => s + unreal(p), 0).toFixed(2)} USDT</b></span>`}</div>
  ${live ? html`<div class="sg th"><span>Coin</span><span>Side</span><span>Strength</span><span>Strong</span><span>Price fits</span><span>Order size</span><span>Bot on</span><span>What stopped it</span></div>
    ${T.scan.top.slice(0, 6).map((s) => { const g = gate(s); return html`<div class="sg"><b>${s.symbol.split("/")[0]}</b><span class=${s.action === "buy" ? "buy" : "sell"}>${s.action === "buy" ? "Long" : "Short"}</span><span>${Math.abs(s.net).toFixed(1)}</span><${Ok} ok=${g.strong} /><${Ok} ok=${g.cheap} /><${Ok} ok=${false} /><${Ok} ok=${false} /><span class="amber">${g.why}</span></div>`; })}`
  : html`<div class="ot th"><span>Coin</span><span>Side</span><span class="r">Entry</span><span class="r">Now</span><span class="r">Stop</span><span class="r">Target</span><span class="r">Profit</span><span>Entered because</span></div>
    ${T.open.slice().sort((a) => (a.symbol === "SOL/USDT" ? -1 : 0)).map((p) => html`<div class=${"ot" + (p.symbol === "SOL/USDT" ? " on" : "")}><b>${p.symbol.split("/")[0]}</b><span class=${p.side === "buy" ? "buy" : "sell"}>${p.side === "buy" ? "Long" : "Short"}</span><span class="r">${px(p.entry_price)}</span><span class="r">${px(T.marks[p.symbol])}</span><span class="r sell">${px(p.stop_loss)}</span><span class="r buy">${px(p.take_profit)}</span><span class=${"r " + tone(unreal(p))}>${sg(unreal(p))}</span><span class="mist">${String(p.entry_factor).toUpperCase()} signal, ${p.entry_regime === "trend" ? "trending" : "choppy"} market</span></div>`)}`}</div>`;

const kv = (l, v, c) => html`<div class="kv"><span class="mist">${l}</span><b class=${c || ""}>${v}</b></div>`;
const Panel = () => html`<div class="panel"><div class="tabs"><a class="on">Paper bot</a><a>My trade</a></div>
  <div class="bstate"><b class=${live ? "amber" : "buy"}>${live ? "Bot is OFF" : "Bot is ON"}</b><span class="mist sm">paper money only</span></div>
  <div class="seg"><em>Spot</em><em class="on">Futures</em></div>
  <div class="go">${live ? html`<span class="btn pri">Start bot</span>` : html`<span class="btn">Stop new trades</span>`}<span class="btn red">Emergency</span></div>
  ${live ? html`${kv("Wallet", "10.00 USDT")}${kv("Per trade, max", "1.00 USDT")}${kv("Open trades", "0 / 5")}${kv("Lost today", "0.00 / 0.30")}
    <div class="warnb"><b>Futures cannot trade now.</b><br/>Order 1 USDT, minimum 5.<br/><span class="lnk">Change the rule ›</span></div>`
  : html`${kv("Open trades", "5 / 5")}<div class="sech">SOL short</div>${kv("If stop hits", sg(-(sol.stop_loss - sol.entry_price) * sol.quantity), "sell")}${kv("If target hits", sg((sol.entry_price - sol.take_profit) * sol.quantity), "buy")}${kv("Profit now", sg(unreal(sol)), tone(unreal(sol)))}
    <p class="mist sm">Past MACD entries: ${T.S.paper_futures.f_macd.n} trades, ${T.S.paper_futures.f_macd.won} won. Too few to judge.</p>`}
  <div class="sech">Result so far <small class="mist">before reset</small></div>${kv("Spot, 25 trades", sg(T.S.paper.pnl), "sell")}${kv("Futures, 63 trades", sg(T.S.paper_futures.pnl), "sell")}
  <div class="foot2"><span class="btn wide">Log my own trade</span><span class="mist sm">026 never places a real order.</span></div></div>`;

const Foot = () => html`<footer><span><i class=${"led " + (live ? "" : "g")}></i>${live ? "Bot off" : "Bot on"}</span><span class="amber">⚑ Bitget delists PNUT, NS, PLAI on 25 Dec (not validated)</span><span class="mist">Binance delisting: none new since 16 Dec</span>
  <span class="tick">${(live ? N.watch : O.watch).filter((w) => w[0] === "BTC" || w[0] === "ETH").map(([s, p, c]) => html`${s} <b class=${tone(c)}>${px(p)} ${sg(c, 1)}%</b>  `)}</span></footer>`;

const cw = 1366 - 196 - 262 - (wide ? 0 : 222);
render(html`<${AppBar} /><${SymBar} /><div class=${"grid" + (wide ? " wide" : "")}><${Watch} /><${ChartBox} w=${cw} />${wide ? "" : html`<${Book} />`}<${Panel} /><${Bottom} /></div><${Foot} />`, document.getElementById("root"));
