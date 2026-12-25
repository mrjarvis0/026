# A007 — Public-Record Intelligence (partial)

> **Status: partial** — live-fetched on real public-record data, kernel-wired, 78 tests pass.
> Both detectors are **muted** (`maturity: implemented`): neither has had its error rate
> measured, so they record and never alert. Source: [`sources/mcp.md`](../../sources/mcp.md)
> `S119` (LuxAlgo Market Trackers, CC0).

```
python -m agents.A007_Public_Record_Intelligence.cli doctor       # contract vs code
python -m agents.A007_Public_Record_Intelligence.cli demo         # whole pipeline, offline
python -m agents.A007_Public_Record_Intelligence.cli poll         # today's publish
python -m agents.A007_Public_Record_Intelligence.cli poll --year 2026   # one event year
python -m agents.A007_Public_Record_Intelligence.cli findings [--ticker NVDA]
python -m agents.A007_Public_Record_Intelligence.cli coverage     # what windows were observed
pytest agents/A007_Public_Record_Intelligence/tests -q            # 78 tests
```

## What's built (2026-12-12)

| Layer | File | What it does |
| --- | --- | --- |
| ingestion | `ingestion/dumps.py` | HTTPS read of the CC0 dumps (`latest.json`, gzipped `snapshot-<YYYY>.json.gz`). Single-host allowlist, size cap, throttle, bounded retry, injectable fetcher. A failed or malformed fetch **raises** — never an empty list. |
| normalization | `normalization/cleaner.py` | Feed rows → canonical records. Owns the one judgement this agent makes: **side**. |
| store | `store/db.py` | SQLite (`data/processed/a007.db`): `congress_trades`, `insider_trades`, `fetch_coverage`. Rows out as dicts. |
| intelligence | `intelligence/cluster.py` | `DET-PUBREC-CLUSTER-01`, `DET-PUBREC-CORRELATION-01`. Both muted. |
| interfaces | `cli.py` | `doctor` / `demo` / `poll` / `findings` / `coverage`. |
| kernel | `bootstrap/adapters/a007.py` | Bus adapter — intents `latest_findings`, `coverage`; brain writes scoped to `public_record`. Registered in `bootstrap/wire.py`. |

## The three rules that make this agent honest

**1. Only SEC codes `P` and `S` carry a side.** A grant (`A`), option exercise (`M`), tax
withholding (`F`), gift (`G`), disposition to the issuer (`D`), conversion (`C`) and "other"
(`J`) are *not* a decision to buy or sell. An executive awarded shares did not choose to buy
them. **69 % of live insider rows have no side** and never reach a direction-matching detector.
Mapping them would invent trades the filings do not report.

**2. No symbol, no finding.** The feed leaves `ticker` null when the filing named no trading
symbol — **93 % of congressional rows** (bonds, funds, structured notes). Collecting them under
a null key would manufacture clusters out of unrelated assets.

**3. `known_at` on every finding.** Windows are built on *transaction* dates, but a
congressional trade is public only at its *filing* date — up to ~45 days later. A consumer
acting before `known_at` would be acting on hindsight. If any filing date is missing,
`known_at` is `None`: *cannot be determined*, not a guess.

Plus: a row the publisher flagged `needsReview` is not evidence, and a fetch that failed
records **no** coverage row — otherwise the store would license the claim "we looked at this
window and found nothing".

## Why one finding per congressional window, not per insider

Measured on real data (2026-12-12): one congressional sale of PG beside ten routine P&G
executive sales produced **ten** findings, each naming one executive. Read quickly that looks
like ten independent corroborations of one trade. It is one convergence containing ten
insiders — and the count is itself the fact, because a large issuer always has executives
selling, so breadth here is closer to a base rate than to a signal. The congressional side is
the rare event (152 rows in 2026 against 17,459 insider rows), so it anchors the finding.
After the change: 23 findings → 8 over the same data.

## Measured on real data (2026-12-12)

| | rows | no symbol | no side | publisher-flagged |
| --- | ---: | ---: | ---: | ---: |
| congress-trades, latest publish | 58 | 54 | 0 | 0 |
| insider-transactions, latest publish | 1,413 | 4 | 972 | 41 |
| congress-trades, 2026 shard | 152 | 66 | 2 | 0 |
| insider-transactions, 2026 shard | 17,459 | 89 | 12,098 | 657 |

8 findings, every one muted, every one citing House Clerk / Senate eFD / SEC EDGAR URLs.

**The feed's own last publish is 2026-09-07.** The dumps have not advanced since; polling today
returns that day's rows. That is upstream, not ours — `coverage` shows the real observation
date so it can never be mistaken for freshness.

## Scope

**In scope, built:** congressional trades (Senate eFD + House Clerk), insider transactions
(SEC Forms 3/4/5).

**In scope, not built:** 13F holdings, lobbying filings, campaign finance + PAC contributions,
patents, clinical trials, FDA drug events, congressional hearings. Two more the source carries
that belong here and are not yet in the scope list: **federal contracts/grants** (USAspending)
and **FINRA short-sale volume** — and **`committee-assignments`**, the join between who trades
and what their committee oversees, which is the most valuable unbuilt piece.

**Out of scope (routed elsewhere — do not duplicate):** futures positioning (COT) → `A006`;
Fed communications → `A006`; federal legislation → `A006`; Wikipedia pageviews → no owner yet.

## What this agent will never do

`execution_enabled: false`, `reports_deviation_only: true`, trust level 1. It reports observed
filings with receipts. It never says bullish, bearish, manipulation, or buy. Both detectors
stay muted until a backtest against a labelled window measures their error rate — there is no
`evaluation/` here yet, and that is the next real piece of work.
