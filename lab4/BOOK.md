# Várkuti Géza: Forex stratégiák, kriptón backtestelve (2026-11-28)

Csak historikus szimuláció: kereskedés nem történt, kulcs nem lett betöltve.

- Kód: [`book_engine.py`](book_engine.py) (órás eseményszimulátor),
  [`book_strategies.py`](book_strategies.py) (a szabályok),
  [`book_run.py`](book_run.py) (futtatás).
- Tesztek: [`tests/test_book.py`](../tests/test_book.py).
- Gépi összefoglaló: [`reports/lab4-book.json`](../reports/lab4-book.json).

## Mit és hogyan teszteltem

- **Piac:** BTCUSDT és ETHUSDT, a tőke fele-fele, ugyanazok a szabályok.
- **Időszak:** 2019-10 – 2026-10. A perpetual funding archívum 2019-09-től
  van. Két szakaszra bontva: 2019-10 – 2022-12 és 2023-01 – 2026-10.
- **Kétféle végrehajtás:**
  - **Spot long-only** (a jelenlegi bothoz illik): 0,10% díj + 0,05% csúszás oldalanként.
  - **Perpetual long/short** (a könyv mindkét irányba kereskedik): 0,05% taker /
    0,02% maker díj + 0,02% csúszás, valós 8 órás fundinggal. A perp árakat a spot
    órás árak közelítik.
  - Stresszteszt: dupla költség.
- **Pénzkezelés a könyv szerint:**
  - kötésenként 1% kockázat a stopig („konzervatív 1%”), legfeljebb 1x pozíció;
  - Turtle: 1 egység = a tőke 1%-a / N.
  - A hozam nagyjából arányos a vállalt kockázattal, a Sharpe ettől független.
- **Pesszimista végrehajtás:**
  - a jel csak lezárt gyertyából számol, a kötés a következő órában történik;
  - ha egy órán belül a stop és a cél is teljesülhetne, a stop számít;
  - a belépés órájában nincs célár-teljesülés;
  - a gap a rosszabb nyitóáron teljesül.

## A könyv szabályai és ahol értéket kellett választanom

| Szabály | A könyvből | Saját, előre rögzített választás (nem hangolva) |
|---|---|---|
| Turtle S1/S2 | 20/55 napos Donchian-kitörés, 2N stop, 10/20 napos kilépés, ½N-enkénti ráépítés max. 4 egységig, közös stop; nyerő S1 után S2 jön | a kihagyott S1 „árnyék” kimenetelét napi gyertyákon követem |
| Mozgóátlag-kereszteződés | 8/12, 21/55, 55/100, 100/200; belépés a kereszteződésnél | SMA; kilépés az ellentétes kereszteződésnél (a szerző szerint ez veszteséges, ezt teszteltem) |
| RSI 50 | belépés az 50-es átlépésnél; MTF: H1 belépés H4 RSI-vel, kilépés H1-en | RSI(14) |
| MACD | első pozitív/negatív hisztogram (MT4: EMA12−EMA26), újrabelépés a szignálvonal áttörésénél | szignál = SMA9 (MT4) |
| Engulfing | test beöleli az előzőt, fordulónál (az előző 6 gyertya nem szélsőségesebb), belépés záráskor, stop a fordulópontnál, cél = a test hossza | a test ≥ 1,3× az előzőnél és ≥ 0,5 ATR (a könyv „bizonyos %”-ot ír) |
| CCI-divergencia | ár magasabb csúcs, CCI alacsonyabb → short a köztes CCI-völgy letörésénél; kilépés a −100 elérése és visszakeresztezése után | CCI(14), 2 gyertyás fraktál-csúcsok, max. 30 gyertya távolság, a jel 15 gyertyáig érvényes |
| Dow + Fibonacci | Dow-trend (emelkedő csúcsok és völgyek), belépés a korrekció csúcsának áttörésénél, stop a korrekció alja alatt, cél 261,8/200/161,8% a korrekciók száma szerint | 2 gyertyás fraktálok |
| Stop „egy spreaddel távolabb” | – | 0,1 × ATR14 |

**Nem teszteltem:**

- **Kulcsszint-stratégia:** a szerző írja: „Az én Key Level stratégiám induló
  szintjeinek a meghatározását egyszerűen nem lehet lefordítani matematikára.”
  Egy gépi közelítés az én közelítésemet tesztelné, nem az övét.
