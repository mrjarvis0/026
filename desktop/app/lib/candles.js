// Pure chart maths (no drawing): turns candles into pixel positions. The screen draws them as SVG.
export function niceTicks(min, max, n) {
  if (!(max > min)) return [min];
  const raw = (max - min) / n, pow = 10 ** Math.floor(Math.log10(raw)), f = raw / pow;
  const step = (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * pow;
  const out = [];
  for (let k = Math.ceil(min / step - 1e-9); k * step <= max + step * 1e-9; k++) out.push(+(k * step).toPrecision(12));
  return out;
}

// candles: [time, open, high, low, close, volume][]. The volume strip is the bottom `volH` pixels.
export function layout(candles, { w, h, volH, padL = 0, padR = 0, padT = 0 }) {
  if (!candles || !candles.length) return null;
  const lo = Math.min(...candles.map((c) => c[3])), hi = Math.max(...candles.map((c) => c[2]));
  const pad = (hi - lo) * 0.04 || hi * 0.01 || 1;
  const min = lo - pad, max = hi + pad, priceH = h - volH - padT;
  const y = (p) => padT + (priceH * (max - p)) / (max - min);
  const slot = (w - padL - padR) / candles.length;
  const vmax = Math.max(...candles.map((c) => c[5]));
  const bars = candles.map((c, i) => {
    const [, o, hh, ll, cl, v] = c;
    const bh = vmax > 0 ? ((volH - 4) * v) / vmax : 0;
    return { x: padL + slot * i + slot / 2, w: Math.max(1, slot * 0.7), up: cl >= o, wickTop: y(hh), wickBot: y(ll),
      bodyTop: y(Math.max(o, cl)), bodyH: Math.max(1, Math.abs(y(o) - y(cl))), volH: bh, volTop: h - bh };
  });
  return { bars, y, min, max, priceH, slot, inRange: (p) => p >= min && p <= max, ticks: niceTicks(min, max, 5).map((price) => ({ price, y: y(price) })) };
}
