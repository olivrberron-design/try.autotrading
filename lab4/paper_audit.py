"""Audit of the forward paper test: are all strategies running the right rules?

    python3 -m lab4.paper_audit            # registry + frozen code + live rules
    python3 -m lab4.paper_audit --replay   # also replay every entry vs backtest

1. Registry: each entry points to the intended function/class, parameters,
   timeframe, venue, symbols, risk, cost and start date (EXPECTED below).
2. Frozen code: SHA-256 of every frozen file equals the registered value.
3. Live rules: today's decisions in paper/forward.json are recomputed from raw
   candles with independent, minimal code (not the strategy implementation).
4. Replay (--replay): every entry is registered into a temporary registry with
   a past start, run through the paper runner, and compared with the research
   backtest of the same rule. They must match to rounding.
"""
import argparse
import json
import math
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REG = ROOT / "paper" / "registry.json"
FWD = ROOT / "paper" / "forward.json"

BASE = ["lab4/engine.py", "lab4/strategies.py", "lab4/data.py"]
EXTRA = BASE + ["lab4/paper_extra.py"]
PATTERN = BASE + ["lab4/features.py", "lab4/pattern_strategy.py"]
BOOK = ["lab4/book_engine.py", "lab4/book_strategies.py", "lab4/data.py"]


def _daily(module, fn, files, first, warm=False):
    return {"engine": "daily", "module": module, "function": fn, "files": files, "first": first,
            "cost": 0.0015, "long_warmup": warm}


def _book(cls, tf, kw=None, first="2026-11-29"):
    return {"engine": "book", "class": cls, "timeframe": tf, "kwargs": kw or {}, "venue": "spot",
            "symbols": ["BTCUSDT", "ETHUSDT"], "risk": 0.01, "files": BOOK, "first": first}


EXPECTED = {
    "xs_mom_top5_vt": _daily("lab4.strategies", "xs_mom_top5_vt", BASE, "2026-11-22"),
    "btceth_trend_vt": _daily("lab4.strategies", "btceth_trend_vt", BASE, "2026-11-22"),
    "pattern_top5_vt": _daily("lab4.pattern_strategy", "pattern_top5_vt", PATTERN, "2026-11-22"),
    "book_turtle_spot": _book("Turtle", "1d"),
    "book_macd_d1_spot": _book("MACD", "1d"),
    "xs_mom_top5": _daily("lab4.strategies", "xs_mom_top5", BASE, "2026-11-29"),
    "tsmom_universe_vt": _daily("lab4.strategies", "tsmom_universe_vt", BASE, "2026-11-29"),
    "ew_universe": _daily("lab4.strategies", "ew_universe", BASE, "2026-11-29"),
    "xs_ridge_rank": _daily("lab4.strategies", "xs_ridge_rank", BASE, "2026-11-29", warm=True),
    "regime_learned_frozen": _daily("lab4.paper_extra", "regime_learned_frozen", EXTRA, "2026-11-29", warm=True),
    **{n: _daily("lab4.paper_extra", n, EXTRA, "2026-11-29")
       for n in ("xs_mom_top3_vt", "xs_mom_top7_vt", "xs_mom_lb14_vt", "xs_mom_lb56_vt")},
    **{f"placebo_random_top5_vt_s{s}": _daily("lab4.paper_extra", f"placebo_random_top5_vt_s{s}", EXTRA,
                                              "2026-11-29") for s in range(1, 9)},
    **{f"placebo_weekly_coinflip_btceth_s{s}": _daily("lab4.paper_extra", f"placebo_weekly_coinflip_btceth_s{s}",
                                                      EXTRA, "2026-11-29") for s in (11, 12)},
    "book_ma_21_55_4h_spot": _book("MACross", "4h", {"fast": 21, "slow": 55}),
    "book_ma_55_100_4h_spot": _book("MACross", "4h", {"fast": 55, "slow": 100}),
    "book_ma_100_200_4h_spot": _book("MACross", "4h", {"fast": 100, "slow": 200}),
    "book_ma_21_55_1d_spot": _book("MACross", "1d", {"fast": 21, "slow": 55}),
    "book_ma_55_100_1d_spot": _book("MACross", "1d", {"fast": 55, "slow": 100}),
    "book_ma_100_200_1d_spot": _book("MACross", "1d", {"fast": 100, "slow": 200}),
    "book_ma_8_12_1h_spot": _book("MACross", "1h", {"fast": 8, "slow": 12}),
    "book_rsi50_4h_spot": _book("RSI50", "4h"),
    "book_rsi50_1d_spot": _book("RSI50", "1d"),
    "book_rsi50_mtf_spot": _book("RSI50MTF", "1h"),
    "book_macd_4h_spot": _book("MACD", "4h"),
    "book_cci_div_4h_spot": _book("CCIDivergence", "4h"),
    "book_cci_div_1d_spot": _book("CCIDivergence", "1d"),
    "book_dow_fib_4h_spot": _book("DowFib", "4h"),
    "book_dow_fib_1d_spot": _book("DowFib", "1d"),
    "book_engulfing_1h_spot": _book("Engulfing", "1h"),
    "book_engulfing_4h_spot": _book("Engulfing", "4h"),
    "book_engulfing_1d_spot": _book("Engulfing", "1d"),
}


