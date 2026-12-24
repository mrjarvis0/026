import { html, render } from "./vendor/htm-preact.js";
import { DotIcon, Mark026, Wave } from "./lib/dots.js";

const which = location.hash.slice(1) || "a";
const S = D.S, spot = S.paper, fut = S.paper_futures;
const tone = (n) => (n > 0 ? "buy" : n < 0 ? "sell" : "mist");
const usd = (n) => (n > 0 ? "+" : n < 0 ? "-" : "") + Math.abs(n).toFixed(2);
const price = (p) => p >= 1000 ? p.toLocaleString("en-US", { maximumFractionDigits: 0 }) : p >= 10 ? p.toFixed(2) : p >= 1 ? p.toFixed(3) : p.toPrecision(4);
const coin = (s) => s.split("/")[0];
const hm = (iso) => iso.slice(11, 16);
const ICON = { desk: ["#########", "#.......#", "#.#...#.#", "#.##.##.#", "#.#.#.#.#", "#.......#", "#########", "...###...", ".#######."] };
const NavIcon = ({ n }) => n === "desk" ? html`<svg width="18" height="18" viewBox="0 0 9 9" fill="currentColor">${ICON.desk.flatMap((r, y) => [...r].map((c, x) => c === "#" ? html`<circle cx=${x + .5} cy=${y + .5} r=".4" />` : null))}</svg>` : html`<${DotIcon} name=${n} size=${2} />`;

const Bar = ({ note }) => html`<header class="bar"><${Mark026} pitch=${3.6} />
  <nav>${[["home", "Home"], ["market", "Market"], ["events", "Events"], ["desk", "Desk"], ["journal", "Journal"], ["agents", "Agents"]].map(([i, n]) => html`<a class=${i === "desk" ? "on" : ""}><${NavIcon} n=${i} />${n}</a>`)}</nav>
  <div class="st"><${Wave} kind="stale" /><span class="amber">${note}</span></div>
  <div class="st amber"><${DotIcon} name="lock" size=${2} />Real orders locked</div></header>`;

const Ok = ({ ok, text }) => html`<span class=${"chk " + (ok ? "buy" : "sell")}><${DotIcon} name=${ok ? "check" : "cross"} size=${1.5} />${text || ""}</span>`;
const Prog = ({ n }) => html`<span class="prog">${Array.from({ length: 30 }, (_, i) => html`<i class=${i < n ? "on" : ""}></i>`)}</span>`;
const Meter = ({ label, v, max, unit }) => html`<div class="meter"><span class="mist">${label}</span><b>${v} <small>/ ${max}${unit || ""}</small></b><div><i style=${`width:${Math.min(100, (parseFloat(v) / parseFloat(max)) * 100)}%`}></i></div></div>`;

// ---------- A: desk control ----------
const gate = (s) => { const p = D.px[s.symbol]; const strong = Math.abs(s.net) >= 2 && s.action !== "hold"; const cheap = p < 10;
  return { p, strong, cheap, why: !strong ? "Signal too weak (needs 2.0)" : !cheap ? `Coin price ${price(p)} is above your 10 USDT` : "Order 1.00 USDT, exchange needs 5.00" }; };
