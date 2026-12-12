from agents.A013_Arbitrage_Detection_Intelligence.core.verify import normalize_wallets, verify_route

ALIASES = {"CKB": ["CKB", "ckb", "ckb2"]}
API3_MIXED = "0x0b38210ea11411557c13457D4dA7dC6ea731B88a"
API3_LOWER = "0x0b38210ea11411557c13457d4da7dc6ea731b88a"


def net(deposit=True, withdraw=True, contract=None, fee=1.0):
    return {"deposit": deposit, "withdraw": withdraw, "contract": contract, "fee": fee}


def test_normalize_reads_every_exchange_shape():
    out = normalize_wallets({
        "API3": {"networks": {"ERC20": {"deposit": True, "withdraw": True, "fee": 6.8,
                                        "info": {"addr": API3_MIXED}}}},                  # gate
        "CENT": {"networks": {"incentiv": {"deposit": True, "withdraw": True, "fee": 200.0,
                                           "info": {"contractAddress": ""}}}},            # kucoin, empty
        "CKB": {"networks": {"CKB": {"deposit": True, "withdraw": True, "fee": 0.002,
                                     "info": {"contractAddress": None}}}},                # bitget, native
        "LINK": {"networks": {"ERC20": {"deposit": True, "withdraw": False, "fee": 1.0,
                                        "info": {"chain": "Ethereum", "contract": "0x5149"}}}},  # xt
        "XYZ": {"networks": {}},
        "NONE": {"networks": None},
    })
    assert out["API3"]["ERC20"] == {"deposit": True, "withdraw": True, "contract": API3_MIXED, "fee": 6.8}
    assert out["CENT"]["incentiv"]["contract"] is None
    assert out["CKB"]["CKB"]["contract"] is None
    assert out["LINK"]["ERC20"]["contract"] == "0x5149" and out["LINK"]["ERC20"]["withdraw"] is False
    assert "XYZ" not in out and "NONE" not in out


def test_same_contract_different_case_ok():
    v = verify_route("API3", {"ERC20": net(contract=API3_MIXED)}, {"ERC20": net(contract=API3_LOWER)}, ALIASES)
    assert v.ok and v.network == "ERC20"


def test_same_ticker_different_contract_rejected():
    v = verify_route("AI", {"ERC20": net(contract="0xaaaa")}, {"ERC20": net(contract="0xbbbb")}, ALIASES)
    assert not v.ok and v.reason == "different_contract"


def test_deposit_closed_on_sell_side():
    v = verify_route("LIT", {"ERC20": net(contract="0xaaaa")}, {"ERC20": net(deposit=False, contract="0xaaaa")}, ALIASES)
    assert not v.ok and v.reason == "wallet_closed"


def test_withdraw_closed_on_buy_side():
    v = verify_route("LIT", {"ERC20": net(withdraw=False, contract="0xaaaa")}, {"ERC20": net(contract="0xaaaa")}, ALIASES)
    assert not v.ok and v.reason == "wallet_closed"


def test_no_common_network():
    v = verify_route("CENT", {"ERC20": net(contract="0xbbde")}, {"incentiv": net()}, ALIASES)
    assert not v.ok and v.reason == "no_common_network"


def test_native_in_alias_ok():
    v = verify_route("CKB", {"CKB": net()}, {"ckb2": net()}, ALIASES)
    assert v.ok


def test_native_not_in_alias_unverified():
    v = verify_route("CKB", {"CKB": net()}, {"ckb2": net()}, {})
    assert not v.ok and v.reason == "unverified_native"


def test_missing_wallet_data():
    assert verify_route("X", None, {"ERC20": net()}, ALIASES).reason == "no_wallet_data"
    assert verify_route("X", {"ERC20": net()}, {}, ALIASES).reason == "no_wallet_data"


def test_unknown_status():
    v = verify_route("X", {"ERC20": net(contract="0xaaaa")}, {"ERC20": net(deposit=None, contract="0xaaaa")}, ALIASES)
    assert not v.ok and v.reason == "wallet_unknown"


def test_coin_fee_returned():
    v = verify_route("API3", {"ERC20": net(contract=API3_MIXED, fee=6.8)}, {"ERC20": net(contract=API3_LOWER)}, ALIASES)
    assert v.coin_fee == 6.8
