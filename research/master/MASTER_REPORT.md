# Master final report: top 5 coins, 5 saal, 6 timeframes (2026-12-02)

Coins: **BTC, ETH, BNB, XRP, SOL** (market cap ke top 5, stablecoin aur tokenized loan chhod kar; CoinGecko, 2026-12-01).
Period: **2021-12-01 se 2026-11-30**. Timeframes: 1m, 5m, 15m, 1h, 4h, 1d.
Files: [MASTER_top5_research.xlsx](MASTER_top5_research.xlsx) (summary), `<COIN>_5yr_booms.xlsx` (har coin ke saare booms),
[BTC_whales.xlsx](../btc/BTC_whales.xlsx) aur [BTC_WHALES.md](../btc/BTC_WHALES.md) (whale list),
[PREREGISTRATION.md](PREREGISTRATION.md), [ETH report](../eth/REPORT.md).

## Chunk 0: seedha jawab

1. **Booms ki list pakki hai.** 33,951 booms aur 12,800 jude hue events: har ek ka samay, price aur move raw candles
   se milaya gaya, 0 galat. Bina simple jaanch ke koi daawa nahi.
2. **Boom aane se pehle ka sabse bharose layak ishaara: market pehle se hil raha ho.** 24 ghante ki range chaudi
   ho to agle 4 ghante me bada boom 4.1% ki jagah lagbhag **24–26%** baar aata hai (6 guna), paanchon coins me
   alag-alag, aur chhupaaye hue 2025–2026 data par bhi.
3. **Model simple niyam se behtar nahi.** "24h range sabse chaudi" akela 25.7% deta hai, boosted-trees model 24.2%.
   Yaani jo kaam karta hai wo volatility ka jhund hai; model ne usme kuch nahi joda.
4. **Upar ya neeche pehle se: lagbhag nahi.** Pooled 55.9%, coin-wise 47–60% (sirf 3 coins me 50% se upar
   saabit). Itna kam ki bharose se kuch banta nahi.
5. **Whales aur smart money (BTC, 2020–2026) boom ki chetavni me madad nahi karte.** Test me unhone model ko behtar nahi kiya.
6. **"Full perfect" detector nahi bana, aur data dekhte hue banna mumkin bhi nahi lagta.** Jo hai wo ek imaandar,
   jaancha hua "garam market me bada move aa sakta hai" signal hai, aage ka live test chal raha hai.

## Chunk 1: data

| Hissa | Files | Size | Source |
|---|---|---|---|
| ETH 1 saal (candles, futures, funding) | 663 | 41.7 MB | data.binance.vision, fapi |
| BTC 2020–2026 (candles, futures, funding) | 3,036 | 263.6 MB | data.binance.vision, fapi |
| ETH, BNB, XRP, SOL 5 saal candles | 2,136 | 566 MB | data.binance.vision |
| ETH, BNB, XRP, SOL 5 saal futures | 7,540 | ~85 MB | data.binance.vision |
| BTC on-chain whales, CFTC, CoinMetrics | 1,912 addresses, 360 hafte, 2,618 din | chhota | blockchain.com, CFTC, CoinMetrics |

Har zip Binance ke SHA-256 checksum se verified, koi key ya login nahi, kuch execute nahi hua. Chhoti pehli koshish me 304
files fail hui thi (server ne beech me roka); dobara chalane par sab aayi, 0 fail.
Gayab candles (1m): har coin me lagbhag 80 (Binance ki purani maintenance), jo booms ko bigaad na saken isliye data-gap
ke aar-paar koi move boom nahi ginta.

## Chunk 2: bugs jo mile aur theek hue (sab ek test ke saath)

| # | Bug | Kaise mila | Asar |
|---|---|---|---|
| 1 | Jude events me samay chhote boom ka, move% bade boom ka | "12 Mar 2020 +19.6% 2 min me" jahan raw me kuch hila hi nahi | 8% events ka samay galat (8 ghante tak) |
| 2 | Boom apni kam-se-kam seema se chhota (0.92% listed 1% rule me) | code padhte hue shak, phir naapa | 3% booms |
| 3 | Price 2 decimal par gol (XRP 0.5123 -> 0.51) | XRP jodte waqt | saste coins ke numbers bigadte |
| 4 | Data ke gap ke aar-paar ka move boom ginna | code review | 7 booms (BTC) |
| 5 | Whale study me threshold poore saal ka dekh kar (hindsight) | "74% upar" wala ishaara tootne par | 2 jhoothe whale nateeje |
| 6 | Bade boom ke peeche paas wale asli boom ka rukna | SOL 10 Jun 2023, 6.8% ka move chhoota | har coin me kuch candles |
| 7 | Alert na dene wale saal par report crash | pipeline toota | script |
| 8 | Coinbase par khali XRP candles ko "0% move" ginna | XRP milan kharab dikha | jaanch-script |

