"""Config and runtime paths for A013.

Other modules read the path constants as ``config.DB_PATH`` at call time (never ``from ... import DB_PATH``
and never as a default argument), so tests can point them at a temp directory.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

_CONFIG_FILE = Path(__file__).resolve().parents[1] / "config" / "arb.yaml"

# Repo-root data/arb/, like A005's data/market/. `data/` is gitignored.
DATA_DIR = Path(__file__).resolve().parents[3] / "data" / "arb"
DB_PATH = DATA_DIR / "arb.db"
LIVE_PATH = DATA_DIR / "live.json"
LOCK_PATH = DATA_DIR / "a013.lock"
HISTORY_DIR = DATA_DIR / "history"


@lru_cache(maxsize=1)
def load() -> dict:
    with open(_CONFIG_FILE, encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}
