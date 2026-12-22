"""Biggest recent HOME (Defi App) transfers on Ethereum, from Etherscan (key in F:\\026\\.env, never printed).

    python home_top_transfers.py [pages]     1000 transfers a page, newest first; default 10 pages

Labels come only from A001's exchange list (agents/A001.../data/labels/evm_cex.csv, a claim by its source, not proven).
An address that is not on that list is "unlabelled", not "unknown whale". Etherscan has no free holder list, so this is
transfers, not balances. USD uses today's Binance HOME price, not the price at the time of the transfer.
"""
import csv
import json
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOME_ETH = "0x57B35fE5378248918d99c20a967304C47B79C207"
KEY = next(l.split("=", 1)[1].strip() for l in open(ROOT / ".env", encoding="utf-8") if l.startswith("ETHERSCAN_API_KEY="))
LABELS = {r["address"].lower(): r["distinct_name"] for r in csv.DictReader(open(
    ROOT / "agents/A001_Blockchain_Intelligence/data/labels/evm_cex.csv", encoding="utf-8"))}


def api(**p):
    for _ in range(3):
        try:
            url = "https://api.etherscan.io/v2/api?" + urllib.parse.urlencode({"chainid": 1, **p, "apikey": KEY})
            return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "026-research/1.0"}), timeout=40).read())
        except Exception:
            time.sleep(1)
    return {}


def name(addr, kind):
    return LABELS.get(addr.lower()) or ("contract" if kind.get(addr.lower()) else "unlabelled")


if __name__ == "__main__":
    pages = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    rows = []
    for page in range(1, pages + 1):
        r = api(module="account", action="tokentx", contractaddress=HOME_ETH, page=page, offset=1000, sort="desc").get("result")
        if not isinstance(r, list) or not r:
            break
        rows += r
        time.sleep(0.25)
    px = float(json.loads(urllib.request.urlopen("https://api.binance.com/api/v3/ticker/price?symbol=HOMEUSDT", timeout=30).read())["price"])
    t0, t1 = (datetime.fromtimestamp(int(rows[i]["timeStamp"]), timezone.utc) for i in (-1, 0))
    print(f"{len(rows)} transfers, {t0:%Y-%m-%d %H:%M} .. {t1:%Y-%m-%d %H:%M} UTC; HOME = {px} USDT now")
    amt = lambda t: int(t["value"]) / 10 ** int(t["tokenDecimal"])  # noqa: E731
    big = sorted(rows, key=amt, reverse=True)[:10]
    ends = {a.lower() for t in big for a in (t["from"], t["to"])}
    kind = {}
    for a in ends:  # is it a contract (pool, router, bridge) or a plain wallet?
        kind[a] = api(module="proxy", action="eth_getCode", address=a, tag="latest").get("result", "0x") not in ("0x", "")
        time.sleep(0.25)
    print("\nTOP 10 TRANSFERS")
    for i, t in enumerate(big, 1):
        print(f"{i:2}. {amt(t):>15,.0f} HOME  ~${amt(t) * px:>10,.0f}  {datetime.fromtimestamp(int(t['timeStamp']), timezone.utc):%m-%d %H:%M}  "
              f"{name(t['from'], kind)} {t['from']}  ->  {name(t['to'], kind)} {t['to']}  tx {t['hash']}")
    net = defaultdict(float)
    vol = defaultdict(float)
    for t in rows:
        net[t["to"].lower()] += amt(t)
        net[t["from"].lower()] -= amt(t)
        vol[t["to"].lower()] += amt(t)
        vol[t["from"].lower()] += amt(t)
    print("\nBUSIEST ADDRESSES IN THE WINDOW (volume in+out, net = in - out)")
    for a in sorted(vol, key=vol.get, reverse=True)[:10]:
        print(f"  {a}  volume {vol[a]:>15,.0f}  net {net[a]:>+15,.0f}  {LABELS.get(a, '')}")
