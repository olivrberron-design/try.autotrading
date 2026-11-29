# AutoTrading: előrehaladási napló

Élő dokumentum: minden munkamenet végén frissül. Legutóbbi frissítés: **2026-11-28** (forexteszt).

## Aktuális állapot (röviden)

- **2026-11-28 óta 42 stratégia fut papírteszten** (32 valódi + 10 placebo).
  Kiértékelés: **2027-05-29**, az előre rögzített szabály szerint
  ([`paper/EVALUATION.md`](paper/EVALUATION.md)). Közbenső ellenőrzés: 2027-02-28.
- **Fő terv:** 70% S&P 500 + 30% kriptós Turtle. A backtestben évi 26,2% volt a
  hozam, Sharpe 1,36, szemben az S&P évi 15,6%-ával és 0,96-os Sharpe-jával
  (2019-10 – 2026-10). Ezt is a papírteszt komponenseiből értékeljük.

- **Nincs validált nyerő stratégia.** Egyik jelölt sem verte az S&P 500-at
  kockázatra korrigálva a 2023–2026-os félretett időszakban. Hozamban többen is
  igen.
- **Jövőbeli papírteszt fut 2026-11-22 óta** (5 stratégia, napi GitHub Actions,
  [`paper/`](paper/)). Csak hipotetikus kötések, megbízás nem megy ki. Az első
  héten mindegyik stratégia készpénzben volt, mert a BTC a 100 napos átlaga
  alatt jár.
- **Kiértékelés: 2027-02-28** (emlékeztető beállítva a Claude-munkamenetben).
- **Élő vagy demo kereskedés nem fut**, és csak külön jóváhagyással indulhat.

## Papírteszt-stratégiák

| Azonosító | Mi ez | Első kitöltés | Backteszt-elvárás (2023–2026) |
|---|---|---|---|
| `xs_mom_top5_vt` | hetente a 16 érméből a top 5 a 28 napos hozam alapján, BTC>SMA100, 40% vol-cél | 2026-11-22 | évi 33%, Sharpe 1,19, MDD 33% |
| `btceth_trend_vt` | BTC/ETH trend (close>SMA50>SMA200), vol-cél (referencia) | 2026-11-22 | évi 13%, Sharpe 0,59 |
| `pattern_top5_vt` | a mintázatkeresés túlélőiből (alacsony vol., csúcsközel, likviditás) | 2026-11-22 | évi 23%, Sharpe 0,82 |
| `book_turtle_spot` | Turtle S1/S2 a könyvből, napi, spot long-only, BTC+ETH | 2026-11-29 | évi 27%, Sharpe 1,08, MDD 23% |
| `book_macd_d1_spot` | MACD nullátlépés a könyvből, napi, spot | 2026-11-29 | évi 9%, Sharpe 1,20, MDD 7% |

Összevetés ugyanerre az időszakra: S&P 500 (SPY) évi 20,9%, Sharpe 1,36, MDD 19%;
BTC-tartás évi 49,6%, Sharpe 1,10, MDD 53%.

## Idővonal

### 2026. október: Engine 3.0 és a Strategy Lab
- 15 rövid távú (15 perces) stratégia és az Engine 3.0 (napi Turtle 20/55,
  több idősíkú trend), GitHub Actions Strategy Lab workflow.
