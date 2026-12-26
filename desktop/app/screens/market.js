// The Market terminal: watchlist, live chart, order book, the paper bot and the operator's own trade on one screen, for coins, stocks and currencies.
// Coins: chart, book and trades straight from Binance (main process), the list, funding and coin data from A005, the bot from T01.
// Stocks and currencies: list, chart and live prices from Yahoo. It has no order book, and no 026 agent follows their price yet.
import { html, useState, useEffect, useMemo, useRef } from "../vendor/htm-preact.js";
import { Loading } from "../lib/states.js";
import { useSnapshot, useLive, useDesk, useQuotes } from "../lib/useData.js";
import { getPref, setPref } from "../lib/prefs.js";
import { KChart, INDICATORS, TOOLS, BAR_MS } from "../lib/chart.js";
import { alertsLayer, placeMarks, marksLayer, levelsLayer, levelsNote, tradesLayer, planLayer, wallsLayer } from "../lib/marks.js";
import { keyOf, newest, useLivePic, useWatch } from "../lib/stream.js";
import { base, capitals, closedRows, openRows } from "../lib/desk.js";
import { coinList, coinView, decimalsOf, fixed, fmtPct, fmtPrice, fmtUsd, isIndian, perpOf, typedPair, typedSymbol } from "../lib/market.js";
import { COST, marketOf, unitOf } from "../lib/plan.js";
import { marketKey, warning } from "../lib/macro.js";
import { Book, BotPanel, Bottom, Foot, MyTrade, Tabs, clock, tone, whenOf } from "./market-panels.js";
import { Alerts, Earnings, Setups, TradeTest, useAlerts, useResults } from "./market-tools.js";
import { Rules } from "./market-rules.js";

const TFS = [["15m", "15 minute"], ["1h", "1 hour"], ["4h", "4 hour"], ["1d", "1 day"]];
const NAMES = { BTC: "Bitcoin", ETH: "Ethereum|Ether", SOL: "Solana", XRP: "Ripple", DOGE: "Dogecoin", BNB: "Binance Coin", ADA: "Cardano", TRX: "Tron", AVAX: "Avalanche", LINK: "Chainlink" };
const CLASSES = [["crypto", "Crypto", "Binance: live prices, order book, 026's agents and the paper bot"], ["stock", "Stocks", "Yahoo: live prices of India and the US while they trade. No order book, no bot"], ["fx", "Forex", "Yahoo: live prices, Monday to Friday. No order book, no bot"]];
const UI = { cls: "crypto", stock: "AAPL", fx: "EUR/USD", stars: { stock: [], fx: [] }, perp: true, book: true, trades: true, liq: true, walls: false, inds: ["VOL"], mine: [], bot: "spot" };
const PLAN = { side: "long", entry: "", stop: "", target: "", size: "", style: "intraday", signal: "", why: "" };
const TREND = { up: ["UP", "higher highs and higher lows", "buy"], down: ["DOWN", "lower highs and lower lows", "sell"], sideways: ["SIDEWAYS", "highs and lows disagree", "mist"] };

// Agent records about one coin, matched on the ticker or the coin's name (short tickers must match in capitals).
const nameRe = (b) => new RegExp(`\\b(${b}${NAMES[b] ? "|" + NAMES[b] : ""})\\b`, b.length < 3 ? "" : "i");
const records = (data) => (data ? [...data.upcoming, ...data.validated, ...data.unvalidated] : []);