const A = () => html`<${Bar} note="last scan 22 Dec 18:11 UTC" />
  <div class="state"><div><div class="big amber">Desk is OFF</div><span class="mist">Bot is stopped. No new trades until you start it.</span></div>
    <div class="wallets"><span class="mist">Paper wallet</span><b>Spot 10.00</b><b>Futures 10.00 <small class="mist">USDT</small></b></div>
    <${Meter} label="Lost today" v="0.00" max="0.30" unit=" (3%)" /><${Meter} label="Open trades" v="0" max="5" /><${Meter} label="Per trade, max" v="0.00" max="1.00" unit=" USDT" />
    <div class="btns"><span class="btn pri">Start paper desk</span><span class="btn red">Emergency stop</span></div></div>
  <div class="warn"><${DotIcon} name="cross" size=${2} /><div><b>Futures cannot trade at all right now.</b> Binance wants at least 5 USDT per order; your rule (10% of 10 USDT) allows 1. Pick one:</div>
    <span class="btn sm">5x leverage</span><span class="btn sm">More paper money</span><span class="btn sm">Turn futures off</span></div>
  <div class="split"><div class="left"><h2>Why no trade? <span class="mist">Every signal from the last scan, and what stopped it</span></h2>
    <div class="sig th"><span>Coin</span><span>Side</span><span>Strength</span><span>Strong enough</span><span>Price fits wallet</span><span>Order big enough</span><span>Desk on</span><span>Result</span></div>
    ${D.scan.top.map((s) => { const g = gate(s); return html`<div class="sig"><b>${coin(s.symbol)}</b><span class=${s.action === "buy" ? "buy" : s.action === "sell" ? "sell" : "mist"}>${s.action === "buy" ? "Long" : s.action === "sell" ? "Short" : "Hold"}</span><span>${Math.abs(s.net).toFixed(1)}</span>
      <${Ok} ok=${g.strong} /><${Ok} ok=${g.cheap} /><${Ok} ok=${false} /><${Ok} ok=${false} /><span class="amber">${g.why}</span></div>`; })}
    <h2 class="gap">Open trades <span class="mist">entry, stop, target and live profit show here</span></h2>
    <div class="empty">Nothing is open. When the desk trades, each row shows: coin, long or short, entry, now, stop, target, profit, and why the bot entered.</div></div>
  <aside><h2>Is it earning? <span class="mist">after fees · before the 22 Dec reset</span></h2>
    <div class="sc"><div class="scr"><b>Spot vote bot</b><span class="sell">${usd(spot.pnl)}</span></div><div class="mist sm">${spot.n} trades, ${spot.won} won, ${spot.mean.toFixed(2)}% each</div><${Prog} n=${spot.n} /><div class="amber sm">Too few to judge, leaning to a loss</div></div>
    <div class="sc"><div class="scr"><b>Futures vote bot</b><span class="sell">${usd(fut.pnl)}</span></div><div class="mist sm">${fut.n} trades, ${fut.won} won, ${usd(fut.mean)}% each</div><${Prog} n=${30} /><div class="amber sm">No edge: average trade is about zero</div>
      <div class="sm">Stops ${fut.stop_loss[0]}× <span class="sell">${usd(fut.stop_loss[1])}</span> · Targets ${fut.take_profit[0]}× <span class="buy">${usd(fut.take_profit[1])}</span></div></div>
    <div class="sc"><div class="scr"><b>Trend filter (BTC, ETH, SOL)</b><span class="mist">0 trades</span></div><div class="mist sm">16 days in cash. Just holding BTC since 7 Dec: <span class="sell">-3.0%</span></div></div>
    <div class="sc dash"><div class="scr"><b>Delisting short · Arbitrage</b><span class="mist">not built</span></div><div class="mist sm">Alerts and gaps are recorded; no bot trades them yet.</div></div></aside></div>`;

// ---------- B: trade room ----------
const open = D.open;
const unreal = (p) => (p.side === "buy" ? 1 : -1) * (D.marks[p.symbol] - p.entry_price) * p.quantity;
const Chart = ({ w, h }) => { const k = D.sol, p = open.find((x) => x.symbol === "SOL/USDT"), lv = [["Stop", p.stop_loss, "#ff5c5c"], ["Entry", p.entry_price, "#f4f4f2"], ["Target", p.take_profit, "#3ddc97"]];
  const hi = Math.max(...k.map((c) => c[1]), p.stop_loss), lo = Math.min(...k.map((c) => c[2]), p.take_profit), sp = hi - lo, W = w - 100, slot = W / k.length, y = (v) => 8 + (1 - (v - lo) / sp) * (h - 16);
  const at = k.findIndex((c) => c[4] >= Date.parse(p.opened_at) - 900000);
  return html`<svg width=${w} height=${h}>${[0, .25, .5, .75, 1].map((f) => html`<line x1="0" x2=${W} y1=${y(lo + sp * f)} y2=${y(lo + sp * f)} stroke="rgba(255,255,255,.06)" />`)}
    ${k.map((c, i) => { const x = slot * i + slot / 2, up = c[3] >= c[0], col = up ? "#3ddc97" : "#ff5c5c"; return html`<line x1=${x} x2=${x} y1=${y(c[1])} y2=${y(c[2])} stroke=${col} /><rect x=${x - slot * .32} width=${slot * .64} y=${y(Math.max(c[0], c[3]))} height=${Math.max(1, Math.abs(y(c[0]) - y(c[3])))} fill=${col} />`; })}
    ${lv.map(([n, v, col]) => html`<line x1="0" x2=${W} y1=${y(v)} y2=${y(v)} stroke=${col} stroke-dasharray="5 4" /><rect x=${W + 4} y=${y(v) - 10} width="94" height="20" rx="4" fill="#111" stroke=${col} /><text x=${W + 10} y=${y(v) + 4} fill=${col} font-size="12">${n} ${price(v)}</text>`)}
    ${at >= 0 ? html`<path d=${`M${slot * at + slot / 2},${y(p.entry_price) - 22} l-7,-11 h14 z`} fill="#ffb020" /><text x=${slot * at + slot / 2 - 40} y=${y(p.entry_price) - 40} fill="#ffb020" font-size="12">Short opened ${hm(p.opened_at)}</text>` : ""}</svg>`; };
