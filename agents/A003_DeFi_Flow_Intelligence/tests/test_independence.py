"""Weakness fixes (2026-11-27): single-family flag, ToS guard, independent-label parsing. Each test names its defect."""
from pathlib import Path

import yaml

from agents.A003_DeFi_Flow_Intelligence.core.models import Finding, Provenance
from agents.A003_DeFi_Flow_Intelligence.detectors import mark_corroboration
from agents.A003_DeFi_Flow_Intelligence.evaluation import labels_extra as L

P = lambda fam: Provenance("D001", "u", "2026-11-27T00:00:00+00:00", "h" * 64, fam)  # noqa: E731


def test_single_family_deviation_says_so_and_two_families_do_not():
    one = Finding("DET-DEFI-FLOW-01", "x", "deviation", "Observed outflow.", provenance=[P("defillama"), P("defillama")])
    two = Finding("DET-DEFI-FLOW-01", "x", "deviation", "Observed outflow.", provenance=[P("defillama"), P("dexscreener")])
    quiet = Finding("DET-DEFI-FLOW-01", "x", "none_observed", "none", provenance=[P("defillama")])
    for f in (one, two, quiet):
        mark_corroboration(f)
    assert "single data family" in one.text and one.coverage["independent_families"] == 1
    assert "single data family" not in two.text and two.coverage["independent_families"] == 2
    assert quiet.text == "none"                                 # only deviations carry the caveat


def test_defillama_terms_are_declared_in_machine_config():
    cfg = yaml.safe_load((Path(__file__).resolve().parents[3] / "config" / "sources" / "a003.yaml").read_text(encoding="utf-8"))
    t = cfg["terms"]["defillama"]
    assert t["redistribution"] == "forbidden_without_consent" and t["use"] == "internal_research_only"


def test_loss_parser_converts_only_usd_and_never_native_coins():
    """Defect guarded: '~84 ETH' or '3BNB' read as dollars would fabricate $-sized labels."""
    assert L.usd(" ~$783K reported") == 783_000
    assert L.usd(" ~1,24M") == 1_240_000
    assert L.usd(" ~3.2K $BUSD") == 3_200
    assert L.usd(" ~84.59 ETH") is None and L.usd(" ~3BNB") is None and L.usd(" ~10.2BNB") is None


def test_label_mapping_is_exact_not_fuzzy_and_ignores_short_generic_names():
    protos = [{"slug": "onyx-protocol", "name": "Onyx Protocol", "category": "Lending"},
              {"slug": "newswap", "name": "Newswap", "category": "Dexs"}, {"slug": "cexy", "name": "Cexy", "category": "CEX"}]
    inc = [{"date": 1, "name": "OnyxProtocol", "loss_usd": 2e6}, {"date": 2, "name": "New", "loss_usd": 5e6},
           {"date": 3, "name": "Cexy", "loss_usd": 9e6}, {"date": 4, "name": "OnyxProtocol", "loss_usd": 1e3}]
    assert [e["slug"] for e in L.map_events(inc, protos)] == ["onyx-protocol"]


def test_heading_parser_reads_date_name_and_loss():
    md = "### 20230315 Foo - desc\n### Lost: ~$2.5M\n```sh\n```\n### 20230316 Bar - x\n### Lost: ~5 ETH\n"
    out = L.parse(md)
    assert [(o["name"], o["loss_usd"]) for o in out] == [("Foo", 2_500_000.0), ("Bar", None)]
