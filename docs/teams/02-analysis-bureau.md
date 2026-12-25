# 02 · Analysis Bureau (`R`) — samajhne wali team

[← Intelligence Team](01-intelligence-team.md) · [Teams](README.md) · *Next: [Trading Desk](03-trading-desk.md)*

> **Mission:** A ke facts aur stored data se **derive** karna — pattern, regime, risk, spread, correlation — aur Desk ko advisory output dena. Read-only, kabhi order nahi. Series letter `R` = Research/Reasoning (provisional).

## 1. Ye team alag kyun hai

A-series ke andar do cheezein mili thi: *raw jankari lana* aur *jankari se kuch nikalna*. Dono ke jhoothe hone ke tareeke alag hain:

- Collector galat ho to **source ya coverage** galat hota hai (stale feed, fetch fail).
- Analyst galat ho to **inference** galat hota hai (overconfidence, double-counting, look-ahead).

Isliye rules alag hain, aur inhe ek hi team me rakhne se collector standard ([01](01-intelligence-team.md) §1) analysts par fit nahi baithta. [Team Topologies](https://martinfowler.com/bliki/TeamTopologies.html) ki bhasha me R ek *complicated-subsystem* team hai: gehri specialist cheezein, jinka output Desk bina andar ghuse leta hai.

## 2. Analyst standard

| # | Niyam | Source |
|---|---|---|
| 1 | **Confidence ≤ sabse kamzor input.** Average nahi. | [AGENTS.md](../../AGENTS.md) §4 rule 1 |
| 2 | **Conflicts record hote hain, resolve nahi.** A001 aur A002 asahmat hon to dono output me. | §4 rule 2 |
| 3 | **Provenance split rehta hai.** Har input ki apni chain; merged chain nahi. | §4 rule 3 |
| 4 | **Independence underlying source se naapo, agent se nahi.** Do agents ek hi tweet se aaye ho sakte hain. | audit §4.6 |
| 5 | **Sirf bus / brain se input.** Apna external fetch nahi — warna wo A hai. | [README](README.md) §2 |
| 6 | **Correlation = hypothesis, verdict nahi**, jab tak har half apne maturity gate se pass na ho. | §4 rule 4 |
| 7 | **Output events me `confidence` + `ceiling` + `maturity` + `coverage`**, aur `evidence_refs` apne inputs ke event ids. | envelope ([05](05-handoffs-and-contracts.md)) |
| 8 | **Deviation / advisory shape.** "Position size 0.4%" theek; "buy karo" nahi. | `reports_deviation_only` |

## 3. Roster (folders abhi `A0NN` naam par; rename baad me)

| Naya ID | Abhi folder | Kaam (README se) | Inputs (kahan se) | Output (kis ko) | Overlap jo tay karna hai |
|---|---|---|---|---|---|
| `R01` | `A009_Technical_Pattern_Intelligence` | chart patterns, TA | **A005** OHLCV | T01/T03 ko advisory | T03 scanner (8 strategies) + T01 ke `signals.py` — **teen TA engines** |
| `R02` | `A010_Volatility_Regime_Intelligence` | volatility regime (calm/trending/choppy) | **A005**, A017 | R03, T01/T03 (regime gate) | T01 ka ATR/ADX regime gate, T03 MTF chop-detect |
| `R04` | `A013_Arbitrage_Detection_Intelligence` | cross-exchange spread, triangular FX | A005 (multi-exchange) | T Desk (alag gated arb job) | — |

**2026-12-25:** `R03` (A012 Risk) aur `R05` (A014 Correlation) operator ne hata diye, kabhi bane nahi. Risk T01 (`safety/rule_book.py`, `analysis/risk.py`) aur T03 (`core/live/risk.py`) me hai; correlation A002 me. A009 aur A013 ab bane hue hain.

## 4. Critical path: R team ko A005 se history chahiye

Audit ke "intended feeds" ke hisaab se R01–R05 sabka input A005 (Market Data) hai. A005 ab live data deta hai, par candle history save nahi karta; R agent ko backtest ke liye labelled history alag se chahiye ([AGENTS.md](../../AGENTS.md) §10). T03 ka `core/lab/data.py` downloader reuse karne par pehle socho.

## 5. Risk ka zimma

Alag risk agent nahi hai. T01 aur T03 apni limits khud lagate hain, aur `data/risk/pause_flags.json` naye trade rok sakta hai. Teesra engine mat banao.

## 6. Rename ka plan (abhi nahi, alag go-ahead par)

| Abhi | Baad me | Kya chhoona padega |
|---|---|---|
| `A009_…` | `R01_…` | folder naam, docs ke references, `sources/` ke "consumed by" columns |
| `A010_…` | `R02_…` | wahi |
| `A013_…` | `R04_…` | wahi |

**Blind substring replace nahi:** hamesha word-boundary (`\bA009\b`) + `A009_` prefix se (pehle `A01→A001` rename me hex addresses me `A01` ghus gaya tha).

## 7. Operator ke sawal

1. Letter `R` aur naam "Analysis Bureau" theek?
2. Freed A-IDs khaali ya reuse?

## 8. Is team ki kamiyan

[Gap register](06-gap-register.md): `G-R-01` … `G-R-04`, `G-A-02`.
