"""The whale / smart-money list as its own files: BTC_whales.xlsx and BTC_WHALES.md.

    python whale_list.py

Organisations only, as publicly labelled by the sources. Unlabelled counterparties are listed by
address alone; nobody is identified.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

import addressbook
import signals

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eth"))
import xlsx  # noqa: E402

HERE = Path(__file__).resolve().parent
CHAIN = HERE / "data" / "chain"

KIND = {
    "silkroadFBIEntities": "Sarkar: US ne zabt kiye (Silk Road / FBI list)",
    "fbiDprk": "FBI ne North Korea (DPRK) se juda bataya",
    "elSalvador": "Sarkar: El Salvador",
    "mtGox": "Band exchange Mt. Gox (karzdaron ko lautane wale coins)",
    "indiaCovid": "Public donation fund",
}
PROTOCOL = ("circleBTC", "lorenzo", "lorenzo2", "merlin", "esbtc", "cygnus", "xlink", "xlinkLST", "bsquaredBTC", "bsquaredBRC20",
            "bitlayerBridge", "allo", "nexusbtc", "pstakeBTC", "hopeMoney", "hemiBTC", "stacksSBTC", "echoMBTC",
            "echoMonadEBTC", "tzbtc", "magpie", "ssiProtocol", "leadbtc", "bevm", "nerveNetworkBridge", "imbtc",
            "tronBTC", "twentyOneCo", "bimaCdp", "boringdao", "rosenBridge", "garden", "multibit", "obelisk",
            "unitbtc", "xbtc", "xrgb", "jbtc", "bitstable", "avalanche", "krakenBTC", "gateBtc", "bitgetBtc",
            "prosper", "chakra", "river", "magicEden", "mento", "echo")


def kind_of(entity: str) -> str:
    name = entity.split(" ")[0]
    if name in KIND:
        return KIND[name]
    if name in PROTOCOL:
        return "Protocol / bridge / wrapped-BTC custody"
    return "Exchange / custodian ka wallet"


def history(address: str) -> pd.DataFrame | None:
    path = CHAIN / "tx" / f"{address}.json"
    if not path.exists():
        return None
    d = json.loads(path.read_text(encoding="utf-8"))
    h = pd.DataFrame(d["txs"], columns=["txid", "time", "net_btc", "other", "other_btc"]).dropna(subset=["time"])
    h["time"] = pd.to_datetime(h.time, unit="s", utc=True)
    h.attrs["complete"] = d["complete_since_2020"]
    return h.sort_values("time")


def describe(row: dict, price: float, now: pd.Timestamp) -> dict:
    out = {
        "entity": row["entity"], "kind": kind_of(row["entity"]), "address": row["address"],
        "balance_btc": round(row["balance_btc"], 2), "balance_musd": round(row["balance_btc"] * price / 1e6, 1),
        "received_btc": round(row["received_btc"], 1), "tx_count": row["tx_count"], "source": row["source"],
        "explorer": f"https://mempool.space/address/{row['address']}",
    }
    h = history(row["address"])
    if h is None or h.empty:
        out["history"] = "itihas nahi liya (bahut vyast wallet ya abhi baaki)"
        return out
    recent = h[h.time >= now - pd.Timedelta("30D")]
    year = h[h.time >= now - pd.Timedelta("365D")]
    big_in, big_out = h.loc[h.net_btc.idxmax()], h.loc[h.net_btc.idxmin()]
    out.update({
        "history": "poora (2020 se)" if h.attrs["complete"] else "adhoora (sirf haal ka)",
        "first_seen": str(h.time.iloc[0])[:10], "last_active": str(h.time.iloc[-1])[:10],
        "net_30d_btc": round(float(recent.net_btc.sum()), 2), "net_365d_btc": round(float(year.net_btc.sum()), 2),
        "moves_500_plus": int((h.net_btc.abs() >= signals.WHALE_MOVE_BTC).sum()),
        "biggest_in_btc": round(float(max(big_in.net_btc, 0)), 1), "biggest_in_date": str(big_in.time)[:10] if big_in.net_btc > 0 else None,
        "biggest_out_btc": round(float(min(big_out.net_btc, 0)), 1), "biggest_out_date": str(big_out.time)[:10] if big_out.net_btc < 0 else None,
    })
    return out


COLUMNS = [("entity", "Naam (public label)"), ("kind", "Kis tarah ka"), ("address", "Bitcoin address"),
           ("balance_btc", "Balance BTC (aaj)"), ("balance_musd", "Balance $ million"), ("received_btc", "Kul mila BTC"),
           ("tx_count", "Transactions"), ("history", "Itihas"), ("first_seen", "Pehli baar (data me)"),
           ("last_active", "Aakhri hulchul"), ("net_30d_btc", "30 din ka net BTC"), ("net_365d_btc", "1 saal ka net BTC"),
           ("moves_500_plus", "500+ BTC wale transfer"), ("biggest_in_btc", "Sabse badi aamad BTC"),
           ("biggest_in_date", "Kab"), ("biggest_out_btc", "Sabse badi nikasi BTC"), ("biggest_out_date", "Kab nikasi"),
           ("source", "Label ka source"), ("explorer", "Chain par dekhein")]


def main() -> None:
    stats = [json.loads(l) for l in (CHAIN / "stats.jsonl").read_text().splitlines()]
    candles = signals.hourly_candles().dropna(subset=["close"])
    price, now = float(candles.close.iloc[-1]), candles.index[-1]
    large = sorted((r for r in stats if r["balance_btc"] >= 500 or r["received_btc"] >= 5000), key=lambda r: -r["balance_btc"])
    rows = [describe(r, price, now) for r in large]
    by_entity: dict[str, list] = {}
    for r in stats:
        e = r["entity"].split(" ")[0]
        agg = by_entity.setdefault(e, [kind_of(r["entity"]), 0, 0.0])
        agg[1] += 1
        agg[2] += r["balance_btc"]
    entities = sorted(by_entity.items(), key=lambda x: -x[1][2])

    moves = signals.whale_moves(1000)
    known = {r["address"] for r in stats}
    unknown = moves[(moves.net_btc < 0) & moves.other.notna() & ~moves.other.isin(known)]
    anonymous = (unknown.assign(got=-unknown.net_btc).groupby("other")
                 .agg(received_from_tracked=("got", "sum"), transfers=("got", "size"), first=("time", "min"),
                      last=("time", "max"), senders=("entity", lambda s: ", ".join(sorted(set(s))[:6])))
                 .sort_values("received_from_tracked", ascending=False).head(200))

    full = [[label for _, label in COLUMNS]] + [[r.get(k) for k, _ in COLUMNS] for r in rows]
    sheets = {
        "Entities": [["Naam", "Kis tarah ka", "Addresses", "Kul balance BTC", "Kul $ million"]]
        + [[e, k, n, round(b, 1), round(b * price / 1e6, 1)] for e, (k, n, b) in entities],
        "Bade wallets": full,
        "Bade transfers": [["Samay (UTC)", "Naam", "Address", "Net BTC (+ aaya, - gaya)", "Saamne wala address",
                            "Saamne wale ka label", "Apne hi andar?", "Transaction id"]]
        + [[m.time, m.entity, m.address, round(m.net_btc, 2), m.other, m.other_entity, "haan" if m.internal else "nahi", m.txid]
           for m in moves.itertuples()],
        "Anjaan paane wale": [["Address (pehchaan nahi)", "Tracked wallets se mila BTC", "Transfers", "Pehli baar", "Aakhri baar", "Kisse mila"]]
        + [[a, round(r.received_from_tracked, 1), int(r.transfers), r["first"], r["last"], r.senders] for a, r in anonymous.iterrows()],
        "Sabhi addresses": [["Naam", "Kis tarah ka", "Address", "Balance BTC", "Kul mila BTC", "Transactions", "Source"]]
        + [[r["entity"], kind_of(r["entity"]), r["address"], round(r["balance_btc"], 4), round(r["received_btc"], 2),
            r["tx_count"], r["source"]] for r in sorted(stats, key=lambda r: -r["balance_btc"])],
    }
    xlsx.write(HERE / "BTC_whales.xlsx", sheets)

    walked = sum(1 for r in rows if r.get("first_seen"))
    lines = [
        "# BTC whales aur bade holders (public labels)", "",
        f"Balance {now:%Y-%m-%d} ke aas-paas ke, BTC bhav ${price:,.0f}. Poori detail: `BTC_whales.xlsx`.", "",
        f"- Public address book se {len(stats)} addresses, {len(by_entity)} naam; kul balance {sum(r['balance_btc'] for r in stats):,.0f} BTC.",
        f"- Bade wallets (500+ BTC abhi ya 5000+ kabhi mile): {len(rows)}; inme {walked} ka transaction itihas liya.",
        f"- 1000+ BTC ke transfers: {len(moves)}.", "",
        "**Savdhani:** labels sources ke dawe hain, maine alag se saabit nahi kiye. Exchange ke wallet me",
        "grahakon ka paisa hota hai; wo 'exchange ki apni' dhan nahi. Aaj ka label 2020 me bhi sahi ho, zaroori nahi.",
        "Ye list aaj ke bade addresses se bani hai (hindsight). Kisi niji vyakti ki pehchaan nahi ki gayi.", "",
        "## Naam ke hisaab se (top 30)", "", "| Naam | Kis tarah ka | Addresses | Balance BTC |", "|---|---|---|---|"]
    lines += [f"| {e} | {k} | {n} | {b:,.0f} |" for e, (k, n, b) in entities[:30]]
    lines += ["", "## Sabse bade 40 wallets", "",
              "| Naam | Address | Balance BTC | Aakhri hulchul | 1 saal ka net BTC |", "|---|---|---|---|---|"]
    lines += [f"| {r['entity']} | `{r['address']}` | {r['balance_btc']:,.0f} | {r.get('last_active') or '-'} | "
              f"{'-' if r.get('net_365d_btc') is None else format(r['net_365d_btc'], ',.0f')} |" for r in rows[:40]]
    gov = [r for r in rows if r["entity"].split(" ")[0] in KIND]
    lines += ["", "## Sarkari / khaas wallets", "", "| Naam | Address | Balance BTC | Aakhri hulchul |", "|---|---|---|---|"]
    lines += [f"| {r['entity']} | `{r['address']}` | {r['balance_btc']:,.0f} | {r.get('last_active') or '-'} |" for r in gov[:30]]
    lines += ["", "## Sources", "", f"- [DefiLlama address book]({addressbook.DEFILLAMA})", f"- [Bitfinex wallets]({addressbook.BITFINEX})",
              "- Balance aur transactions: blockchain.com public API; links mempool.space ke."]
    (HERE / "BTC_WHALES.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"entities {len(by_entity)}, large wallets {len(rows)} (history {walked}), transfers 1000+ {len(moves)}, anonymous {len(anonymous)}")


if __name__ == "__main__":
    main()
