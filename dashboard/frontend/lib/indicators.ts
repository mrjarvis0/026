// Standard chart indicators, computed in the browser from the candles on screen.
// Checked against T01's own on 1000 real BTCUSDT 1m bars: RSI, EMA 50 and MACD match exactly (EMA 200 to 0.007, a seeding
// difference). Bollinger uses the population stdev like TradingView; T01 uses the sample stdev, so its bands are ~1.3% wider.
import type { Candle } from "./binance";

export type Pt = { time: number; value: number };

const series = (c: Candle[], v: (number | null)[]): Pt[] =>
  v.flatMap((x, i) => (x == null || !Number.isFinite(x) ? [] : [{ time: c[i].time, value: x }]));

const ema = (v: (number | null)[], n: number): (number | null)[] => {
  const out: (number | null)[] = Array(v.length).fill(null);
  const k = 2 / (n + 1);
  let prev: number | null = null;
  let sum = 0;
  let seen = 0;
  for (let i = 0; i < v.length; i++) {
    const x = v[i];
    if (x == null) continue;
    if (prev == null) {
      sum += x;
      if (++seen === n) out[i] = prev = sum / n; // seeded with the SMA of the first n values
    } else out[i] = prev = x * k + prev * (1 - k);
  }
  return out;
};

export const closes = (c: Candle[]) => c.map((x) => x.close);

export function sma(c: Candle[], n: number): Pt[] {
  const out: (number | null)[] = Array(c.length).fill(null);
  let sum = 0;
  for (let i = 0; i < c.length; i++) {
    sum += c[i].close;
    if (i >= n) sum -= c[i - n].close;
    if (i >= n - 1) out[i] = sum / n;
  }
  return series(c, out);
}

export const emaPts = (c: Candle[], n: number): Pt[] => series(c, ema(closes(c), n));

export function bollinger(c: Candle[], n = 20, mult = 2) {
  const mid: (number | null)[] = Array(c.length).fill(null);
  const up = [...mid];
  const lo = [...mid];
  for (let i = n - 1; i < c.length; i++) {
    let m = 0;
    for (let j = i - n + 1; j <= i; j++) m += c[j].close;
    m /= n;
    let v = 0;
    for (let j = i - n + 1; j <= i; j++) v += (c[j].close - m) ** 2;
    const sd = Math.sqrt(v / n);
    mid[i] = m;
    up[i] = m + mult * sd;
    lo[i] = m - mult * sd;
  }
  return { mid: series(c, mid), up: series(c, up), lo: series(c, lo) };
}

/** VWAP anchored to each UTC day. */
export function vwap(c: Candle[]): Pt[] {
  let pv = 0;
  let vol = 0;
  let day = -1;
  return series(
    c,
    c.map((x) => {
      const d = Math.floor(x.time / 86400);
      if (d !== day) [day, pv, vol] = [d, 0, 0];
      pv += ((x.high + x.low + x.close) / 3) * x.volume;
      vol += x.volume;
      return vol > 0 ? pv / vol : null;
    }),
  );
}

export function rsi(c: Candle[], n = 14): Pt[] {
  const out: (number | null)[] = Array(c.length).fill(null);
  let gain = 0;
  let loss = 0;
  for (let i = 1; i < c.length; i++) {
    const d = c[i].close - c[i - 1].close;
    const g = Math.max(d, 0);
    const l = Math.max(-d, 0);
    if (i <= n) {
      gain += g / n;
      loss += l / n;
    } else {
      gain = (gain * (n - 1) + g) / n;
      loss = (loss * (n - 1) + l) / n;
    }
    if (i >= n) out[i] = loss === 0 ? 100 : 100 - 100 / (1 + gain / loss);
  }
  return series(c, out);
}

export function macd(c: Candle[], fast = 12, slow = 26, sig = 9) {
  const f = ema(closes(c), fast);
  const s = ema(closes(c), slow);
  const line = f.map((x, i) => (x == null || s[i] == null ? null : x - (s[i] as number)));
  const signal = ema(line, sig);
  const hist = line.map((x, i) => (x == null || signal[i] == null ? null : x - (signal[i] as number)));
  return { line: series(c, line), signal: series(c, signal), hist: series(c, hist) };
}
