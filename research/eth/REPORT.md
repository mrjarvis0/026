# ETH ke pump aur dump: 1 saal ki research (2025-12-01 se 2026-11-30)

Excel: [ETH_boom_research.xlsx](ETH_boom_research.xlsx). Checklist: [REQUIREMENTS.md](REQUIREMENTS.md).

## Data
- Binance public data: ETH spot 1m, 5m, 15m, 1h, 4h, 1d; BTC 5m; ETH futures open interest, long/short,
  taker ratio (har 5 min) aur funding. 663 files, 41.7 MB, **har ek SHA-256 checksum se verified**.
- 1m me 525,600 candles: ek bhi gayab nahi.
- On-chain (rozana): exchange me aaya/gaya paisa, gas fees (CoinMetrics community), stablecoin supply (DefiLlama).
- US data/Fed ki tareekhen sarkari pages se (BLS, Federal Reserve). Fed ka 14:00 ET samay maana gaya hai.

## Boom kitne
| Timeframe | Pump | Dump |
|---|---|---|
| 1m | 312 | 294 |
| 5m | 196 | 191 |
| 15m | 102 | 113 |
| 1h | 42 | 53 |
| 4h | 22 | 23 |
| 1d | 9 | 10 |

1367 booms ko raw candles se alag se mila kar dekha: 0 mismatch. 1m–1h wale jodne par **517 events**;
3%+ wale 153 (76 pump, 77 dump); 5%+ wale 68 (34, 34). Sabse bada: +20.7% (2026-08-19).

## Wajah

**Data se kya dikhta hai (5%+ ke 68 events; ek event par kai label):**
| Label | Events |
|---|---|
| Poora market hila (BTC bhi) | 45 |
| Move ke dauran naya leverage (open interest +3%) | 15 |
| Leverage tootna: long liquidation / short squeeze | 11 |
| Data me saaf wajah nahi | 12 |
| Sirf ETH | 3 |
| US data/Fed ke paas | 5 |

**Khabron se (web research, source Excel me):** 68 me se 32 par khabar mili; bharosa: **high 2, medium 8,
low 22**. 36 par khabar dhoondhi nahi gayi ya mili nahi.

Baar-baar aane wali wajahein:
1. **Geopolitics ke elaan** (Iran par hamle taalna, ceasefire): sabse saaf, achanak.
2. **US ke aarthik data aur Fed** (CPI, jobs).
3. **Leverage ka tootna**: girawat ko bahut gehra karta hai (31 Jan: open interest −14%).
4. **Policy/ETF khabrein** (CLARITY Act, ETF inflows/outflows).
5. **Poore market ka risk-off** (AI/tech shares ki bikri).

Savdhani: ye mel hai, saboot nahi. Zyada-tar khabrein ghatna ke baad likhi gayi vyakhya hain, kai low-quality
sites se. 5 June ko jobs report ke pehle ghante me ETH par khaas asar nahi dikha, badi girawat baad me aayi.
GDELT news API ne rate limit ke karan sirf 1 event ki headlines di.

## Patterns (3%+ ke 153 events)
| Pattern | Naap |
|---|---|
| 12:00–17:00 UTC (**IST 17:30–22:30**, US khulne ka samay) me shuru | 45% (din ka sirf 21% hissa) |
| US data/Fed release ke paas | 8.5% banaam random samay ke liye 1.35% (lagbhag 6 guna) |
| Pichhle boom ke 24 ghante ke andar | 43% (bina pattern ke bhi 34% hota; jhund ka asar ~9 point) |
| BTC bhi kam se kam aadha hila | 72% |
| Move ke dauran open interest 3%+ gira | 8.5% (zyada-tar booms liquidation se shuru nahi hote) |

**Boom se pehle ka ghanta:** 24 ghante ki range zyada thi (median 5.1% banaam 4.0%), volume aur BTC ki
hulchul zyada. **Funding, open interest aur taker buy me khaas fark nahi.**

**Pump ya dump pehle se?** 9 cheezon me se sirf 1 (top traders ka long/short) me fark saabit hua. 9 tulna me
1 ittefaq se bhi aa sakta hai. **Is data se direction pehle nahi pehchani ja saki.**

