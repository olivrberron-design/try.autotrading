# Előre rögzített kiértékelési szabály: 6 hónapos papírteszt

Rögzítve: **2026-11-28**, mielőtt bármelyik új stratégia első kitöltése megtörtént
volna. A kiértékelés napja: **2027-05-29**. Addig nem módosítjuk a szabályt, és nem
emelünk ki stratégiát.

## Mit mérünk

Mindegyik stratégiára a saját első kitöltési napjától
(`paper/registry.json`) a kiértékelés napjáig:

- teljes hozam;
- legnagyobb visszaesés;
- kötések száma.

Ugyanerre az időszakra összevetjük:

- **S&P 500** (SPY, osztalékkal);
- **BTC-tartás**;
- **placebók:** véletlenszerűen választó, egyébként azonos felépítésű ál-stratégiák
  (`lab4/paper_extra.py`).

Keverék, amelyet a komponensekből számolunk: **70% SPY + 30% `book_turtle_spot`**,
havi újrasúlyozással.

## Mikor számít egy stratégia „jövőbeli jelöltnek”

Mind a négy feltételnek teljesülnie kell:

1. A hozama nagyobb, mint az S&P 500-é ugyanarra az időszakra.
2. A hozama nagyobb, mint a **legjobb placebóé**.
3. A legnagyobb visszaesése legfeljebb másfélszerese a backtestben mért
   legnagyobb visszaesésnek.
4. A backtestje is pozitív volt. Ha egy backtestben veszteséges szabály fél év
   alatt nyer, az szerencse, nem jelölt.

## A család egészére (szerencsepróba)

Megszámoljuk, a valódi stratégiák hány százaléka verte az S&P-t, és ugyanezt a
placebóknál is. Ha a valódiak aránya nem egyértelműen magasabb (legalább
kétszerese a placebókénak), akkor az eredmény: **a 6 hónap nem mutat tudást.**

## Amit a 6 hónap nem dönt el

- **Medvepiac:** ha a BTC az időszak nagy részében a 100 napos átlaga alatt van, a
  trend- és momentum-stratégiák várhatóan nagyrészt készpénzben ülnek. Akkor azt
  nézzük, mennyivel veszítettek kevesebbet a BTC-nél, nem azt, hogy verték-e az
  S&P-t.
- **Éles kereskedés:** élőt vagy demót 6 hónapos eredmény alapján sem indítunk
  külön jóváhagyás nélkül. A legjobb esetben is csak kis, előre rögzített méretű
  próba jöhet szóba.
- **Statisztikai súly:** 6 hónap egyetlen stratégiánál nagyon kevés adat.
