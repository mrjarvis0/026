import random

import pytest


@pytest.fixture(scope="session")
def csv_path(tmp_path_factory):
    """Synthetic 1-minute random walk (the real feed file is git-ignored), with two bad rows."""
    rng, price, lines = random.Random(7), 50000.0, ["date,Open,High,Low,Close,Volume"]
    for i in range(1500):
        price *= 1 + rng.gauss(0, 0.001)
        close = {10: "0", 20: ""}.get(i, f"{price:.2f}")
        lines.append(f"m{i},{price:.2f},{price:.2f},{price:.2f},{close},1")
    path = tmp_path_factory.mktemp("feed") / "feed.csv"
    path.write_text("\n".join(lines), encoding="utf-8")
    return str(path)