- A 4 éves discovery futás (#45) elbukott. A Binance 2022-ben kivezette, majd
  2023-ban újraindította a BTC/ETH-USDC párokat, ezért nincs folyamatos 4 éves
  USDC-adat.
- A Turtle-változatok kis pluszt hoztak, de elmaradtak a passzív tartástól. A
  15 perces stratégiák a költségek miatt nem működtek.

### 2026-11-06: Kronologikus, közös tőkés kutatás (Codex-ág, PR #1, nincs beolvasztva)
- 16 hipotézis 20%-os kitettségi plafonnal, költségstressz, bootstrap,
  rezsimdiagnosztika.
- Nincs validált nyertes. Az időrendi stratégiaválasztó veszteséges volt.
- Ág: `codex/robust-strategy-research-20261106`.

### 2026-11-21: lab4 (S&P 500-hoz mért, többeszközös kutatás)
- **Felállás:**
  - 16 érme a 2019-es top-listából, a kihalt érmékkel együtt;
  - fejlesztési időszak 2018-04 – 2022-12, félretett időszak 2023-01 – 2026-10;
  - a 20%-os plafon helyett 100%, volatilitás-célzással.
- **18 stratégia**, köztük funding carry, piaci helyzet szerinti váltás, ML
  rangsoroló és napon belüli szabályok. Eredmény: [`lab4/REPORT.md`](lab4/REPORT.md).
- **A napon belüli és gyakori kereskedés minden formában veszített** a
  költségek miatt.
- **Mintázatkeresés:** 41 jellemző (MACD, RSI, Bollinger, order flow…), 268
  teszt, FDR-korrekció. 18 túlélő, de a klasszikus indikátorok nem élték túl.
  Részletek: [`lab4/PATTERNS.md`](lab4/PATTERNS.md).
- **Elindult a papírteszt** ([`paper/`](paper/), `.github/workflows/lab4-paper.yml`).
- **CI-javítás:** a Python 3.9-es tesztek ubuntu-22.04-en futnak.

### 2026-11-28: Várkuti Géza: Forex stratégiák, kriptón
- **20 szabályváltozat**, spot long-only és perpetual long/short. Eredmény:
  [`lab4/BOOK.md`](lab4/BOOK.md).
- **A Turtle a legjobb:** 2019-10 – 2026-10 között évi 47,9%, Sharpe 1,40,
  MDD 25% (spot). 2023–2026-ban évi 26,9%, Sharpe 1,08.
- **A gyakori kereskedésű könyvszabályok (H1) mind veszítettek.** A CCI-divergencia,
  az engulfing és a Dow+Fibonacci nagyjából nullát hozott.
- **A kulcsszint-stratégiát nem teszteltem:** a szerző szerint a szintjei nem
  gépesíthetők.
- **Papírteszt:** +2 stratégia (Turtle és MACD, napi, spot).
- **Emlékeztető:** 2027-02-28-án a papírteszt kiértékelése.

### 2026-11-28: A jelöltek forexen (45 pár, 2005–2026)
- **Mind az öt jelölt veszített** forexen: Turtle, napi MACD, trend, momentum,
  mintázat. A portfólió-Sharpe minden időszakban nulla körül vagy negatív, az
  S&P-é 0,46–0,84. A Turtle 45 párból 3-on volt nyereséges.
- **A USD/TRY óriási trendnyeresége a hiányzó swap műterméke.** A kamatadat nem
  volt letölthető, ezért a G10-portfólió és a TRY nélküli portfólió is külön
  szerepel, és mindkettő negatív.
- Részletek: [`lab4/FX.md`](lab4/FX.md).

### 2026-11-28: 6 hónapos papírteszt, 42 stratégiával
- **Bekerült minden spot adatból futtatható stratégia:** a lab4 család, a könyv
  mind a 20 szabálya, az ML-rangsoroló, a tanult helyzetváltó és a momentum
  változatai.
- **10 placebo is fut** (véletlen döntés, azonos felépítés) a szerencse mérésére.
- **A kiértékelési szabály előre rögzítve:** egy stratégiának az S&P-t és a
  legjobb placebót is vernie kell, és a család egészének jobbnak kell lennie a
  placebóknál.
- **Kiértékelés:** 2027-05-29 (emlékeztető beállítva).

### 2026-11-29: Szabály-audit a papírteszten
- **Regisztráció és befagyasztott kód:** mind a 42 bejegyzés a szándékolt
  stratégiára, paraméterekre, idősíkra és költségre mutat, a lenyomatok
  változatlanok.
- **Motor-egyezés:** mind a 42 stratégiánál a papírteszt-futtató ugyanazt adja,
  mint a backteszt (2026-08 – 2026-11 ablak, legnagyobb eltérés 7·10⁻⁷).
- **Független történeti audit** (2023–2026), mindenhol 0 eltéréssel és 0
  kihagyott jellel:
  - momentum: 200 kedd;
  - BTC/ETH-trend: 1400 nap;
  - Turtle: 59 első belépés és 113 ráépítés (szint, N, 2N stop, max. 4 egység);
  - mozgóátlag, RSI 50 és MACD: több mint 1500 belépés.
- **Javított hiba:** a könyvstratégiák egy nappal később indultak volna, mert a
  11-28-i napzáró döntés kimaradt. Most ugyanúgy indulnak, mint a napi
  stratégiák.
- **Napi audit:** minden futás végén automatikusan lefut (`python3 -m lab4.paper_audit`).

## Fő tanulságok eddig

1. **A sok kötés költség, nem hozam.** Minden órás vagy napon belüli szabály
   veszített a díjak miatt.
2. **A fejlesztési időszak győztesei rendre visszaestek a félretett időszakban.**
   Csak a félretett és a jövőbeli adat számít.
3. **A két tartósan működő jel a trendkövetés (Turtle) és a keresztmetszeti
   momentum.** Mindkettő bikapiacon termel, medvepiacon készpénzben ül.
4. **Az S&P 2023–2026-ban kivételesen jó volt** (Sharpe 1,36), ezt kockázatra
   korrigálva egyik kriptós szabály sem verte.
5. **A kriptós előny kriptó-specifikus.** Ugyanezek a szabályok forexen
   (45 pár, 21 év) nem működtek. Más piacra csak külön teszttel szabad átvinni őket.

## Nyitott kérdések és következő lépések

- [ ] 2027-02-28: közbenső ellenőrzés (3 hónap).
- [ ] 2027-05-29: a 6 hónapos kiértékelés a [`paper/EVALUATION.md`](paper/EVALUATION.md) szerint.
- [ ] Momentum + Turtle kombináció (diverzifikáció). Csak új regisztrációval,
      a meglévő rekordok átírása nélkül.
- [ ] A PR #1 (Codex-ág) sorsa: beolvasztás vagy lezárás.
- [ ] A Lovable Hub még a régi adatfolyamot mutatja, a lab4-eredmények nincsenek bekötve.
- [ ] Ha szeretnéd: félautomata kulcsszint-eszköz (te jelölöd a szinteket, a bot kezeli a kötéseket).

## Hogyan futtasd (csak publikus adat, nincs kulcs)

```sh
python3 -m unittest discover -s tests          # minden offline teszt
python3 -m lab4.run --holdout                  # lab4 család
python3 -m lab4.patterns && python3 -m lab4.patterns --backtest
python3 -m lab4.book_run                       # könyvstratégiák
python3 -m lab4.fx                             # a jelöltek forexen (Yahoo napi adat)
python3 -m lab4.paper                          # papírteszt frissítése
```

A felhő-munkamenet környezete (`try.autotrading`) csak a Binance publikus
adathostjait (`data-api.binance.vision`, `data.binance.vision`), a Yahoo Finance-t
és a FRED-et éri el.
