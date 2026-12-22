import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";

// Spec rule 9: any readable text is at least 4.5:1 on black. Decoration (borders, bars, pips) is not checked.
const css = fs.readFileSync(new URL("../app.css", import.meta.url), "utf8");
const lum = (h) => { const c = [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)); return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]; };
const onBlack = (h) => (lum(h) + 0.05) / 0.05;
const vars = Object.fromEntries([...css.matchAll(/--(\w+):\s*(#[0-9a-fA-F]{6})/g)].map((m) => [m[1], m[2]]));

test("the five palette colours are readable on black", () => {
  for (const k of ["ink", "mist", "buy", "sell", "amb"]) assert.ok(onBlack(vars[k]) >= 4.5, `${k} ${vars[k]} is ${onBlack(vars[k]).toFixed(2)}:1`);
});

test("no rule sets a text colour (color, fill) from a hex literal below 4.5:1", () => {
  const bad = [];
  const textSelector = /(^|[\s,])(text\.|\.t\d+|\.axis|\.nowtxt)/; // an SVG `fill` is text colour only on text; on a shape it is decoration
  for (const rule of css.matchAll(/([^{}]+)\{([^}]*)\}/g))
    for (const d of rule[2].matchAll(/(?<![-\w])(color|fill):\s*(#[0-9a-fA-F]{6})/g)) if ((d[1] === "color" || textSelector.test(rule[1].trim())) && onBlack(d[2]) < 4.5) bad.push(`${rule[1].trim()} ${d[1]} ${d[2]}`);
  assert.deepEqual(bad, []);
});
