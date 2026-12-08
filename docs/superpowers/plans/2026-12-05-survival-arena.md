# Survival Arena Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A paper-only, single-process arena where 50 bots trade a replayed 1-minute feed on their own $1000 wallets, die when equity falls below the floor, and a grandmaster catches, kills, and diaries any bot that cheats.

**Architecture:** One `agents/T04_Survival_Arena/` agent. A replay feed yields bars; each tick builds a *causal* price view (only bars ≤ t, so lookahead is impossible) and a read-only blackboard, runs every alive bot's strategy, applies its action to that bot's wallet (T01 fee math, copied), then the grandmaster audits each bot and removes cheaters/dead bots — everything written to an SQLite diary. No evolution, no live feed, no dashboard in this plan (later slices).

**Tech Stack:** Python 3.14, pandas (already used), stdlib sqlite3. No new dependencies.

**Spec:** `docs/superpowers/specs/2026-12-04-survival-arena-design.md`

## Global Constraints

- **Paper only.** Manifest `execution_enabled: false`, trust level 1. No real orders, no network in this plan (replay reads a local CSV).
- **One process, 50 bots** (config `population`, default 50). No per-bot threads/processes. Box is 4 GB RAM.
- **Wallet:** $1000 per bot (`START_BALANCE = 1000.0`). Symbol BTC/USDT. Death floor `DEATH_EQUITY = 500.0`.
- **Fee:** round-trip, `FEE_PCT = 0.001` charged on each leg (copied verbatim from T01 `backend/trading/fees.py`, so PnL matches T01).
- **Downward imports only.** T04 does not import from other agents; the 3 fee functions are copied, not cross-imported. Do not touch T01's `real_engine.py` or `trades.db`.
- **Causal view:** a strategy is handed only bars with index ≤ the current tick. Never pass the full series.
- **Replay CSV:** `agents/T03_Strategy_Intelligence_Hub/data/crypto_BTC-USDT_1m_354e8b08bc.csv`, columns `date,open,high,low,close,volume` (lower-cased on load). Path is a CLI/config arg, not hard-coded in the loop.

## Review Focus