function SymBar({ v, pair, perp, setPerp, streamKey, fav, setFav }) {
  const pic = useLivePic(streamKey), tk = pic && pic.ticker, mark = pic && pic.mark, now = Date.now();
  const price = pic && pic.price != null ? pic.price : perp ? null : v && v.price, change = tk ? tk.changePct : perp || !v ? null : v.changePct;
  const high = tk ? tk.high : perp || !v ? null : v.high, low = tk ? tk.low : perp || !v ? null : v.low, d = decimalsOf([price, high, low, ...(pic && pic.book ? [...pic.book.bids, ...pic.book.asks].map((r) => r[0]) : [])]), left = mark ? Math.max(0, mark.nextFundingMs - now) : 0;
  const stat = (name, value, cls, title) => html`<div class="t-stat" title=${title}><span>${name}</span><b class=${cls || ""}>${value}</b></div>`;
  const oi = v && v.oiUsd;
  return html`<div class="t-sym"><${Star} on=${fav} flip=${setFav} /><h1>${pair}</h1>
    <div class="t-seg" role="group" aria-label="Spot or perpetual"><button class=${perp ? "" : "on"} aria-pressed=${!perp} onClick=${() => setPerp(false)}>Spot</button><button class=${perp ? "on" : ""} aria-pressed=${perp} onClick=${() => setPerp(true)}>Perp</button></div>
    <div class=${"t-last " + tone(change)}><b>${fixed(price, d)}</b><span>${change == null ? "" : fmtPct(change)}</span></div>
    ${perp ? html`${stat("Mark", mark ? fixed(mark.price, d) : "n/a")}${stat("Funding", mark ? `${(mark.funding * 100).toFixed(4)}% in ${Math.floor(left / 36e5)}:${String(Math.floor((left % 36e5) / 6e4)).padStart(2, "0")}` : "n/a", mark ? "amber" : "", "Plus: longs pay shorts. The time is hours and minutes to the next payment.")}` : ""}
    ${stat("24h high", fixed(high, d))}${stat("24h low", fixed(low, d))}${stat("24h volume", fmtUsd(tk ? tk.volumeUsd : perp || !v ? null : v.volumeUsd))}${perp && oi ? stat("Open interest", fmtUsd(oi)) : ""}
    <div class="t-stat t-age" role="status"><span>Data</span><b class=${pic && pic.live ? "" : "amber"}>${pic && pic.at ? `${pic.live ? "live" : "line lost"} ${clock(pic.at)} UTC` : "connecting"}</b></div></div>`;
}

const Star = ({ on, flip }) => html`<button class=${"t-star" + (on ? " on" : "")} aria-pressed=${on} aria-label=${on ? "Remove from Mine" : "Add to Mine"} title=${on ? "Remove from Mine" : "Add to Mine"} onClick=${flip}>${on ? "★" : "☆"}</button>`;

