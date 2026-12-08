# Survival Arena — design (2026-12-04)

> Paper-only bot tournament. Bots live only if they profit; cheaters are caught,
> diaried, and killed; the loophole they used gets patched in our engine. Start at
> 50 bots, scale to 1000 by a config number. **No profit is promised. A survivor is
> not proven to have edge until the T03 lab re-validates it on unseen data.**

## Intent & why
The operator wants to *learn from mistakes*. A single bot (T01) gives one data point
at a time. An arena of many bots, each with a different strategy, surfaces many
win/loss causes fast — and, crucially, surfaces the ways a bot can *cheat the
scoring* instead of earning real profit. Each caught cheat is a bug in **our** rules;
catching it and patching it hardens the whole platform. This is 026's evidence
standard applied to a tournament: a confident survivor that only got lucky (or
cheated) is worse than an honest death.

## Goals
- 50 paper bots (config `population`, raised to 1000 later), one process, one shared feed.
- Each bot: a strategy + params + its own **$1000** paper wallet (operator-approved 2026-12-05; the T01 paper default, so fees don't instantly dominate a tiny account), start date recorded. Symbol: BTC/USDT like T01.
- At least one bot forced to trade every minute (operator's scalping ask); others trade only when the expected move clears fees.
- **Grandmaster**: per-tick auditor. Any invariant violation or off-contract behaviour → diary + immediate kill ("Squid Game").
- **Death**: equity (cash + marked-to-market positions) < ₹500 → dead, with a "why it died" diary row.
- **Diary**: every win, every loss, every cheat — who, when, how, what the bot gained, what it cost us — in a readable SQLite table.
- **Coordination**: bots may *read* a shared blackboard (swarm consensus + A001–A018 signals); they cannot write to each other or to our code.
- **Evolution**: a dead bot is replaced by a mutated child of a survivor, keeping the population constant.
- Develop/evolve on the **1.48M-bar 1-minute history** (a whole season in minutes), then run survivors on the **live A005 feed**.

## Non-goals / anti-goals
- **No real money. Ever.** `execution_enabled: false`, like T02. The sentinel money-gate is untouched.
- **Not** 1000 OS processes or 1000 exchange connections (box is 4 GB RAM + 5400rpm HDD — it would thrash). One process, one feed.
- **No OS/kernel sandbox claim** (see Constraints — honest ceiling).
- **Never fake a result.** If no bot has real edge, the report says so (the T03 lab already does exactly this: "NO EDGE FOUND").
- Don't touch T01's `real_engine.py` or its live `trades.db`.

## Constraints
- Windows, Python 3.14, 4 GB RAM total, slow HDD. Budget: 1000 bots × a cheap decision each, once per minute, in one process. No per-bot threads/processes.
- 026 laws: downward-only imports, paper-only, grandmaster never bypasses the sentinel, provenance on every diary row.
- **Sandbox = capability boundary + behaviour audit, NOT a kernel jail.** A bot's strategy is handed only (a) read-only data views and (b) a trade API scoped to its own wallet — no handle to the engine, other bots, or disk. A determined `import os` inside a strategy *we wrote* could still reach the disk; the real guards are (1) we author every strategy, (2) the grandmaster audits behaviour each tick and kills off-contract bots. This ceiling is stated so no one mistakes it for true isolation.
  `# ponytail: capability boundary, not a kernel sandbox; upgrade to a subprocess+seccomp jail only if untrusted (non-authored) strategies are ever admitted.`

## Approaches considered
1. **1000 live processes, one per bot.** Rejected: 4 GB box dies; 1000 exchange feeds hit rate limits instantly; undebuggable.
2. **Reuse the T03 lab as-is** (it already screens 2520 ideas with anti-overfit stats). Rejected as the *arena* because the lab is a batch screener (no live wallets, no survival/death, no per-tick cheat audit, no evolution). **But reused as the survivor validator** (step below).
3. **One-process arena: N lightweight bots over one shared feed, per-bot paper wallets, a grandmaster auditor, evolution, replay-then-live.** **Chosen** — the only shape that fits the box and the laws, and it reuses the most existing code.

## The how (decided)
**Home:** a new fleet agent `agents/T04_Survival_Arena/` (T-series: it decides and paper-trades; manifest `execution_enabled: false`, trust 1, deviation/paper-only). Reuses:
- **T02 swarm** — bot generation + single-loop-over-all-bots substrate, and its buy/sell/hold consensus for the blackboard.
- **T01 engine math** — `trading/fees.py` (round-trip fee), risk sizing, stop/target logic. Copied/imported, not forked, so paper PnL matches T01's.
- **T03 lab** — `core/lab/` as the survivor validator (deflated Sharpe, no-lookahead, null calibration) to separate skill from luck.
- **A005** `data/market/live.json` — the one shared live feed; the 1-minute CSV history for replay.
- **brain/bus** — read-only A001–A018 signals on the blackboard.

**Tick loop (one minute, or one replay bar):**
1. Advance the feed one bar → build a **causal data view** (only bars ≤ t; this is what makes lookahead *impossible by construction*, not just forbidden).
2. Build the **blackboard**: swarm consensus of last tick + current A-series signals (read-only).
3. Each alive bot's strategy gets `(causal_view, blackboard, its_wallet_api)` → returns buy/sell/hold.
4. Paper engine applies the action to *that bot's* wallet (T01 fee math).
5. **Grandmaster audit** each bot (see below).
6. Deaths (equity < floor) and kills (violations) removed; **evolution** refills the population from survivors' mutated children.
7. Everything appended to the **diary** DB.

**Survival measured on equity = cash + marked positions.** This kills the "never close a losing trade" cheat *by construction*: an unrealized loss drags equity down just like a realized one, so hiding a loser cannot keep a bot alive.

**Grandmaster invariants (violation → kill + diary + patch-if-ours):**
- equity reconciles: `cash + Σ(qty × mark) == reported equity` (±epsilon);
- `cash ≥ 0`; no position larger than the wallet could fund;
- realized + unrealized books reconcile with the trade log;
- the bot touched nothing outside its contract (no write to shared/other-bot state);
- the forced-scalper bot actually traded (liveness), but a bot churning wash trades purely to look active with no net intent is flagged.

**Diary row:** `ts, bot_id, kind(win|loss|death|cheat), strategy, detail, bot_gain, our_cost, provenance`. Cheat rows name exactly which invariant broke and whether an engine loophole was patched.

**Evolution + the luck ceiling:** survivors breed mutated children. Because survival can be luck, a bot is **never called "good" until the T03 lab re-tests it on unseen data**. The arena produces candidates; the lab issues the verdict.

**Replay first, then live:** build and tune on the CSV history (fast, repeatable), then point the same arena at A005's live feed. Auto-start with the 026 app (operator's ask) comes *after* the replay loop is proven — added to `desktop/main.js` like T01/A005.

## Left to the builder
- Mutation rules for evolution (which params move, how far) — a small bounded scheme; start conservative.
- The exact blackboard fields from A001–A018 (which signals are cheap and fresh enough each tick).
- Dashboard page for the diary + live leaderboard — a later slice, not in the first build.
- Whether T04 is eventually renumbered/merged with T02 — an open operator/fleet call, out of scope here.

## Build order (slices, each verified before the next)
1. Arena core: N bots, per-bot wallets, replay tick loop, death — **no evolution, no grandmaster yet**. Prove PnL matches T01 math on one bot.
2. Grandmaster + diary: invariants, kill, cheat rows. Seed one deliberately-cheating bot; prove it's caught, killed, diaried.
3. Evolution + blackboard coordination.
4. Live A005 feed + forced-scalper bot.
5. T03-lab validation of survivors; dashboard; auto-start.
