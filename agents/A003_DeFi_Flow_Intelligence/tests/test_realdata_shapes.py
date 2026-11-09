"""Tests pinned to REAL payload shapes seen on 2026-11-08 (probed live), plus the features built from them."""
import os
import time

from agents.A003_DeFi_Flow_Intelligence import cli
from agents.A003_DeFi_Flow_Intelligence.core import demo_data
from agents.A003_DeFi_Flow_Intelligence.core.models import Provenance
from agents.A003_DeFi_Flow_Intelligence.detectors.coverage import stale_sources
from agents.A003_DeFi_Flow_Intelligence.evaluation.backtest import wilson
from agents.A003_DeFi_Flow_Intelligence.ingestion.raw import prune, save_raw
from agents.A003_DeFi_Flow_Intelligence.normalization import normalize
from agents.A003_DeFi_Flow_Intelligence.store.db import Store

PROV = Provenance("D002", "u", "2026-11-08T00:00:00+00:00", "h" * 64, "defillama")


def test_yield_chart_real_shape_becomes_daily_pool_history():
    payload = {"status": "success", "data": [
        {"timestamp": "2022-05-03T00:00:00.000Z", "tvlUsd": 11074372760, "apy": 3.6},
        {"timestamp": "2022-05-04T00:00:00.000Z", "tvlUsd": 11744709791, "apy": 3.6},
        {"timestamp": "bad", "tvlUsd": 1}, {"timestamp": "2022-05-05T00:00:00.000Z", "tvlUsd": -5}]}
    pools, dropped = normalize.yield_pool_history("747c1d2a-c668-4682-b9f9-296708a3dd90", payload, PROV)
    assert len(pools) == 2 and dropped == 2
    assert pools[1].ts - pools[0].ts == 86400 and pools[0].pool_id.startswith("yl:")


def test_stale_source_is_reported_not_silently_used():
    s = Store(":memory:")
    now = int(time.time())
    s.mark_observed("D001", "aave-v3", now - 5 * 86400)
    s.mark_observed("D001", "lido", now - 3600)
    stale = stale_sources(s, now)
    assert [x["subject"] for x in stale] == ["aave-v3"] and stale[0]["event"] == "system.source.stale"


def test_raw_retention_keeps_only_newest_and_removes_prov_files(tmp_path):
    for i in range(8):
        p = Provenance("D001", "u", f"2026-11-0{i + 1}T00:00:00+00:00", f"{i:064x}", "defillama")
        f = save_raw(f"{{\"i\": {i}}}".encode(), p, tmp_path)
        os.utime(f, (1_700_000_000 + i, 1_700_000_000 + i))
    assert prune(tmp_path, keep_per_source=3) == 5
    assert len(list(tmp_path.rglob("*.json"))) == 6      # 3 bodies + 3 prov files


def test_top_pools_selects_by_tvl_on_configured_chains_only():
    payload = {"data": [{"pool": "a" * 10, "chain": "Ethereum", "tvlUsd": 5}, {"pool": "b" * 10, "chain": "Ethereum", "tvlUsd": 9},
                        {"pool": "c" * 10, "chain": "Tron", "tvlUsd": 99}, {"pool": "d" * 10, "chain": "Base", "tvlUsd": "x"}]}
    assert cli._top_pools(payload, 5) == ["b" * 10, "a" * 10]


def test_wilson_interval_behaves_at_zero_and_full_counts():
    lo, hi = wilson(0, 100)
    assert lo == 0.0 and 0.03 < hi < 0.05          # rule-of-three territory
    assert wilson(0, 0) == (0.0, 1.0)
    lo, hi = wilson(20, 20)
    assert hi == 1.0 and lo > 0.8


def test_cli_summary_prints_counts_not_one_line_per_undeterminable_pool(capsys):
    s = Store(":memory:")
    for i in range(30):
        s.add_pools(demo_data.pool_series(f"p{i}", days=5))
    cli._print(__import__("agents.A003_DeFi_Flow_Intelligence.detectors", fromlist=["run_all"]).run_all(s))
    out = capsys.readouterr().out
    assert "30 x cannot_be_determined" in out and out.count("\n") < 6


def test_spoofed_symbol_stablecoin_is_not_used_for_peg():
    """Defect: DexScreener returned a fake 'USDC' (pulsechain, $0.0005, $4M liquidity). Only canonical contracts count."""
    canon = {"USDC": {"ethereum": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"}}
    real = {"chainId": "ethereum", "dexId": "uniswap", "pairAddress": "0xp1", "priceUsd": "0.9998", "liquidity": {"usd": 5e7},
            "baseToken": {"symbol": "USDC", "address": "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"}}
    fake = {"chainId": "pulsechain", "dexId": "pulsex", "pairAddress": "0xp2", "priceUsd": "0.0004929", "liquidity": {"usd": 4e6},
            "baseToken": {"symbol": "USDC", "address": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"}}
    thin = dict(real, pairAddress="0xp3", liquidity={"usd": 5000.0})
    _, pegs = normalize.dex_pairs({"pairs": [real, fake, thin]}, 1, PROV, canon, 1e6)
    assert [(p.venue, p.price) for p in pegs] == [("dex:ethereum:uniswap", 0.9998)]


def test_dexscreener_token_address_is_validated():
    import pytest
    from agents.A003_DeFi_Flow_Intelligence.sensors import dexscreener
    from agents.A003_DeFi_Flow_Intelligence.sensors.http import UnsafeRequest
    with pytest.raises(UnsafeRequest):
        dexscreener.token("../../etc/passwd", fetcher=lambda u: b"{}")
    dexscreener.token("0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48", fetcher=lambda u: b"{}")


def test_drain_scoring_flags_only_a_real_drop_and_ignores_gaps():
    """Defect guarded: z scored across a data gap, or an inflow counted as a drain."""
    from agents.A003_DeFi_Flow_Intelligence.evaluation.drain import _scored
    day = 86400
    rows = [[i * day, 1e6 * (1 + 0.01 * (i % 3))] for i in range(80)]
    rows.append([80 * day, rows[-1][1] * 0.5])
    s = _scored(rows)
    assert s[-1][2] < -0.4 and s[-1][1] is not None and s[-1][1] < -8
    gapped = rows[:60] + [[70 * day, 5e5]]                      # 10-day gap -> not a usable step
    assert all(x[0] != 70 * day for x in _scored(gapped))
