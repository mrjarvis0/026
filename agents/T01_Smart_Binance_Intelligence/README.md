# T01 — Smart Binance Intelligence

A self-learning crypto trading agent with a live web dashboard. It works on **any** Binance pair, practices with **paper trading** ($1,000 virtual), tracks its own accuracy, and only unlocks **real trading** once it proves **70%+ accuracy over 50+ trades**.

## Features
- 🌐 Universal — trade/analyze any Binance spot pair (pick from dashboard)
- 📊 Live web dashboard (candlestick chart, signals, P&L, accuracy meter)
- 🧠 Self-learning strategy tuner (adjusts parameters from results)
- 📝 Paper trading with full trade history & metrics (accuracy, expectancy, Sharpe, drawdown, ROI)
- 💸 **Fee-aware paper PnL** — round-trip trading fees applied so simulated results are realistic
- 🎯 **Volatility-adaptive (ATR) stops & targets** + risk-based position sizing that shrinks in choppy tape
- 📈 **VWAP confluence** sub-signal on top of RSI/MACD/EMA/Bollinger/volume scoring
- 🪜 **Trailing stops** — lock in profit as price runs, never loosen a stop
- 🔬 **Loss reflection** — tags *why* each trade lost (which sub-signal, trend vs chop regime, exit type) and corrects that specific cause, not one blunt global dial
- 🔭 **Scenario foresight** — shows what conservative / standard / aggressive settings would each decide (bot still trades the standard one)
- 🌍 **Geo-block resilient** — auto-falls back to public Kraken data when Binance returns HTTP 451
- 🔒 Real trading locked behind the 70% accuracy gate
- 🛑 Emergency STOP + daily loss-limit circuit breaker

## Setup

```bash
cd T01_Smart_Binance_Intelligence
python -m venv venv
venv\Scripts\activate            # Windows
pip install -r requirements.txt
copy .env.example .env           # optional — only needed for real trading
```

## Run

```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 in your browser (landing page → **Open Terminal**, or
go straight to the dashboard at http://127.0.0.1:8000/terminal).

## How it works

1. **Pick a coin** from the dropdown (any Binance USDT pair).
2. Click **▶ Start** — the bot analyzes the market every ~12s and paper-trades.
3. Watch the **Accuracy Gate** climb. Real trading stays locked until 70%.
4. Once unlocked (and you've added API keys + a sub-account), you can enable real mode.

## Safety
- Paper mode uses **no real money** — prices are real, trades are simulated.
- Real trading requires your own Binance API keys (in `.env`, never committed).
- Use a **dedicated sub-account** with **withdrawals disabled**.
- Start with Binance **testnet** (`BINANCE_TESTNET=true`) before going live.

⚠️ **Not financial advice.** Crypto trading carries real risk of loss.

## Project layout
```
backend/
  main.py          FastAPI app (REST + WebSocket + serves dashboard)
  bot.py           Background trading loop
  config.py        Settings from .env
  data/            collector (ccxt), database (SQLite)
  analysis/        indicators, signals, risk
  strategy/        decision engine + self-learning tuner
  trading/         paper_engine, real_engine (locked), performance, fees (shared round-trip math, F2)
  safety/          circuit_breaker (emergency stop, loss limits), pause_flags, rule_book (docs/rules before every new entry)
frontend/          index.html, styles.css, app.js (canvas terminal)
  landing/         index.html (product landing page at /)
```

## The rule book at the door (2026-12-23)
`backend/safety/rule_book.py` stands before every new entry, spot and futures. It can only refuse; exits, stops, sizes and
the real-trading gate never see it.

- **Safety rules, always enforced:** R03 no stop, R06 fees and spread over 0.10 of the risk, R07 target under 1.5 times
  the risk, R11 no new trade around big news (30 min before; after it Fed 2 h, CPI 1 h, jobs, PCE and PPI 30 min; needs A006's
  calendar, without it T01 trades as before and logs that once), R12 three losses in a row (one hour off), R13 more than 3 % of the wallet at risk in open trades, R16 wallet
  20 % under its best. If they cannot be checked, the entry stays out.
- **Witnesses:** A009's rule engine is asked once per candle; the ids of the rules for and against go into the trade's
  `entry_context.rules`, to learn from later. Only a rule that passed its exam can stop a trade.
- Every refusal is in the activity log as `[RULES] ...`. On 15m R06 refuses most calm coins: their stop is so near that
  the fee alone is a quarter of the risk. Switch: `RULE_BOOK_ENABLED` in `.env` (default on).

## Roadmap (v2)

The next build phase turns this spot paper-trader into a **scalping-first,
multi-market auto-trader**. Full plan (scalping-first, foundation-first)
lives in [`T01_Smart_Binance_Intelligence.agent.md`](../T01_Smart_Binance_Intelligence.agent.md) §11.

**✅ Recently shipped** (foundation for the scalping build):
- **Fees + expectancy** — round-trip paper fees + expectancy metric (roadmap #1)
- **Adaptive ATR stops/targets** + volatility-scaled position sizing (roadmap #2)
- **VWAP + ATR + ADX indicators** and a VWAP confluence sub-signal (part of roadmap #6)
- **Trailing stops** to protect open profit (part of roadmap #12)
- **Kraken fallback** for public data when Binance is geo-blocked (HTTP 451)
- **Loss reflection** (roadmap #16) — per-trade loss attribution + targeted self-correction
- **Scenario predictions** — non-acting conservative/standard/aggressive foresight

**Still planned:**
- Dedicated **scalping profile** (1m/5m/30m, maker orders), **real-time WebSocket** data
- **Multi-timeframe** confluence, **Stochastic / volume-profile**, **chart-pattern & market-structure** detection
- **Multi-symbol scanner**, **exchange-native OCO/stop-limit**, a **backtester**, order reconciliation
- **Multi-strategy** engine (scalping/swing/trend) and a **futures + shorting** module

**Foundation track (F1–F4) — shipped:**
- **F1** — `.env.example` synced with every `config.py` knob (ATR/trailing/ADX/reflection/REAL_FEE/TRUSTED_HOSTS were missing)
- **F2** — shared fee math (`backend/trading/fees.py`); real fills now record **net-of-fee** PnL via `REAL_FEE_PCT`, same formula as paper
- **F3** — `param_history` audit table + `save_params(source, reason)` logging; `GET /api/params/history` surfaces every tuned change
- **F4** — bot heartbeat (`last_cycle_ts`, `consecutive_errors`); `GET /api/health`; N failed cycles in a row **auto-pause** the bot instead of trading on a stale feed
