# Boom detector: pehli report (2026-11-30)

**Seedha jawab:** abhi koi aisa detector nahi bana jo boom se pehle bharose ke saath upar/neeche bata de.
Boom ki **chetavni** me asli signal hai, par wo zyada-tar hulchul shuru hone ke baad aati hai, aur fees
kaat kar kisi bhi timeframe me pakka munafa saabit nahi hua.

## Sawal aur data

"Boom" = agle N candle me price ka coin ke apne haal ke utaar-chadhav se 3 guna bada safar (kam se kam
ek tay %). Nateeje dekhne se pehle yahi tay kiya gaya. Boom kul samay ke lagbhag 4% moments me hota hai.

Data: Binance spot candles (sirf price aur volume), 15 crypto coins; 15m aur 1h par 2 saal, 1m par 5
coins ke 90 din. Gold aur tokenized stocks hata diye.

Teen hisse, samay ke kram me: 60% sikhane, 20% chunne, 20% **chhupa hua** (aakhri parkh, ek baar).

## Boom se pehle kya badalta hai (training data)

| Pehle ye ho | Boom ke chance |
|---|---|
| Candle ki range phail rahi ho | 2.2 se 3.6 guna |
| Volume badh raha ho | 2.3 se 3.4 guna |
| Volatility badh chuki ho | 2.2 se 3.0 guna |

- Yaani boom aksar **pehle se garam market** se nikalta hai. "Bahut shaant market ke baad dhamaka" wala
  pattern in features me nahi dikha.
- Direction: chhote timeframes me in halaat me upar aur neeche lagbhag barabar (47–56%). 24 ghante wale me
  upar ka jhukav (60–67%) us tezi wale daur ka asar ho sakta hai. Model ka direction ishaara zyada-tar
  "jis taraf abhi chal raha hai, usi taraf" jaisa hai.
- **Kyun** hota hai (news, bade orders, liquidations) is data se saabit nahi ho sakta. Ye correlation hai,
  wajah nahi. Research literature order-flow imbalance, patli liquidity aur forced liquidations ko wajah
  batati hai; wo data hamare paas abhi nahi hai.

## Aakhri parkh: chhupa hua data

Recipe aur pass ke niyam holdout kholne se pehle `PREREGISTRATION.md` me likhe gaye. Entry ek candle der se.

| Timeframe | Alerts/din | Alert ke baad boom (aam taur par) | Har alert: sahi / ulti taraf | Boom aaya to direction sahi | Fees ke baad average (95% range) | Warning · Direction · Paisa |
|---|---|---|---|---|---|---|
| 15m → 1h | 11.3 | 24.6% (3.7%) | 15.2% / 9.5% | 61.5% | −0.24% (−0.39, −0.10) | pass · pass · fail |
| 15m → 4h | 4.5 | 21.2% (4.1%) | 13.6% / 7.6% | 64.0% | −0.01% (−0.48, +0.42) | pass · fail · fail |
| 1h → 4h | 2.9 | 24.0% (3.8%) | 12.7% / 11.3% | 53.1% | +0.14% (−0.31, +0.66) | pass · fail · fail |
| 1h → 24h | 1.2 | 21.5% (4.3%) | 17.4% / 4.1% | 81.1% | +1.21% (−0.46, +2.97) | fail · pass · fail |
| 1m → 15m | 27.4 | 24.3% (3.6%) | 17.7% / 6.6% | 72.7% | −0.24% (−0.35, −0.14) | pass · pass · fail |
| 1m → 60m | 8.8 | 17.0% (4.0%) | 14.5% / 2.5% | 85.2% | −0.17% (−0.33, +0.04) | fail · kam saboot · fail |

- Teeno niyam kisi timeframe ne pass nahi kiye.
- "Boom aaya to direction sahi" wala number asli zindagi me nahi milta, kyunki alert ke waqt pata nahi
  hota ki boom aayega. Asli tasveer "har alert: sahi / ulti taraf" wala column hai.
