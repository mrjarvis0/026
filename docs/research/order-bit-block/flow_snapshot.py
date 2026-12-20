"""Smart-money PROXY snapshot for the top-20 Binance USDT perpetuals (public, read-only data).

Nothing here identifies institutions or whales. Every number is a public proxy:
  taker net flow  = 2 * taker-buy quote volume - total quote volume   (aggressive buyers minus aggressive sellers)
  OI change       = open interest (USD) now vs 4 h / 24 h ago
  top-trader L/S  = Binance 'top traders' position long/short ratio (accounts ranked by margin balance)
  global L/S      = all accounts' long/short ratio (the crowd)
Votes (-5..+5) use arbitrary dead-bands and are descriptive, not validated.
"""
import json, sys, time, urllib.request, concurrent.futures as cf
from datetime import datetime, timezone

F = "https://fapi.binance.com"; S = "https://api.binance.com"; CB = "https://api.exchange.coinbase.com"
STABLE = {"USDC", "FDUSD", "TUSD", "USDP", "DAI", "USD1", "USDE", "PYUSD", "USDS", "EUR", "AEUR", "RLUSD", "BUSD"}


def get(u):
    err = None
    for _ in range(3):
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=40).read())
        except Exception as e:
            err = e; time.sleep(1.0)
    return None


def sgn(x, band):
    return 0 if x is None or abs(x) < band else (1 if x > 0 else -1)


def net(rows, n):
    r = rows[-n:]
    qv = sum(float(x[7]) for x in r); tb = sum(float(x[10]) for x in r)
    return (2 * tb - qv), ((2 * tb - qv) / qv if qv else None)


def one(sym, base, fund):
    o = {"symbol": sym}
    k = get(f"{F}/fapi/v1/klines?symbol={sym}&interval=5m&limit=288")
    if not k or len(k) < 288:
        return {**o, "error": "futures klines"}
    o["px"] = float(k[-1][4])
    o["chg4h"] = (float(k[-1][4]) / float(k[-49][4]) - 1) * 100
    o["chg24h"] = (float(k[-1][4]) / float(k[0][1]) - 1) * 100
    for lab, n in (("1h", 12), ("4h", 48), ("24h", 288)):
        usd, ratio = net(k, n)
        o[f"fut_net_{lab}"] = usd; o[f"fut_ratio_{lab}"] = ratio
    sp = base[4:] if base.startswith("1000") and base[4:].isalpha() else base
    sk = get(f"{S}/api/v3/klines?symbol={sp}USDT&interval=5m&limit=288")
    if sk and len(sk) >= 288:
        for lab, n in (("4h", 48), ("24h", 288)):
            usd, ratio = net(sk, n)
            o[f"spot_net_{lab}"] = usd; o[f"spot_ratio_{lab}"] = ratio
        o["spot_px"] = float(sk[-1][4])
    oi = get(f"{F}/futures/data/openInterestHist?symbol={sym}&period=1h&limit=25")
    if oi and len(oi) >= 25:
        v = [float(x["sumOpenInterestValue"]) for x in oi]
        o["oi_usd"] = v[-1]; o["oi_chg4h"] = (v[-1] / v[-5] - 1) * 100; o["oi_chg24h"] = (v[-1] / v[0] - 1) * 100
    tp = get(f"{F}/futures/data/topLongShortPositionRatio?symbol={sym}&period=1h&limit=25")
    if tp and len(tp) >= 25:
        r = [float(x["longShortRatio"]) for x in tp]
        o["top_ls"] = r[-1]; o["top_ls_chg4h"] = (r[-1] / r[-5] - 1) * 100; o["top_ls_chg24h"] = (r[-1] / r[0] - 1) * 100
    gl = get(f"{F}/futures/data/globalLongShortAccountRatio?symbol={sym}&period=1h&limit=2")
    if gl:
        o["global_ls"] = float(gl[-1]["longShortRatio"])
    ta = get(f"{F}/futures/data/topLongShortAccountRatio?symbol={sym}&period=1h&limit=2")
    if ta:
        o["top_acc_ls"] = float(ta[-1]["longShortRatio"])
    o["funding_pct"] = fund.get(sym)
    cb = get(f"{CB}/products/{sp}-USD/ticker")
    if cb and "price" in cb and o.get("spot_px"):
        o["cb_price"] = float(cb["price"])
    # votes
    v1 = sgn(o.get("fut_ratio_4h"), 0.02)
    v2 = sgn(o.get("spot_ratio_4h"), 0.02)
    v3 = sgn(o["chg4h"], 0.0) if (o.get("oi_chg4h") or 0) >= 1.0 else 0
    v4 = sgn(o.get("top_ls_chg4h"), 5.0)
    v5 = 0
    if o.get("top_acc_ls") and o.get("global_ls"):   # account vs account: same definition on both sides
        v5 = sgn((o["top_acc_ls"] / o["global_ls"] - 1) * 100, 10.0)
    o["votes"] = {"fut_flow": v1, "spot_flow": v2, "oi_with_price": v3, "top_ls_trend": v4, "top_vs_crowd": v5}
    o["vote_sum"] = v1 + v2 + v3 + v4 + v5
    return o


