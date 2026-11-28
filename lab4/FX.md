# A kriptós jelöltek forexen (2026-11-28)

Csak historikus szimuláció: nincs bróker, nincs megbízás. Kód:
[`fx.py`](fx.py) (futtatás: `python3 -m lab4.fx`). Gépi összefoglaló:
[`reports/lab4-fx.json`](../reports/lab4-fx.json).

## Röviden

**Forexen egyik kriptós nyerőnk sem működött.**

- 45 deviza­párról van szó, 2005 és 2026 között. Az egyenlő súlyú portfólió Sharpe-ja
  minden időszakban nulla körül vagy negatív volt, miközben az S&P 500-é 0,46 és 0,84
  között mozgott.
- A Turtle a 45 párból csak 3-on volt nyereséges a teljes időszakban.
- Amit kriptón találtunk, az a kriptó rendkívül erős trendjeiből és lendületéből él.
  Nem általános piaci törvényszerűség.
- A könyv szerzője szerint a Turtle-kísérlet ma már nem működne. A forexen igaza lett.

## Mit teszteltem

- **Adat:** Yahoo Finance napi OHLC 2004-től (warmup), az értékelés 2005-01 és 2026-10 között.
- **45 pár:**
  - 7 fődeviza;
  - 21 keresztpár;
  - 11 USD-alapú feltörekvő vagy skandináv pár (SEK, NOK, DKK, SGD, ZAR, MXN,
    TRY, PLN, HUF, CZK, ILS);
  - 6 EUR-kereszt (köztük EUR/HUF).
- **Stratégiák:** ugyanazok a szabályok, mint kriptón, a forex sajátosságaihoz
  igazítva.

  | Stratégia | Forexes változat |
  |---|---|
  | Turtle és napi MACD | ugyanaz a kód, mint kriptón (`lab4/book_strategies.py`), long és short, 1% kockázat kötésenként, legfeljebb 10x tőkeáttét páronként |
  | Trend (a kriptós `btceth_trend_vt` megfelelője) | close > SMA50 > SMA200: long, fordítva: short, páronként 10%-os éves volatilitásra méretezve |
  | Momentum (a kriptós `xs_mom_top5_vt` megfelelője) | 17 deviza a dollárral szemben, hetente a top 5 a 28 napos hozam alapján (csak a pozitívak), 10%-os portfólió-volatilitás; mellette a klasszikus long/short változat is |
  | Mintázat-kompozit | a kriptóban talált mintázatokból azok, amelyek forexen is értelmezhetők (alacsony saját volatilitás, kosár-korreláció, ATR, 90 napos csúcsközel); forgalmi adat nincs |

  A BTC-szűrőnek nincs forexes megfelelője, ezért kimaradt.
- **Költségek oldalanként:** fődevizák 0,01%, keresztek 0,02%,
  skandináv/SGD 0,03%, CEE/ILS 0,05%, TRY/ZAR/MXN 0,08%. Stresszteszt: dupla költség.
- **Portfólió:** egyenlő súly a párok között, naponta újrasúlyozva. Ha egy pár
  számlája lenullázódik, kiesik.

## Eredmények (Sharpe)

| Stratégia | 2005–2014 | 2015–2026 | 2019-10–2026-10 | Teljes | Teljes CAGR / max. visszaesés | Nyereséges párok (teljes) |
|---|---|---|---|---|---|---|
| Turtle S1/S2 (könyv) | −0,18 | −0,32 | −0,36 | −0,25 | −2,78% / 52% | 3/45 |
| MACD napi (könyv) | −0,02 | −0,37 | −0,27 | −0,19 | −0,35% / 12% | 9/45 |
| Trend (SMA50/200, vol-cél) | 0,00 | −0,19 | 0,08 | −0,09 | −0,35% / 18% | 11/45 |
| Momentum top 5 (devizák vs USD) | −0,39 | −0,66 | −0,62 | −0,54 | −4,62% / 71% | – (egy portfólió) |
| Momentum long/short (top 5 vs alsó 5) | −0,56 | −0,27 | −0,06 | −0,42 | −1,78% / 37% | – (egy portfólió) |
| Mintázat-kompozit (forgalom nélkül) | −0,20 | −0,24 | −0,15 | −0,23 | −2,39% / 55% | – (egy portfólió) |
| **S&P 500 (SPY)** | 0,46 | 0,81 | 0,84 | 0,64 | 10,74% / 55% | – |

| Csak G10-párok (Sharpe) | 2005–2014 | 2015–2026 | 2019-10–2026-10 | Teljes |
|---|---|---|---|---|
| Turtle S1/S2 (könyv) | −0,08 | −0,51 | −0,69 | −0,29 |
| MACD napi (könyv) | −0,07 | −0,50 | −0,50 | −0,28 |
| Trend (SMA50/200, vol-cél) | 0,07 | −0,45 | −0,44 | −0,20 |

**A legjobb eredmény is gyenge:**

- A trend 2005–2014-ben nagyjából nulla volt (G10-en 0,07), 2015 óta negatív.
- A momentum mindkét változata minden időszakban veszített.
- A Turtle-nél egyszer egy számla teljesen lenullázódott (USD/CZK, egy 2008-as gap
  10x tőkeáttéttel). Ez pont az a kockázat, amitől a forexes tőkeáttét veszélyes.

## A USD/TRY csapda

Kezdetben (újrasúlyozás nélküli összesítéssel) a portfólió nyereségesnek látszott.
Ezt egyetlen pár csinálta: a USD/TRY-n a Turtle több mint ezerszeresét hozta, mert a
líra 1,3-ról 50-re gyengült.

- Ez a hiányzó swap műterméke. A long USD/TRY pozíció évi 10–40%
  kamatkülönbözetet fizetett volna, ami a nyereség jelentős részét elvitte volna.
- A kamatadatokat (FRED) ebből a környezetből nem lehetett letölteni, ezért a swap
  nincs modellezve.
- Ezért szerepel külön a G10-portfólió és a TRY nélküli portfólió. Mindkettő
  negatív.

## Torzítások és korlátok

- **Nincs swap/carry.** A G10-en ez kisebb hatású, a feltörekvő párokon nagy.
  Előjele párfüggő, de jellemzően a trendkövetés ellen dolgozik a magas kamatozású
  devizák leértékelődésekor.
- **A Yahoo napi high/low adatai zajosak.** Páronként a gyertyák 2–6%-a
  következetlen volt, és javítani kellett. Ez a stop- és kitörés-alapú szabályokat
  (Turtle, MACD) hátrányosan érintheti. A csak záróárat használó szabályok (trend,
  momentum) is veszítettek, így a következtetés ettől függetlenül áll.
- **Napi bontás:** a Turtle-t egy napon belül pesszimista sorrenddel szimuláltam
  (stop a cél előtt). Ez konzervatív.
