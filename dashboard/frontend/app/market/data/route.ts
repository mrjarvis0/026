// A005's live snapshot, read from its file, and the operator's coin selection, written for A005 to pick up.
// Nothing is computed or cached here: a missing or stale file is reported as such.
import { readFile, rename, writeFile } from "node:fs/promises";
import path from "node:path";
import { ROOT } from "@/lib/fleet";
import { SYMBOL_RE } from "@/lib/t01";

export const dynamic = "force-dynamic";

const LIVE = path.join(ROOT, "data/market/live.json");
const SELECTED = path.join(ROOT, "data/market/selected.json");

const readJson = async (file: string) => JSON.parse(await readFile(file, "utf8"));

export async function GET() {
  const selected: string[] = (await readJson(SELECTED).catch(() => ({}))).symbols ?? [];
  try {
    const snap = await readJson(LIVE);
    return Response.json({ snap, ageMs: Date.now() - Date.parse(snap.as_of), selected });
  } catch {
    // missing, or caught between two writes: the page keeps its last copy and shows it as old
    return Response.json({ snap: null, ageMs: null, selected });
  }
}

export async function POST(req: Request) {
  // a cross-site form cannot send this content type without a preflight, which is never granted
  if (!req.headers.get("content-type")?.startsWith("application/json")) {
    return Response.json({ error: "Expected JSON." }, { status: 415 });
  }
  const symbol = String((await req.json().catch(() => ({})))?.symbol ?? "");
  if (symbol !== "" && !SYMBOL_RE.test(symbol)) return Response.json({ error: "Bad symbol." }, { status: 400 });
  try {
    const tmp = `${SELECTED}.${process.pid}.tmp`;
    await writeFile(tmp, JSON.stringify({ symbols: symbol ? [symbol] : [] }), "utf8");
    await rename(tmp, SELECTED);
    return Response.json({ ok: true });
  } catch (e) {
    // data/market/ is created by A005 on its first run
    return Response.json({ error: `Could not save the selection (${(e as Error).message}).` }, { status: 500 });
  }
}
