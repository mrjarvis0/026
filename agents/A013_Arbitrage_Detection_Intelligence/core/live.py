"""Atomic live.json writer: a reader (T05) sees the old file or the new one, never half a file."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path


def write_live(path: Path, doc: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(doc), encoding="utf-8")
    for attempt in range(5):          # Windows refuses to replace a file a reader has open at that instant
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.05)
