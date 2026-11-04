"use client";

import {
  CandlestickSeries,
  ColorType,
  CrosshairMode,
  HistogramSeries,
  LineSeries,
  LineStyle,
  TickMarkType,
  createChart,
  createSeriesMarkers,
  type IChartApi,
  type IPriceLine,
  type ISeriesApi,
  type ISeriesMarkersPluginApi,
  type SeriesMarker,
  type Time,
  type UTCTimestamp,
} from "lightweight-charts";
import { useEffect, useRef, useState } from "react";
import { CHART_TFS, connectBinance, kline, loadCandles, type Candle, type LiveState } from "@/lib/binance";
import * as ind from "@/lib/indicators";

export type Marker = { id: number; kind: "entry" | "exit"; ts: number; price: number; side: string; pnl: number | null };
export type Level = { id: number; entry: number; stop: number | null; tp: number | null };

const UP = "#26a69a";
const DOWN = "#ef5350";
const GRID = "#12161d";
const LINE = "#222833";
const MAX_BARS = 6000;

// Overlays share the price pane; RSI and MACD get a pane of their own, in this order.
const INDICATORS = [
  { id: "vol", label: "Volume" },
  { id: "sma20", label: "SMA 20", color: "#f0b90b" },
  { id: "ema50", label: "EMA 50", color: "#5fb8ea" },
  { id: "ema200", label: "EMA 200", color: "#c792ea" },
  { id: "bb", label: "Bollinger", color: "#8a93a0" },
  { id: "vwap", label: "VWAP", color: "#ec835a" },
  { id: "rsi", label: "RSI 14" },
  { id: "macd", label: "MACD" },
] as const;
type IndId = (typeof INDICATORS)[number]["id"];
const DEFAULT_ON: Record<IndId, boolean> = { vol: true, sma20: false, ema50: true, ema200: false, bb: false, vwap: false, rsi: false, macd: false };

const store = {
  get<T>(key: string, fallback: T): T {
    try {
      const raw = localStorage.getItem(key);
      return raw == null ? fallback : (JSON.parse(raw) as T);
    } catch {
      return fallback;
    }
  },
  set(key: string, value: unknown) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch {}
  },
};

const precision = (p: number) => (p >= 1000 ? 2 : p >= 1 ? 4 : p >= 0.01 ? 6 : 8);
const fmt = (n: number, d: number) => n.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
const bar = (c: Candle) => ({ time: c.time as UTCTimestamp, open: c.open, high: c.high, low: c.low, close: c.close });
const volBar = (c: Candle) => ({ time: c.time as UTCTimestamp, value: c.volume, color: c.close >= c.open ? `${UP}80` : `${DOWN}80` });
const pt = (p: ind.Pt) => ({ time: p.time as UTCTimestamp, value: p.value });
const last = <T,>(a: T[]) => a[a.length - 1];

type LineS = ISeriesApi<"Line">;
type SubPanes = { rsi?: LineS; macd?: { line: LineS; signal: LineS; hist: ISeriesApi<"Histogram"> } };

