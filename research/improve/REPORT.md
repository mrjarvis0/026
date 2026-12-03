# Detector ko behtar karne ki koshish: nateeja (2 Dec 2026)

## Ek line me
Kai tareeke chalaye aur 5 anjaan coins par ek baar parkha. **Koi bhi model pass nahi hua.** Boom ki disha
(upar/neeche) 2025-26 me sikka uchhalne jaisi nikli.

## Anjaan coins ka imtihaan: ADA, LINK, AVAX, LTC, DOT (aakhri aur sabse saaf)
Data: data.binance.vision, 12,095 files, checksum sab pass, 740 MB. Booms 38,469; raw candles se milane par
0 galti, 0 chhoote. Models sirf purane 5 coins se seekhe. Niyam pehle likhe (`PLAN.md`), ek baar chala.

### Warning: "4 ghante me coin ke apne normal se kahin bada move?" (2025-26)
| Model | Top alerts sahi | Seedha niyam | Fark (95% range) | Faisla |
|---|---|---|---|---|
| W (freeze) | 22.1% (710 alerts) | 20.9% | +1.2% (-4.2..+7.0) | **FAIL** |
| W2 (tuned) | 24.4% (602 alerts) | 20.9% | +3.6% (-1.5..+8.9) | **FAIL** |

Kisi bhi ghante me aisa move 3.7% baar aata hai. Alert ke baad ~6 guna zyada, par **4 me se 3 alert phir bhi
khali**, aur seedha niyam lagbhag utna hi deta hai. W 2025 me niyam se kharab tha (15.8% vs 20.3%).
Ek ishara: AP (poori ranking) dono models ka chaaron saal niyam se upar raha. Ye pass-niyam ke liye kaafi
nahi tha.

### Direction: "boom aaya to upar ya neeche?"
| Model | 2025-26 (niyam) | Sirf bharose wale 30% (niyam) | 2023-24 (niyam) |
|---|---|---|---|
| D (freeze) | **50.8%** (51.6%) FAIL | 56.4%, range 49.1..63.7 (55.2%) FAIL | 56.2% (52.3%) pass |
| D2 (tuned) | **50.9%** (51.6%) FAIL | 57.5%, range 49.8..65.1 (55.9%) FAIL | 56.3% (52.3%) pass |

Matlab: 2023-24 wala fark naye coins par bhi dikha, par **2025-26 me gayab**. Wo us daur ki baat thi, tikne
wala pattern nahi. Pehle ka "65% sure wala" ishara bhi yahan nahi dohraya.

### Is imtihaan ki seemayein
- Coins naye the, samay aur bazaar wahi. 2023-24 wala "pass" us daur par dev ke saath chuna gaya tha, isliye
  saboot nahi.
- 2022 ka positioning data kam hai (top-trader ratio ke 87% khaane khaali), purane aur naye dono me.
- Ab ye 5 coins bhi "dekhe hue" hain. Aage ka saaf saboot sirf aane wale data se.

## Kya-kya try kiya (dev saal 2023 aur 2024, 107 experiments)
| Idea | Nateeja |
|---|---|
| E1 HAR volatility, E2 order flow, E3 positioning, E4 doosre coins, E5 implied volatility (DVOL) | bade move ki warning me **koi bhi "24h range" niyam se behtar nahi** |
| E6 logistic / trees / ausat, E7 har 3 mahine dobara sikhana | fark nahi pada |
| E10 kam aur log wale features (nateeje dekh kar joda) | range+DVOL kareeb pahuncha (+5.4% top alerts), par 2024 AP 0.001 kam: **pass nahi** |
| E8 naya target: "coin ke apne normal se kahin bada" move | base-trees dev me **behtar** (+6.0%, range +1.7..+10.1) |
| E9 direction | positioning ke saath 4h me dev par **behtar** (55.5% vs 52.6%), bahut kinare par; 24h me nahi |

2023 me zyadatar model seedhe niyam se **kharab** rahe (tez 2022 par sikhe, shaant 2023 me chale).

## 2025-2026 par doosri nazar (ek baar; pass-niyam pehle likhe the)
| Model | 2025 | 2026 | Dono saal | Faisla |
|---|---|---|---|---|
| W warning: top alerts sahi (niyam) | 22.9% (24.4%) | 31.3% (26.6%) | gain +1.8%, range -2.3..+5.8 | **FAIL** |
| W: AP (niyam) | 0.144 (0.134) | 0.243 (0.179) | dono saal upar | |
| D direction (niyam) | 53.5% (52.3%) | 56.3% (50.5%) | 54.6% (range 51.3..57.7) vs 51.6% | **FAIL, bahut kareeb** (51.3 < 51.6) |
| D: sirf sabse bharose wale 30% | 62.4% | 69.0% | 65.2% (range 59.7..70.4) | pass-niyam me nahi tha |

Aakhri line sabse dilchasp hai, par isme **us hisse par seedhe niyam ka ank 2025-26 ke liye nahi nikala
gaya** aur ye pehle se likhi pariksha nahi thi. Dev me wahi hissa niyam se 3-6% upar tha. Ise saboot nahi,
sirf ishara maniye. Aur direction tabhi poochhi gayi jab pata ho ki bada move aaya; live me ye pata nahi hota.