Ek galat daawa bhi tha jo maine kiya tha aur ab sahi hai: "11 Sep ko move CPI se pehle shuru hua" galat tha
(report ke baad +1.44%). Pehle bataya "5 Feb par exchange ka fark" asal me bug #1 tha.

## Chunk 3: boom kitne (final)

| Coin | 1m | 5m | 15m | 1h | 4h | 1d | Kul | Jude events | 3%+ events |
|---|---|---|---|---|---|---|---|---|---|
| BTC | 1,801 | 1,388 | 786 | 351 | 177 | 67 | 4,570 | 1,749 | 530 |
| ETH | 3,219 | 2,052 | 1,174 | 535 | 244 | 129 | 7,353 | 2,812 | 865 |
| BNB | 1,891 | 1,394 | 862 | 430 | 200 | 93 | 4,870 | 1,831 | 634 |
| XRP | 3,567 | 2,189 | 1,339 | 637 | 297 | 141 | 8,170 | 2,996 | 1,067 |
| SOL | 3,889 | 2,353 | 1,564 | 710 | 314 | 158 | 8,988 | 3,412 | 1,330 |

Boom = N candle ke andar kam se kam tay % aur aam utaar-chadhav ka tay guna (1m: 1%, 6x; 1d: 10%, 2x; poori
definition `research/eth/events.py`). Pump aur dump lagbhag barabar har coin me.

## Chunk 4: jaanch paanch tareeke se

| Jaanch | Nateeja (paanchon coins) |
|---|---|
| Har boom aur jude event raw candles se (samay, price, move, avadhi) | **0 mismatch** (33,951 + 12,800) |
| Alag likhe rule se "koi boom chhoota?" (1d, 4h, 1h, 15m) | **0 chhoota** |
| Doosre exchange se (Coinbase, jahan khali ho wahan OKX) | BTC 15/15, ETH 15/15, XRP 15/15, SOL 15/15, BNB 9/9 usi disha me; median fark 0.13–0.95 point |
| Jaanch-script khud: galat samay/price/move jaan-boojh kar daalna | har tarah ki galti pakdi gayi (test) |
| Excel ki andar ki values CSV se | 200 random rows, 0 mismatch |

BNB: Coinbase par listed nahi, 15 me 9 hi comparable mile. XRP/SOL me kuch bade moves (1 point se zyada) exchange-wick ki
wajah se alag; sabse bada fark 10 Oct 2025 ka XRP (Binance −53%, doosre par −34%).

## Chunk 5: patterns, paanchon coins me

| Pattern | BTC | ETH | BNB | XRP | SOL |
|---|---|---|---|---|---|
| US samay (12–17 UTC, IST 17:30–22:30) me 3%+ boom shuru | 42% | 42% | 34% | 32% | 38% |
| Utna hi market ki kul hulchul us samay me | 27% | 26% | 25% | 24% | 25% |
| 24 ghante ke andar phir boom | 45% | 50% | 52% | 57% | 61% |
| Bina pattern ke itna hota | 25% | 38% | 29% | 44% | 52% |
| BTC bhi kam se kam aadha hila | (khud) | 76% | 63% | 39% | 38% |

- US samay me booms **har coin me** hulchul ke hisse se zyada hain, lagbhag har saal me (2021 sirf ek mahina).
- Jhund me aana har coin me ittefaq se zyada hai, par asar chhota hai (BTC 20 point, SOL sirf 9 point).
- ETH aur BNB BTC ke saath chalte hain; XRP aur SOL zyada apne dum par.
- ETH par US data/Fed ke paas booms 8.5% banaam 1.4% aam (6 guna); ye sirf ETH ke 1 saal me naapa gaya.

## Chunk 6: smart money aur whales (BTC)

- **Address book:** public labels wale 1,912 addresses, 123 sansthayein (exchange, protocol, FBI/sarkari list, Mt. Gox), kul 15.3 lakh BTC.
  422 bade wallets, 290 ka poora transaction itihas (baaki 19 me aaj 0 BTC). 1000+ BTC ke 1,871 transfers, 137 anjaan paane wale
  (sirf address, pehchaan nahi). Balance dusre server se 12/12 match.
- **Event study** (agle 24h me boom, aam taur par 25.1%): whale transfer 25–27% (fark nahi), exchange me coins ki baadh 32% (haan),
  chain par bahut value ka hilna 36% (haan), market pehle se hil raha ho 36% (haan, sabse tez).
  Hindsight theek karne par "bahut whale transfers" aur "bade trades" wale pehle ke nateeje gayab ho gaye.
