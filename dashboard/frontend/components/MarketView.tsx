"use client";

import { useCallback, useEffect, useState } from "react";
import TradeChart from "@/components/TradeChart";

type Level = [number, number];
type Book = { bids: Level[]; asks: Level[] };
type Light = { price: number | null; change_1m_pct: number | null; change_24h_pct: number | null; direction: string | null; quote_volume_24h: number | null };
type Spot = {
  price: number | null; bid: number | null; ask: number | null; spread_bps: number | null; book: Book;
  imbalance_10: number | null; taker_buy_ratio_10s: number | null; vol_1m: number | null; volume_burst_z: number | null;
  rel_strength_vs_btc_1m: number | null;
  flow?: Flow | null;
  depth_profile?: Profile | null;
  turbulence?: Turbulence | null;
};
type Turbulence = {
  level: "calm" | "normal" | "high" | "very high"; range_24h_pct: number; above_pct: number; move_pct: number; ahead_h: number;
  followed_pct: number | null; any_hour_pct: number; hours: number; days: number; history_days: number; as_of_ms: number;
};
type Print = { ms: number; side: "buy" | "sell"; price: number; qty: number; usd: number };
type Flow = { observed_s: number; cvd_usd: number; delta_1m_usd: number | null; delta_5m_usd: number | null; large_trades: Print[] };
type Resting = { price: number; usd: number; distance_pct: number };
type Profile = {
  age_ms: number; largest_bids: Resting[]; largest_asks: Resting[];
  bid_usd_0_2pct: number | null; ask_usd_0_2pct: number | null; bid_usd_1pct: number | null; ask_usd_1pct: number | null;
};
type Mover = { symbol: string; change_24h_pct: number };
type Overview = {
  coins: number; priced: number; up_1m: number; down_1m: number; flat_1m: number; median_change_24h_pct: number | null;
  btc_change_24h_pct: number | null; beating_btc_24h: number | null; top_gainers_24h: Mover[]; top_losers_24h: Mover[];
};
type Perp = {
  contract: string; full: boolean; mark_price: number | null; index_price: number | null; basis_bps: number | null;
  funding_rate: number | null; next_funding_ms: number | null; spread_bps?: number | null; imbalance_10?: number | null; book?: Book;
  liquidations_5m?: { long_usd: number; short_usd: number; count: number; observed_s: number } | null;
  open_interest_usd?: number | null; long_short_ratio?: number | null;
};
type Snap = {
  as_of: string; feed: { state: string };
  symbols: Record<string, Spot>; light?: Record<string, Light>; overview?: Overview;
  futures?: { feed: { market: string; public: string }; symbols: Record<string, Perp> };
};

const POLL_MS = 1000;
const STALE_MS = 5000;
const GOOD = "#26a69a";
const BAD = "#ef5350";

// price needs more places the smaller it is
const price = (n: number | null | undefined) =>
  n == null ? "—" : n.toLocaleString("en-US", { maximumSignificantDigits: n >= 1000 ? 7 : 5 });
const num = (n: number | null | undefined, d = 2) =>
  n == null ? "—" : n.toLocaleString("en-US", { maximumFractionDigits: d, minimumFractionDigits: d });
const pct = (n: number | null | undefined, d = 2) => (n == null ? "—" : `${n > 0 ? "+" : ""}${n.toFixed(d)}%`);
const usd = (n: number | null | undefined) =>
  n == null ? "—" : `$${n.toLocaleString("en-US", { notation: "compact", maximumFractionDigits: 2 })}`;
const tone = (n: number | null | undefined) => (n == null || n === 0 ? undefined : n > 0 ? GOOD : BAD);

function Stat({ k, v, color }: { k: string; v: string; color?: string }) {
  return (
    <div className="bg-bg p-3">
      <dt className="text-[11px] text-mute">{k}</dt>
      <dd className="mt-1 break-words font-pixel text-sm text-ink tabular-nums" style={{ color }}>{v}</dd>
    </div>
  );
}

