"""The lab4 candidate strategies on forex (daily Yahoo Finance data, 2004-2026).

Historical simulation only: no broker, no orders. Run:  python3 -m lab4.fx

What is tested (each applied identically to every pair):
  * book Turtle S1/S2 and daily MACD (lab4.book_strategies, same code as on
    crypto), long and short, 1% risk sizing, max 10x leverage per pair;
  * time-series trend (crypto btceth_trend_vt): close > SMA50 > SMA200 long,
    mirrored short, sized to 10% annual volatility per pair;
  * cross-sectional momentum (crypto xs_mom_top5_vt): 17 currencies vs USD,
    weekly top 5 by 28-bar return (> 0), 10% portfolio vol target; plus the
    classic long/short version (top 5 vs bottom 5);
  * pattern composite (crypto pattern_top5_vt) with the features that exist
    in FX (idio vol, basket correlation, ATR, 90-bar drawdown; no volume).
Costs per side by pair class (fraction of price), stress = 2x. Swap/carry
(interest differential) is NOT modelled: interest-rate data could not be
loaded here. That matters most for high-yield EM pairs (TRY, ZAR, MXN, HUF,
PLN), so G10 and EM results are also reported separately.
"""
import json
import math
import subprocess
import time
from datetime import date, datetime, timezone
from pathlib import Path

from . import book_engine as E
from . import book_strategies as B
from . import data as D

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "lab4" / "fx"
OUT = ROOT / "data" / "lab4" / "out"
DAY = 86_400_000
G10 = ("EUR", "GBP", "AUD", "NZD", "JPY", "CHF", "CAD", "SEK", "NOK", "DKK", "USD")
COST = {"major": 0.0001, "cross": 0.0002, "scandi": 0.0003, "cee": 0.0005, "em": 0.0008}
EM_CLASS = {"SEK": "scandi", "NOK": "scandi", "DKK": "scandi", "SGD": "scandi",
            "PLN": "cee", "HUF": "cee", "CZK": "cee", "ILS": "cee",
            "TRY": "em", "ZAR": "em", "MXN": "em"}
MAJORS = ("EURUSD", "GBPUSD", "AUDUSD", "NZDUSD", "USDJPY", "USDCHF", "USDCAD")
CROSSES = ("EURGBP", "EURJPY", "EURCHF", "EURAUD", "EURCAD", "EURNZD", "GBPJPY", "GBPCHF",
           "GBPAUD", "GBPCAD", "GBPNZD", "AUDJPY", "AUDCAD", "AUDCHF", "AUDNZD", "CADJPY",
           "CADCHF", "CHFJPY", "NZDJPY", "NZDCAD", "NZDCHF")
USD_EM = ("USDSEK", "USDNOK", "USDDKK", "USDSGD", "USDZAR", "USDMXN", "USDTRY", "USDPLN",
          "USDHUF", "USDCZK", "USDILS")
EUR_EM = ("EURHUF", "EURPLN", "EURSEK", "EURNOK", "EURCZK", "EURTRY")
PAIRS = MAJORS + CROSSES + USD_EM + EUR_EM
XS_CCYS = ("EUR", "GBP", "AUD", "NZD", "JPY", "CHF", "CAD", "SEK", "NOK", "SGD",
           "ZAR", "MXN", "TRY", "PLN", "HUF", "CZK", "ILS")   # DKK left out: pegged to EUR


def yahoo_ticker(pair):
    return (pair[3:] + "=X") if pair.startswith("USD") else (pair + "=X")


def pair_class(pair):
    a, b = pair[:3], pair[3:]
    if pair in MAJORS:
        return "major"
    em = [EM_CLASS[x] for x in (a, b) if x in EM_CLASS]
    if em:
        return max(em, key=lambda k: COST[k])
    return "cross"


def is_g10(pair):
    return pair[:3] in G10 and pair[3:] in G10