def check_registry(reg):
    from . import paper as P
    problems, seen = [], set()
    for e in reg["strategies"]:
        sid = e["id"]
        seen.add(sid)
        x = EXPECTED.get(sid)
        if x is None:
            problems.append(f"{sid}: not in the expected list")
            continue
        if x["first"] != e["first_fill_day"]:
            problems.append(f"{sid}: first fill {e['first_fill_day']} != {x['first']}")
        if sorted(e["frozen_files"]) != sorted(x["files"]):
            problems.append(f"{sid}: frozen files {sorted(e['frozen_files'])} != {sorted(x['files'])}")
        for rel, sha in e["frozen_files"].items():
            if P.file_sha(rel) != sha:
                problems.append(f"{sid}: {rel} changed since registration")
        if x["engine"] == "book":
            got = (e.get("engine"), e.get("class"), e.get("timeframe"), e.get("kwargs"), e.get("venue"),
                   e.get("symbols"), e.get("risk"))
            want = ("book", x["class"], x["timeframe"], x["kwargs"], x["venue"], x["symbols"], x["risk"])
            if got != want:
                problems.append(f"{sid}: book spec {got} != {want}")
        else:
            got = (e.get("module"), e.get("function"), e.get("cost_per_side"), bool(e.get("warmup_days")))
            want = (x["module"], x["function"], x["cost"], x["long_warmup"])
            if got != want:
                problems.append(f"{sid}: daily spec {got} != {want}")
            if x["long_warmup"]:
                need = (date.fromisoformat(e["first_fill_day"]) - date(2017, 8, 1)).days
                if e.get("warmup_days", 0) < need:
                    problems.append(f"{sid}: warm-up {e.get('warmup_days')} < {need} (must reach 2017-08-01)")
            P.resolve(e)  # must import
    for sid in EXPECTED:
        if sid not in seen:
            problems.append(f"{sid}: expected but not registered")
    return problems


# -- independent rule checks on today's live decisions --------------------------------

def _sma(xs, n):
    return sum(xs[-n:]) / n if len(xs) >= n else None


def _daily_closes(asset, end):
    from . import data
    rows = data.asset_daily(asset, end - timedelta(days=420), end)
    return [rows[t][3] for t in sorted(rows)], sorted(rows)


def check_live_rules(fwd, reg):
    """Recompute a few decisions from raw candles with independent code."""
    from . import data
    out, problems = [], []
    today = date.fromisoformat(fwd["latest_open_day"])
    yesterday = today - timedelta(days=1)
    s = fwd["strategies"]
    # (a) BTC > SMA100 market filter at the latest weekly decision (Tuesday close)
    tue = yesterday - timedelta(days=(yesterday.weekday() - 1) % 7)
    btc, days = _daily_closes("BTC", tue + timedelta(days=1))
    risk_on = btc[-1] > _sma(btc, 100)
    out.append(f"BTC close {btc[-1]:.0f} vs SMA100 {_sma(btc, 100):.0f} at {tue} close -> risk-on={risk_on}")
    for sid in ("xs_mom_top5_vt", "xs_mom_top5", "xs_mom_top3_vt", "xs_mom_top7_vt", "xs_mom_lb14_vt",
                "xs_mom_lb56_vt", "pattern_top5_vt", "xs_ridge_rank") + tuple(
                    f"placebo_random_top5_vt_s{k}" for k in range(1, 9)):
        w = (s[sid]["today_target"] or {}).get("weights", {})
        if not risk_on and w:
            problems.append(f"{sid}: holds {w} although BTC <= SMA100 at {tue}")
    if not risk_on:
        out.append("BTC filter OFF -> all 17 BTC-filtered momentum/pattern/ridge/placebo entries must be in cash: "
                   + ("OK" if not [p for p in problems if "BTC <= SMA100" in p] else "VIOLATION"))
    # (b) btceth_trend_vt: long only if close > SMA50 > SMA200 (yesterday's close)
    for a in ("BTC", "ETH"):
        c, _ = _daily_closes(a, today)
        cond = c[-1] > _sma(c, 50) > _sma(c, 200)
        held = a in (s["btceth_trend_vt"]["today_target"] or {}).get("weights", {})
        out.append(f"btceth_trend_vt {a}: close {c[-1]:.2f} SMA50 {_sma(c, 50):.2f} SMA200 {_sma(c, 200):.2f} "
                   f"-> rule says {'hold' if cond else 'cash'}, record {'holds' if held else 'cash'}")
        if cond != held:
            problems.append(f"btceth_trend_vt {a}: rule/record mismatch")
    # (c) ew_universe: equal weights over coins tradable at the monthly anchor
    w = (s["ew_universe"]["today_target"] or {}).get("weights", {})
    if w:
        vals = sorted(set(round(x, 6) for x in w.values()))
        out.append(f"ew_universe: {len(w)} coins, weights {vals}")
        if len(vals) != 1 or abs(sum(w.values()) - 1) > 1e-3:
            problems.append("ew_universe: weights not equal / not summing to 1")
    # (d) Turtle: pending long stop levels = 20/55-day highs (spot: no short orders)
    for sym in ("BTCUSDT", "ETHUSDT"):
        st = s["book_turtle_spot"]["state"][sym]
        rows = data.daily_klines(sym, today - timedelta(days=90), today)
        highs = [rows[t][1] for t in sorted(rows)]
        h20, h55 = max(highs[-20:]), max(highs[-55:])
        lv = sorted(round(o["price"], 2) for o in st["pending_orders"] if o["side"] > 0)
        shorts = [o for o in st["pending_orders"] if o["side"] < 0]
        out.append(f"Turtle {sym}: position {st['position_qty']}, pending long stops {lv}; "
                   f"20d high {h20:.2f}, 55d high {h55:.2f}")
        if shorts:
            problems.append(f"Turtle {sym}: spot record has short orders")
        if st["position_qty"] == 0 and not (set(lv) <= {round(h20, 2), round(h55, 2)} and round(h55, 2) in lv):
            problems.append(f"Turtle {sym}: pending levels {lv} not the 20/55-day highs")
    return out, problems