- **Model:** market data me smart money aur whale jodne se **koi fayda nahi**: 4h, 2025–26 test me market-only 18.2%, + smart money 15.6%,
  + whales 18.2% (nichli haden 10% / 3% / 6%); gain ka 95% range 0 ko kaatta hai.
- **Upar ka ishaara "top traders bahut short to boom upar"** pehle 74% dikha tha; sirf pichhle data se threshold lene par 42–63%, saal dar saal asthir.
- Seemayein: list aaj ke bade wallets se bani (hindsight); exchange wallet me grahakon ka paisa hota hai; CoinMetrics ke figures baad me badalte hain.

## Chunk 7: detector, aakhri parkh (ek hi baar, niyam pehle likhe)

Pooled model, paanchon coins, 4 ghante aage. Test: 2025-01..2026-11, sikhaya sirf 2024 se pehle ke data par.

| Coin | Alerts | Alert ke baad boom | Aam taur par | Nichli had | Seedha niyam | Direction |
|---|---|---|---|---|---|---|
| BTC | 80 | 20.0% | 3.2% | 13.0% | 16.7% | 51.6% fail |
| ETH | 136 | 26.5% | 5.7% | 19.6% | 25.0% | 56.2% pass |
| BNB | 82 | 23.2% | 3.5% | 15.4% | 28.6% | 59.6% pass |
| XRP | 141 | 34.0% | 5.3% | 26.3% | 36.2% | 56.8% pass |
| SOL | 160 | 16.2% | 3.0% | 11.3% | 15.1% | 54.2% fail |
| **Pooled** | **599** | **24.2%** | **4.1%** | **20.0%** | **25.7%** | **55.9% pass** |

24 ghante aage (pooled): 190 alerts, 60.0% banaam 19.3% (seedha niyam 63.0%).
Shaant ghanton me chetavni: pooled pass (61 alerts, 23.0%), har coin me akele "saboot kam".

**Mera nishkarsh:**
- Chetavni asli hai, paanchon coins aur chhupaaye data par: jo market pehle se hil raha hai, uske agle ghanton me bada move 5–6 guna zyada.
- Par ye volatility ka jhund hai: seedha niyam ussi ke barabar hai. Model aur smart money/whales isse behtar nahi.
- Direction 54–56% pooled: statistically 50% se upar, par coins saath chalte hain (5 swatantra test nahi) aur ye bahut chhota hai. 5 me se
  2 coins fail. Is par bharose se nahi chalna chahiye.
- Pichhle ETH/BTC kaam me fees ke baad koi timeframe paisa nahi bana paya; yahan paisa dobara test nahi hua.
- **Seedhi baat:** ye "kab bada move aa sakta hai" batata hai, "kis taraf" nahi, aur "paisa kamane layak" saabit nahi.

Sachchai ke liye: chhupa data (2025–26) kitni baar khula: master pooled test **1 baar**; BTC-akela test 2 baar (pehli baar bug wale labels par);
ETH early-warning test 1 baar. BTC 2025–26 aur ETH 2025-12..2026-11 pehle dekhe ja chuke the, isliye saaf coins BNB, XRP, SOL hain
(BNB 23.2%/3.5%, XRP 34.0%/5.3%, SOL 16.2%/3.0%: teeno pass).

## Chunk 8: live watcher (record-only)

`research/btc/watch.py`: har ghante market-data model ka score likhta hai, 4 ghante baad outcome bharta hai, koi trade/alert-action nahi.
Chala kar dekha, ek ghanta record hua (koi chetavni nahi). 30+ judged chetavniyan jama hone par hi koi nateeja nikalna.
Ye A005 me nahi judaa: A005 ka niyam "sirf measurement, koi bhavishyavani nahi" hai, aur ye signal abhi sirf research hai.

## Chunk 9: seemayein aur jo khula hai

- Coins aaj ke top 5 hain (survivorship). Paanchon coins saath chalte hain.
- BTC detector ke 2025–26 nateeje (pehle wale) bug-fix se pehle ke labels par the; master unko badalta hai.
- ETH ka early-warning nateeja bug-fix ke baad kamzor hua (3.4 se 2.7 guna), jo is signal ki nazuk hone ki nishani hai.
- US data/Fed ka asar sirf ETH ke 1 saal par naapa gaya; 5 saal ke calendar nahi liye.
- BNB ka doosre exchange se milan 9 events tak seemit.
- Autostart, desktop app me jodna, price alerts: nahi kiye.
- Whale detail sirf BTC ke liye.

## Chunk 10: dobara chalana

```
cd research/master
python fetch.py klines ; python fetch.py futures        # data (checksum verified)
for c in BTC ETH BNB XRP SOL: python study.py find $c ; python study.py verify $c
python detect.py valid ; python detect.py test          # test sirf ek baar
python master_excel.py
python -m pytest -q                                      # research/eth, btc, boom, master me
```
