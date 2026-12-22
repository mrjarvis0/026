import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from agents.A003_DeFi_Flow_Intelligence import supply  # noqa: E402

BODY = (Path(__file__).parent / "fixtures" / "stablecoins_llama.json").read_bytes()
NOW = 1_800_000_000.0
DATA = json.loads(BODY)


def usd(sym, key="circulating"):
    return next(a for a in DATA["peggedAssets"] if a["symbol"] == sym)[key]["peggedUSD"]


def test_total_counts_only_dollar_pegged_assets():
    s = supply.snapshot(DATA, NOW)
    assert s["assets"] == 3                                   # USDT, USDC, NEWD; the euro coin is left out
    assert s["totalUsd"] == round(usd("USDT") + usd("USDC") + 5_000_000.0)


def test_regression_a_coin_without_a_previous_day_figure_is_not_money_that_arrived_today():
    s = supply.snapshot(DATA, NOW)
    expected = round((usd("USDT") - usd("USDT", "circulatingPrevDay")) + (usd("USDC") - usd("USDC", "circulatingPrevDay")))
    assert s["change24hUsd"] == expected and s["assetsInChange24h"] == 2


def test_biggest_mints_and_burns_are_listed():
    s = supply.snapshot(DATA, NOW)
    ch = {a["symbol"]: usd(a["symbol"]) - usd(a["symbol"], "circulatingPrevDay") for a in DATA["peggedAssets"] if a["symbol"] in ("USDT", "USDC")}
    assert s["topMinted"][0]["symbol"] == max(ch, key=ch.get) and s["topBurned"][0]["symbol"] == min(ch, key=ch.get)


def test_an_answer_with_no_dollar_stablecoins_is_an_error_not_a_zero():
    with pytest.raises(ValueError):
        supply.snapshot({"peggedAssets": [a for a in DATA["peggedAssets"] if a["pegType"] != "peggedUSD"]}, NOW)


def test_run_fetches_through_the_sensor_and_writes_the_file_atomically(tmp_path):
    out = supply.run(tmp_path, fetcher=lambda url: BODY, now=NOW)
    d = tmp_path / "data" / "home"
    assert [p.name for p in d.iterdir()] == ["stablecoin.json"]
    assert json.loads((d / "stablecoin.json").read_text())["totalUsd"] == out["totalUsd"]
    assert out["source"]["id"] == "D003" and "not a purchase" in out["source"]["note"]