/* ---- stocks and currencies ---- */
const quoted = (cls, p) => (p == null ? "n/a" : p.toLocaleString("en-US", { minimumFractionDigits: cls === "fx" ? 3 : 2, maximumFractionDigits: 5 }));
function QuoteBar({ cls, pair, q, pic, fav, setFav }) {
  const age = q && q.at ? Date.now() - q.at : Infinity, up = pic && pic.live, live = up && age < 120000, out = pic && pic.outside, away = out && q && q.price && out.at > q.at ? (out.price / q.price - 1) * 100 : null;
  return html`<div class="t-sym"><${Star} on=${fav} flip=${setFav} /><h1>${pair}</h1>${q && q.name ? html`<span class="mist">${q.name}</span>` : ""}
    <div class=${"t-last " + tone(q && q.changePct)}><b>${quoted(cls, q && q.price)}</b><span>${q && q.changePct != null ? `${fmtPct(q.changePct)} since the last close` : ""}</span></div>
    ${cls === "stock" ? html`<div class="t-stat"><span>Priced in</span><b>${unitOf(cls, pair)}</b></div>` : ""}
    ${away != null ? html`<div class="t-stat" title="Traded while the exchange is closed: few buyers and sellers, so the price can jump. The chart does not hold it."><span>Outside hours</span><b class=${tone(away)}>${quoted(cls, out.price)} ${fmtPct(away)}</b></div>` : ""}
    <div class="t-stat t-age" role="status"><span>${live ? "Yahoo, live" : up ? "Market closed or quiet" : pic && pic.at ? "Yahoo, line lost" : "Yahoo, connecting"}</span><b class=${live ? "" : "amber"}>${!q || !q.at ? "no price" : live ? `${clock(q.at)} UTC` : `last price ${whenOf(q.at)} UTC`}</b></div></div>`;
}
function QuoteList({ cls, quotes, sym, mine, pick }) {
  const stock = cls === "stock", [q, setQ] = useState(""), [tab, setTab] = useState(!stock ? "all" : isIndian(sym) ? "in" : "us"), typed = q.trim().toUpperCase(), other = typed ? typedSymbol(cls, q) : null, tight = (x) => x.toUpperCase().replace(/[^A-Z0-9]/g, "");
  const rows = quotes.rows.filter((r) => (typed ? tight(r.symbol).includes(tight(typed)) || r.name.toUpperCase().includes(typed) : tab === "mine" ? mine.includes(r.symbol) : tab === "all" || isIndian(r.symbol) === (tab === "in"))), go = (s) => { setQ(""); pick(s); }, best = rows.find((r) => r.symbol === other) || (cls === "fx" && !rows.length ? null : rows[0]);
  useEffect(() => { if (stock) setTab((t) => (t === "mine" ? t : isIndian(sym) ? "in" : "us")); }, [sym]); // one opened from a search or an alert shows its own list
  return html`<section class="t-watch" aria-label=${cls === "stock" ? "Stocks" : "Currencies"}><input class="finput t-search" type="search" value=${q} placeholder=${cls === "stock" ? "Like Apple or TCS.NS" : "Like EURUSD"} aria-label="Search" onInput=${(e) => setQ(e.target.value)} onKeyDown=${(e) => { if (e.key === "Enter" && (best || other)) go(best ? best.symbol : other); if (e.key === "Escape") setQ(""); }} />
    <${Tabs} label="List" value=${tab} onPick=${setTab} options=${[...(stock ? [["in", "India"], ["us", "US"]] : [["all", "All"]]), ["mine", "★ Mine"]]} />
    <div class="t-w t-th"><span>${cls === "stock" ? "Stock" : "Pair"}</span><span>Price</span><span>Day</span></div>
    <div class="t-list">${rows.map((r) => html`<button key=${r.symbol} class=${"t-w" + (r.symbol === sym ? " on" : "")} title=${r.name} aria-pressed=${r.symbol === sym} onClick=${() => go(r.symbol)}><b>${tab === "in" ? r.symbol.replace(/\.(NS|BO)$/, "") : r.symbol}</b><span>${quoted(cls, r.price)}</span><span class=${tone(r.changePct)}>${r.changePct == null ? "" : fmtPct(r.changePct, 1)}</span></button>`)}
      ${other && !rows.some((r) => r.symbol === other) ? html`<button class="t-w wide" onClick=${() => go(other)}><b>Open ${other}</b></button>` : ""}
      ${quotes.error ? html`<p class="t-pad amber">Prices could not be refreshed: ${quotes.error}</p>` : !quotes.rows.length ? html`<div class="t-pad"><${Loading} /></div>` : !rows.length && !typed ? html`<p class="t-pad mist">Press the star beside a name to keep it here.</p>` : ""}</div></section>`;
}

