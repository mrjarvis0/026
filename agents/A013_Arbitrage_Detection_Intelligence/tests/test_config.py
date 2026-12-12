from agents.A013_Arbitrage_Detection_Intelligence import cli
from agents.A013_Arbitrage_Detection_Intelligence.core.config import load


def test_config_matches_spec():
    cfg = load()
    assert cfg["probe_size_usdt"] == 50
    assert cfg["min_net_pct"] == 0.3
    assert cfg["confirm_delay_s"] == 2
    assert cfg["rearm_cooldown_s"] == 60
    assert cfg["poll_interval_s"] == 3
    assert cfg["min_quote_volume"] == 200_000
    assert cfg["lane_top_n"] == 10
    assert cfg["lane_window_h"] == 24
    assert cfg["lane_min_episodes"] == 3
    assert cfg["lane_track_days"] == 7
    assert cfg["lane_track_cap"] == 30
    assert cfg["history_days"] == 60
    assert cfg["history_coins"] == 30
    assert list(cfg["exchanges"]) == ["gate", "kucoin", "bitget", "htx", "poloniex", "xt"]
    assert cfg["watch_only"] == ["binance", "okx", "bitrue", "digifinex"]
    assert cfg["exchanges"]["xt"]["bids_asks"] is True


def test_doctor_offline_ok(capsys):
    assert cli.doctor() == 0
    assert "[A013] doctor: OK" in capsys.readouterr().out