function BookTable({ title, book }: { title: string; book: Book | undefined }) {
  const rows = (levels: Level[], color: string) => {
    const max = Math.max(1e-9, ...levels.map((l) => l[1]));
    return levels.map(([p, q]) => (
      <li key={p} className="relative grid grid-cols-2 px-2 py-0.5 font-pixel text-[10px] tabular-nums">
        <span className="absolute inset-y-0 right-0 opacity-20" style={{ width: `${(q / max) * 100}%`, background: color }} />
        <span className="relative" style={{ color }}>{price(p)}</span>
        <span className="relative text-right text-mute">{q.toPrecision(4)}</span>
      </li>
    ));
  };
  return (
    <div className="frame p-4">
      <h3 className="font-pixel text-[11px] uppercase tracking-[0.2em] text-soft">{title}</h3>
      {!book?.bids.length ? (
        <p className="mt-3 text-xs text-mute">Not observed yet.</p>
      ) : (
        <>
          <ol className="mt-3 flex flex-col-reverse">{rows(book.asks, BAD)}</ol>
          <ol className="mt-1 border-t border-line pt-1">{rows(book.bids, GOOD)}</ol>
        </>
      )}
    </div>
  );
}

const signedUsd = (n: number | null | undefined) => (n == null ? "—" : `${n < 0 ? "−" : "+"}${usd(Math.abs(n))}`);