## Direction ka ishara kahan se aata hai
Model ke sabse bade vazan (logistic): jab **aam accounts zyada long** hon aur **7 din me open interest**
bahut bana ho, to agla bada move zyada baar **neeche**. Ye model ka vazan hai, karan ka saboot nahi.

## Code me jo sudhra
- `btc/watch.py` ka bug: nateeja 5 ghante baad tay kar deta tha, jabki dheeme boom ko 12 ghante chahiye.
  Kuch boom "nahi aaya" likhe ja sakte the. Ab theek (test ke saath); purana koi nateeja judge nahi hua tha.
- `improve/shadow.py`: dono ummeedwaron ka **record-only** live watcher, 5 coins. Live features training
  table se mil kar check kiye (30 Nov, paanchon coin: 2% se bada koi fark nahi).
- Live taker ratio ka timestamp archive se 5 min alag hai; sambhala gaya (test ke saath).

## Chalana
```
python shadow.py once      # din me ek baar kaafi; 7 din tak ka chhoota hua bhar leta hai
python shadow.py report
```
Abhi 160 ghante record hain, koi warning ya judged boom nahi: **koi nateeja nahi**. Pass-niyam `PLAN.md` me.

## Kamzoriyan
- 107 experiments me 2 "behtar": itne try me 2-3 ittefaq se bhi nikal sakte hain.
- 2025-26 purane study me dekha ja chuka tha. Coins aapas me juḍe hain, 5 coin = 5 alag saboot nahi.
- Dev me lab ke feature/loader code ke tests hain; experiment chalane wale hisse (E8/E9 comparison) ke nahi.
- Paisa (fees ke baad) is kaam me test nahi hua.
- Shadow ka 88% pehla record ghante beet jaane ke baad bhara gaya; model pehle se freeze the.

## Aage
Public price + futures data se disha batane ka koi tikau tareeka nahi mila. Jo imaandari se kaam ka hai wo
ek seedha "hulchul ka khatra" meter hai (haal ki volatility), jisme disha ka dawa na ho. Shadow record
chalta reh sakta hai, par ab usse ummeed kam rakhein.

Dobara chalane ke liye (nateeje `data/unseen/result.json` me; `test` dobara nahi chalega):
```
python unseen.py get klines
python unseen.py get futures
python unseen.py build
```

## Boom ke kuch minute pehle, aur shuru hote hi (3 Dec 2026)
10 coins, 1 minute candles. Niyam pehle likhe (`PLAN.md`), ek baar chala. `onset.py`.

### A. Pehle se chetavni (30 Nov wali recipe bina badlav; parkh 2025-01..2026-11)
| Size | Alert ke baad boom (aam rate), purane / naye coins | Boom tak beech ka samay | Disha (boom aaye to) | Fees ke baad |
|---|---|---|---|---|
| 15 min me 0.4%+ | 19.3% (3.5%) / 17.9% (2.8%) | 8 min | 63% / 65% | -0.30% / -0.29% |
| 60 min me 0.8%+ | 15.8% (4.0%) / 15.5% (3.2%) | 32 / 31 min | 62% / 67% | -0.29% / -0.27% |
| 60 min me 2%+ | 10.6% (1.9%) / 10.3% (2.5%) | 32 / 33 min | 64% / 66% | -0.31% / -0.29% |

- Chetavni asli hai: alert ke baad boom 4 se 6 guna zyada. Par **81 se 90% alerts ke baad boom nahi aata**.
- "Disha 62-67%" sirf un alerts par hai jinme boom aaya; alert ke waqt ye pata nahi hota. Saare alerts
  par disha ki taraf ausat move **fees se pehle bhi lagbhag zero** (+0.005% se +0.018%).
- Timer (2%+ wala): 5 min me 0.7%, 15 min me 2%, 30 min me 5%, 60 min me 10-11% alerts ke baad boom.

### B. Move shuru hote hi (5 minute me 1% ya 2%)
| Trigger | Aage chala (sikka = 50%) 2022-24 / 2025-26 | Fees ke baad, 60 min |
|---|---|---|
| 1% (26,999 baar) | 51.8% / 51.1% | -0.30% / -0.30% |
| 2% (4,895 baar) | 52.1% / 52.3% | -0.35% / -0.39% |

Pakad turant ho jati hai, par uske baad aage jana ya palatna lagbhag barabar. Fees se pehle ausat move
lagbhag zero. BTC ke 400 trigger candles se alag nikale: 0 farak.

## Order book aur liquidation recording (3 Dec 2026 se)
`record.py` BTC, ETH, BNB, XRP, SOL ka har minute ek saar `data/flow/<din>.csv` me likhta hai
(lagbhag 2 MB roz, git me nahi). Ye abhi koi andaza nahi lagata. Jaanch ke niyam `PLAN.md` me hain:
kam se kam 90 achhe din aur 100 bade move ke baad.
```
python record.py          # chalu rakhna hai; Ctrl+C se band
python record.py status   # kis din kitne minute record hue
```
Chalu na ho (laptop sleep, net band, window band) to us waqt ka data hamesha ke liye chhoot jata hai.