## Early warning test
"Agle 4 ghante me 3%+ boom shuru hoga?" Sikhaya Dec–Jul par, parkha Aug–Nov par (ek baar).

| Tareeka | Alerts | Alert ke baad boom | Aam taur par | Kitna guna (95% nichli had) |
|---|---|---|---|---|
| Boosted trees, sab ghante | 58 | 16% | 5.7% | 2.7 (1.1) |
| Boosted trees, sirf shaant ghante | 24 | 17% | 5.0% | 3.3 (0.8) |
| Logistic, sab ghante | 68 | 7% | 5.7% | 1.3 (0.3) |
| Seedha niyam: 24h range chaudi | 29 | 7% | 5.7% | 1.2 (0) |

- Trees model sabse zyada in par tikta hai: 24h range, long/short ratio, din ka samay (training data par naapa).
- **Kamzor saboot:** shaant wala nateeja sirf 24 alerts (lagbhag 4 sahi) par hai aur uski nichli had 1 se neeche hai (matlab saabit nahi); doosra model (logistic) fail
  hai; 5 me se 4 alerts jhoothe; direction nahi batata. Ise live alert ya trading me lagane layak nahi maanta.

## Reverse engineering: boom aise banta dikhta hai
**Ye upar ke naapon ko jod kar mera anumaan hai, alag se saabit nahi kiya gaya.**
Market pehle se hil raha ho → US session ya koi bada elaan → BTC ke saath move → agar leverage zyada ho to
liquidations move ko lamba karti hain → agle 24 ghante me aur booms. Direction elaan ki khabar tay karti hai,
jo chart me pehle se nahi hoti.

## Audit aur sudhaar (2026-12-01, `audit.py`)
- **Badi galti mili aur theek hui (2026-12-01):** jude hue events me tareekh/samay pehle chhote boom ka tha,
  par move%, price aur avadhi bade boom ki. 517 me se 40 events (8%) ka samay galat tha, 8 ghante tak.
  `events.py` theek kiya, test joda, aur ye report aur Excel **dobara banaye**.
- Theek karne ke baad Coinbase milan: sabse bade 20 me 20 usi disha me, median fark 0.04, sabse bada 0.29
  point. Pehle bataya gaya "5 Feb par exchange ka fark" asal me isi galti se tha.
- 11 Sep: pehle likha tha ki move CPI report se pehle shuru hua; galat tha (report ke baad +1.44%).
- **Sudhaar:** "43% booms pichhle boom ke 24h me" akela adhoora tha. Random samay par bhi 34% hota
  (95% simulations 40% se neeche). Jhund wala asar asli hai (p≈0.004) par chhota: lagbhag 9 point.
- US samay (12–17 UTC): booms 45%, jabki market ki kul hourly range ka 28% usi samay me hai.

## Antim sudhaar (2026-12-02)
Boom-dhoondhne ke code me aur bugs mile aur theek hue (boom ki kam-se-kam seema, gap ke aar-paar move,
paas wale boom ka rukna). Isse ETH ka early-warning nateeja kamzor hua: sab ghante 3.4 se 2.7 guna,
shaant ghante 5.2 se 3.3 guna aur uski nichli had 0.8. Yaani ye ishaara saabit nahi hai. Patterns
(US samay 45%, US data 8.5% banaam 1.4%, jhund 42.5% banaam 34%) lagbhag wahi rahe.

## Seemayein
- Sirf 1 saal, sirf ETH; patterns doosre saal me badal sakte hain.
- Boom ki definition tay thresholds par hai; doosri definition se ginti badlegi.
- Order book aur liquidation ka purana data nahi tha.
- Early warning ka test data ab dekh liya gaya; usi par tuning khud ko dhoka hoga.

## Aage ka imaandar test
Early warning ko live chala kar sirf record karna (koi alert-par-action nahi): har warning aur uske 4 ghante
baad ka nateeja. 2–3 mahine me pata chalega ki ye fayda asli tha ya ittefaq.

## Chalana
```
cd research/eth
python download.py     # data (checksum verified)
python run_events.py   # booms
python patterns.py     # patterns + early warning
python by_direction.py # pump banaam dump
python build_excel.py  # Excel
python -m pytest test_eth.py -q
```
