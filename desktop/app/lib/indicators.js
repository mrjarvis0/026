// MACD as TradingView shows it: the histogram is MACD minus signal. (KLineChart's own MACD doubles the histogram.)
export function ema(values, n) {
  const out = []; let sum = 0, prev = null;
  values.forEach((v, i) => { sum += v; prev = i < n - 1 ? null : i === n - 1 ? sum / n : (v - prev) * (2 / (n + 1)) + prev; out.push(prev); });
  return out;
}
export function macd(closes, [fast, slow, sig] = [12, 26, 9]) {
  const f = ema(closes, fast), s = ema(closes, slow), line = closes.map((_, i) => (f[i] === null || s[i] === null ? null : f[i] - s[i]));
  const from = line.findIndex((x) => x !== null), signal = from < 0 ? [] : ema(line.slice(from), sig);
  return line.map((m, i) => { if (m === null) return {}; const g = signal[i - from]; return g === null ? { macd: m } : { macd: m, signal: g, hist: m - g }; });
}