const B = () => { const p = open.find((x) => x.symbol === "SOL/USDT"), u = unreal(p), tot = open.reduce((a, x) => a + unreal(x), 0);
  const loss = -(p.stop_loss - p.entry_price) * p.quantity, gain = (p.entry_price - p.take_profit) * p.quantity;
  return html`<${Bar} note="picture uses 22 Dec 16:15 UTC, before the reset" />
  <div class="tline"><span><i>Open trades</i> <b>${open.length} / 5</b></span><span><i>Open profit now</i> <b class=${tone(tot)}>${usd(tot)} USDT</b></span><span><i>Closed today</i> <b>${D.today}</b></span><span><i>Desk</i> <b class="buy">ON</b></span><span class="btn sm">Stop new trades</span><span class="btn sm red">Emergency stop</span></div>
  <div class="bgrid"><div class="list"><h2>Open trades</h2>${open.map((x) => { const v = unreal(x); return html`<div class=${"pos" + (x.symbol === "SOL/USDT" ? " on" : "")}><b>${coin(x.symbol)}</b><span class=${x.side === "buy" ? "buy" : "sell"}>${x.side === "buy" ? "Long" : "Short"}</span><span class=${"r " + tone(v)}>${usd(v)}</span><span class="mist sm">${price(x.entry_price)} → ${price(D.marks[x.symbol])}</span></div>`; })}</div>
    <div class="mid"><div class="ph"><h1>SOL / USDT</h1><span class="pbig">${price(D.marks["SOL/USDT"])}</span><span class="sell">Short</span><b class=${tone(u)}>${usd(u)}</b><span class="mist sm tf">15 min candles</span></div><${Chart} w=${760} h=${330} />
      <h2 class="gap">Last closed</h2>${D.closed.slice(0, 5).map((t) => html`<div class="cl"><span class="mist">${hm(t.closed_at)}</span><b>${coin(t.symbol)}</b><span class=${t.side === "buy" ? "buy" : "sell"}>${t.side === "buy" ? "Long" : "Short"}</span><span class="mist">${WHY[t.exit_reason] || t.exit_reason}</span><span class=${"r " + tone(t.pnl)}>${usd(t.pnl)}</span></div>`)}</div>
    <aside><h2>This trade</h2>
      ${[["Entry", price(p.entry_price)], ["Stop", price(p.stop_loss)], ["Target", price(p.take_profit)]].map(([k, v]) => html`<div class="kv"><span class="mist">${k}</span><b>${v}</b></div>`)}
      <div class="rr"><div><span class="mist">If stop hits</span><b class="sell">${usd(loss)}</b></div><div><span class="mist">If target hits</span><b class="buy">${usd(gain)}</b></div></div>
      <h3>Why the bot entered</h3><p>MACD turned down on the 15 min chart while the market was choppy.</p>
      <h3>What past trades like this did</h3><p class="sm">MACD entries: ${fut.f_macd.n} trades, ${fut.f_macd.won} won, <span class="sell">${fut.f_macd.mean.toFixed(1)}%</span> each.<br/>RSI entries: ${fut.f_rsi.n} trades, ${fut.f_rsi.won} won, <span class="buy">+${fut.f_rsi.mean.toFixed(1)}%</span> each.</p>
      <p class="amber sm">Too few trades to call either one.</p></aside></div>`; };