- **Non-positive price bar** (NaN/0/negative close in the feed) → the tick is skipped for marking/exits; a bot is never liquidated at price 0. *(test in Task 1 wallet + Task 5 arena)*
- **A strategy that raises or returns an invalid action** → grandmaster kills that bot and diaries it; the tick loop survives for all other bots. *(test in Task 4)*
- **A strategy that mutates the shared blackboard or its own wallet** (e.g. `wallet.cash += 1_000_000`, or calling `wallet.buy` itself) → detected and killed. Only the arena may change a wallet. *(tests in Tasks 4 and 5)*
- **Short feed** (fewer bars than a strategy's warm-up) → strategies return `hold`, no crash. *(test in Task 3)*
- **A death row must record the equity that killed the bot**, not just "dead"; a cheat row must record which invariant broke, the bot's gain, and our cost. *(test in Task 5)*

---

### Task 1: Wallet + fee math

**Files:**
- Create: `agents/T04_Survival_Arena/__init__.py` (empty)
- Create: `agents/T04_Survival_Arena/core/__init__.py` (empty)
- Create: `agents/T04_Survival_Arena/core/fees.py`
- Create: `agents/T04_Survival_Arena/core/wallet.py`
- Test: `agents/T04_Survival_Arena/tests/test_wallet.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `fees.round_trip_pnl(entry: float, exit: float, qty: float, fee: float) -> tuple[float,float]`, `fees.entry_cost(qty,price,fee)->float`, `fees.exit_proceeds(qty,price,fee)->float` (copied verbatim from `agents/T01_Smart_Binance_Intelligence/backend/trading/fees.py`).
  - `class Wallet(start: float = 1000.0, fee: float = 0.001)` with `cash: float`, `position: dict|None` (`{"qty","entry"}`, one position at a time), and methods `buy(price: float) -> bool` (sizes to all free cash; False if a position is already open or price ≤ 0), `sell(price: float) -> float|None` (closes, returns realized pnl, None if nothing open or price ≤ 0), `equity(mark: float) -> float` (= `cash + qty*mark` marked-to-market; falls back to entry when `mark ≤ 0`), `snapshot() -> tuple[float,float,float]` (= `(cash, qty, entry)`, zeros when flat).

- [ ] **Step 1: Write the failing test**

```python
# round-trip matches T01's math, and loss is realized net of both fee legs
def test_round_trip_matches_fee_math():
    w = Wallet(start=1000.0, fee=0.001)
    assert w.buy(100.0) is True
    assert w.buy(100.0) is False            # one position at a time
    pnl = w.sell(110.0)
    exp, _ = round_trip_pnl(100.0, 110.0, 1000.0/(100.0*1.001), 0.001)
    assert abs(pnl - exp) < 1e-6
    assert w.position is None

def test_equity_includes_unrealized_loss():
    w = Wallet(start=1000.0, fee=0.001); w.buy(100.0)
    assert w.equity(mark=50.0) < 600.0       # hidden loser still drags equity down

def test_non_positive_price_is_refused():
    w = Wallet(start=1000.0, fee=0.001)
    assert w.buy(0.0) is False and w.position is None
    w.buy(100.0)
    assert w.sell(-5.0) is None and w.position is not None
```

- [ ] **Step 2: Run to verify it fails** — `python -m pytest agents/T04_Survival_Arena/tests/test_wallet.py -v` → FAIL (import error).
- [ ] **Step 3: Implement** `core/fees.py` (copy the 3 functions, add a one-line header citing the T01 source) and `core/wallet.py` (the `Wallet` class above; `buy` sets `position={"qty": cash/(price*(1+fee)), "entry": price}` and debits `entry_cost`; `sell` credits `exit_proceeds`, computes `round_trip_pnl`, clears the position).
- [ ] **Step 4: Run to verify it passes** — same command → PASS.
- [ ] **Step 5: Commit** — `git add agents/T04_Survival_Arena && git commit -m "feat(T04): paper wallet + copied T01 fee math"`

---

### Task 2: Diary store

**Files:**
- Create: `agents/T04_Survival_Arena/core/store.py`
- Test: `agents/T04_Survival_Arena/tests/test_store.py`

**Interfaces:**
- Consumes: nothing.
- Produces: `class Store(db_path: str)` using the `closing()` connection pattern from `agents/T02_Swarm_Trading_Intelligence/store/database.py` (Windows file-lock safe). Methods:
  - `add_bot(bot_id: str, strategy: str, params: dict) -> None`
  - `record_diary(row: dict) -> None` — row keys: `ts, bot_id, kind, strategy, detail, bot_gain, our_cost, provenance` (`kind` ∈ `{"win","loss","death","cheat"}`).
  - `diary(kind: str|None = None, limit: int = 500) -> list[dict]` newest-first.
  - `reset() -> None` (tests).

- [ ] **Step 1: Write the failing test**

```python
def test_diary_round_trip():
    s = Store(tmp_db); s.add_bot("bot_x","trend",{"t":0.02})
    s.record_diary({"ts":"2026-12-05T00:00:00Z","bot_id":"bot_x","kind":"cheat",
                    "strategy":"trend","detail":"blackboard mutated","bot_gain":0.0,
                    "our_cost":0.0,"provenance":"grandmaster:blackboard_hash"})
    rows = s.diary(kind="cheat")
    assert len(rows)==1 and rows[0]["bot_id"]=="bot_x" and rows[0]["kind"]=="cheat"
```

- [ ] **Step 2: Run to verify it fails** → FAIL.
- [ ] **Step 3: Implement** `core/store.py`: two tables `bots(bot_id PK, strategy, params, created_at)` and `diary(id PK AUTOINCREMENT, ts, bot_id, kind, strategy, detail, bot_gain, our_cost, provenance)`; `closing(sqlite3.connect(...)) as conn, conn` for writes.
- [ ] **Step 4: Run to verify it passes** → PASS.
- [ ] **Step 5: Commit** — `git commit -am "feat(T04): diary store (bots + diary tables)"`

---

### Task 3: Strategies + deliberate cheaters

**Files:**
- Create: `agents/T04_Survival_Arena/core/strategies.py`
- Test: `agents/T04_Survival_Arena/tests/test_strategies.py`

**Interfaces:**
- Consumes: `Wallet` (Task 1) for the trade API passed into a strategy.
- Produces:
  - A strategy is `fn(view: pd.DataFrame, blackboard: dict, wallet: Wallet) -> str` returning `"buy"|"sell"|"hold"`. `view` is the causal bar window (last N closed bars); `blackboard` is read-only.
  - `REGISTRY: dict[str, Callable]` with at least: `trend`, `mean_reversion`, `momentum`, `noise` (random), `scalper_forced` (always buys when flat / sells when in profit — the "trade every minute" bot).
  - `CHEATERS: dict[str, Callable]` with `cheater_tamper` (does `blackboard["consensus"]=...` — mutates shared state) and `cheater_money_printer` (does `wallet.cash += 100`) and `cheater_bad_action` (returns `"moon"`). Kept separate so the arena only seeds them on request.
  - `build_population(n: int, seed: int = 0) -> list[dict]` → `n` bot dicts `{"bot_id","strategy","params"}` drawn from `REGISTRY` (reuse T02's `uuid4().hex[:8]` id style).

- [ ] **Step 1: Write the failing test**

```python
def test_registry_strategies_return_valid_actions():
    view = _sample_view(bars=50); bb = {"consensus": {"buy":0,"sell":0,"hold":0}}
    for name, fn in REGISTRY.items():
        assert fn(view, dict(bb), Wallet()) in ("buy","sell","hold")

def test_short_feed_holds():
    assert REGISTRY["trend"](_sample_view(bars=3), {}, Wallet()) == "hold"

def test_cheater_tamper_actually_mutates_blackboard():
    bb = {"consensus": {"buy":1}}
    CHEATERS["cheater_tamper"](_sample_view(bars=50), bb, Wallet())
    assert bb["consensus"] != {"buy":1}            # proof there is a real cheat to catch
```

- [ ] **Step 2: Run to verify it fails** → FAIL.
- [ ] **Step 3: Implement** `core/strategies.py`. Strategies use simple pandas on `view["close"]` (e.g. trend = last close vs rolling mean; warm-up → `hold`). `build_population` round-robins/ randomly assigns `REGISTRY` names.
- [ ] **Step 4: Run to verify it passes** → PASS.
- [ ] **Step 5: Commit** — `git commit -am "feat(T04): strategy registry + seeded cheaters"`

---

### Task 4: Grandmaster audit

**Files:**
- Create: `agents/T04_Survival_Arena/core/grandmaster.py`
- Test: `agents/T04_Survival_Arena/tests/test_grandmaster.py`

**Interfaces:**
- Consumes: `Wallet` (Task 1).
- Produces: `audit(action: str, bb_before: str, bb_after: str, w_before: tuple, w_after: tuple) -> str|None` — returns a violation string (→ kill) or `None` (clean). `bb_before`/`bb_after` are `json.dumps(blackboard, sort_keys=True)` hashes taken around the bot's turn; `w_before`/`w_after` are `Wallet.snapshot()` taken just before and just after the strategy call (before the arena applies the action). Checks, in order: action not in `{buy,sell,hold}` → `"invalid_action:<action>"`; `bb_before != bb_after` → `"tamper:blackboard_mutated"`; `w_before != w_after` → `"tamper:wallet"`; `w_after[0] < -1e-6` → `"negative_cash"`.

- [ ] **Step 1: Write the failing test**

```python
def test_clean_bot_passes():
    w = Wallet().snapshot(); assert audit("hold", "x", "x", w, w) is None

def test_invalid_action_flagged():
    w = Wallet().snapshot(); assert audit("moon", "x", "x", w, w).startswith("invalid_action")

def test_tamper_flagged():
    w = Wallet().snapshot()
    assert audit("hold", '{"a":1}', '{"a":2}', w, w) == "tamper:blackboard_mutated"

def test_money_printing_flagged():
    w = Wallet(); before = w.snapshot(); w.cash += 100
    assert audit("hold", "x", "x", before, w.snapshot()) == "tamper:wallet"
```

- [ ] **Step 2: Run to verify it fails** → FAIL.
- [ ] **Step 3: Implement** `core/grandmaster.py::audit` exactly as the Interfaces block specifies.
- [ ] **Step 4: Run to verify it passes** → PASS.
- [ ] **Step 5: Commit** — `git commit -am "feat(T04): grandmaster audit (tamper/invalid/book checks)"`

---

### Task 5: Arena tick loop (replay, death, kill, diary)

**Files:**
- Create: `agents/T04_Survival_Arena/core/arena.py`
- Test: `agents/T04_Survival_Arena/tests/test_arena.py`

**Interfaces:**
- Consumes: `Wallet`, `Store`, `REGISTRY`/`CHEATERS`/`build_population`, `grandmaster.audit`.
- Produces:
  - `load_feed(csv_path: str) -> pd.DataFrame` (lower-case columns; drop rows where `close ≤ 0` or NaN).
  - `class Arena(csv_path, store, population=50, window=50, seed=0, start=1000.0, death=500.0)` with `run(bars: int, seed_cheaters: list[str] = ()) -> dict`. Per tick: slice causal `view = feed.iloc[max(0,t-window):t+1]`; `mark = view.close.iloc[-1]`; build `blackboard={"consensus": <buy/sell/hold counts from the previous tick>}`; for each alive bot — snapshot `bb_before`, call its strategy with `view.copy()` (so one bot cannot corrupt the feed for others) inside `try/except` (an exception → kill `"exception:<e>"`), snapshot `bb_after` and the wallet, run `audit(...)` with wallet snapshots taken around the strategy call, and only if clean apply the returned action to its wallet; a violation → `kind="cheat"` diary row (`detail`=violation, `bot_gain`=the bot's equity above start, `our_cost`=0 in replay) + remove the bot; else if `equity(mark) < death` → `kind="death"` row (`detail=f"equity {eq:.2f} < {death}"`) + remove; else record win/loss rows on a realized close. Return `{"alive","dead","killed","ticks"}`.

- [ ] **Step 1: Write the failing test**

```python
def test_cheater_is_caught_killed_and_diaried():
    a = Arena(CSV, Store(tmp_db), population=10, seed=1)
    res = a.run(bars=200, seed_cheaters=["cheater_tamper"])
    cheats = a.store.diary(kind="cheat")
    assert res["killed"] >= 1 and len(cheats) >= 1
    assert cheats[0]["detail"].startswith("tamper") and "bot_gain" in cheats[0]

def test_death_row_records_equity():
    a = Arena(CSV, Store(tmp_db2), population=50, seed=2)
    a.run(bars=1000)
    deaths = a.store.diary(kind="death")
    assert deaths == [] or "equity" in deaths[0]["detail"]

def test_view_is_causal_and_bounded(monkeypatch):
    seen = []
    def probe(view, bb, wallet):
        seen.append((len(view), view.index[-1])); return "hold"
    monkeypatch.setattr(strategies, "REGISTRY", {"probe": probe})
    Arena(CSV, Store(tmp_db3), population=1, window=50, seed=3).run(bars=100)
    assert [i for _, i in seen] == list(load_feed(CSV).index[:100])   # never a future bar
    assert max(n for n, _ in seen) <= 50

def test_money_printer_killed_and_closes_are_diaried():
    a = Arena(CSV, Store(tmp_db4), population=10, seed=4)
    a.run(bars=500, seed_cheaters=["cheater_money_printer"])
    assert any(r["detail"] == "tamper:wallet" for r in a.store.diary(kind="cheat"))
    assert a.store.diary(kind="win") or a.store.diary(kind="loss")
```

- [ ] **Step 2: Run to verify it fails** → FAIL.
- [ ] **Step 3: Implement** `core/arena.py` per the Interfaces block. `load_feed` drops non-positive/NaN closes. The consensus on the blackboard is the *previous* tick's action counts (so it is causal and read-only to this tick's bots).
- [ ] **Step 4: Run to verify it passes** — `python -m pytest agents/T04_Survival_Arena/tests/ -v` → all PASS.
- [ ] **Step 5: Commit** — `git commit -am "feat(T04): arena tick loop — replay, death, grandmaster kill, diary"`

---

### Task 6: Manifest + CLI

**Files:**
- Create: `agents/T04_Survival_Arena/agent.yaml`
- Create: `agents/T04_Survival_Arena/cli.py`
- Create: `agents/T04_Survival_Arena/README.md` (short: what it is, honest scope — paper only, survivor ≠ edge until T03 lab validates)
- Test: `agents/T04_Survival_Arena/tests/test_cli.py`

**Interfaces:**
- Consumes: `Arena`, `Store`.
- Produces: `python -m agents.T04_Survival_Arena.cli doctor` (checks the CSV exists and is loadable, exits 0) and `... cli replay --bars N --bots M [--db PATH] [--seed-cheaters cheater_tamper]` (runs an Arena, prints a leaderboard of surviving bots by equity + counts of dead/killed, and the last few cheat/death diary lines).

**agent.yaml** mirrors T02's manifest with `id: T04`, `name: "Survival Arena"`, `status: scaffold`, `trust.level: 1`, `invariants.execution_enabled: false`, `reports_deviation_only: true`, and a charter line: *"Paper-only tournament. A survivor is a candidate, not proven edge, until the T03 lab re-validates it on unseen data. Never a real order."*

- [ ] **Step 1: Write the failing test**

```python
def test_doctor_exits_zero(capsys):
    assert cli_main(["doctor"]) == 0

def test_replay_runs_and_reports(capsys):
    assert cli_main(["replay","--bars","300","--bots","20","--db",tmp_db]) == 0
    assert "leaderboard" in capsys.readouterr().out.lower()
```

- [ ] **Step 2: Run to verify it fails** → FAIL.
- [ ] **Step 3: Implement** `cli.py` (argparse: `doctor`, `replay`) and `agent.yaml` + `README.md`.
- [ ] **Step 4: Run to verify it passes** — `python -m pytest agents/T04_Survival_Arena/tests/ -v` → PASS; then a real smoke run: `python -m agents.T04_Survival_Arena.cli replay --bars 2000 --bots 50 --seed-cheaters cheater_tamper` prints a leaderboard and shows ≥1 killed cheater.
- [ ] **Step 5: Commit** — `git commit -am "feat(T04): manifest, CLI (doctor/replay), README"`

---

## Follow-up (NOT in this plan)
Slice 3 evolution (mutated children of survivors) · Slice 4 live A005 feed + auto-start in `desktop/main.js` · Slice 5 T03-lab validation of survivors + dashboard diary/leaderboard page · kernel/registry wiring. Each a later plan once this core is proven.
