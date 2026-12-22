"""Operator's rule of 2026-12-22: T03 never trades on a timeframe shorter than 15 minutes.

Run: python -m pytest agents/T03_Strategy_Intelligence_Hub/tests/test_trade_rules.py -q
"""
import sys
from pathlib import Path

T03_ROOT = Path(__file__).resolve().parent.parent
if str(T03_ROOT) not in sys.path:
    sys.path.insert(0, str(T03_ROOT))

import yaml

from core.config import tradeable_timeframe
from core.futures.scalper import FuturesScalper


def test_short_or_unreadable_timeframes_are_raised_to_15m():
    got = [tradeable_timeframe(t) for t in ("1m", "5m", "15m", "1h", "1d", "?")]
    assert got == ["15m", "15m", "15m", "1h", "1d", "15m"]


def test_the_scalper_cannot_be_configured_below_15m():
    for cfg in ({}, {"timeframe": "1m", "mtf_timeframes": ["1m", "5m", "15m", "1h"]},
                {"timeframe": "5m", "mtf_timeframes": ["1m", "5m"]}):
        bot = FuturesScalper(cfg)
        assert bot.timeframe == "15m"
        assert set(bot.mtf_tfs) <= {"15m", "1h"} and bot.mtf_tfs


def test_the_scalper_config_file_asks_for_nothing_shorter():
    cfg = yaml.safe_load((T03_ROOT / "agents" / "$009-scalper" / "config.yaml").read_text(encoding="utf-8"))
    assert all(tradeable_timeframe(t) == t for t in [cfg["timeframe"], *cfg["mtf_timeframes"]])
