# ETH boom research: operator ki checklist (2026-12-01)

Operator ke shabdon se (isse bhoolna nahi):

- [x] ETH ka multiple timeframe candle data, 1 saal, Binance (ya kisi reliable jagah) se download
- [x] Us data me aise boom dhoondho jo achanak aaye ya bade aaye (pump aur dump dono)
- [x] Excel sheet: timeframe, date, time, kitna pump ya dump
- [x] Un khaas candles par research: multiple platform / data (market, blockchain, news, waghera)
- [~] Pata karo ye pump/dump kis wajah se hua (68 bade me se 32 par khabar mili; 36 par nahi)
- [x] Patterns banao aur mukhya nateeje par pahuncho
- [x] Jo seedha samajh na aaye, reverse engineer karke samjho
- [~] Tuning aur complete kaam (test data kharch; aage ki tuning ko naya data chahiye)
- [x] Machine par ek saath na ho to chunks me dheere-dheere karo
- [x] Secure tarike se kaam karo

Pichli baat (abhi bhi lagu): kaam intelligent aur smart ho, koi jhooth nahi, koi error nahi; sabse behtar
detector banane ki koshish.

## Kaam ke niyam
- Sirf public, bina-key wale endpoints. Koi order, wallet, login nahi.
- Download ki hui files `data/` me (git me nahi), checksum se verify, kabhi execute nahi.
- Har "wajah" ke saath saboot aur bharosa-star; saboot na ho to "pata nahi".
