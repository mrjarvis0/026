"""Read the public Bitcoin chain (mempool.space) for the addresses in the book.

    python fetch_chain.py stats      -> data/chain/stats.jsonl (balance and totals per address)
    python fetch_chain.py history    -> data/chain/tx/<address>.json for the large, finite ones

Politely paced, resumable, read-only. Nothing is written anywhere but this folder.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import addressbook

CHAIN = Path(__file__).resolve().parent / "data" / "chain"
API = "https://mempool.space/api"
PACE_S = 0.6
SAT = 100_000_000
MAX_TX = 2500          # busier addresses (hot wallets) are listed but their history is not walked
MIN_BALANCE = 500      # BTC now, or
MIN_RECEIVED = 5000    # BTC ever received
START = 1577836800     # 2020-01-01: older history is not needed


def get(path: str):
    wait = 5
    for _ in range(8):
        time.sleep(PACE_S)
        try:
            req = urllib.request.Request(API + path, headers={"User-Agent": "research-client"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                return None
        except Exception:
            pass
        time.sleep(wait)
        wait = min(wait * 2, 120)
    raise OSError(f"gave up: {path}")


BATCH = "https://blockchain.info/balance?active="  # ~100 addresses a call


def stats() -> None:
    CHAIN.mkdir(parents=True, exist_ok=True)
    book = addressbook.load()
    rows = []
    for start in range(0, len(book), 80):
        part = book[start:start + 80]
        url = BATCH + "|".join(r["address"] for r in part)
        for attempt in range(5):
            time.sleep(3 + attempt * 20)
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "research-client"})
                with urllib.request.urlopen(req, timeout=90) as r:
                    got = json.loads(r.read())
                break
            except Exception as e:
                print(f"batch {start}: {type(e).__name__}", flush=True)
        else:
            got = {}
        for row in part:
            g = got.get(row["address"])
            if g:
                rows.append({**row, "tx_count": g["n_tx"], "received_btc": g["total_received"] / SAT,
                             "balance_btc": g["final_balance"] / SAT,
                             "sent_btc": (g["total_received"] - g["final_balance"]) / SAT})
        print(f"stats {start + len(part)}/{len(book)}", flush=True)
    (CHAIN / "stats.jsonl").write_text("".join(json.dumps(r) + chr(10) for r in rows), encoding="utf-8")
    print(f"stats done: {len(rows)} of {len(book)}", flush=True)


def selected() -> list[dict]:
    rows = [json.loads(l) for l in (CHAIN / "stats.jsonl").read_text().splitlines()]
    big = [r for r in rows if r["balance_btc"] >= MIN_BALANCE or r["received_btc"] >= MIN_RECEIVED]
    return sorted((r for r in big if r["tx_count"] <= MAX_TX), key=lambda r: r["tx_count"])


def compact(tx: dict, address: str) -> dict:
    """Net effect of one transaction on the address, and the largest other party."""
    inflow = sum(o["value"] for o in tx["vout"] if o.get("scriptpubkey_address") == address)
    outflow = sum(i["prevout"]["value"] for i in tx["vin"]
                  if i.get("prevout") and i["prevout"].get("scriptpubkey_address") == address)
    net = inflow - outflow
    others: dict[str, int] = {}
    if net < 0:
        for o in tx["vout"]:
            a = o.get("scriptpubkey_address")
            if a and a != address:
                others[a] = others.get(a, 0) + o["value"]
    else:
        for i in tx["vin"]:
            p = i.get("prevout")
            if p and p.get("scriptpubkey_address") and p["scriptpubkey_address"] != address:
                a = p["scriptpubkey_address"]
                others[a] = others.get(a, 0) + p["value"]
    top = max(others.items(), key=lambda x: x[1]) if others else (None, 0)
    return {"txid": tx["txid"], "time": tx["status"].get("block_time"), "net_btc": net / SAT,
            "other": top[0], "other_btc": top[1] / SAT}


RAWADDR = "https://blockchain.info/rawaddr/{}?limit=100&offset={}"


def compact_bc(tx: dict, address: str) -> dict:
    """The same record from a blockchain.com transaction."""
    mine_in = sum(i["prev_out"]["value"] for i in tx["inputs"] if (i.get("prev_out") or {}).get("addr") == address)
    mine_out = sum(o["value"] for o in tx["out"] if o.get("addr") == address)
    net = mine_out - mine_in
    side = ([(o.get("addr"), o["value"]) for o in tx["out"]] if net < 0 else
            [((i.get("prev_out") or {}).get("addr"), (i.get("prev_out") or {}).get("value", 0)) for i in tx["inputs"]])
    others: dict[str, int] = {}
    for a, v in side:
        if a and a != address:
            others[a] = others.get(a, 0) + v
    top = max(others.items(), key=lambda x: x[1]) if others else (None, 0)
    return {"txid": tx["hash"], "time": tx.get("time"), "net_btc": net / SAT, "other": top[0], "other_btc": top[1] / SAT}


def page(address: str, offset: int) -> dict:
    wait = 20
    for _ in range(7):
        time.sleep(2)
        try:
            req = urllib.request.Request(RAWADDR.format(address, offset), headers={"User-Agent": "research-client"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.loads(r.read())
        except Exception:
            time.sleep(wait)
            wait = min(wait * 2, 240)
    raise OSError("gave up")


def history() -> None:
    folder = CHAIN / "tx"
    folder.mkdir(parents=True, exist_ok=True)
    todo = sorted(selected(), key=lambda r: -r["balance_btc"])  # biggest holders first
    print(f"history for {len(todo)} addresses", flush=True)
    for n, row in enumerate(todo, 1):
        path = folder / f"{row['address']}.json"
        if path.exists():
            continue
        rows, offset, complete = [], 0, True
        try:
            while True:
                got = page(row["address"], offset)["txs"]
                rows += [compact_bc(t, row["address"]) for t in got if t.get("block_height")]
                offset += 100
                if len(got) < 100 or (got[-1].get("time") or 0) < START:
                    break
                if offset > MAX_TX:
                    complete = False
                    break
        except OSError:
            print(f"skipped {row['address']}", flush=True)
            continue
        path.write_text(json.dumps({"address": row["address"], "complete_since_2020": complete, "txs": rows}),
                        encoding="utf-8")
        if n % 20 == 0:
            print(f"history {n}/{len(todo)}", flush=True)
    print("history done", flush=True)


def history_small() -> None:
    """Wallets with few transactions, from a second public server (blockstream.info), same record."""
    folder = CHAIN / "tx"
    folder.mkdir(parents=True, exist_ok=True)
    todo = selected()  # sorted by tx count: quick ones first; files already there are skipped
    print(f"small histories: {len(todo)}", flush=True)
    for n, row in enumerate(todo, 1):
        path = folder / f"{row['address']}.json"
        rows, last, ok = [], None, True
        while not path.exists():
            url = f"https://blockstream.info/api/address/{row['address']}/txs/chain" + (f"/{last}" if last else "")
            got = None
            for attempt in range(5):
                time.sleep(1.5 + attempt * 30)
                try:
                    req = urllib.request.Request(url, headers={"User-Agent": "research-client"})
                    with urllib.request.urlopen(req, timeout=90) as r:
                        got = json.loads(r.read())
                    break
                except Exception:
                    pass
            if got is None:
                ok = False
                break
            rows += [compact(t, row["address"]) for t in got if t.get("status", {}).get("confirmed")]
            if len(got) < 25 or (got[-1]["status"].get("block_time") or 0) < START:
                break
            last = got[-1]["txid"]
        if ok and not path.exists():
            path.write_text(json.dumps({"address": row["address"], "complete_since_2020": True, "txs": rows}),
                            encoding="utf-8")
        if n % 20 == 0:
            print(f"small {n}/{len(todo)}", flush=True)
    print("small done", flush=True)


if __name__ == "__main__":
    {"stats": stats, "history": history, "history_small": history_small}[sys.argv[1]]()
