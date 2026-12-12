"""A scripted stand-in for core.market.Market: same interface, no network."""
from agents.A013_Arbitrage_Detection_Intelligence.core.types import Quote


def net(deposit=True, withdraw=True, contract=None, fee=1.0):
    return {"deposit": deposit, "withdraw": withdraw, "contract": contract, "fee": fee}


class FakeMarket:
    def __init__(self):
        self.now = 0.0                      # stamped on every book as "at"
        self.quotes: dict[str, dict[str, Quote]] = {}
        self.failed: list[str] = []
        self.wallet_data: dict[str, dict] = {}
        self.wallets_fail: set[str] = set()
        self.books: dict[tuple[str, str], dict] = {}
        self.book_calls: list[tuple[str, str]] = []
        self.book_error = False
        self.fee = 0.001

    def load(self):
        return list(self.quotes)

    def prices(self):
        return ({ex: dict(q) for ex, q in self.quotes.items() if ex not in self.failed}, list(self.failed))

    def wallets(self):
        return {ex: w for ex, w in self.wallet_data.items() if ex not in self.wallets_fail}

    def book(self, exchange, symbol, depth=20):
        self.book_calls.append((exchange, symbol))
        if self.book_error:
            raise ConnectionError("book gone")
        book = self.books[(exchange, symbol)]
        return {"bids": book["bids"], "asks": book["asks"], "at": self.now}

    def taker(self, exchange, symbol):
        return self.fee


def gap_market(coins=("CKB",), contracts=None):
    """gate sells at 1.00 and kucoin buys at 1.02: a 2 % gross gap, same ERC20 contract on both sides.
    A $50 round trip with 0.1 % fees gains 0.899 USDT. ``contracts`` overrides {coin: (gate, kucoin)}."""
    m = FakeMarket()
    for i, coin in enumerate(coins):
        sym = f"{coin}/USDT"
        m.quotes.setdefault("gate", {})[sym] = Quote(0.99, 1.0, 1e6)
        m.quotes.setdefault("kucoin", {})[sym] = Quote(1.02, 1.03, 1e6)
        gate_c, kucoin_c = (contracts or {}).get(coin, (f"0x{i + 1:040x}",) * 2)
        m.wallet_data.setdefault("gate", {})[coin] = {"ERC20": net(contract=gate_c)}
        m.wallet_data.setdefault("kucoin", {})[coin] = {"ERC20": net(contract=kucoin_c)}
        m.books[("gate", sym)] = {"bids": [[0.99, 1000]], "asks": [[1.0, 1000]]}
        m.books[("kucoin", sym)] = {"bids": [[1.02, 1000]], "asks": [[1.03, 1000]]}
    return m
