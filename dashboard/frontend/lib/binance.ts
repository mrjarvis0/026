// Browser-side, keyless Binance market data: REST history + WebSocket live streams.
// Nothing here is stored or cached: every price, candle and book level on the desk is the exchange's own, as it arrives.
export type Candle = { time: number; open: number; high: number; low: number; close: number; volume: number }; // time = UTC seconds
export type BookLevel = [number, number]; // price, quantity
export type LiveState = "connecting" | "live" | "offline";

export const CHART_TFS = ["1m", "3m", "5m", "15m", "30m", "1h", "2h", "4h", "1d", "1w"] as const;
export const pair = (symbol: string) => symbol.replace("/", "");

const REST = "https://api.binance.com/api/v3";
// tried in turn when one gives nothing; :9443 failed to connect from this network on 2026-11-29
const WS = ["wss://data-stream.binance.vision/stream", "wss://stream.binance.com:443/stream"];

type Kline = (string | number)[];
const toCandle = (k: Kline): Candle => ({
  time: Math.floor(Number(k[0]) / 1000),
  open: Number(k[1]),
  high: Number(k[2]),
  low: Number(k[3]),
  close: Number(k[4]),
  volume: Number(k[5]),
});

/** Up to 1000 candles ending at `endMs` (or now). */
export async function loadCandles(symbol: string, tf: string, signal: AbortSignal, endMs?: number): Promise<Candle[]> {
  const end = endMs ? `&endTime=${endMs}` : "";
  const res = await fetch(`${REST}/klines?symbol=${pair(symbol)}&interval=${tf}&limit=1000${end}`, { signal, cache: "no-store" });
  if (!res.ok) throw new Error(`Binance answered HTTP ${res.status} for ${pair(symbol)} ${tf}`);
  return ((await res.json()) as Kline[]).map(toCandle);
}

export function kline(d: { k: { t: number; o: string; h: string; l: string; c: string; v: string } }): Candle {
  const k = d.k;
  return { time: Math.floor(k.t / 1000), open: +k.o, high: +k.h, low: +k.l, close: +k.c, volume: +k.v };
}

/**
 * One combined-stream socket. Reconnects with backoff, and drops a socket that has gone quiet for 10 s
 * (a half-open connection looks alive but delivers nothing). Returns a disposer.
 */
export function connectBinance(
  symbol: string,
  streams: string[],
  onMsg: (stream: string, data: any) => void,
  onState: (s: LiveState) => void,
): () => void {
  const query = `?streams=${streams.map((s) => `${pair(symbol).toLowerCase()}@${s}`).join("/")}`;
  let endpoint = 0;
  let got = false;
  let ws: WebSocket | null = null;
  let stopped = false;
  let tries = 0;
  let lastMsg = Date.now();
  let retry: ReturnType<typeof setTimeout> | undefined;

  const open = () => {
    onState("connecting");
    got = false;
    ws = new WebSocket(WS[endpoint] + query);
    ws.onopen = () => {
      tries = 0;
      lastMsg = Date.now();
    };
    ws.onmessage = (e) => {
      got = true;
      lastMsg = Date.now();
      onState("live");
      const m = JSON.parse(e.data);
      const name = String(m.stream).split("@").slice(1).join("@");
      onMsg(name, m.data);
    };
    ws.onclose = () => {
      if (stopped) return;
      onState("offline");
      if (!got) endpoint = (endpoint + 1) % WS.length;
      retry = setTimeout(open, Math.min(15000, 1000 * 2 ** tries++));
    };
    ws.onerror = () => ws?.close();
  };
  const watchdog = setInterval(() => {
    if (ws?.readyState === WebSocket.OPEN && Date.now() - lastMsg > 10000) ws.close();
  }, 3000);
  open();

  return () => {
    stopped = true;
    clearInterval(watchdog);
    clearTimeout(retry);
    if (ws) {
      ws.onmessage = ws.onclose = ws.onerror = null;
      ws.close();
    }
  };
}