def main(out):
    t0 = time.time()
    info = get(F + "/fapi/v1/exchangeInfo")
    coin = {s["symbol"]: s["baseAsset"] for s in info["symbols"]
            if s["contractType"] == "PERPETUAL" and s["quoteAsset"] == "USDT" and s["status"] == "TRADING"
            and s.get("underlyingType") == "COIN" and s["baseAsset"] not in STABLE}
    tk = [x for x in get(F + "/fapi/v1/ticker/24hr") if x["symbol"] in coin]
    tk = [x for x in tk if (float(x["highPrice"]) - float(x["lowPrice"])) / float(x["lastPrice"]) >= 0.005]
    tk.sort(key=lambda x: -float(x["quoteVolume"]))
    top = [x["symbol"] for x in tk[:20]]
    if len(sys.argv) > 2 and sys.argv[2] == "mcap":      # top-20 by market cap (CoinGecko), mapped to Binance USDT perps
        cg = get("https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=60&page=1") or []
        by_base = {}
        for s, b in coin.items():
            by_base[b.upper()] = s
            if b.startswith("1000") and b[4:].isalpha():
                by_base.setdefault(b[4:].upper(), s)
        top, skipped = [], []
        for c in cg:
            sym = by_base.get(c["symbol"].upper())
            if sym and sym not in top:
                top.append(sym)
            else:
                skipped.append(c["symbol"].upper())
            if len(top) == 20:
                break
        print("mcap skipped (stable/wrapped/no perp):", skipped)
    fund = {x["symbol"]: float(x["lastFundingRate"]) * 100 for x in (get(F + "/fapi/v1/premiumIndex") or [])}
    usdt_usd = get(f"{CB}/products/USDT-USD/ticker")
    basis = float(usdt_usd["price"]) if usdt_usd and "price" in usdt_usd else None
    rows = []
    with cf.ThreadPoolExecutor(6) as ex:
        for r in ex.map(lambda s: one(s, coin[s], fund), top):
            rows.append(r)
    for r in rows:
        if r.get("cb_price") and r.get("spot_px") and basis:
            r["coinbase_premium_pct"] = (r["cb_price"] / (r["spot_px"] * basis) - 1) * 100
        v24 = next((float(x["quoteVolume"]) for x in tk if x["symbol"] == r["symbol"]), None)
        r["quote_vol_24h"] = v24
    res = {"as_of_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "usdt_usd": basis, "secs": round(time.time() - t0, 1),
           "universe": ("top-20 by market cap (CoinGecko) that have a Binance USDT perpetual" if len(sys.argv) > 2 and sys.argv[2] == "mcap" else "top-20 Binance USDT perpetuals by 24h quote volume (stable-like and non-COIN excluded)"), "rows": rows}
    open(out, "w", encoding="utf8").write(json.dumps(res, indent=1))
    print("done", res["secs"], "s;", sum(1 for r in rows if "error" in r), "errors")


main(sys.argv[1])
