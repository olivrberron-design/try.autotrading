"""Backtest the book strategies on BTC and ETH. Historical simulation only.

    python3 -m lab4.book_run

Two venues per strategy: Binance USD-M perpetual (long and short, 0.05% taker /
0.02% maker + 0.02% slippage, real 8-hourly funding) and spot long-only
(0.10% fee + 0.05% slippage). Each instrument trades its own half of the
capital; one continuous account per run, reported for 2019-10 – 2022-12 and
2023-01 – 2026-10. Perpetual funding archives start 2019-09, which sets the
start date. Rules are the book's; no parameter was tuned on these results.
"""
import json
from datetime import date
from pathlib import Path

from . import data, metrics
from . import book_engine as E
from . import book_strategies as B

START = date(2017, 8, 1)
SIM_START = date(2019, 10, 1)
SPLIT = date(2023, 1, 1)
SIM_END = date(2026, 11, 1)
SYMBOLS = ("BTCUSDT", "ETHUSDT")
OUT = Path(__file__).resolve().parents[1] / "data" / "lab4" / "out"
ROOT = Path(__file__).resolve().parents[1]
RISK = 0.01   # book: "konzervatív módon 1 százalék kockázat"


def specs(bars):
    """(id, timeframe, factory) for every tested book rule."""
    h1, h4, d1 = bars["1h"], bars["4h"], bars["1d"]
    out = [("turtle_s1s2", "1d", lambda: B.Turtle(d1))]
    for tf, bb in (("4h", h4), ("1d", d1)):
        for f, s in ((21, 55), (55, 100), (100, 200)):
            out.append((f"ma_cross_{f}_{s}", tf, lambda bb=bb, f=f, s=s: B.MACross(bb, f, s)))
    out.append(("ma_cross_8_12", "1h", lambda: B.MACross(h1, 8, 12)))
    out.append(("rsi50", "4h", lambda: B.RSI50(h4)))
    out.append(("rsi50", "1d", lambda: B.RSI50(d1)))
    out.append(("rsi50_mtf_h4_on_h1", "1h", lambda: B.RSI50MTF(h1, h4)))
    for tf, bb in (("4h", h4), ("1d", d1)):
        out.append(("macd", tf, lambda bb=bb: B.MACD(bb)))
        out.append(("cci_divergence", tf, lambda bb=bb: B.CCIDivergence(bb)))
        out.append(("dow_fib", tf, lambda bb=bb: B.DowFib(bb)))
    for tf, bb in (("1h", h1), ("4h", h4), ("1d", d1)):
        out.append(("engulfing", tf, lambda bb=bb: B.Engulfing(bb)))
    return out


def load():
    hourly, bars, funding = {}, {}, {}
    for sym in SYMBOLS:
        hr = data.klines(sym, START, SIM_END, "1h")
        hourly[sym] = hr
        bars[sym] = {tf: E.resample(hr, n) for tf, n in (("1h", 1), ("4h", 4), ("1d", 24))}
        fr = data.funding_rates(sym, date(2019, 9, 1), SIM_END)
        funding[sym] = {round(t / E.HOUR) * E.HOUR: r for t, r in fr}
    return hourly, bars, funding


def period_stats(daily, a, b):
    """daily: [(day_number, equity)] -> metrics over calendar days [a, b)."""
    da, db = (a - date(1970, 1, 1)).days, (b - date(1970, 1, 1)).days
    eq = [e for d, e in daily if da - 1 <= d < db]
    if len(eq) < 30:
        return None
    rets = [eq[k + 1] / eq[k] - 1 for k in range(len(eq) - 1)]
    first = date.fromordinal(date(1970, 1, 1).toordinal() + max(da, daily[0][0]))
    m = metrics.summary(rets, first)
    return {k: m[k] for k in ("cagr", "sharpe", "max_drawdown", "total_return", "worst_year",
                              "rolling182_positive")} | {"years": {y: v["return"] for y, v in m["years"].items()}}


def trade_stats(trades, a, b):
    ta = (a - date(1970, 1, 1)).days * 86_400_000
    tb = (b - date(1970, 1, 1)).days * 86_400_000
    tr = [t for t in trades if ta <= t["closed_ms"] < tb]
    if not tr:
        return {"trades": 0}
    wins = [t["pnl"] for t in tr if t["pnl"] > 0]
    losses = [-t["pnl"] for t in tr if t["pnl"] <= 0]
    years = (b - a).days / 365.0
    return {"trades": len(tr), "trades_per_year": len(tr) / years,
            "win_rate": len(wins) / len(tr),
            "profit_factor": (sum(wins) / sum(losses)) if losses and sum(losses) > 0 else None,
            "long_share": sum(1 for t in tr if t["side"] > 0) / len(tr)}


