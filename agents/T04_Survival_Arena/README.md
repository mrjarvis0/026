# T04 Survival Arena

Paper-only. Many bots, one replayed BTC/USDT feed as 15-minute candles (never shorter), 1000 USDT paper wallet each.
Below 500 equity (open position included) a bot dies. A bot that touches its wallet, the
shared blackboard, or returns a bad action is killed and diaried.

    python -m agents.T04_Survival_Arena.cli doctor
    python -m agents.T04_Survival_Arena.cli replay --bars 2000 --bots 50 --seed-cheaters cheater_money_printer
    python -m agents.T04_Survival_Arena.cli evolve --generations 8 --exam-bars 2880

Evolution: a bot that made money survives; other slots are half mutated children of the least-losing
bots (parents need 3 closed trades), half new bots. Bots may follow or fade last bar's crowd.
First real runs (3 periods, 2024-2026): evolved bots lost less than random ones in 15 of 15
comparisons, **only because they trade less** - the price move earned per trade was about 0
against about 1.8 fee. No profitable behaviour was found.

Lessons (a child corrects its parent's main mistake; `--no-lessons` turns it off) did **not** help
in the first test: 1 h candles, 3 periods, exam equity 953/958/1022 with lessons vs 950/982/1028 without.
On 1 h candles evolution beat random bots in only 1 of 3 periods. On 15 m all populations lost.

## Honest limits
- Survival is not skill. Nothing here is validated edge; the T03 lab must re-test survivors.
- Fills at the bar close, fee 0.1 % per side, **no slippage**: real results would be worse.
- Equity = cash + what selling the open position now would pay (exit fee included).
- No buy-and-hold baseline yet, so "in profit" is not compared with simply holding BTC.
- The "sandbox" is copies + audit, not a jail: a strategy doing `import os`, patching other
  modules, or looping forever is not stopped. Rewrites of the wallet class, strategy tables and
  fee math are detected, undone and the bot killed.
  Only authored strategies may run here.
- Not built yet: A-series signals, live feed,
  1000-bot scale, dashboard, auto-start, fleet registration.
