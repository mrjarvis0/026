// shared helpers for the clean (non-dot) 026 screens. dots only for icons, LEDs and motion.
let c;
const INK = '#f4f4f2', MIST = '#8a8d93', LINE = 'rgba(255,255,255,.10)', BUY = '#3ddc97', SELL = '#ff5c5c', AMB = '#ffb020';
const R = rng(26);
const IC = {
 home:['....#....','...###...','..#####..','.#######.','#########','.##...##.','.##.#.##.','.##.#.##.','.#######.'],
 market:['.........','.......#.','.....#.#.','.#...#.#.','.#.#.#.#.','.#.#.#.#.','.#.#.#.#.','.#.#.#.#.','#########'],
 events:['....#....','...###...','..#####..','..#####..','..#####..','.#######.','#########','.........','....#....'],
 journal:['.#######.','##.....##','##.###.##','##.....##','##.###.##','##.....##','##.###.##','##.....##','.#######.'],
 agents:['####.####','####.####','####.####','####.####','.........','####.####','####.####','####.####','####.####'],
 lock:['..#####..','.##...##.','.#.....#.','.#.....#.','#########','#########','####.####','#########','#########'],
 up:['....#....','...###...','..#####..','.#######.','....#....','....#....','....#....','....#....'],
 down:['....#....','....#....','....#....','....#....','.#######.','..#####..','...###...','....#....'],
 hour:['#########','.#######.','..#####..','...###...','....#....','...#.#...','..#...#..','.#######.','#########'],
 check:['.........','........#','.......##','#.....##.','##...##..','.##.##...','..###....','...#.....','.........'],
 cross:['.........','.#.....#.','..#...#..','...#.#...','....#....','...#.#...','..#...#..','.#.....#.','.........']
};
function icon(n, x, y, p, col, a) { IC[n].forEach((row, j) => [...row].forEach((ch, i) => { if (ch === '#') dot(c, x + i * p + p / 2, y + j * p + p / 2, p * 0.4, col, a); })); }
function tx(s, x, y, size, col, o) { o = o || {}; c.font = (o.w || 400) + ' ' + size + 'px Bahnschrift'; c.fontStretch = o.st || 'normal'; c.letterSpacing = (o.ls || 0) + 'px';
  c.fillStyle = col; c.textAlign = o.a || 'left'; c.textBaseline = 'alphabetic'; c.fillText(s, x, y); return c.measureText(s).width; }
function line(x1, y1, x2, y2, col) { c.strokeStyle = col || LINE; c.lineWidth = 1; c.beginPath(); c.moveTo(x1, y1 + .5); c.lineTo(x2, y2 + .5); c.stroke(); }
function rr(x, y, w, h, r, fill, stroke, dash) { c.beginPath(); c.roundRect(x, y, w, h, r); if (fill) { c.fillStyle = fill; c.fill(); } if (stroke) { c.setLineDash(dash || []); c.strokeStyle = stroke; c.lineWidth = 1; c.stroke(); c.setLineDash([]); } }
const cub = (a, b, c2, d, t) => (1-t)**3*a + 3*(1-t)**2*t*b + 3*(1-t)*t*t*c2 + t**3*d;
// thin flowchart connector with arrowhead and a few moving dots (the animation frame)
function edge(x0, y0, x1, y1, col, o) { o = o || {}; const xm = (x0 + x1) / 2;
  c.strokeStyle = col; c.lineWidth = o.w || 1.6; c.setLineDash(o.dash || []); c.beginPath(); c.moveTo(x0, y0); c.bezierCurveTo(xm, y0, xm, y1, x1, y1); c.stroke(); c.setLineDash([]);
  if (o.arrow !== false) { c.fillStyle = col; c.beginPath(); c.moveTo(x1, y1); c.lineTo(x1 - 8, y1 - 4.5); c.lineTo(x1 - 8, y1 + 4.5); c.closePath(); c.fill(); }
  const n = o.dots == null ? 3 : o.dots; for (let i = 0; i < n; i++) { const t = .12 + (i + R() * .6) / (n + .3) * .76; dot(c, cub(x0, xm, xm, x1, t), cub(y0, y0, y1, y1, t), 1.7, '#fff', .85); } }
function chip(x, y, s, col, o) { o = o || {}; const w = tx(s, 0, -50, 12, col) + 18; rr(x, y, w, 22, 11, o.fill || null, col); tx(s, x + 9, y + 15.5, 12, col, { w: 600 }); return w; }
function bar(active) {
  T(c, '026', 40, 22, 4.4, INK);
  let nx = 170; [['home','Home'],['market','Market'],['events','Events'],['journal','Journal'],['agents','Agents']].forEach(([ic, n]) => {
    const on = n === active; icon(ic, nx, 26, 2.3, on ? INK : MIST); const w = tx(n, nx + 30, 42, 15, on ? INK : MIST, { w: on ? 600 : 400 });
    if (on) for (let k = 0; k < Math.round((w + 30) / 5); k++) dot(c, nx + k * 5 + 2, 58, 1.1, INK);
    nx += w + 74; });
  [3,5,2,6,4].forEach((h, i) => { for (let k = 0; k < h; k++) dot(c, 960 + i * 6, 44 - k * 5, 1.7, BUY, .95 - k * .08); });
  tx('Binance live, 3 s ago', 998, 42, 14, MIST);
  icon('lock', 1290, 24, 2.4, AMB); tx('Real orders locked', 1322, 42, 14, AMB);
  tx('Sample numbers, not live', W - 40, 66, 12, AMB, { a: 'right' });
  line(40, 78, W - 40, 78);
}
