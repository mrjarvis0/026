// A009's marks (indices into its own finished candles) placed on the chart's candles by open time. Pure.
export function placeMarks(m, candles, symbol, tf) {
  if (!m || !m.candles || m.symbol !== symbol.replace("/", "") || m.tf !== tf) return null; // old marks are never drawn on a new coin
  const at = new Map(candles.map((c, i) => [c[0], i]));
  const when = (i) => at.get(m.candles[i][0]);
  const zones = m.zones.filter((z) => z.state !== "filled").map((z) => ({ ...z, at: when(Math.max(0, z.i - 2)) ?? 0 }));
  return {
    trend: m.trend, zones, filled: m.zones.length - zones.length, evidence: m.evidence,
    breakouts: m.breakouts.filter((b) => when(b.i) !== undefined).map((b) => ({ ...b, from: when(b.from) ?? 0, to: when(b.i) })),
    swings: m.swings.filter((w) => when(w.i) !== undefined).map((w) => ({ ...w, at: when(w.i) })),
    fib: m.fib ? { ...m.fib, at: when(m.fib.from_i) ?? 0 } : null,
  };
}

// Right-hand labels in price order, at least `gap` pixels apart; `at` is where each one is written.
export function spread(labels, gap) {
  let prev = -Infinity;
  return [...labels].sort((a, b) => a.y - b.y).map((l) => ({ ...l, at: (prev = Math.max(l.y, prev + gap)) }));
}