- Ek seedha niyam ("pichhle 4 candle jis taraf gaye, usi taraf") ke muqable model ki pakki badhat nahi:
  validation me ye niyam 6 me se 5 timeframe me model ke barabar ya behtar tha, holdout me model 5 me aage
  raha, par 1h → 4h me niyam kahin behtar (65% banaam 53%).
- Median alert har timeframe me ghaate me raha; average kuch bade jeet par tika hai.
- 1m ka holdout sirf 18 din ka hai.

## Alert kitna pehle aata hai

Holdout ke un alerts par jinke baad boom aaya:

| Timeframe | Boom level tak pahunchne me (median) | Alert se pehle price chal chuka (median, boom size ka %) | Alert ke waqt market shaant |
|---|---|---|---|
| 15m → 1h | 30 min | 92% | 10% |
| 1m → 15m | 7 min | 51% | 17% |
| 1h → 4h | 2 ghante | 86% | 14% |

## Sirf shaant market se chetavni (validation data)

Yahi aapka asli sawal hai. Shaant = pichhle 4 candle boom size ke chauthai se kam chale aur range aam se
zyada nahi.

| Timeframe | Shaant me boom aam taur par | Early alert ke baad boom | Kitne boom shaant se shuru hote hain |
|---|---|---|---|
| 15m → 1h | 1.6% | 5.5% | 21% |
| 15m → 4h | 2.4% | 7.5% | 38% |
| 1h → 4h | 2.3% | 6.6% | 24% |
| 1h → 24h | 2.9% | 3.3% | 32% |
| 1m → 15m | 1.5% | 9.0% | 27% |
| 1m → 60m | 2.4% | 4.7% | 36% |

Tay model (boosted trees) aam se 1.1 se 6 guna behtar raha (24 ghante wale me lagbhag koi fayda nahi), aur
**100 me se 91 se 97 early alerts jhoothe**.

## Nateeje par bharosa kyun, aur kahan nahi

Jaancha:
- Features future nahi dekhte (test). Jaan-boojh kar teen leak daale, tests ne teeno pakde.
- Din ke hisaab se shuffled direction labels par model 45–55% raha.
- Holdout do baar khula (`holdout_log.jsonl`): ek parkh ke liye, ek sirf timing naapne ke liye; uske baad
  kuch badla nahi gaya.

Kamzori:
- 15 coins data ke aakhri din ke volume se chune gaye the (survivorship), jo nateejon ko behtar dikha sakta hai.
- Lagbhag 2 saal ka itihas; holdout ek hi daur hai.
- Sirf price aur volume. Slippage 0.30% cost ke andar maana gaya.
- `boom.py` aur uske tests saath likhe gaye the; bharosa leak wale jaan-boojh ke test se aata hai.

## Agla kadam

Holdout ab kharch ho chuka hai. Isi data par aur tuning karke "behtar" number banana khud se jhooth hoga.
Behtar hone ka imaandar raasta **nayi jaankari aur naya data** hai:

1. Taker buy volume (kaun zordaar kharid/bech raha hai): Binance ki asli kline files me hota hai.
2. Futures funding rate ka itihas.
3. 2026-11-07 ke baad ka data, jo kisi model ne nahi dekha: naya holdout.

Order book aur liquidation ka purana data muft me nahi mila; wo A005 ko chala kar aage se jama karna padega.

## Chalana

```
cd research/boom
python -m pytest test_boom.py -q
python explore.py      # boom se pehle kya badalta hai
python train.py        # validation
python stress.py       # todne wali jaanch
python final.py valid  # tay recipe
```
`final.py holdout` ko dobara chalana nayi parkh nahi hai.

## Sources

- [Scaillet et al., high-frequency jumps in Bitcoin](https://www.scaillet.ch/pdfs/bitcoin.pdf)
- [Why do markets crash? Bitcoin data](https://journals.plos.org/plosone/article?id=10.1371%2Fjournal.pone.0139356)
- [Intraday direction prediction with ML, Annals of Operations Research](https://repository.bilkent.edu.tr/server/api/core/bitstreams/a209e6d2-ab87-4de6-9295-09e994d36ccc/content)
- [Predicting intraday stock jumps with liquidity measures](https://arxiv.org/pdf/1912.07165)
