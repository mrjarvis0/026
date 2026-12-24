// Dot-matrix pieces. Dots are used only for icons, status LEDs, the 026 mark and motion (spec section 2).
import { html } from "../vendor/htm-preact.js";

// 9x9 bitmaps, copied from docs/superpowers/mockups/FINAL/dm2.js
export const ICONS = {
  home: ["....#....", "...###...", "..#####..", ".#######.", "#########", ".##...##.", ".##.#.##.", ".##.#.##.", ".#######."],
  market: [".........", ".......#.", ".....#.#.", ".#...#.#.", ".#.#.#.#.", ".#.#.#.#.", ".#.#.#.#.", ".#.#.#.#.", "#########"],
  events: ["....#....", "...###...", "..#####..", "..#####..", "..#####..", ".#######.", "#########", ".........", "....#...."],
  journal: [".#######.", "##.....##", "##.###.##", "##.....##", "##.###.##", "##.....##", "##.###.##", "##.....##", ".#######."],
  agents: ["####.####", "####.####", "####.####", "####.####", ".........", "####.####", "####.####", "####.####", "####.####"],
  lock: ["..#####..", ".##...##.", ".#.....#.", ".#.....#.", "#########", "#########", "####.####", "#########", "#########"],
  up: ["....#....", "...###...", "..#####..", ".#######.", "....#....", "....#....", "....#....", "....#...."],
  down: ["....#....", "....#....", "....#....", "....#....", ".#######.", "..#####..", "...###...", "....#...."],
  hour: ["#########", ".#######.", "..#####..", "...###...", "....#....", "...#.#...", "..#...#..", ".#######.", "#########"],
  check: [".........", "........#", ".......##", "#.....##.", "##...##..", ".##.##...", "..###....", "...#.....", "........."],
  cross: [".........", ".#.....#.", "..#...#..", "...#.#...", "....#....", "...#.#...", "..#...#..", ".#.....#.", "........."],
};

// 5x7 glyphs for the 026 mark, copied from FINAL/dm.js
const GLYPH = {
  0: [".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."],
  2: [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"],
  6: ["..##.", ".#...", "#....", "####.", "#...#", "#...#", ".###."],
};

const dotsOf = (rows, ox = 0) => rows.flatMap((row, y) => [...row].map((ch, x) => (ch === "#" ? html`<circle cx=${ox + x + 0.5} cy=${y + 0.5} r="0.4" />` : null)));

export const DotIcon = ({ name, size = 2.3, color = "currentColor" }) => {
  const rows = ICONS[name] || [];
  return html`<svg class="dot-icon" width=${9 * size} height=${rows.length * size} viewBox="0 0 9 ${rows.length}" fill=${color} aria-hidden="true">${dotsOf(rows)}</svg>`;
};

export const Mark026 = ({ pitch = 4.4 }) => html`<svg class="mark" width=${17 * pitch} height=${7 * pitch} viewBox="0 0 17 7" fill="currentColor" role="img" aria-label="026">${dotsOf(GLYPH[0], 0)}${dotsOf(GLYPH[2], 6)}${dotsOf(GLYPH[6], 12)}</svg>`;

// Live LED: five columns of dots. kind: live (green, moves) | stale (amber, still) | none (grey, still)
const WAVE = [3, 5, 2, 6, 4];
export const Wave = ({ kind }) => html`<svg class=${"wave " + kind} width="30" height="40" viewBox="0 0 5 6.4" fill="currentColor" aria-hidden="true">
  ${WAVE.flatMap((h, i) => Array.from({ length: h }, (_, k) => html`<circle style=${"--i:" + (i + k)} cx=${i + 0.5} cy=${6 - k} r="0.32" opacity=${0.95 - k * 0.1} />`))}
</svg>`;
