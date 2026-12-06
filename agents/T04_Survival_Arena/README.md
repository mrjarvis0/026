# T04 Survival Arena

Paper-only. Many bots, one replayed BTC/USDT 1-minute feed, 1000 USDT paper wallet each.
Below 500 equity (open position included) a bot dies. A bot that touches its wallet, the
shared blackboard, or returns a bad action is killed and diaried.

    python -m agents.T04_Survival_Arena.cli doctor
    python -m agents.T04_Survival_Arena.cli replay --bars 2000 --bots 50 --seed-cheaters cheater_money_printer

## Honest limits
- Survival is not skill. Nothing here is validated edge; the T03 lab must re-test survivors.
- Fills at the bar close, fee 0.1 % per side, **no slippage**: real results would be worse.
- The "sandbox" is copies + audit, not a jail: a strategy doing `import os` is not stopped.
  Only authored strategies may run here.
- Not built yet: evolution, bots reading the shared consensus, A-series signals, live feed,
  1000-bot scale, dashboard, auto-start, fleet registration.