function Movers({ title, rows, onPick }: { title: string; rows: Mover[]; onPick: (s: string) => void }) {
  return (
    <div className="frame p-4">
      <h3 className="font-pixel text-[11px] uppercase tracking-[0.2em] text-soft">{title}</h3>
      <ul className="mt-2 font-pixel text-xs tabular-nums">
        {rows.length === 0 && <li className="text-mute">None right now.</li>}
        {rows.map((r) => (
          <li key={r.symbol} className="flex justify-between py-0.5">
            <button type="button" onClick={() => onPick(r.symbol)} className="text-ink hover:text-accent">{r.symbol}</button>
            <span style={{ color: tone(r.change_24h_pct) }}>{pct(r.change_24h_pct)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function FlowPanel({ flow }: { flow: Flow | null | undefined }) {
  return (
    <div className="frame p-4">
      <h3 className="font-pixel text-[11px] uppercase tracking-[0.2em] text-soft">Trade flow (buys − sells)</h3>
      <dl className="mt-3 grid grid-cols-3 gap-px bg-line">
        <Stat k="Last 1 min" v={signedUsd(flow?.delta_1m_usd)} color={tone(flow?.delta_1m_usd)} />
        <Stat k="Last 5 min" v={signedUsd(flow?.delta_5m_usd)} color={tone(flow?.delta_5m_usd)} />
        <Stat k={flow ? `Running, ${flow.observed_s}s seen` : "Running"} v={signedUsd(flow?.cvd_usd)} color={tone(flow?.cvd_usd)} />
      </dl>
      <h4 className="mt-4 text-[11px] text-mute">Orders of $100k or more, newest first</h4>
      <ul className="mt-1 font-pixel text-[11px] tabular-nums">
        {!flow?.large_trades.length && <li className="text-mute">None seen.</li>}
        {flow?.large_trades.map((t, i) => (
          <li key={`${t.ms}-${i}`} className="grid grid-cols-4 py-0.5">
            <span className="text-mute">{new Date(t.ms).toLocaleTimeString()}</span>
            <span style={{ color: t.side === "buy" ? GOOD : BAD }}>{t.side}</span>
            <span className="text-right text-ink">{price(t.price)}</span>
            <span className="text-right text-soft">{usd(t.usd)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function RestingPanel({ profile }: { profile: Profile | null | undefined }) {
  const rows = (levels: Resting[], color: string) =>
    levels.map((l) => (
      <li key={l.price} className="grid grid-cols-3 py-0.5">
        <span style={{ color }}>{price(l.price)}</span>
        <span className="text-right text-soft">{pct(l.distance_pct)}</span>
        <span className="text-right text-ink">{usd(l.usd)}</span>
      </li>
    ));
  return (
    <div className="frame p-4">
      <h3 className="font-pixel text-[11px] uppercase tracking-[0.2em] text-soft">Largest resting orders</h3>
      {!profile ? (
        <p className="mt-3 text-xs text-mute">Not observed yet.</p>
      ) : (
        <>
          <ul className="mt-2 font-pixel text-[11px] tabular-nums">
            {rows([...profile.largest_asks].sort((a, b) => b.price - a.price), BAD)}
            <li className="my-1 border-t border-line" />
            {rows([...profile.largest_bids].sort((a, b) => b.price - a.price), GOOD)}
          </ul>
          <dl className="mt-3 grid grid-cols-2 gap-px bg-line">
            <Stat k="Buy orders within 0.2%" v={usd(profile.bid_usd_0_2pct)} />
            <Stat k="Sell orders within 0.2%" v={usd(profile.ask_usd_0_2pct)} />
            <Stat k="Buy orders within 1%" v={usd(profile.bid_usd_1pct)} />
            <Stat k="Sell orders within 1%" v={usd(profile.ask_usd_1pct)} />
          </dl>
          <p className="mt-2 text-[11px] text-mute">
            Read {Math.round(profile.age_ms / 1000)}s ago. Orders can be pulled at any time. A dash: the 1000-level book does not reach that far.
          </p>
        </>
      )}
    </div>
  );
}

// size of movement only. Amber, never green or red: those would read as up or down.
function TurbulenceMeter({ t }: { t: Turbulence | null | undefined }) {
  const levels = ["calm", "normal", "high", "very high"];
  const at = t ? levels.indexOf(t.level) : -1;
  return (
    <div className="frame mt-3 p-4">
      <h3 className="font-pixel text-[11px] uppercase tracking-[0.2em] text-soft">Turbulence meter · size only, not direction</h3>
      {!t ? (
        <p className="mt-3 text-xs text-mute">Not known yet (needs 90 days of hourly candles, read once the coin is selected).</p>
      ) : (
        <>
          <ol className="mt-3 grid grid-cols-4 gap-1" aria-label={`Level: ${t.level}`}>
            {levels.map((name, i) => (
              <li key={name}>
                <span className={`block h-2 ${i <= at ? "bg-warning" : "bg-line"}`} />
                <span className={`mt-1 block font-pixel text-[10px] uppercase ${i === at ? "text-warning" : "text-mute"}`}>{name}</span>
              </li>
            ))}
          </ol>
          <p className="mt-3 text-sm text-ink">
            {t.followed_pct == null
              ? `Seen on only ${t.days} separate days in this coin's history: too few to say how often a big move followed.`
              : `In this coin's past, a move of ${t.move_pct}% or more (up or down) came within ${t.ahead_h} h after ${num(t.followed_pct, 1)}% of hours at this level. Any hour: ${num(t.any_hour_pct, 1)}%.`}
          </p>
          <p className="mt-2 text-[11px] text-mute">
            Last 24 h range {num(t.range_24h_pct)}%, wider than {num(t.above_pct, 0)}% of hours in the last {t.history_days} days. Level seen {t.hours} hours on{" "}
            {t.days} days. Candle closed {new Date(t.as_of_ms).toLocaleTimeString()}. A past frequency, not a forecast: it drifts from year to year.
          </p>
        </>
      )}
    </div>
  );
}

export function MarketView({ startCommand }: { startCommand: string }) {
  const [snap, setSnap] = useState<Snap | null>(null);
  const [stale, setStale] = useState(true);
  const [loaded, setLoaded] = useState(false);
  const [selected, setSelected] = useState("");
  const [note, setNote] = useState("");

  const refresh = useCallback(async () => {
    try {
      const body = await (await fetch("/market/data", { cache: "no-store" })).json();
      if (body.snap) setSnap(body.snap);
      setStale(!body.snap || body.ageMs > STALE_MS);
      setSelected(body.selected[0] ?? "");
    } catch {
      setStale(true);
    }
    setLoaded(true);
  }, []);

  useEffect(() => {
    refresh();
    const id = setInterval(() => document.visibilityState === "visible" && refresh(), POLL_MS);
    return () => clearInterval(id);
  }, [refresh]);

  const select = async (symbol: string) => {
    setSelected(symbol);
    setNote("");
    const res = await fetch("/market/data", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ symbol }) });
    if (!res.ok) setNote((await res.json().catch(() => ({}))).error ?? `HTTP ${res.status}`);
    refresh();
  };

  if (!loaded) return <p className="mt-10 text-sm text-mute">Reading A005…</p>;

  // an old snapshot is not data: show nothing rather than numbers that have stopped moving
  const live = stale ? null : snap;
  const light = Object.entries(live?.light ?? {});
  const perps = live?.futures?.symbols ?? {};
  const spot = selected ? live?.symbols[selected] : undefined;
  const perp = selected ? perps[selected] : undefined;
  const up = light.filter(([, r]) => r.direction === "up").length;
  const down = light.filter(([, r]) => r.direction === "down").length;
  const liq = perp?.liquidations_5m;
  const fundingIn = perp?.next_funding_ms ? Math.max(0, Math.round((perp.next_funding_ms - Date.now()) / 60000)) : null;

  return (
    <>
      {stale && (
        <div className="frame mt-8 p-5">
          <p className="text-sm text-warning">A005 is not delivering live data{snap ? ` (last snapshot ${snap.as_of})` : ""}.</p>
          <pre className="mt-3 overflow-x-auto border border-line bg-bg p-3 font-pixel text-[11px] text-ink">{startCommand}</pre>
        </div>
      )}
      <p className="mt-8 text-xs text-mute" aria-live="polite">
        {live
          ? `spot ${live.feed.state} · futures ${live.futures?.feed.market ?? "off"} · last minute: ${up} up, ${down} down of ${light.length}`
          : "waiting for data"}
        {note && <span className="ml-3 text-warning">{note}</span>}
      </p>

      {selected && (
        <section className="mt-4" aria-label={`${selected} in full`}>
          <div className="flex items-baseline justify-between gap-3">
            <h2 className="text-2xl font-medium text-ink">
              {selected} <span className="font-pixel text-base text-soft">{price(spot?.price)}</span>
            </h2>
            <button type="button" onClick={() => select("")} className="frame px-3 py-1.5 text-xs text-soft hover:text-ink">Close</button>
          </div>

          <TurbulenceMeter t={spot?.turbulence} />

          <div className="frame mt-3 h-[520px] overflow-hidden bg-panel/40">
            <TradeChart symbol={selected} botTf="1m" markers={[]} levels={[]} />
          </div>

          <h3 className="mt-5 font-pixel text-[11px] uppercase tracking-[0.2em] text-soft">Spot</h3>
          <dl className="mt-2 grid grid-cols-2 gap-px bg-line sm:grid-cols-4 lg:grid-cols-7">
            <Stat k="Bid / ask" v={`${price(spot?.bid)} / ${price(spot?.ask)}`} />
            <Stat k="Spread" v={`${num(spot?.spread_bps)} bps`} />
            <Stat k="Book imbalance" v={num(spot?.imbalance_10)} color={tone(spot?.imbalance_10)} />
            <Stat k="Taker buy, 10 s" v={spot?.taker_buy_ratio_10s == null ? "—" : `${(spot.taker_buy_ratio_10s * 100).toFixed(0)}%`} />
            <Stat k="Volatility, 1 m" v={spot?.vol_1m == null ? "—" : `${(spot.vol_1m * 100).toFixed(4)}%`} />
            <Stat k="Volume z (5 min warm-up)" v={num(spot?.volume_burst_z)} />
            <Stat k="Vs BTC, 1 m" v={pct(spot?.rel_strength_vs_btc_1m == null ? null : spot.rel_strength_vs_btc_1m * 100, 3)} color={tone(spot?.rel_strength_vs_btc_1m)} />
          </dl>

          <h3 className="mt-5 font-pixel text-[11px] uppercase tracking-[0.2em] text-soft">
            Perpetual futures {perp ? `· ${perp.contract}` : live ? "· none listed for this coin" : ""}
          </h3>
          <dl className="mt-2 grid grid-cols-2 gap-px bg-line sm:grid-cols-4 lg:grid-cols-7">
            <Stat k="Mark / index" v={`${price(perp?.mark_price)} / ${price(perp?.index_price)}`} />
            <Stat k="Basis" v={perp?.basis_bps == null ? "—" : `${num(perp.basis_bps)} bps`} color={tone(perp?.basis_bps)} />
            <Stat k="Funding" v={perp?.funding_rate == null ? "—" : pct(perp.funding_rate * 100, 4)} color={tone(perp?.funding_rate)} />
            <Stat k="Next funding" v={fundingIn == null ? "—" : `${Math.floor(fundingIn / 60)}h ${fundingIn % 60}m`} />
            <Stat k="Open interest" v={usd(perp?.open_interest_usd)} />
            <Stat k="Long / short accounts" v={num(perp?.long_short_ratio)} />
            <Stat
              k={liq ? `Liquidated, seen ${liq.observed_s}s (at least)` : "Liquidations, 5 m"}
              v={liq ? `long ${usd(liq.long_usd)} · short ${usd(liq.short_usd)}` : "—"}
            />
          </dl>

          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            <FlowPanel flow={spot?.flow} />
            <RestingPanel profile={spot?.depth_profile} />
          </div>

          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <BookTable title="Spot order book" book={spot?.book} />
            <BookTable title="Futures order book" book={perp?.book} />
          </div>
        </section>
      )}

      {live?.overview && (
        <section className="mt-8" aria-label="Market overview">
          <dl className="grid grid-cols-2 gap-px bg-line sm:grid-cols-4">
            <Stat k="Priced now" v={`${live.overview.priced} of ${live.overview.coins}`} />
            <Stat k="Median 24 h change" v={pct(live.overview.median_change_24h_pct)} color={tone(live.overview.median_change_24h_pct)} />
            <Stat k="BTC 24 h" v={pct(live.overview.btc_change_24h_pct)} color={tone(live.overview.btc_change_24h_pct)} />
            <Stat k="Doing better than BTC, 24 h" v={live.overview.beating_btc_24h == null ? "—" : String(live.overview.beating_btc_24h)} />
          </dl>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <Movers title="Up most, 24 h" rows={live.overview.top_gainers_24h} onPick={select} />
            <Movers title="Down most, 24 h" rows={live.overview.top_losers_24h} onPick={select} />
          </div>
        </section>
      )}

      <section className="mt-8 overflow-x-auto" aria-label="Top pairs">
        <table className="w-full min-w-[640px] border-collapse text-sm">
          <thead>
            <tr className="border-b border-line-strong text-left text-[11px] text-mute">
              <th className="py-2 font-normal">Coin</th>
              <th className="text-right font-normal">Price</th>
              <th className="text-right font-normal">1 min</th>
              <th className="text-right font-normal">24 h</th>
              <th className="text-right font-normal">24 h volume</th>
              <th className="text-right font-normal">Perp mark</th>
              <th className="text-right font-normal">Funding</th>
            </tr>
          </thead>
          <tbody className="font-pixel text-xs tabular-nums">
            {light.map(([symbol, r]) => (
              <tr key={symbol} className={`border-b border-line ${symbol === selected ? "bg-white/[0.06]" : ""}`}>
                <td className="py-1.5">
                  <button type="button" onClick={() => select(symbol)} aria-pressed={symbol === selected} className="text-ink hover:text-accent">
                    {symbol}
                  </button>
                </td>
                <td className="text-right text-ink">{price(r.price)}</td>
                <td className="text-right" style={{ color: tone(r.change_1m_pct) }}>
                  {r.direction === "up" ? "▲ " : r.direction === "down" ? "▼ " : ""}
                  {pct(r.change_1m_pct, 3)}
                </td>
                <td className="text-right" style={{ color: tone(r.change_24h_pct) }}>{pct(r.change_24h_pct)}</td>
                <td className="text-right text-soft">{usd(r.quote_volume_24h)}</td>
                <td className="text-right text-soft">{price(perps[symbol]?.mark_price)}</td>
                <td className="text-right text-soft">{perps[symbol]?.funding_rate == null ? "—" : pct(perps[symbol].funding_rate! * 100, 4)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}