function Watch({ live, feedError, sym, held, named, ev, mine, pick }) {
  const [q, setQ] = useState(""), [tab, setTab] = useState("all"), typed = q.trim().toUpperCase();
  const all = coinList(live), extra = mine.filter((s) => !all.includes(s)), pool = tab === "mine" ? mine : tab === "ev" ? all.filter((s) => named.has(base(s))) : [...extra, ...all];
  const rows = typed ? [...extra, ...all].filter((s) => s.includes(typed.replace(/[\s/-]/g, "").replace(/(.)USDT$/, "$1"))) : pool, other = typedPair(q);
  const go = (s) => { setQ(""); pick(s); };
  return html`<section class="t-watch" aria-label="Coins"><input class="finput t-search" type="search" value=${q} placeholder="Search any Binance coin" aria-label="Search coin" onInput=${(e) => setQ(e.target.value)} onKeyDown=${(e) => { if (e.key === "Enter" && (rows[0] || other)) go(rows.find((s) => base(s) === typed) || rows[0] || other); if (e.key === "Escape") setQ(""); }} />
    <${Tabs} label="Coin list" value=${tab} onPick=${setTab} options=${[["all", "All"], ["mine", "★ Mine"], ["ev", "With events"]]} />
    <div class="t-w t-th"><span>Coin</span><span>Price</span><span>24h</span></div>
    <div class="t-list">${rows.map((s) => { const v = coinView(live, s); return html`<button key=${s} class=${"t-w" + (s === sym ? " on" : "")} aria-pressed=${s === sym} onClick=${() => go(s)}><b>${base(s)}${held.has(s) || held.has(perpOf(live, s)) ? html`<i class="t-dot" title="The bot holds a paper trade"></i>` : ""}</b><span>${v ? fmtPrice(v.price) : "n/a"}</span><span class=${v ? tone(v.changePct) : "mist"}>${v ? fmtPct(v.changePct, 1) : ""}</span></button>`; })}
      ${typed && other && !rows.includes(other) ? html`<button class="t-w wide" onClick=${() => go(other)}><b>Open ${other}</b></button>` : ""}
      ${!rows.length && !typed ? html`<p class="t-pad mist">${feedError ? html`<span class="amber">A005's list cannot be read (${feedError}). Type a coin name above.</span>` : tab === "mine" ? "Press the star beside a coin's name to keep it here." : tab === "ev" ? (ev.data ? "No agent record names a coin of this list in the last 7 days." : ev.state === "error" ? "The agents' findings could not be read." : html`<${Loading} />Reading the agents' findings.`) : html`<${Loading} />`}</p>` : ""}</div></section>`;
}

// What was measured for this timeframe, said next to the marks so a zone is not read as a signal.
const signed = (x) => (x > 0 ? "+" : "") + x.toFixed(2);
const measured = (e, tf) => (!e || !e.gap ? "No test results are saved for this timeframe, so treat the marks as unproven."
  : `Tested on 14 coins over 2 years, ${tf} candles: price came back to a gap within 10 candles ${e.gap.touch10.real}% of the time, and to a fake zone with no gap ${e.gap.touch10.fake}%. After touching it, ${e.gap.bounce.real}% turned away (fake ${e.gap.bounce.fake}%).${e.trade ? ` Trading every gap averaged ${signed(e.trade.net_real)} R a trade after fees, ${signed(e.trade.gross_real)} R before them.` : ""}`);

const sweepsMeasured = (e, tf) => (!e || !e.sweep ? "No test results are saved for this timeframe, so treat the sweeps as unproven."
  : `Tested on ${e.sweep.coins} coins over 2 years, ${tf} candles, ${e.sweep.n.toLocaleString("en-US")} sweeps: entering at the close that confirms a sweep, target twice the risk, averaged ${signed(e.sweep.net)} R a trade after fees. The same trade on a candle with the same wick but no level: ${signed(e.sweep.gross_fake)} R before fees, against ${signed(e.sweep.gross)} R at a level.`);

function Menu({ id, name, count, children }) {
  return html`<button class="t-tool" popovertarget=${id}>${name}${count ? ` (${count})` : ""} ▾</button><div id=${id} popover="auto" class="t-menu">${children}</div>`;
}