def load(pair, start=date(2004, 1, 1), end=date(2026, 11, 21)):
    """Daily bars [(date_iso, o, h, l, c)], cached; OHLC made self-consistent."""
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{pair}.json"
    if not path.exists():
        t0 = int(datetime(start.year, start.month, start.day, tzinfo=timezone.utc).timestamp())
        t1 = int(datetime(end.year, end.month, end.day, tzinfo=timezone.utc).timestamp())
        url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{yahoo_ticker(pair)}"
               f"?period1={t0}&period2={t1}&interval=1d")
        for attempt in range(4):
            r = subprocess.run(["curl", "-sS", "-m", "60", "-A", "Mozilla/5.0", url],
                               capture_output=True, text=True)
            if r.returncode == 0 and r.stdout.startswith("{"):
                break
            time.sleep(2 * (attempt + 1))
        res = json.loads(r.stdout)["chart"]["result"][0]
        q = res["indicators"]["quote"][0]
        rows = []
        for ts, o, h, l, c in zip(res["timestamp"], q["open"], q["high"], q["low"], q["close"]):
            if None in (o, h, l, c) or min(o, h, l, c) <= 0:
                continue
            d = datetime.fromtimestamp(ts, timezone.utc).date().isoformat()
            rows.append([d, o, h, l, c])
        path.write_text(json.dumps(rows))
    rows = json.loads(path.read_text())
    dedup, prev = [], None
    for r in rows:
        if prev is None or r[0] > prev:
            dedup.append(r)
            prev = r[0]
    out, fixed = [], 0
    for i, (d, o, h, l, c) in enumerate(dedup):
        if 0 < i < len(dedup) - 1:
            c0, c2 = dedup[i - 1][4], dedup[i + 1][4]
            # one-day spike that fully reverts next day = bad tick; real moves
            # (e.g. TRY in Dec 2021) persist and are kept
            if abs(math.log(c / c0)) > 0.25 and abs(math.log(c2 / c0)) < 0.05:
                fixed += 1
                continue
        hh, ll = max(h, o, c), min(l, o, c)
        fixed += (hh != h) + (ll != l)
        out.append((d, o, hh, ll, c))
    return out, fixed


# -- book strategies on daily FX bars -------------------------------------------------

class _FxSleeve(E.Sleeve):
    def __init__(self, capital, venue, risk=0.01, max_lev=10.0):
        super().__init__(capital, venue, risk, max_lev)


def run_book(strategy_cls, bars, cost, start_iso, end_iso, capital=1.0, risk=0.01):
    """Daily bars as steps of the hourly engine (pessimistic intrabar order now
    applies within a day). Returns [(date_iso, equity)], trades."""
    steps, tf = {}, []
    for k, (d, o, h, l, c) in enumerate(bars):
        t = k * DAY
        steps[t] = (o, h, l, c, 0.0)
        tf.append({"t": t, "o": o, "h": h, "l": l, "c": c, "close_ms": t + E.HOUR})
    idx = {d: k for k, (d, *_r) in enumerate(bars)}
    ks = [k for d, k in idx.items() if start_iso <= d < end_iso]
    if not ks:
        return [], []
    venue = E.Venue("fx", taker=cost, maker=cost, slip=0.0, allow_short=True, funding=False)
    saved = E.Sleeve
    E.Sleeve = _FxSleeve          # FX accounts are leveraged: allow up to 10x per pair
    try:
        sl, daily = E.run(strategy_cls(tf), steps, tf, venue, min(ks) * DAY, (max(ks) + 1) * DAY,
                          capital=capital, risk=risk)
    finally:
        E.Sleeve = saved
    return blown_floor([(bars[d][0], eq) for d, eq in daily]), sl.trades


def blown_floor(curve):
    """A leveraged account that loses all its equity is closed: equity stays 0."""
    out, dead = [], False
    for d, e in curve:
        dead = dead or e <= 0
        out.append((d, 0.0 if dead else e))
    return out


