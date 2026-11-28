> **Előrehaladási napló: [`progress.md`](progress.md).** Itt van minden eddigi
> lépés, az aktuális állapot és a teendők.

## lab4 — S&P 500-hoz mért, többeszközös kutatás (2026. november)

Historikus szimuláció 16 érmén, funding carry-vel, piaci helyzet szerinti
bontással és napon belüli stratégiákkal, az S&P 500-hoz (SPY) mérve.
Eredmény: **nincs validált nyerő stratégia**; a legjobb jelölt a
volatilitás-célzott keresztmetszeti momentum (`xs_mom_top5_vt`).
Könyvstratégiák (Várkuti Géza: Forex stratégiák) kriptón:
[`lab4/BOOK.md`](lab4/BOOK.md). A jelöltek forexen (45 pár, 2005–2026):
[`lab4/FX.md`](lab4/FX.md). Részletek: [`lab4/REPORT.md`](lab4/REPORT.md), protokoll:
[`lab4/PROTOCOL.md`](lab4/PROTOCOL.md), futtatás (csak publikus adat):

```sh
python3 -m lab4.run --holdout && python3 -m lab4.publish
```

## Engine 3.0 — advanced, read-only backtesting

The same [GitHub Strategy Lab workflow](https://github.com/olivrberron-design/try.autotrading/actions/workflows/strategy-lab.yml) now runs **two separate research engines** (in `discover` mode):

1. The original 15 strategies on 15-minute bars, with unchanged historical assumptions and 70/30 methodology.
2. Engine 3.0 on hourly execution bars with **completed 4-hour and daily context**, consisting of:
   - `turtle_daily_20`: previous **20 completed DAILY highs**, 10 DAILY lows for signal exit, 2x daily ATR stop, spot-long adaptation.
   - `turtle_daily_55`: previous **55 completed DAILY highs**, 20 DAILY lows for signal exit, 2x daily ATR stop, spot-long adaptation.
   - `multi_tf_trend`: daily EMA50/200 trend + 4h EMA20 pullback + 1h EMA20/RSI recapture, with ATR-based risk sizing.

**All executions are mathematical research only.** No demo or live orders; Binance API keys are not loaded by either research engine.

### Data and methodology

- Binance PUBLIC 1h/4h/1d klines, 240 calendar days of warmup, then 365/540/730 study days (your chosen study range). Data must be contiguous.
- **Chronological discovery**: only first 75% of the selected study, with positions rolled across the full discovery period; remaining 25% is explicitly left untouched by Engine 3.0.
- **Walk-forward selection** entirely inside discovery: rolling 120 trading-calendar-days of training followed by 30 days of non-overlapping out-of-sample research. If no training strategy has positive net return **and** positive equal-allocation BH20 excess with at least two trades, the fold chooses **cash**. Training-only selection is frozen for the subsequent test month.
- **Random stress**: 4 to 8 non-overlapping **30/45/60-day** discovery windows. When 24 or 36 legacy random windows are requested in the UI, Engine 3.0 deliberately reduces their count (shown in output) rather than using inappropriate five-day windows for multiweek Turtle systems.
- Fee, spread, adverse slippage, optional additional whole-hour execution latency, exchange minimum/step quantity filters, estimated target/stop/trailing stop and risk-limited position sizing.
- A single signal uses only closed OHLCV candles, then fills no earlier than the next **hour OPEN**. If a stop and target both lie in one OHLC bar, the stop wins (pessimistic).
- Position sizing is capped by available cash, max position fraction, and portfolio-risk budget divided by ATR distance. Max account loss disables new entries and queues liquidation at next allowed open.
- Metrics include net return, equal-allocation buy-and-hold/cash comparators, max drawdown, net liquidation value, win rate, profit factor, Sharpe on daily marked equity, daily equity curve, turnover, exposure, paid fees, modeled adverse execution impact, rejected small market orders and stop/circuit-breaker activity.
- Simulation starts **fresh with 5,000 USDC for EACH symbol independently**, not with one shared portfolio. Both-market numbers are NOT additive, and multi-asset joint allocation/correlation constraints remain future work.
- The `/api/v3/exchangeInfo` quantity filters are **CURRENT**, not point-in-time historical. No minute-level order book, queue priority, historical variable spreads, funding, tax or realistic news availability; stop paths inside a bar remain unobserved.
- The previously seen 2026 historical periods are **already contaminated** by earlier research. Only newly arriving future DEMO data can become genuinely pristine forward evaluation.

Running locally if ever needed (no secrets, no trades):

```sh
python3 -m unittest discover -s tests -v
python3 advanced_lab.py --days 730 --symbol both --windows 8 --seed 42
```

On GitHub Actions, the detailed artifact is `advanced-engine3-<run-id>`; a **sanitized historical-only summary** goes to `reports/advanced-latest.json`, consumed by AutoTrading Hub's Strategy Lab page. Publishing this file in a PUBLIC repository exposes the research results publicly despite the password-protected frontend. Do **not** make the engine private until a private server-side GitHub data fetch replaces the current public raw feed.

### Six-month stress tests, trade audit and capital sensitivity

The advanced engine now additionally computes one or two **fixed-length 180-day**
random, DISJOINT discovery windows. At 730 studied days two fit into the
discovery period; shorter runs provide one. Samples never touch the final
chronological 25%, which remains reserved and is not pristine given earlier
experiments.

**Capital and trading volume are different**. For each strategy, report:

- Filled BUY and SELL counts and total BUY / SELL notionals in USDC.
- Total gross BUY+SELL turnover both as dollars and % of the initial 5,000
  USDC. It can exceed 100% even when the account never uses leverage.
- Per-trade entry value, fraction of initial capital and contemporaneous
  equity, entry time and triggering closed-candle time, risk/position cap,
  initial stop and subsequent exit reason, gross sell value and net PnL.
- Maximum **simultaneously deployed** position as USDC and fraction of equity,
  mean percentage of account equity deployed across ALL hours, and time with
  an open position. Open unrealized positions are not counted as closed wins.
- A controlled sensitivity grid varying ONLY maximum spot allocation cap
  (20/50/80/100%) on the same discovery period with the SAME ATR risk
  fraction. Increasing the cap cannot override the risk limit. These are
  **not independent validation experiments** or proofs of future returns.

The `autotrading.audit3` module independently replays the stated
daily Turtle20/55 and 1d/4h/1h entry and exit signal rules from completed
candles. It verifies every hourly discovery signal, and every executed BUY,
SELL, stop/take-profit trigger, cash PnL and BTC/ETH position limit in the
full discovery runs. An inconsistency raises AssertionError and prevents
publishing new results. The additional regression tests deliberately corrupt
signals to make sure the audit detects such errors.

The read-only report dashboard displays six-month windows, utilization
scenarios and the complete closed-trade audit ledger after the next
successful run. Until then, the earlier report cannot be considered audited
under these newer rules.

**Privacy limitation:** while the engine repository remains public, detailed
historical trade metadata in the new published JSON is also public, EVEN
though the Lovable webapp requests an admin password. To keep strategies
and detailed positions truly private, we must migrate the feed to an
authenticated server-side GitHub fetch and then make the engine repo private.

### Többéves kutatás és alternatív idősíkok (2026. október)

A webapp / GitHub Actions támogatja a 365/540/730 nap mellett **1460 nap (4 év),
2190 nap (6 év), 2920 nap (8 év)** vizsgálati tartományokat. Ezek az új Engine
3.0-ra vonatkoznak; a korábbi **15×15 perces stratégia maximum 730 napon**
fut az összehasonlíthatóság és az API-korlát miatt.

A hosszú Engine 3.0-futtatás először megkeresi a BTCUSDC/ETHUSDC kereskedési
pár tényleges első elérhető Binance spot 1h/4h/1d gyertyáját. Ezután csak
egy *teljes UTC naptól* kezdi az adatletöltést, fenntart **240 nap**
indikátor-bemelegítést, és a maradék tényleges adathosszt külön riportolja
`data_coverage` alatt. **Nyolc kiválasztott év nem jelent garantáltan nyolc
elérhető évet**; a korábban nem létező kereskedési pár gyertyáit nem helyettesíti
más instrumentum adataival. Bármely historikus adatrés vagy hibás gyertya esetén
a letöltés fail-closed; az eredmény nem publikálható úgy, mintha teljes lenne.

Az Engine 3.0 jelenleg **1h végrehajtási, 4h setup- és napi rezsim** gyertyákat
használ. A historikus adatréteg már ismeri az 5m, 6h és 12h intervallumokat,
de **ezek még nem választható kereskedési idősíkok** – külön stratégia-,
audit-, és végrehajtási modell kell hozzájuk. Az 5m×8 év adat nagy mérete
miatt a Binance monthly archive + checksum (és időbélyeg-konverzió) a tervezett
következő adatforrás; az általános REST 90 000 gyertyás korlátját nem lazítottuk
fel meggondolatlanul.

A 180 napos véletlen stresszablakok száma a rendelkezésre álló discovery
adatokkal nőhet: 2 év esetén körülbelül 2, 4 év esetén 4, 6 év esetén 7,
8 év esetén maximum 8 – a valódi dátumhatárok és az elkülönített holdout
előzetesen adottak. Sok idősík és sok paraméter ismételt próbálgatása
túlillesztést okozhat; a választási szabályokat előre rögzíteni kell.

### Sources and scope

Original Turtle strategy rulebook: [Original Turtle Rules](https://tradingblox.com/originalturtles/originalturtlerules.htm). The systems were multi-market, volatility-unit futures systems with pyramiding and shorting; these are **not reproduced** in our spot-long experiments. Exchange constraints: [Binance Spot filters](https://github.com/binance/binance-spot-api-docs/blob/master/filters.md). Binance historic public data: [Binance Public Data](https://github.com/binance/binance-public-data).

**NOT IMPLEMENTED YET**: genuinely point-in-time symbol universe/exchange filter archives, shared multi-asset portfolio, true order-book/latency-calibrated fills, full original Turtle pyramiding, machine-learned regime switching, advanced DSR/PBO multiple-testing adjustment, news-based trading, and autonomous Demo/Live execution. These require more data, independent validation, and separate engineering work; do not interpret the Engine 3.0 reports as predictive guarantees.

---

# AutoTrading — Binance Spot Demo research

A Binance Spot Demo API-kapcsolatot és egy 25 USDC-s virtuális BTC-vételt már sikeresen kipróbáltunk. **A megvásárolt BTC-t nem adjuk el automatikusan.**

## Strategy Lab 2.0 — egy kattintással, terminál nélkül

**[▶ Stratégiai tesztek indítása a GitHubon](https://github.com/olivrberron-design/try.autotrading/actions/workflows/strategy-lab.yml)**

Válaszd a **Run workflow** gombot, állítsd be a 365/540/730 napot, a BTC/ETH piacokat és a 4/8/12/24/36 véletlen időablakot, majd indítsd el. A GitHub szerverén fut, **nem kell Terminal vagy API-kulcs**, és nem ér hozzá a virtuális BTC-hez.

A **Summary** oldal mutatja mind a 15 stratégiát, külön az **abszolút medián hozamot**, a benchmarkhoz képesti medián előnyt, a drawdownt, a kötéseket és a piaci rezsimeket. Az **Artifacts** szekcióból két külön csomag tölthető le:
- `strategy-lab-dashboard-...`: egy `index.html`, amelyre duplán kattintva a Maceden a Chrome megnyitja az interaktív dashboardot. Van sorrendezhető rangsor, időszakonkénti grafikon, piaci rezsimek és kiválasztott stratégia részletei.
- `strategy-lab-...`: CSV és JSON fájlok a részletes kutatási eredményekhez.

### Opcionális állandó weboldal — GitHub Pages

Ha minden futás után egy állandó webcímen szeretnéd látni a legutolsó dashboardot, nyisd meg a GitHubon:
**Settings → Pages → Build and deployment → Source: GitHub Actions**.

Ezzel engedélyezed, hogy egy sikeres Strategy Lab-futtatás után a workflow automatikusan frissítse a **[Strategy Lab dashboard weboldalt](https://olivrberron-design.github.io/try.autotrading/)**. A beállítás előtt a link még nem biztos, hogy működik; GitHub Actions-ből az offline HTML mindenképpen letölthető. Ez **publikus oldal** egy publikus repóhoz, de csak historikus kutatási eredményeket tartalmaz, semmilyen API-kulcsot vagy számlaadatot nem.

### Milyen 15 stratégiát tesztel?

1. Baseline (EMA + RSI + MACD + volume)
2. RSI momentum + volume
3. RSI mean reversion
4. EMA pullback
5. Donchian breakout 20/10
6. Donchian breakout 55/20
7. Bollinger lower-band reversal
8. Bollinger upper-band breakout
9. MACD crossover
10. RSI strength cross
11. RSI(2) oversold recovery
12. Triple EMA alignment
13. 20-bar rate-of-change momentum
14. EMA + ATR channel breakout
15. Stochastic rebound

A szabályok a `autotrading/catalog.py` fájlban vannak dokumentálva. Ezek **saját tesztelhető implementációk közismert módszercsaládokból**, nem másolt, hitelesített nyereségreceptjei konkrét tradereknek.

### Miben szigorúbb a 2.0?

- A mintavételezett időablakok **nem fedik egymást**, de a hozamok ettől még lehetnek korreláltak. A 0% átfedést program és tesztkód ellenőrzi.
- **Minden stratégia ugyanazokat** a véletlenszerű szakaszokat kapja, azonos fee/slippage feltételekkel.
- Egyéves adaton 36 db különálló 30 napos teszt **nem fér el**. A rendszer automatikusan rövidebb (például 5/7/10/14 napos) tesztablakokat használ; másfél-két évnyi adaton hosszabb szakaszok is választhatók. Ha nem fér bele a vizsgálat, a rendszer hibával leáll, nem hamisítja a függetlenséget.
- A `discover` mód csak a múltbeli adatok első 75%-án kísérletezik. A jelenlegi 25%-os „fenntartott” időszak **nem tekinthető teljesen érintetlennek**, mert a korábbi, 2026-ig futó tesztek egy része már felfedte. A `validate` mód csak külön kérésre értékeli, és az eredményt utólag nem használhatjuk a szabályok hangolására. Valóban friss bizonyítékhoz **jövőbeli felügyelet nélküli demós forward teszt** kell.
- A stratégia csak előzetes kutatási szűrőn lép át, ha van elég kötése, pozitív az abszolút medián hozama, pozitív a benchmarkhoz képesti medián előnye, és az ablakok több mint felében felülmúlja a benchmarkot. **Ez önmagában nem profitgarancia.**
- Piaci rezsim: `bull`/`bear`/`sideways`, kizárólag az ablak elején **már lezárt** 1 órás adatok alapján. A rezsim az ablak során változhat; AI-modell még nincs.
- A kutatási futtatás a GitHubon alapértelmezés szerint **vasárnaponként automatikusan is elindul**, amennyiben a GitHub Actions engedélyezi.

A végső cél nem a múlt legjobb paramétereinek hajszolása, hanem új, időben később felvett piaci adatokon fennmaradó, költségek után is mérhető előny keresése.

---

## Historikus backtesting (korábbi parancssoros mód, jelenleg 15 stratégiával)

A backtest **csak adatot olvas** a Binance hivatalos nyilvános Spot Market Data API-jából: `https://data-api.binance.vision`. Nem használ `.env` kulcsokat, nem küld kereskedési megbízást, és **nem nyúl a demós BTC-hez**. Az összes kötés helyi matematikai szimuláció.

**GitHub Desktop:** Fetch origin → Pull origin → Repository → Open in Terminal, majd:

```bash
python3 -m unittest discover -s tests -v
python3 backtest.py
```

Első futáskor akár 1–3 percig is tarthat, mert a legutóbbi 180 nap + 16 nap indikátor-warmup **valódi 15 perces és órás BTCUSDC/ETHUSDC adatait** tölti le. A letöltött adatokat a `data/history` alatt gyorsítótárazza, a jelentéseket a `data/backtests` alá írja. Ezek nem kerülnek GitHubra.

Rövidebb első próba (30 nap):

```bash
python3 backtest.py --days 30 --symbol BTCUSDC
```

Teljes egyéves teszt:

```bash
python3 backtest.py --days 365
```

Külön költségfeltételekkel:

```bash
python3 backtest.py --days 180 --fee-bps 10 --slippage-bps 5 --allocation 0.2
```

**A modellezési feltételek és korlátok:**
- 15 kutatási stratégia: lásd [STRATEGY_CATALOG.md](STRATEGY_CATALOG.md).
- Minden stratégia **külön**, 5000 USDC indulótőkével szimulál; nincs valódi tőkeáttétel, short vagy több párból összerakott portfólió.
- Alapesetben egyszerre a szabad cash **20%-át** teszi virtuális pozícióba; az egyes stratégiák **nem kezelik a tényleges Binance Demo-egyenleget**.
- Jelzés kizárólag **lezárt 15m gyertyából** és addig lezárult 1h adatokból; végrehajtás a **következő 15m gyertya nyitóján**.
- Mindkét oldalon **10 bázispont** fee és **5 bázispont** kedvezőtlen slippage az alapbeállítás. Ezek feltételezések, nem élő díjak vagy garantált végrehajtási árak.
- **70% train / 30% holdout:** a kiválasztott stratégia kizárólag a train teljesítménye alapján dől el, a holdout csak a későbbi értékelésre szolgál. A holdout kezdetén minden szimulált portfólió újra 5000 USDC-vel indul, a train-ből nyitott pozíció nem megy át.
- A táblázatban hozam, maximum drawdown, lezárt kötések száma, win rate és **azonos 20%-os allokációjú buy-and-hold** szerepel. A részletes JSON a full buy-and-holdot, profit factort, kötésnaplót és a nyitott pozíció becsült felszámolási értékét is tartalmazza.
- **Nem modellezünk stop-loss megbízást**, könyvlikviditást, finanszírozási költséget, változó fee tier-eket vagy order-size filtereket; egy gyertyán belüli mozgás nem garantál teljesíthető árat.
- Ha nincs lezárt kötés, a win rate és profit factor **N/A**, nem 0% vagy 100%. A szimuláció teljesítménye önmagában nem bizonyít jövőbeli előnyt.
- A train/test ismételt válogatása idővel szintén túlillesztést okozhat; később walk-forward validációra és több független időszakra lesz szükség.

A régebbi `demo_smoke_test.py --trade` továbbra is **külön, kifejezett demós megbízási próba**. A backtesthez ezt **ne futtasd**.

Forrás: [Binance Spot Market Data Only](https://github.com/binance/binance-spot-api-docs/blob/master/faqs/market_data_only.md).

---

## Technikai elemzés — új, csak olvasó mód

A technikai elemző modul **nem használ API-kulcsot, nem helyez el megbízást, és nem módosítja a számládon lévő BTC-t**. A Binance demó piaci adataiból (lezárt gyertyákból) dolgozik.

GitHub Desktopban: **Fetch origin**, majd **Pull origin**. A projektmappában Terminal:

```sh
python3 analyze.py
```

Kizárólag BTC/USDC:

```sh
python3 analyze.py --symbol BTCUSDC
```

Csak kiírás, helyi napló nélkül:

```sh
python3 analyze.py --no-log
```

A program BTC/USDC és ETH/USDC párokról lekér **15 perces és 1 órás** gyertyákat. EMA(20/50) keresztet, 1 órás EMA(50/200) trendet, RSI(14)-et, MACD(12/26/9)-et, ATR(14)-et és volumenfeltételt vizsgál. Az elemzést helyben a `data/signals.jsonl` fájlba naplózza, ez Gitből kizárt.

Az `ENTRY_CANDIDATE`, `EXIT_CANDIDATE` és `HOLD` értékek **kutatási jelzések, nem megbízások vagy befektetési ajánlások**. Egy belépési jel sem jelent bizonyítottan nyereséges stratégiát. Ez az első, magyarázható baseline. Következő fejlesztések: szigorúbb walk-forward elemzés, papírtrading, majd előre meghatározott risk engine és külön jóváhagyott, hosszú távú Demo végrehajtás.

## Korábbi Binance Demo API smoke test

A `demo_smoke_test.py` a különálló API-megvalósíthatósági próba, nem a technikai elemző. A `--trade` mód megbízást küld a **virtuális DEMO** számlára, ezért ne indítsd újra, ha már vásároltál! Az állapotot ellenőrizheted:

```sh
python3 demo_smoke_test.py --status
```

A `--status` nem helyez el megbízást. A virtuális BTC-t változatlanul hagyja.

## Biztonság és hozzáférés

- Mindkét modul csak a `https://demo-api.binance.com` címet használja.
- Csak a smoke test igényel DEMO API-kulcsot, helyi `.env` fájlban.
- A `.env`, az állapotfájl és a helyi adatnapló kizárt a Gitből; a kulcsokat soha ne küldd el chaten vagy commitban.
- A piaci adatok és tesztpozíciók nem garantálják az éles kötési árakat, likviditást vagy stratégiateljesítményt.

## Tesztek

```sh
python3 -m unittest discover -s tests -v
```

A tesztek nem küldenek megbízást, és nem kérnek API-kulcsot.

## Dokumentáció

- [Binance Spot Demo](https://developers.binance.info/en/docs/products/spot/demo-mode/general-info)
- [Binance Spot REST API](https://developers.binance.com/en/docs/products/spot/rest-api)