function ChartBox({ pair, market, tf, setTf, ui, set, v, open, closed, plan, alerts, setPerp }) {
  const [tool, setTool] = useState(null), handle = useRef(null), spot = market === "spot", coin = spot || market === "perp";
  const snap = useSnapshot((ui.marks || ui.liq) && coin ? "marks" : null, 60000, { symbol: pair, tf, market });
  const m = (ui.marks || ui.liq) && coin ? placeMarks(snap.data, pair, tf, market) : null, walls = spot && v ? v.depth : [], lv = m && ui.liq ? levelsNote(m.levels, m.count) : null;
  const parts = [m && ui.liq && levelsLayer(m.levels), m && ui.marks && marksLayer(m), ui.trades && (open.length || closed.length) && tradesLayer(open, closed, BAR_MS[tf]), ui.walls && walls.length && wallsLayer(walls), plan && planLayer(plan), alerts.length && alertsLayer(alerts)].filter(Boolean);
  const layer = { zones: parts.flatMap((p) => p.zones || []), lines: parts.flatMap((p) => p.lines || []), tags: parts.flatMap((p) => p.tags || []) };
  const toggle = (k, name, off, title) => html`<button class=${"t-tool pill" + (ui[k] && !off ? " on" : "")} aria-pressed=${!!ui[k]} disabled=${!!off} title=${off || title} onClick=${() => set(k, !ui[k])}>${name}</button>`;
  const ind = (n) => set("inds", ui.inds.includes(n) ? ui.inds.filter((x) => x !== n) : [...ui.inds, n]);
  return html`<section class="t-chart" aria-label="Chart"><div class="t-tools"><div class="t-tf" role="group" aria-label="Timeframe">${TFS.map(([id, name]) => html`<button class=${tf === id ? "on" : ""} aria-pressed=${tf === id} aria-label=${name} onClick=${() => setTf(id)}>${id}</button>`)}</div>
      <${Menu} id="m-ind" name="Indicators" count=${ui.inds.length}>${Object.entries(INDICATORS).map(([n, i]) => html`<label><input type="checkbox" checked=${ui.inds.includes(n)} onChange=${() => ind(n)} />${i.title}</label>`)}</${Menu}>
      <${Menu} id="m-draw" name="Draw">${Object.entries(TOOLS).map(([n, t]) => html`<button popovertarget="m-draw" onClick=${() => setTool(n)}>${t}</button>`)}<button class="sell" popovertarget="m-draw" onClick=${() => { setTool(null); handle.current.clear(); }}>Delete all drawings</button><p class="mist">Right-click a drawing to delete it. Esc drops the tool.</p></${Menu}>
      ${!coin ? "" : html`${toggle("marks", "FVG", null, "Fair value gaps, trend, breakouts and Fibonacci, from A009")}${toggle("liq", "Liquidity", null, "Where stops usually rest: yesterday's and last week's high and low, equal highs and lows, untouched swings (faint), and sweeps of them, from A009")}${toggle("trades", "Bot trades", null, "The paper bot's entries, stops, targets and results")}
      ${toggle("walls", "Walls", spot ? (walls.length ? null : "Starts about a minute after you pick the coin") : "A005 measures walls on spot only: switch to Spot", "The biggest resting orders now. They can be cancelled at any moment, so they are not support or resistance.")}${toggle("book", "Book", null, "Show or hide the order book")}`}
      <button class="t-tool" title="Go to the newest candle" onClick=${() => handle.current.toNow()}>Now ›</button></div>
    ${ui.marks && coin ? html`<div class="t-note">${m ? html`<b class=${TREND[m.trend][2]}>Trend ${TREND[m.trend][0]}</b> <span class="mist">${TREND[m.trend][1]}, ${m.zones.length} gaps open, ${m.filled} filled and hidden.</span> <span class="amber" tabindex="0" title=${measured(m.evidence, tf) + (spot ? "" : " Measured on spot candles, not on perpetuals.")}>A map, not a signal: what was tested ⓘ</span>` : snap.error ? html`<span class="amber">Marks unavailable: ${snap.error}</span>` : html`<span class="mist">Marking the chart</span>`}</div>` : ""}
    ${lv ? html`<div class="t-note"><b>Liquidity</b> <span class="mist">${lv.above} untouched above, ${lv.below} below.</span> ${lv.testing ? html`<b>${lv.testing} just passed: the next candle decides.</b>` : lv.last ? html`Last sweep: ${lv.last.name}, ${lv.last.ago ? `${lv.last.ago} candle${lv.last.ago > 1 ? "s" : ""} ago` : "on the last candle"} <span class=${lv.last.dir > 0 ? "buy" : "sell"}>${lv.last.dir > 0 ? "▲" : "▼"}</span>.` : html`<span class="mist">No sweep on this chart.</span>`} <span class="amber" tabindex="0" title=${sweepsMeasured(m.evidence, tf) + (spot ? "" : " Measured on spot candles, not on perpetuals.")}>What was tested ⓘ</span>${m.levelsNote ? html` <span class="amber">${m.levelsNote}</span>` : ""}</div>` : ui.liq && !ui.marks && coin && snap.error ? html`<div class="t-note amber">Marks unavailable: ${snap.error}</div>` : ""}
    <${KChart} pair=${pair} market=${market} tf=${tf} inds=${market === "fx" ? ui.inds.filter((n) => n !== "VOL") : ui.inds} layer=${layer} tool=${tool} onTool=${setTool} handle=${handle} onSpot=${() => setPerp(false)} /></section>`;
}