# -- weight-based daily FX simulator (long and short) -----------------------------------

def simulate_weights(dates, opens, weight_fn, costs, start_iso, end_iso, gross_cap=5.0):
    """Decide at the close of day k-1 with data <= k-1, trade at the open of k,
    hold open(k) -> open(k+1). opens[name][k] may be None (not tradable)."""
    w, curve, eq = {}, [], 1.0
    names = list(opens)
    for k in range(1, len(dates) - 1):
        if not (start_iso <= dates[k] < end_iso):
            continue
        target = {a: x for a, x in weight_fn(k - 1).items() if abs(x) > 1e-9
                  and opens[a][k] is not None and opens[a][k + 1] is not None}
        g = sum(abs(x) for x in target.values())
        if g > gross_cap:
            target = {a: x * gross_cap / g for a, x in target.items()}
        tc = sum(abs(target.get(a, 0) - w.get(a, 0)) * costs[a] for a in set(target) | set(w))
        r = sum(x * (opens[a][k + 1] / opens[a][k] - 1) for a, x in target.items())
        eq = max(0.0, eq * (1 - tc) * (1 + r))
        curve.append((dates[k + 1], eq))
        if eq <= 0:
            break  # account wiped out
        w = {a: x * (opens[a][k + 1] / opens[a][k]) / (1 + r) for a, x in target.items()} if 1 + r > 0 else {}
        for a in names:
            if a not in target:
                w.pop(a, None)
    return curve


def _ann_vol(closes, k, n=30, ppy=260):
    w = closes[k - n:k + 1]
    if k - n < 0 or any(x is None for x in w):
        return None
    rs = [math.log(w[i] / w[i - 1]) for i in range(1, len(w))]
    m = sum(rs) / len(rs)
    return math.sqrt(sum((x - m) ** 2 for x in rs) / (len(rs) - 1) * ppy)


def _sma(closes, k, n):
    w = closes[k - n + 1:k + 1]
    if k - n + 1 < 0 or any(x is None for x in w):
        return None
    return sum(w) / n


# -- metrics -------------------------------------------------------------------------

def stats(curve, a_iso, b_iso, ppy=260):
    pts = [(d, e) for d, e in curve if a_iso <= d < b_iso]
    if len(pts) < 60:
        return None
    eqs = [e for _, e in pts]
    if eqs[0] <= 0:
        return None  # sleeve already wiped out before this period
    rets = [eqs[i + 1] / eqs[i] - 1 if eqs[i] > 0 else 0.0 for i in range(len(eqs) - 1)]
    days = (date.fromisoformat(pts[-1][0]) - date.fromisoformat(pts[0][0])).days or 1
    total = eqs[-1] / eqs[0]
    m = sum(rets) / len(rets)
    sd = math.sqrt(sum((x - m) ** 2 for x in rets) / (len(rets) - 1)) if len(rets) > 1 else 0
    peak, mdd, e = 1.0, 0.0, 1.0
    for x in rets:
        e *= 1 + x
        peak = max(peak, e)
        mdd = max(mdd, 1 - e / peak)
    return {"cagr": total ** (365.25 / days) - 1 if total > 0 else -1.0,
            "sharpe": m / sd * math.sqrt(ppy) if sd > 0 else 0.0,
            "vol": sd * math.sqrt(ppy), "max_drawdown": mdd, "total_return": total - 1}


PERIODS = {"2005-2014": ("2005-01-01", "2015-01-01"), "2015-2026": ("2015-01-01", "2026-11-01"),
           "2019-10..2026-10": ("2019-10-01", "2026-11-01"), "full": ("2005-01-01", "2026-11-01")}


