"""Raw capture (layer: ingestion). Every response is kept with provenance before anything is parsed."""
from __future__ import annotations

import json
from pathlib import Path

from agents.A003_DeFi_Flow_Intelligence.core.models import Provenance

RAW_ROOT = Path(__file__).resolve().parents[1] / "memory" / "raw"   # git-ignored runtime state


def save_raw(body: bytes, prov: Provenance, root: Path | None = None) -> Path:
    root = Path(root) if root else RAW_ROOT
    d = root / prov.source_id / prov.fetched_at[:10]
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{prov.response_hash[:16]}.json"
    path.write_bytes(body)
    path.with_suffix(".prov.json").write_text(json.dumps(prov.__dict__), encoding="utf-8")
    return path


def prune(root: Path | None = None, keep_per_source: int = 5) -> int:
    """Retention: keep only the newest `keep_per_source` raw bodies (+ their .prov.json) per source. Returns removed count."""
    root = Path(root) if root else RAW_ROOT
    removed = 0
    if not root.is_dir():
        return 0
    for src in (p for p in root.iterdir() if p.is_dir()):
        bodies = sorted((f for f in src.rglob("*.json") if not f.name.endswith(".prov.json")),
                        key=lambda f: f.stat().st_mtime, reverse=True)
        for f in bodies[keep_per_source:]:
            f.with_suffix(".prov.json").unlink(missing_ok=True)
            f.unlink(missing_ok=True)
            removed += 1
    return removed
