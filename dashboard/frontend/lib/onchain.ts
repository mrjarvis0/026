import { readFile, stat } from "node:fs/promises";
import path from "node:path";
import { ROOT } from "./fleet";

// Server-only, read-only view of A001. The heavy reads (its IntelligenceService and the scan of a001.db)
// happen in dashboard/backend/onchain_cache.py, which the supervisor runs after each ingest; this only
// reads the JSON it writes. Scanning the 350 MB store here froze the whole server (node:sqlite is synchronous).

const CACHE_FILE = path.join(ROOT, "data/dashboard/onchain.json");
const WEI = 10n ** 18n;

// Exact wei -> ETH as a number for display (BigInt keeps the integer part exact).
export const eth = (wei: string | bigint | number) => {
  const w = BigInt(typeof wei === "number" ? Math.round(wei) : wei);
  const neg = w < 0n;
  const a = neg ? -w : w;
  const v = Number(a / WEI) + Number(a % WEI) / 1e18;
  return neg ? -v : v;
};

// The shape is A001's own; fields are read defensively in the page.
type Snapshot = Record<string, any>;

export type Tx = { hash: string; block: number; from: string; to: string | null; eth: number };
export type Block = {
  number: number;
  time: string;
  txs: number;
  complete: boolean;
  reason: string;
  gasUsed: number | null;
  gasLimit: number | null;
  valueEth: number;
  top: Tx[];
};
export type ChainRecords = {
  selectiveGap: { blocks: number; header: number; kept: number };
  blocks: Block[];
  top: Tx[];
  labels: Record<string, string>;
  tokens: { token: string; n: number; senders: number; mints: number; burns: number }[];
  tokenTotal: number;
  nftTotal: number;
  txTotal: number;
  generatedAt: string | null;
};

const EMPTY: ChainRecords = {
  selectiveGap: { blocks: 0, header: 0, kept: 0 },
  blocks: [],
  top: [],
  labels: {},
  tokens: [],
  tokenTotal: 0,
  nftTotal: 0,
  txTotal: 0,
  generatedAt: null,
};
const NOT_BUILT = "no snapshot yet; it is written after A001's next ingest, or run: python -m dashboard.backend.onchain_cache";

// Re-read only when the supervisor has rewritten the file.
let cached: { mtime: number; data: { generated_at: string; service: Snapshot; records: ChainRecords } } | null = null;

async function loadCache() {
  const mtime = (await stat(CACHE_FILE)).mtimeMs;
  if (cached?.mtime !== mtime) cached = { mtime, data: JSON.parse(await readFile(CACHE_FILE, "utf8")) };
  return cached.data;
}

export const loadA001Service = (): Promise<Snapshot> =>
  loadCache().then(
    (c) => c.service,
    () => {
      throw new Error(NOT_BUILT);
    },
  );

export const loadChainRecords = (): Promise<ChainRecords> =>
  loadCache().then(
    (c) => ({ ...c.records, generatedAt: c.generated_at }),
    () => EMPTY,
  );