- **Martingale:** a szerző maga mutatja be, miért viszi el előbb-utóbb a teljes
  tőkét.
- **Hírkereskedés:** gazdasági naptár kellene hozzá.

## Eredmények: CAGR / Sharpe / legnagyobb visszaesés

| Stratégia | Idősík | Spot long-only 2019-10–2022-12 | Spot 2023-01–2026-10 | Spot teljes | Perp long/short teljes | Kötés/év (spot) |
|---|---|---|---|---|---|---|
| Turtle S1/S2 | 1D | 77,3% / 1,71 / 25% | 26,9% / 1,08 / 23% | 47,9% / 1,40 / 25% | 42,8% / 1,18 / 25% | 14 |
| MA 21/55 | 4H | 12,5% / 1,04 / 17% | 4,6% / 0,45 / 18% | 8,2% / 0,72 / 20% | 0,6% / 0,11 / 45% | 47 |
| MA 55/100 | 4H | 7,8% / 0,67 / 18% | 9,7% / 0,83 / 14% | 8,8% / 0,75 / 18% | 6,3% / 0,50 / 21% | 23 |
| MA 100/200 | 4H | 20,0% / 1,07 / 17% | 9,8% / 0,69 / 13% | 14,4% / 0,88 / 17% | 9,0% / 0,57 / 28% | 11 |
| MA 21/55 | 1D | 13,5% / 1,15 / 14% | 4,4% / 0,90 / 5% | 8,5% / 0,98 / 14% | 7,5% / 0,77 / 14% | 7 |
| MA 55/100 | 1D | 9,3% / 0,71 / 22% | 2,0% / 0,41 / 6% | 5,3% / 0,56 / 22% | 2,8% / 0,30 / 25% | 4 |
| MA 100/200 | 1D | 8,4% / 0,57 / 21% | 0,4% / 0,12 / 8% | 4,0% / 0,40 / 21% | 1,4% / 0,17 / 25% | 2 |
| MA 8/12 | 1H | -39,8% / -1,77 / 82% | -54,4% / -3,32 / 96% | -48,2% / -2,54 / 99% | -39,8% / -1,32 / 98% | 905 |
| RSI 50 | 4H | 13,6% / 0,91 / 25% | 8,5% / 0,55 / 23% | 10,8% / 0,70 / 26% | 8,5% / 0,50 / 30% | 224 |
| RSI 50 | 1D | 11,7% / 1,20 / 7% | 7,6% / 0,85 / 11% | 9,5% / 1,02 / 11% | 8,9% / 0,87 / 11% | 34 |
| RSI 50 MTF (H4→H1) | 1H | -13,8% / -0,88 / 38% | -25,2% / -1,72 / 68% | -20,2% / -1,34 / 80% | -9,4% / -0,36 / 57% | 421 |
| MACD | 4H | 10,6% / 0,94 / 15% | 6,2% / 0,59 / 20% | 8,2% / 0,75 / 20% | 6,2% / 0,49 / 26% | 79 |
| CCI-divergencia | 4H | -1,4% / -0,24 / 14% | -0,4% / -0,07 / 6% | -0,8% / -0,15 / 18% | -2,2% / -0,32 / 23% | 38 |
| Dow + Fibonacci | 4H | -3,3% / -0,57 / 11% | 2,0% / 0,38 / 12% | -0,4% / -0,05 / 12% | -0,0% / 0,03 / 15% | 34 |
| MACD | 1D | 11,4% / 1,18 / 9% | 8,7% / 1,20 / 7% | 9,9% / 1,18 / 9% | 8,1% / 0,92 / 12% | 11 |
| CCI-divergencia | 1D | -0,7% / -0,79 / 3% | -0,6% / -0,48 / 4% | -0,7% / -0,60 / 5% | -1,9% / -0,79 / 13% | 4 |
| Dow + Fibonacci | 1D | 2,0% / 0,76 / 5% | 1,4% / 0,58 / 3% | 1,6% / 0,67 / 7% | 1,8% / 0,73 / 4% | 5 |
| Engulfing | 1H | -11,6% / -2,04 / 33% | -14,8% / -2,63 / 47% | -13,4% / -2,37 / 64% | -10,6% / -1,30 / 57% | 194 |
| Engulfing | 4H | -0,9% / -0,33 / 5% | -2,0% / -0,67 / 12% | -1,5% / -0,52 / 13% | -0,5% / -0,10 / 11% | 44 |
| Engulfing | 1D | 0,8% / 0,64 / 3% | 0,4% / 0,29 / 3% | 0,6% / 0,43 / 3% | 0,2% / 0,12 / 7% | 10 |
| **S&P 500 (SPY)** | – | 9,9% / 0,51 / 34% | 20,9% / 1,36 / 19% | 15,7% / 0,84 / 34% | – | – |
| **BTC tartás** | – | 23,7% / 0,67 / 77% | 49,6% / 1,10 / 53% | 37,1% / 0,83 / 77% | – | – |