def combine_rebalanced(curves):
    """Equal-weight portfolio rebalanced daily: the mean daily return of the
    sleeves that are alive and have data that day (a wiped-out sleeve
    contributes its -100% day, then drops out)."""
    rets = {}
    for c in curves:
        for (d0, e0), (d1, e1) in zip(c, c[1:]):
            if e0 > 0:
                rets.setdefault(d1, []).append(e1 / e0 - 1)
    eq, out = 1.0, []
    for d in sorted(rets):
        eq *= 1 + sum(rets[d]) / len(rets[d])
        out.append((d, eq))
    return out


def combine(curves):
    """Equal-capital portfolio: each sleeve gets 1/N of capital at the start and
    holds cash (1.0) until its pair has data; later values carry forward over
    missing dates. Curves must already be normalised to start at 1."""
    curves = [c for c in curves if c]
    if not curves:
        return []
    dates = sorted({d for c in curves for d, _ in c})
    pos = [0] * len(curves)
    last = [1.0] * len(curves)
    out = []
    for d in dates:
        for j, c in enumerate(curves):
            while pos[j] < len(c) and c[pos[j]][0] <= d:
                last[j] = c[pos[j]][1]
                pos[j] += 1
        out.append((d, sum(last) / len(last)))
    return out


def main():
    bars, fixes = {}, {}
    for p in PAIRS:
        try:
            bars[p], fixes[p] = load(p)
        except Exception as exc:  # a missing ticker must not stop the study
            print("skip", p, type(exc).__name__)
    spy = D.spy_total_return(date(2004, 12, 1), date(2026, 11, 21))
    from . import metrics as M
    report = {"type": "HISTORICAL_SIMULATION_ONLY", "pairs": {}, "costs_per_side": COST,
              "carry_modelled": False, "periods": PERIODS,
              "spy": {k: M.spy_summary(spy, date.fromisoformat(a), date.fromisoformat(b))
                      for k, (a, b) in PERIODS.items()},
              "strategies": {}}
    for p, b in bars.items():
        report["pairs"][p] = {"bars": len(b), "first": b[0][0], "last": b[-1][0],
                              "class": pair_class(p), "g10": is_g10(p), "sanitised_values": fixes[p]}
    a0, b0 = PERIODS["full"]
    per_pair = {}
    # 1-2) book strategies per pair
    for sid, cls in (("book_turtle", B.Turtle), ("book_macd_d1", B.MACD)):
        for mult in (1, 2):
            key = sid if mult == 1 else sid + "_x2cost"
            per_pair[key] = {}
            for p, b in bars.items():
                curve, trades = run_book(cls, b, COST[pair_class(p)] * mult, a0, b0)
                per_pair[key][p] = (curve, len(trades))
            print("done", key, flush=True)
    # 3) time-series trend per pair, 10% vol target, long/short
    for mult in (1, 2):
        key = "ts_trend_vt" if mult == 1 else "ts_trend_vt_x2cost"
        per_pair[key] = {}
        for p, b in bars.items():
            dates = [x[0] for x in b]
            closes = [x[4] for x in b]
            opens = {p: [x[1] for x in b]}

            def wf(k, closes=closes, p=p):
                s50, s200, v = _sma(closes, k, 50), _sma(closes, k, 200), _ann_vol(closes, k)
                if None in (s50, s200, v) or v <= 0:
                    return {}
                c = closes[k]
                side = 1 if c > s50 > s200 else -1 if c < s50 < s200 else 0
                return {p: side * min(10.0, 0.10 / v)} if side else {}

            curve = simulate_weights(dates, opens, wf, {p: COST[pair_class(p)] * mult}, a0, b0, gross_cap=10.0)
            per_pair[key][p] = (curve, None)
        print("done", key, flush=True)
    # 4-6) cross-sectional strategies on currencies vs USD
    ccy_series = {}
    for c in XS_CCYS:
        direct, inverse = c + "USD", "USD" + c
        if direct in bars:
            ccy_series[c] = {d: (o, h, l, cl) for d, o, h, l, cl in bars[direct]}
        elif inverse in bars:
            ccy_series[c] = {d: (1 / o, 1 / l, 1 / h, 1 / cl) for d, o, h, l, cl in bars[inverse]}
    cal = [d for d, *_ in bars["EURUSD"]]
    opens = {c: [s.get(d, (None,))[0] for d in cal] for c, s in ccy_series.items()}
    closes = {c: [s[d][3] if d in s else None for d in cal] for c, s in ccy_series.items()}
    highs = {c: [s[d][1] if d in s else None for d in cal] for c, s in ccy_series.items()}
    lows = {c: [s[d][2] if d in s else None for d in cal] for c, s in ccy_series.items()}
    xs_cost = {c: COST[pair_class(("USD" + c) if ("USD" + c) in bars else (c + "USD"))] for c in ccy_series}

    def ret(c, k, n):
        x0, x1 = closes[c][k - n] if k - n >= 0 else None, closes[c][k]
        return x1 / x0 - 1 if x0 and x1 else None

    def vol_scale(w, k, target=0.10, cap=5.0):
        est = sum(abs(x) * (_ann_vol(closes[c], k) or 0.5) for c, x in w.items())
        if est <= 0:
            return {}
        g = sum(abs(x) for x in w.values())
        s = min(cap / g, target / est)
        return {c: x * s for c, x in w.items()}

    memo = {}

    def weekly(k, fn):
        anchor = k - (k % 5)
        if (fn, anchor) not in memo:
            memo[(fn, anchor)] = fn(anchor)
        return memo[(fn, anchor)]

    def xs_long(anchor):
        sc = sorted(((ret(c, anchor, 28), c) for c in closes if ret(c, anchor, 28) is not None), reverse=True)
        chosen = [c for r, c in sc[:5] if r > 0]
        return {c: 1.0 / len(chosen) for c in chosen} if chosen else {}

    def xs_ls(anchor):
        sc = sorted(((ret(c, anchor, 28), c) for c in closes if ret(c, anchor, 28) is not None), reverse=True)
        if len(sc) < 10:
            return {}
        w = {c: 0.1 for _, c in sc[:5]}
        w.update({c: -0.1 for _, c in sc[-5:]})
        return w

    def basket_r(k):
        rs = [closes[c][k] / closes[c][k - 1] - 1 for c in closes
              if k >= 1 and closes[c][k] and closes[c][k - 1]]
        return sum(rs) / len(rs) if rs else None

    basket = [basket_r(k) for k in range(len(cal))]

    def pattern_long(anchor):
        feats = {}
        for c in closes:
            cs, hs, ls = closes[c], highs[c], lows[c]
            if anchor < 120 or any(x is None for x in cs[anchor - 90:anchor + 1]):
                continue
            r = [cs[i] / cs[i - 1] - 1 for i in range(anchor - 89, anchor + 1)]
            bk = basket[anchor - 89:anchor + 1]
            if any(x is None for x in bk):
                continue
            mr, mb = sum(r) / 90, sum(bk) / 90
            cov = sum((x - mr) * (y - mb) for x, y in zip(r, bk))
            vb = sum((y - mb) ** 2 for y in bk)
            vr = sum((x - mr) ** 2 for x in r)
            if vb <= 0 or vr <= 0:
                continue
            beta = cov / vb
            idio = math.sqrt(sum((x - mr - beta * (y - mb)) ** 2 for x, y in zip(r, bk)) / 89)
            trs = [max(hs[i] - ls[i], hs[i] - cs[i - 1], cs[i - 1] - ls[i]) for i in range(anchor - 13, anchor + 1)
                   if None not in (hs[i], ls[i], cs[i - 1])]
            if len(trs) < 14:
                continue
            feats[c] = {"idio": idio, "corr": cov / math.sqrt(vb * vr), "atr": sum(trs) / 14 / cs[anchor],
                        "dd90": cs[anchor] / max(x for x in hs[anchor - 89:anchor + 1] if x) - 1}
        if len(feats) < 8:
            return {}
        score = {c: 0.0 for c in feats}
        for f, sign in (("idio", -1), ("corr", 1), ("atr", -1), ("dd90", 1)):
            order = sorted(feats, key=lambda c: feats[c][f])
            for i, c in enumerate(order):
                score[c] += sign * (i / (len(order) - 1) - 0.5) / 4
        chosen = [c for s, c in sorted(((s, c) for c, s in score.items()), reverse=True)[:5] if s > 0]
        return {c: 1.0 / len(chosen) for c in chosen} if chosen else {}

    for name, fn in (("xs_mom_top5_vt", xs_long), ("xs_mom_long_short_vt", xs_ls), ("pattern_top5_vt", pattern_long)):
        for mult in (1, 2):
            key = name if mult == 1 else name + "_x2cost"
            costs = {c: v * mult for c, v in xs_cost.items()}
            curve = simulate_weights(cal, opens, lambda k, fn=fn: vol_scale(weekly(k, fn), k), costs, a0, b0)
            per_pair[key] = {"portfolio": (curve, None)}
        print("done", name, flush=True)
    # summarise
    for key, pp in per_pair.items():
        entry = {"per_pair": {}, "portfolio": {}, "portfolio_g10": {}, "portfolio_em": {}, "portfolio_ex_try": {}}
        for p, (curve, ntr) in pp.items():
            entry["per_pair"][p] = {k: stats(curve, a, b) for k, (a, b) in PERIODS.items()}
            if ntr is not None:
                entry["per_pair"][p]["trades"] = ntr
        groups = {"portfolio": list(pp), "portfolio_g10": [p for p in pp if p != "portfolio" and is_g10(p)],
                  "portfolio_em": [p for p in pp if p != "portfolio" and not is_g10(p)],
                  "portfolio_ex_try": [p for p in pp if p != "portfolio" and "TRY" not in p]}
        for g, members in groups.items():
            if key.startswith(("xs_", "pattern")) and g != "portfolio":
                continue
            for k, (a, b) in PERIODS.items():
                sub = [[pt for pt in pp[p][0] if a <= pt[0] < b] for p in members]
                sub = [[(d, e / s[0][1]) for d, e in s] for s in sub if len(s) > 60 and s[0][1] > 0]
                entry[g][k] = stats(combine_rebalanced(sub), a, b) if sub else None
        entry["blown_pairs"] = [p for p, (c, _n) in pp.items() if c and c[-1][1] <= 0]
        full = [v["full"] for v in entry["per_pair"].values() if v.get("full")]
        entry["share_pairs_positive_full"] = (sum(1 for s in full if s["total_return"] > 0) / len(full)) if full else None
        entry["median_pair_sharpe_full"] = sorted(s["sharpe"] for s in full)[len(full) // 2] if full else None
        report["strategies"][key] = entry
        pf = entry["portfolio"].get("full") or {}
        print(f"{key:28s} pairs+ {entry['share_pairs_positive_full'] or 0:4.0%} median pair Sharpe "
              f"{entry['median_pair_sharpe_full'] or 0:5.2f} | portfolio full Sharpe {pf.get('sharpe', 0):5.2f} "
              f"CAGR {pf.get('cagr', 0)*100:5.1f}% vol {pf.get('vol', 0)*100:4.1f}% MDD {pf.get('max_drawdown', 0)*100:4.1f}%",
              flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "fx.json").write_text(json.dumps(report, indent=1, default=str))
    slim = {k: v for k, v in report.items() if k != "strategies"}
    slim["strategies"] = {k: {g: v[g] for g in ("portfolio", "portfolio_g10", "portfolio_em", "portfolio_ex_try",
                                                  "share_pairs_positive_full", "median_pair_sharpe_full")}
                          for k, v in report["strategies"].items()}
    (ROOT / "reports" / "lab4-fx.json").write_text(json.dumps(slim, indent=1, default=str))
    print("wrote", OUT / "fx.json")


if __name__ == "__main__":
    main()
