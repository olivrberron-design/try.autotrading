# Előre rögzített papírteszt (forward test)

A `paper/registry.json`-ban befagyasztott stratégiák **naponta, új piaci adaton**
futnak. Csak hipotetikus kötések: nincs API-kulcs, nincs tőzsdei fiók, nincs megbízás.

- **Ki futtatja:** a `lab4 forward paper test` GitHub Actions workflow minden nap
  00:23 UTC körül.
- **Döntés:** csak a 00:00 UTC-kor lezárult napi gyertyákból.
- **Kitöltés:** az aznapi hivatalos nyitóáron, 0,15%/oldal költséggel. A motor
  pontosan ugyanaz, mint a backtesté (`lab4/engine.py`), és egy ellenőrzés szerint
  egy 143 napos múltbeli ablakon centre azonos eredményt ad.
- **Befagyasztás:** a regisztrációkor a stratégia kódfájljainak SHA-256 lenyomata
  rögzítve van. Ha bármelyik fájl változik, a futás leáll. Stratégiát módosítani
  csak új azonosítóval és új kezdőnappal lehet, a meglévő rekord nem írható át
  utólag.
- **Kimenet:** a `paper/forward.json` tartalma:
  - tőkegörbe;
  - minden napi döntés (súlyok);
  - a BTC tartás és az S&P 500 (SPY) összehasonlítása ugyanarra az időszakra.
  
  A git-történet mutatja, hogy minden napi döntés publikus volt, mielőtt a
  kimenetele kiderült.
- **Kiértékelés:** legalább 3–6 hónap után. Ennél rövidebb idő alatt a
  véletlen dominál.

Regisztrált stratégiák: **42** (32 valódi + 10 placebo). A lista a
[`registry.json`](registry.json)-ban van, a kiértékelési szabály az
[`EVALUATION.md`](EVALUATION.md)-ben, rögzítve 2026-11-28-án.

- **Első kitöltés 2026-11-22:** `xs_mom_top5_vt`, `btceth_trend_vt`, `pattern_top5_vt`.
- **Első kitöltés 2026-11-29:**
  - **lab4 napi stratégiák:** `xs_mom_top5`, `tsmom_universe_vt`, `ew_universe`,
    `xs_ridge_rank`, `regime_learned_frozen`, valamint a momentum négy változata
    (`xs_mom_top3_vt`, `xs_mom_top7_vt`, `xs_mom_lb14_vt`, `xs_mom_lb56_vt`).
  - **A könyv mind a 20 szabálya spot, BTC+ETH változatban** (`book_*`): Turtle,
    mozgóátlag-kereszteződések, RSI 50 (az MTF változattal), MACD, CCI-divergencia,
    Dow+Fibonacci, engulfing. Ezek a [`lab4/BOOK.md`](../lab4/BOOK.md) óra-alapú,
    stop-megbízásos motorján futnak (`lab4/book_engine.py`).
  - **Placebók:** 8 véletlen érmeválasztó és 2 véletlen időzítő
    (`lab4/paper_extra.py`). Ugyanaz a felépítésük, mint a valódiaké, csak a
    döntés véletlen. Azt mérik, mennyire néz ki jól a puszta szerencse.

Kimaradtak a funding carry-t vagy perpetual shortot használó változatok, mert a
napi funding adat nem érhető el a GitHub szervereiről.