// ---------- C: scoreboard ----------
const WHY = { stop_loss: "hit stop", take_profit: "hit target", app_closed: "app was closed", signal_sell: "signal turned", signal_flip: "signal turned" };
const Curve = ({ w, h }) => { const line = (mode) => { let t = 0; return [0, ...D.allclosed.filter((x) => x.mode === mode).sort((a, b) => a.closed_at.localeCompare(b.closed_at)).map((x) => (t += x.pnl))]; };
  const a = line("paper"), b = line("paper_futures"), N = Math.max(a.length, b.length) - 1, lo = Math.min(0, ...a, ...b), hi = Math.max(0, ...a, ...b), x = (i) => 36 + (i / N) * (w - 130), y = (v) => 10 + (1 - (v - lo) / (hi - lo || 1)) * (h - 34);
  return html`<svg width=${w} height=${h}>${[hi, 0, lo].map((v) => html`<line x1="36" x2=${w - 90} y1=${y(v)} y2=${y(v)} stroke=${v ? "rgba(255,255,255,.07)" : "rgba(255,255,255,.35)"} stroke-dasharray=${v ? "" : "4 4"} /><text x="0" y=${y(v) + 4} fill="#8a8d93" font-size="11">${usd(v)}</text>`)}
    ${[[a, "#8ab4ff", "Spot"], [b, "#ffb020", "Futures"]].map(([p, c, n]) => html`<polyline fill="none" stroke=${c} stroke-width="1.8" points=${p.map((v, i) => `${x(i)},${y(v)}`).join(" ")} /><text x=${x(p.length - 1) + 6} y=${y(p[p.length - 1]) + (n === "Spot" ? -10 : 4)} fill=${c} font-size="12">${n} ${usd(p[p.length - 1])}</text>`)}
    <text x="36" y=${h - 6} fill="#8a8d93" font-size="11">trade 1</text><text x=${w - 90} y=${h - 6} fill="#8a8d93" font-size="11" text-anchor="end">trade ${N}</text></svg>`; };
const card = (name, state, sc, body) => html`<div class=${"sc card" + (state === "not built" ? " dash" : "")}><div class="scr"><b>${name}</b><span class=${"chip " + sc}>${state}</span></div>${body}</div>`;
const C = () => { const losers = D.closed.filter((t) => t.pnl < 0).slice(0, 6);
  return html`<${Bar} note="results before the 22 Dec reset" />
  <div class="cards">${card("Spot vote bot", "paper · stopped", "amber", html`<div class=${"big " + tone(spot.pnl)}>${usd(spot.pnl)}</div><div class="mist sm">${spot.n} trades · ${spot.won} won · ${spot.mean.toFixed(2)}% each</div><${Prog} n=${spot.n} /><div class="amber sm">Problem: stops cost ${usd(spot.stop_loss[1])}, targets made ${usd(spot.take_profit[1])}</div>`)}
    ${card("Futures vote bot", "cannot trade", "sell", html`<div class=${"big " + tone(fut.pnl)}>${usd(fut.pnl)}</div><div class="mist sm">${fut.n} trades · ${fut.won} won · ${usd(fut.mean)}% each</div><${Prog} n=${30} /><div class="amber sm">Problem: no edge, and your 1 USDT order is under the 5 USDT minimum</div>`)}
    ${card("Trend filter", "paper", "mist", html`<div class="big mist">0 trades</div><div class="mist sm">BTC, ETH, SOL · 16 days in cash</div><${Prog} n=${0} /><div class="sm">Just holding BTC: <span class="sell">-3.0%</span> since 7 Dec</div>`)}
    ${card("Delisting short", "not built", "mist", html`<div class="big mist">-</div><div class="mist sm">Binance delisting alerts are validated</div><div class="sm">Needed: written test, then paper</div>`)}
    ${card("Arbitrage", "not built", "mist", html`<div class="big mist">-</div><div class="mist sm">Gaps are recorded only</div><div class="sm">Needed: fees and transfer time counted</div>`)}</div>
  <div class="cgrid"><div><h2>Paper money made or lost <span class="mist">added up trade by trade</span></h2><${Curve} w=${740} h=${270} /><p class="amber sm">Wallets were bigger before the reset, so read the shape, not the size.</p></div>
    <div><h2>Mistake diary <span class="mist">latest losing trades</span></h2><div class="md th"><span>When</span><span>Coin</span><span>Side</span><span>Bought or sold because</span><span class="r">Lost</span></div>
      ${losers.map((t) => html`<div class="md"><span class="mist">${hm(t.closed_at)}</span><b>${coin(t.symbol)}</b><span class=${t.side === "buy" ? "buy" : "sell"}>${t.side === "buy" ? "Long" : "Short"}</span><span>${String(t.entry_factor).toUpperCase()} signal, ${t.entry_regime === "trend" ? "trending market" : "choppy market"}, ${WHY[t.exit_reason] || t.exit_reason}</span><span class="r sell">${usd(t.pnl)}</span></div>`)}
      <span class="btn sm">Review with me</span></div></div>`; };

render(html`<${which === "b" ? B : which === "c" ? C : A} />`, document.getElementById("root"));