# -- replay: paper runner vs research backtest on a past window ------------------------------

def replay(start=date(2026, 8, 1), end=date(2026, 11, 20)):
    import tempfile
    from . import paper as P
    from . import run as R
    from . import metrics
    from . import book_run as BR
    from . import book_engine as E
    from . import book_strategies as B
    from . import data
    from .engine import simulate
    import importlib
    reg = json.loads(REG.read_text())
    with tempfile.TemporaryDirectory() as d:
        P.PAPER, P.REGISTRY, P.FORWARD = Path(d), Path(d) / "registry.json", Path(d) / "forward.json"
        clone = {"strategies": []}
        for e in reg["strategies"]:
            e2 = dict(e)
            e2["first_fill_day"] = start.isoformat()
            if e2.get("warmup_days"):
                e2["warmup_days"] = (start - date(2017, 8, 1)).days
            clone["strategies"].append(e2)
        P.REGISTRY.write_text(json.dumps(clone))
        out = P.update(today=end + timedelta(days=1))
    p = R.build_panel(end + timedelta(days=1))
    a, b = p.index_of(start), p.index_of(end)
    hourly, bars, _f = BR.load()
    rows, worst = [], 0.0
    for e in reg["strategies"]:
        sid = e["id"]
        if e.get("engine") == "book":
            ds = []
            tf = e["timeframe"]
            for sym in e["symbols"]:
                if e["class"] == "RSI50MTF":
                    st = B.RSI50MTF(bars[sym]["1h"], bars[sym]["4h"])
                else:
                    st = getattr(B, e["class"])(bars[sym][tf], **e.get("kwargs", {}))
                _sl, daily = E.run(st, hourly[sym], bars[sym][tf], E.SPOT, data._ms_of(start) - E.HOUR,
                                   data._ms_of(end), capital=1.0 / len(e["symbols"]), risk=e["risk"])
                ds.append(dict(daily))
            last = max(set(ds[0]) & set(ds[1]))
            bt = sum(x[last] for x in ds)
            day = datetime.fromtimestamp(last * 86_400, timezone.utc).date().isoformat()
            pv = dict((d_, v) for d_, v in out["strategies"][sid]["equity_curve"]).get(day)
        else:
            fn = getattr(importlib.import_module(e["module"]), e["function"])
            res = simulate(p, fn, a, b, cost=e["cost_per_side"])
            bt = metrics.equity(res["returns"])[-1]
            day = end.isoformat()
            pv = dict((d_, v) for d_, v in out["strategies"][sid]["equity_curve"]).get(day)
        diff = abs((pv or float("nan")) - bt)
        worst = max(worst, diff if not math.isnan(diff) else 1.0)
        rows.append((sid, bt, pv, diff))
    return rows, worst


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--replay", action="store_true")
    args = ap.parse_args()
    reg = json.loads(REG.read_text())
    fwd = json.loads(FWD.read_text())
    probs = check_registry(reg)
    print(f"[1-2] registry + frozen code: {len(reg['strategies'])} entries, problems: {len(probs)}")
    for x in probs:
        print("   ", x)
    info, rule_probs = check_live_rules(fwd, reg)
    print(f"[3] live rule checks ({fwd['latest_open_day']} open), problems: {len(rule_probs)}")
    for x in info + rule_probs:
        print("   ", x)
    if args.replay:
        rows, worst = replay()
        print(f"[4] replay paper runner vs backtest, 2026-08-01..2026-11-20: worst abs diff {worst:.2e}")
        for sid, bt, pv, diff in rows:
            flag = "OK" if diff < 1e-4 else "MISMATCH"
            print(f"    {sid:36s} backtest {bt:.6f} paper {pv if pv is None else round(pv, 6)} {flag}")
        probs += [r[0] for r in rows if not r[3] < 1e-4]
    sys.exit(1 if probs or rule_probs else 0)


if __name__ == "__main__":
    main()