function Terminal({ live, feedError, init }) {
  const [sym, setSym] = useState(init.sym), [tf, setTfS] = useState(init.tf), [ui, setUi] = useState(init.ui), [side, setSide] = useState("bot"), [plan, setPlan] = useState(PLAN), [tab, setTab] = useState("open"), [risk, setRiskS] = useState(init.risk);
  const set = (k, val) => { const n = { ...ui, ...(typeof k === "object" ? k : { [k]: val }) }; setUi(n); setPref("market.ui", n); };
  const setRisk = (r) => { setRiskS(r); setPref("market.risk", r); };
  const setTf = (t) => { setTfS(t); setPref("market.tf", t); };
  const cls = ui.cls, crypto = cls === "crypto", perp = ui.perp, market = marketOf(cls, perp), pair = !crypto ? ui[cls] : perp ? perpOf(live, sym) || sym : sym, streamKey = keyOf(market, pair, tf), coin = crypto ? base(sym) : pair, mineTab = side === "mine" || !crypto;
  const streamError = useWatch(market, pair, tf), pic = useLivePic(mineTab ? streamKey : null);
  const stars = crypto ? ui.mine : ui.stars[cls] || [], read = useQuotes(crypto ? null : cls, crypto ? [] : [...new Set([pair, ...stars])]), quotes = { ...read, rows: read.rows.map((r) => newest(r)) }, quote = quotes.rows.find((r) => r.symbol === pair) || null, box = useAlerts();
  const blank = () => setPlan((p) => ({ ...p, entry: "", stop: "", target: "" }));
  const v = coinView(live, sym), desk = useDesk(), d = desk.data;

  const pick = (s, book) => {
    const fut = live && live.futures && live.futures.symbols, known = fut && !fut[s] ? Object.keys(fut).find((k) => perpOf(live, k) === s) : null, next = known || s; // 1000PEPE is the perpetual of PEPE
    if (next !== sym) { setSym(next); setPref("market.coin", next); blank(); const cv = coinView(live, next); if (cv && !cv.full && window.api.selectCoin) window.api.selectCoin(next); }
    if (book) set({ perp: book === "futures", bot: book });
  };
  const setCls = (c) => { if (c !== cls) { blank(); set("cls", c); } }, results = useResults(cls === "stock" ? pair : null);
  const goTo = (s, m) => { // from an alert or a setup, whatever market it is in
    if (m === "stock" || m === "fx") { if (m !== cls || s !== ui[m]) { blank(); set({ cls: m, [m]: s }); } return; }
    if (!crypto) blank();
    pick(s); set({ cls: "crypto", perp: m === "perp" });
  };
  const priceOf = (s, book) => {
    const fut = (live && live.futures && live.futures.symbols) || {}, f = fut[s] || Object.values(fut).find((x) => x.contract === s.replace("/", ""));
    const cv = book === "futures" ? null : coinView(live, s);
    return book === "futures" ? (f ? f.mark_price : null) : cv ? cv.price : null;
  };
  const rows = d ? openRows(d, priceOf) : [], bookName = perp ? "futures" : "spot", cap = d ? capitals(d) : null;
  const rules = useSnapshot(cap && cap.spot != null && cap.futures != null && d.spotStats ? "t01rules" : null, 600000, cap && { spot: cap.spot, spotWins: d.spotStats ? d.spotStats.wins : 0, futures: cap.futures, futuresWins: d.futures ? d.futures.metrics.wins : 0 }).data;
  const ev = useSnapshot("events", 30000, { windowH: 168, includeUs: cls === "stock" }), all = records(ev.data);
  const news = warning(ev.data && ev.data.macro, Date.now(), marketKey(cls, isIndian(pair))); // A006: big news close by, for a trade by hand too
  const hits = useMemo(() => { const re = nameRe(coin); return all.filter((r) => r.base === coin || re.test(r.title)).sort((a, b) => b.t.localeCompare(a.t)); }, [ev.data, coin]);
  const list = coinList(live).join(), named = useMemo(() => new Set(list.split(",").map(base).filter((b) => { const re = nameRe(b); return b && all.some((r) => r.base === b || re.test(r.title)); })), [ev.data, list]);
  const held = new Set(rows.map((r) => r.symbol)), fav = stars.includes(crypto ? sym : pair), closed = d ? closedRows(d) : [], own = (r) => r.symbol === pair && r.book === bookName;
  const editPlan = (p) => setPlan((x) => ({ ...x, ...p }));
  const flip = () => { const s = crypto ? sym : pair, next = fav ? stars.filter((x) => x !== s) : [...stars, s]; set(crypto ? { mine: next } : { stars: { ...ui.stars, [cls]: next } }); };
  const price = !crypto ? (quote ? quote.price : null) : pic ? pic.price : v && !perp ? v.price : null, cost = Number({ ...COST, ...risk.cost }[market]) || 0;
  const setups = useSnapshot(tab === "setups" ? "setups" : null, 1800000, { market: cls }), waiting = box.alerts.filter((a) => !a.rang);
  const ruleBook = useSnapshot(tab === "rules" ? "rulebook" : null, 3600000), ruleNow = useSnapshot(tab === "rules" && crypto ? "rules" : null, 60000, { symbol: pair, tf, market });
  const tools = {
    ...(cls === "stock" ? { earn: ["Earnings", html`<${Earnings} s=${results} pair=${pair} name=${quote && quote.name} />`] } : {}),
    test: ["Trade test", html`<${TradeTest} plan=${plan} cls=${cls} pair=${pair} market=${market} cost=${cost} price=${price} setTarget=${(target) => editPlan({ target })} />`],
    setups: ["Setups", html`<${Setups} snap=${setups} cls=${cls} pair=${pair} pick=${(s) => goTo(s, crypto ? (perp ? "perp" : "spot") : cls)} />`],
    rules: ["Rules", html`<${Rules} book=${ruleBook} now=${ruleNow} pair=${pair} market=${market} tf=${tf} coin=${crypto} />`],
    alerts: [`Alerts${waiting.length ? ` (${waiting.length})` : ""}`, html`<${Alerts} key=${market + pair} box=${box} pair=${pair} market=${market} price=${price} tf=${tf} pick=${goTo} />`],
  };

  return html`<main class="term"><div class="t-mkt"><${Tabs} label="Market" value=${cls} options=${CLASSES} onPick=${setCls}><span class="mist">${CLASSES.find(([id]) => id === cls)[2]}</span>${news ? html`<span class=${"t-news " + news.tone} title=${news.title}>${news.text}</span>` : ""}</${Tabs}></div>
    ${crypto ? html`<${SymBar} v=${v} pair=${pair} perp=${perp} setPerp=${(p) => set("perp", p)} streamKey=${streamKey} fav=${fav} setFav=${flip} />` : html`<${QuoteBar} cls=${cls} pair=${pair} q=${quote} pic=${pic} fav=${fav} setFav=${flip} />`}
    <div class=${"t-grid" + (ui.book && crypto ? "" : " nobook") + (ui.low ? " low" : "")}>
      ${crypto ? html`<${Watch} live=${live} feedError=${feedError} sym=${sym} held=${held} named=${named} ev=${ev} mine=${ui.mine} pick=${(s) => pick(s)} />` : html`<${QuoteList} key=${cls} cls=${cls} quotes=${quotes} sym=${pair} mine=${stars} pick=${(s) => goTo(s, cls)} />`}
      <${ChartBox} pair=${pair} market=${market} tf=${tf} setTf=${setTf} ui=${ui} set=${set} v=${v} open=${crypto ? rows.filter(own) : []} closed=${crypto ? closed.filter(own) : []} plan=${mineTab ? plan : null} alerts=${waiting.filter((a) => a.symbol === pair && a.market === market)} setPerp=${(p) => set("perp", p)} />
      ${ui.book && crypto ? html`<${Book} streamKey=${streamKey} unit=${base(pair)} error=${streamError} onPrice=${(p) => { setSide("mine"); editPlan({ entry: p }); }} />` : ""}
      <aside class="t-panel" aria-label="Trading"><${Tabs} label="Paper bot or my trade" value=${mineTab ? "mine" : side} onPick=${setSide} options=${crypto ? [["bot", "Paper bot"], ["mine", "My trade"]] : [["mine", "My trade"]]} />
        <div class="t-body">${!mineTab ? html`<${BotPanel} desk=${desk} rules=${rules} open=${rows} pair=${pair} book=${ui.bot} setBook=${(b) => set("bot", b)} />`
          : html`<${MyTrade} f=${plan} set=${editPlan} cls=${cls} pair=${pair} market=${market} price=${price} risk=${risk} setRisk=${setRisk} onTest=${() => { setTab("test"); set("low", false); }} onSaved=${() => setPlan({ ...PLAN, side: plan.side, style: plan.style })} />`}</div></aside>
      <${Bottom} desk=${desk} rules=${rules} rows=${rows} pair=${pair} coin=${coin} v=${v} ev=${ev} hits=${hits} book=${ui.bot} priceOf=${priceOf} pick=${pick} low=${!!ui.low} setLow=${(x) => set("low", x)} tab=${tab} setTab=${setTab} tools=${tools} bot=${crypto} /></div>
    <${Foot} desk=${desk} ev=${ev} live=${live} /></main>`;
}

export function MarketScreen() {
  const [init, setInit] = useState(null);
  useEffect(() => { Promise.all([getPref("market.coin", "BTC/USDT"), getPref("market.tf", "1h"), getPref("market.marks", false), getPref("market.ui", {}), getPref("market.risk", {})])
    .then(([sym, tf, marks, ui, risk]) => setInit({ risk, sym: typedPair(sym) || "BTC/USDT", tf: BAR_MS[tf] ? tf : "1h", ui: { ...UI, marks, ...ui } })); }, []);
  const feed = useLive(); // the list needs it; the chart does not, so a broken feed never blanks the screen
  if (!init || feed.state === "loading") return html`<main class="term"><div class="t-pad"><${Loading} /></div></main>`;
  return html`<${Terminal} live=${feed.data || null} feedError=${feed.error} init=${init} />`;
}