export default function TradeChart({ symbol, botTf, markers, levels }: { symbol: string; botTf: string; markers: Marker[]; levels: Level[] }) {
  const box = useRef<HTMLDivElement>(null);
  const legend = useRef<HTMLSpanElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const candle = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const volume = useRef<ISeriesApi<"Histogram"> | null>(null);
  const overlays = useRef<Record<string, LineS>>({});
  const subs = useRef<SubPanes>({});
  const plugin = useRef<ISeriesMarkersPluginApi<Time> | null>(null);
  const lines = useRef<IPriceLine[]>([]);
  const data = useRef<Candle[]>([]);

  const [tf, setTf] = useState<string>(() => {
    const saved = store.get<string>("desk.tf", "");
    return (CHART_TFS as readonly string[]).includes(saved) ? saved : (CHART_TFS as readonly string[]).includes(botTf) ? botTf : "5m";
  });
  const [on, setOn] = useState<Record<IndId, boolean>>(() => ({ ...DEFAULT_ON, ...store.get("desk.indicators", {}) }));
  const onRef = useRef(on);
  onRef.current = on;
  const [state, setState] = useState<LiveState>("connecting");
  const [error, setError] = useState<string | null>(null);
  const [version, setVersion] = useState(0); // bumps when history is (re)drawn, so markers re-snap to the bars

  const paintLegend = (c: Candle | undefined) => {
    const el = legend.current;
    if (!el || !c) return;
    const d = precision(c.close);
    const chg = ((c.close - c.open) / c.open) * 100;
    el.textContent = `O ${fmt(c.open, d)}  H ${fmt(c.high, d)}  L ${fmt(c.low, d)}  C ${fmt(c.close, d)}  ${chg >= 0 ? "+" : ""}${chg.toFixed(2)}%  Vol ${c.volume.toLocaleString("en-US", { maximumFractionDigits: 2 })}`;
    el.style.color = c.close >= c.open ? UP : DOWN;
  };

  // Indicator series for the current candles. `whole` = redraw everything; otherwise only the newest point moves.
  const paintIndicators = (whole: boolean) => {
    const d = data.current;
    const o = overlays.current;
    const put = (s: LineS | undefined, pts: ind.Pt[]) => {
      if (!s || !pts.length) return;
      if (whole) s.setData(pts.map(pt));
      else if (last(pts).time === last(d).time) s.update(pt(last(pts)));
    };
    const flags = onRef.current;
    if (flags.sma20) put(o.sma20, ind.sma(d, 20));
    if (flags.ema50) put(o.ema50, ind.emaPts(d, 50));
    if (flags.ema200) put(o.ema200, ind.emaPts(d, 200));
    if (flags.bb) {
      const b = ind.bollinger(d);
      put(o.bbMid, b.mid);
      put(o.bbUp, b.up);
      put(o.bbLo, b.lo);
    }
    if (flags.vwap) put(o.vwap, ind.vwap(d));
    put(subs.current.rsi, flags.rsi ? ind.rsi(d) : []);
    if (subs.current.macd && flags.macd) {
      const m = ind.macd(d);
      put(subs.current.macd.line, m.line);
      put(subs.current.macd.signal, m.signal);
      const h = m.hist.map((p) => ({ time: p.time as UTCTimestamp, value: p.value, color: p.value >= 0 ? `${UP}b0` : `${DOWN}b0` }));
      const hs = subs.current.macd.hist;
      if (whole) hs.setData(h);
      else if (h.length && last(h).time === last(d).time) hs.update(last(h));
    }
  };

  // RSI / MACD live in panes that exist only while switched on; rebuild them in order so pane indices stay dense.
  const syncPanes = () => {
    const chart = chartRef.current;
    if (!chart) return;
    const s = subs.current;
    if (s.rsi) chart.removeSeries(s.rsi);
    if (s.macd) [s.macd.line, s.macd.signal, s.macd.hist].forEach((x) => chart.removeSeries(x as ISeriesApi<"Line">));
    subs.current = {};
    let pane = 1;
    if (onRef.current.rsi) {
      const rsi = chart.addSeries(LineSeries, { color: "#c792ea", lineWidth: 1, priceLineVisible: false, title: "RSI" }, pane++);
      rsi.createPriceLine({ price: 70, color: "#5a6270", lineWidth: 1, lineStyle: LineStyle.Dotted, axisLabelVisible: false, title: "" });
      rsi.createPriceLine({ price: 30, color: "#5a6270", lineWidth: 1, lineStyle: LineStyle.Dotted, axisLabelVisible: false, title: "" });
      subs.current.rsi = rsi;
    }
    if (onRef.current.macd) {
      const opt = { lineWidth: 1 as const, priceLineVisible: false, lastValueVisible: false };
      subs.current.macd = {
        hist: chart.addSeries(HistogramSeries, { priceLineVisible: false, lastValueVisible: false }, pane),
        line: chart.addSeries(LineSeries, { ...opt, color: "#5fb8ea", title: "MACD" }, pane),
        signal: chart.addSeries(LineSeries, { ...opt, color: "#f0b90b" }, pane),
      };
    }
    const panes = chart.panes();
    panes.forEach((p, i) => p.setStretchFactor(i === 0 ? 3 : 1));
  };

  const draw = () => {
    const d = data.current;
    candle.current?.setData(d.map(bar));
    volume.current?.setData(d.map(volBar));
    if (d.length) candle.current?.applyOptions({ priceFormat: { type: "price", precision: precision(last(d).close), minMove: 10 ** -precision(last(d).close) } });
    paintIndicators(true);
    paintLegend(last(d));
    setVersion((v) => v + 1);
  };

  // One chart for the life of the component.
  useEffect(() => {
    const chart = createChart(box.current!, {
      autoSize: true,
      layout: { background: { type: ColorType.Solid, color: "transparent" }, textColor: "#8a93a0", panes: { separatorColor: LINE, separatorHoverColor: "#2c3442" } },
      grid: { vertLines: { color: GRID }, horzLines: { color: GRID } },
      crosshair: { mode: CrosshairMode.Normal },
      rightPriceScale: { borderColor: LINE },
      timeScale: {
        borderColor: LINE,
        timeVisible: true,
        secondsVisible: false,
        rightOffset: 6,
        tickMarkFormatter: (t: Time, type: TickMarkType) => {
          const d = new Date((t as number) * 1000);
          if (type === TickMarkType.Year) return String(d.getFullYear());
          if (type === TickMarkType.Month) return d.toLocaleString([], { month: "short" });
          if (type === TickMarkType.DayOfMonth) return String(d.getDate());
          return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false });
        },
      },
      localization: { timeFormatter: (t: Time) => new Date((t as number) * 1000).toLocaleString([], { hour12: false, dateStyle: "medium", timeStyle: "short" }) },
    });
    chartRef.current = chart;

    const c = chart.addSeries(CandlestickSeries, { upColor: UP, downColor: DOWN, borderVisible: false, wickUpColor: UP, wickDownColor: DOWN });
    candle.current = c;
    const v = chart.addSeries(HistogramSeries, { priceFormat: { type: "volume" }, priceScaleId: "vol", lastValueVisible: false, priceLineVisible: false });
    chart.priceScale("vol").applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });
    volume.current = v;

    const line = (color: string, width: 1 | 2 = 1, style = LineStyle.Solid) =>
      chart.addSeries(LineSeries, { color, lineWidth: width, lineStyle: style, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false });
    const col = (id: string) => (INDICATORS.find((i) => i.id === id) as { color: string }).color;
    overlays.current = {
      sma20: line(col("sma20")),
      ema50: line(col("ema50")),
      ema200: line(col("ema200")),
      bbUp: line(col("bb"), 1, LineStyle.Dashed),
      bbMid: line(col("bb"), 1, LineStyle.Dotted),
      bbLo: line(col("bb"), 1, LineStyle.Dashed),
      vwap: line(col("vwap")),
    };
    plugin.current = createSeriesMarkers(c, []);

    chart.subscribeCrosshairMove((p) => {
      const b = p.seriesData.get(c) as { time: number } | undefined;
      const hit = b && data.current.find((x) => x.time === b.time);
      paintLegend(hit ?? last(data.current));
    });
    return () => {
      chart.remove();
      chartRef.current = candle.current = volume.current = plugin.current = null;
      overlays.current = {};
      subs.current = {};
      lines.current = [];
    };
  }, []);

  // Which indicators show: persisted, applied without touching the data.
  useEffect(() => {
    store.set("desk.indicators", on);
    volume.current?.applyOptions({ visible: on.vol });
    candle.current?.priceScale().applyOptions({ scaleMargins: { top: 0.06, bottom: on.vol ? 0.2 : 0.06 } });
    const o = overlays.current;
    const show = (ids: string[], v: boolean) => ids.forEach((id) => o[id]?.applyOptions({ visible: v }));
    show(["sma20"], on.sma20);
    show(["ema50"], on.ema50);
    show(["ema200"], on.ema200);
    show(["bbUp", "bbMid", "bbLo"], on.bb);
    show(["vwap"], on.vwap);
    syncPanes();
    paintIndicators(true);
  }, [on]);

  // History + live stream for the chosen symbol and timeframe.
  useEffect(() => {
    store.set("desk.tf", tf);
    const ac = new AbortController();
    let dead = false;
    let first = true;
    let loadingMore = false;
    let exhausted = false;
    let prev: LiveState = "connecting";
    data.current = [];
    candle.current?.setData([]);
    volume.current?.setData([]);
    setError(null);

    const load = async () => {
      try {
        const d = await loadCandles(symbol, tf, ac.signal);
        if (dead) return;
        data.current = d;
        draw();
        setError(null);
        if (first) {
          first = false;
          chartRef.current?.timeScale().setVisibleLogicalRange({ from: d.length - 130, to: d.length + 6 });
        }
      } catch (e) {
        if (!dead) setError((e as Error).message);
      }
    };
    load();

    // Scrolled to the left edge: pull in the 1000 bars before it.
    const more = async () => {
      const d = data.current;
      if (loadingMore || exhausted || !d.length || d.length >= MAX_BARS) return;
      loadingMore = true;
      try {
        const older = await loadCandles(symbol, tf, ac.signal, d[0].time * 1000 - 1);
        if (dead) return;
        if (!older.length) exhausted = true;
        else {
          data.current = [...older, ...data.current];
          draw();
        }
      } catch {
        /* the next scroll retries */
      } finally {
        loadingMore = false;
      }
    };
    const onRange = (r: { from: number } | null) => r && r.from < 30 && more();
    chartRef.current?.timeScale().subscribeVisibleLogicalRangeChange(onRange);

    const stop = connectBinance(
      symbol,
      [`kline_${tf}`],
      (_, m) => {
        const d = data.current;
        if (!d.length) return; // history not here yet; it already holds the forming bar
        const c = kline(m);
        if (c.time === last(d).time) d[d.length - 1] = c;
        else if (c.time > last(d).time) d.push(c);
        else return;
        candle.current?.update(bar(c));
        volume.current?.update(volBar(c));
        paintIndicators(false);
        paintLegend(c);
      },
      (s) => {
        setState(s);
        if (s === "live" && prev === "offline") load(); // reconnected: close any gap with a fresh history
        prev = s;
      },
    );
    return () => {
      dead = true;
      ac.abort();
      stop();
      chartRef.current?.timeScale().unsubscribeVisibleLogicalRangeChange(onRange);
    };
  }, [symbol, tf]);

  // The bot's trades, snapped onto the bar they happened in.
  useEffect(() => {
    const d = data.current;
    if (!plugin.current) return;
    const barAt = (ms: number) => {
      const t = ms / 1000;
      let lo = 0;
      let hi = d.length - 1;
      let hit = -1;
      while (lo <= hi) {
        const mid = (lo + hi) >> 1;
        if (d[mid].time <= t) [hit, lo] = [mid, mid + 1];
        else hi = mid - 1;
      }
      return hit < 0 ? null : d[hit].time;
    };
    const out: SeriesMarker<Time>[] = [];
    for (const m of markers) {
      const time = barAt(m.ts);
      if (time == null) continue;
      out.push(
        m.kind === "entry"
          ? { time: time as UTCTimestamp, position: "belowBar", shape: "arrowUp", color: "#e6edf3", text: `BUY #${m.id}` }
          : { time: time as UTCTimestamp, position: "aboveBar", shape: "arrowDown", color: (m.pnl ?? 0) >= 0 ? UP : DOWN, text: `EXIT #${m.id}${m.pnl != null ? ` ${m.pnl >= 0 ? "+" : ""}${m.pnl.toFixed(2)}` : ""}` },
      );
    }
    plugin.current.setMarkers(out.sort((a, b) => (a.time as number) - (b.time as number)));
  }, [markers, version]);

  // The bot's open positions: entry, stop and target as price lines.
  useEffect(() => {
    const c = candle.current;
    if (!c) return;
    lines.current.forEach((l) => c.removePriceLine(l));
    const mk = (price: number | null, color: string, title: string) =>
      price == null ? [] : [c.createPriceLine({ price, color, lineWidth: 1, lineStyle: LineStyle.Dashed, axisLabelVisible: true, title })];
    lines.current = levels.flatMap((l) => [...mk(l.entry, "#8ab4f8", `ENTRY #${l.id}`), ...mk(l.stop, DOWN, "SL"), ...mk(l.tp, UP, "TP")]);
  }, [levels]);

  const badge =
    state === "live" ? { text: "LIVE", color: UP } : state === "connecting" ? { text: "CONNECTING", color: "#fab219" } : { text: "OFFLINE — reconnecting", color: DOWN };

  return (
    <div className="flex h-full flex-col">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-line px-3 py-2 text-xs">
        <div className="flex gap-0.5" role="group" aria-label="Timeframe">
          {CHART_TFS.map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setTf(t)}
              aria-pressed={tf === t}
              title={t === botTf ? "The bot trades on this timeframe" : undefined}
              className={`px-2 py-1 ${tf === t ? "bg-white/[0.08] text-ink" : "text-soft hover:text-ink"} ${t === botTf ? "underline decoration-accent decoration-2 underline-offset-4" : ""}`}
            >
              {t}
            </button>
          ))}
        </div>
        <div className="flex flex-wrap gap-0.5" role="group" aria-label="Indicators">
          {INDICATORS.map((i) => (
            <button
              key={i.id}
              type="button"
              onClick={() => setOn((p) => ({ ...p, [i.id]: !p[i.id] }))}
              aria-pressed={on[i.id]}
              className={`px-2 py-1 ${on[i.id] ? "bg-white/[0.08] text-ink" : "text-mute hover:text-soft"}`}
            >
              {"color" in i && <span className="mr-1" style={{ color: (i as { color: string }).color }}>■</span>}
              {i.label}
            </button>
          ))}
        </div>
        <button type="button" onClick={() => chartRef.current?.timeScale().scrollToRealTime()} className="ml-auto px-2 py-1 text-soft hover:text-ink" title="Jump to the latest candle">
          Latest ›
        </button>
        <span className="font-pixel text-[10px] tracking-wider" style={{ color: badge.color }}>
          ● {badge.text}
        </span>
      </div>
      <div className="relative min-h-0 flex-1">
        <div className="pointer-events-none absolute top-2 left-3 z-10 space-y-0.5 text-[11px]">
          <p className="font-pixel text-soft">
            {symbol} · {tf} · Binance spot
          </p>
          <span ref={legend} className="tabular-nums" />
        </div>
        <div ref={box} className="absolute inset-0" />
        {error && (
          <p className="absolute inset-x-0 top-1/2 z-10 mx-auto w-fit max-w-md -translate-y-1/2 border border-line bg-bg/90 p-4 text-center text-sm text-warning">
            No chart data: {error}
          </p>
        )}
      </div>
    </div>
  );
}
