"""A halt is a transition of the market's own state field, whatever the exchange calls it."""
import pytest

from agents.A015_Exchange_Listing_Delisting_Intelligence.detectors.status_change import detect_status_change


def _change(exchange, old, new):
    return {"change_type": "changed", "exchange": exchange, "symbol": "FOO/USDT",
            "old_value": old, "new_value": new}


@pytest.mark.parametrize("exchange, key, live, halted", [
    ("binance", "status", "TRADING", "BREAK"),
    ("okx", "state", "live", "suspend"),
    ("gate", "trade_status", "tradable", "untradable"),
    ("coinbase", "status", "online", "delisted"),
    ("bitget", "status", "online", "offline"),
])
def test_each_exchange_state_field_is_read(exchange, key, live, halted):
    [report] = detect_status_change([_change(exchange, {"info": {key: live}}, {"info": {key: halted}})])
    assert (report["status_from"], report["status_to"]) == (live, halted)


def test_kucoin_boolean_trading_flag():
    [report] = detect_status_change([_change("kucoin", {"info": {"enableTrading": True}},
                                             {"info": {"enableTrading": False}})])
    assert report["status_to"] == "HALT"


def test_no_event_without_a_transition_into_a_halted_state():
    same = _change("okx", {"info": {"state": "suspend", "x": 1}}, {"info": {"state": "suspend", "x": 2}})
    resumed = _change("okx", {"info": {"state": "suspend"}}, {"info": {"state": "live"}})
    unknown = _change("okx", {"info": {}}, {"info": {"x": 1}})
    assert detect_status_change([same, resumed, unknown]) == []