def main():
    hourly, bars, funding = load()
    s_ms, e_ms = data._ms_of(SIM_START), data._ms_of(SIM_END)
    spy_px = data.spy_total_return(date(2019, 9, 1), SIM_END)
    periods = {"2019-10..2022-12": (SIM_START, SPLIT), "2023-01..2026-10": (SPLIT, SIM_END),
               "full": (SIM_START, SIM_END)}
    report = {"type": "HISTORICAL_SIMULATION_ONLY", "risk_per_trade": RISK,
              "venues": {v.name: {"taker": v.taker, "maker": v.maker, "slip": v.slip,
                                  "short": v.allow_short, "funding": v.funding} for v in (E.PERP, E.SPOT)},
              "periods": {k: [a.isoformat(), b.isoformat()] for k, (a, b) in periods.items()},
              "spy": {k: metrics.spy_summary(spy_px, a, b) for k, (a, b) in periods.items()},
              "btc_buy_hold": {}, "results": []}
    # BTC buy-and-hold on the same daily marks
    bh = [(t // 86_400_000, bar[3]) for t, bar in sorted(hourly["BTCUSDT"].items())
          if s_ms <= t < e_ms and (t // E.HOUR) % 24 == 23]
    for k, (a, b) in periods.items():
        report["btc_buy_hold"][k] = period_stats(bh, a, b)
    keys = [(sid, tf) for sid, tf, _ in specs(bars["BTCUSDT"])]
    for idx, (sid, tf) in enumerate(keys):
        for venue in (E.PERP, E.SPOT, E.stressed(E.PERP)):
            sleeves, dailies = [], []
            for sym in SYMBOLS:
                fac = specs(bars[sym])[idx][2]
                strat = fac()
                sl, daily = E.run(strat, hourly[sym], bars[sym][tf], venue, s_ms, e_ms,
                                  capital=0.5, risk=RISK, funding=funding[sym])
                sleeves.append(sl)
                dailies.append(dict(daily))
            days = sorted(set(dailies[0]) & set(dailies[1]))
            port = [(d, dailies[0][d] + dailies[1][d]) for d in days]
            trades = sleeves[0].trades + sleeves[1].trades
            row = {"strategy": sid, "timeframe": tf, "venue": venue.name,
                   "fees": sum(s.fees for s in sleeves), "funding_paid": sum(s.funding_paid for s in sleeves),
                   "periods": {}}
            for k, (a, b) in periods.items():
                ps = period_stats(port, a, b)
                if ps:
                    ps.update(trade_stats(trades, a, b))
                    spy = report["spy"][k]
                    ps["beats_spy_sharpe"] = ps["sharpe"] > spy["sharpe"]
                    ps["beats_spy_cagr"] = ps["cagr"] > spy["cagr"]
                row["periods"][k] = ps
            report["results"].append(row)
            f = row["periods"]["full"] or {}
            pa, pb = row["periods"]["2019-10..2022-12"] or {}, row["periods"]["2023-01..2026-10"] or {}
            print(f"{sid:20s} {tf:3s} {venue.name:24s} full CAGR {f.get('cagr', 0)*100:6.1f}% "
                  f"Sh {f.get('sharpe', 0):5.2f} MDD {f.get('max_drawdown', 0)*100:5.1f}% | "
                  f"A Sh {pa.get('sharpe', 0):5.2f} B Sh {pb.get('sharpe', 0):5.2f} | "
                  f"trades/yr {f.get('trades_per_year', 0):6.1f} win {f.get('win_rate', 0)*100:4.0f}%", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "book.json").write_text(json.dumps(report, indent=1, default=str))
    slim = {k: v for k, v in report.items() if k != "results"}
    slim["results"] = [{"strategy": r["strategy"], "timeframe": r["timeframe"], "venue": r["venue"],
                        "periods": {k: ({x: p[x] for x in ("cagr", "sharpe", "max_drawdown", "trades",
                                                           "win_rate", "profit_factor") if x in p} if p else None)
                                    for k, p in r["periods"].items()}} for r in report["results"]]
    (ROOT / "reports" / "lab4-book.json").write_text(json.dumps(slim, indent=1, default=str))
    print("wrote", OUT / "book.json")


if __name__ == "__main__":
    main()