## Mit mutat ez

1. **A Turtle a könyv messze legjobb szabálya kriptón.**
   - Spot long-only, BTC+ETH, teljes időszak: évi 47,9%, Sharpe 1,40, max. visszaesés 25%.
   - A BTC-tartás ugyanekkor évi 37,1%-ot hozott, Sharpe 0,83 és 77%-os visszaesés mellett.
   - Dupla költséggel is évi 45,8%.
   - BTC-n és ETH-en külön is működik (évi 49%, illetve 47%).
   - A paraméter-szomszédokkal (×0,75 és ×1,5 hosszú csatornák) évi 33–37%, Sharpe 1,07–1,20.
   - Érdekesség: a szerző szerint a Turtle-kísérlet ma már nem működne. A
     forexen ez igaz lehet, a kriptó trendjei viszont jóval erősebbek.
2. **2023–2026-ban a Turtle sem verte az S&P-t kockázatra korrigálva.**
   Hozamban igen (évi 26,9% vs 20,9%), Sharpe-ban nem (1,08 vs 1,36). Ugyanez
   volt a helyzet minden korábbi jelöltünkkel.
3. **A long-only spot jobb volt, mint a long/short perp** (évi 47,9% vs 42,8%).
   A shortok a medvepiaci felpattanásokon veszítettek, a longok pedig fundingot fizettek.
4. **A gyakori kereskedés itt is elvérzett.**
   - H1 8/12 mozgóátlag: évi ~900 kötés, −48%/év.
   - H1 engulfing: −13%/év, pedig 63% a találati arány.
   - H1 MTF RSI: −20%/év.
5. **A szerző két állítása mást mutatott kriptón:**
   - Az ellentétes mozgóátlag-kereszteződésre zárás nem veszteséges, csak
     gyenge (napi és 4 órás idősíkon évi 4–14%).
   - Az általa kedvelt Dow + Fibonacci és a CCI-divergencia nagyjából nullát
     hozott.
6. **A MACD napi idősíkon stabil, de kicsi:** évi 9,9%, Sharpe 1,18 / 1,20 a két
   szakaszban, 9%-os max. visszaesés (1% kockázattal).

## Torzítások

- **Szelekció:** 20 szabályváltozatból emeltem ki a legjobbat. A Turtle viszont a
  könyv fő rendszere és egy évtizedek óta ismert szabály, nem én bányásztam ki.
- **Erős trendek:** a kriptó 2020–21-es és 2023–24-es trendjei kedveztek a
  trendkövetésnek. Egy oldalazó évtizedben ez sokkal rosszabb lehet.
- **Közelítések:**
  - A perp árakat spot árak közelítik.
  - A szabad készpénz 0%-ot kamatozik.
  - A drawdown napi záróárból számolt.

## Papírteszt

A `book_turtle_spot` (Turtle, napi, spot long-only) és a `book_macd_d1_spot`
(MACD, napi, spot) 2026-11-29-től a jövőbeli papírtesztben fut. Csak ennek a
kettőnek volt mindkét szakaszban legalább 1,0 a Sharpe-ja.

- A futás a backteszttel azonos motort használ. Egy 4 hónapos ellenőrző ablakon
  a papírteszt és a backteszt ugyanazt adta (1,051913 vs 1,051912).
- A rekord a [`paper/forward.json`](../paper/forward.json)-ban gyűlik. Benne van
  az aktuális pozíció és a másnapra kitett stop-megbízások is.
