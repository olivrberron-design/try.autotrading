"""Independent historical rule audit (no strategy code used for the expected side).

    python3 -m lab4.paper_audit_history

Recomputes, from raw candles with minimal independent code, what each rule
should have done over 2023-01..2026-10 and compares it with what the strategy
implementation actually did in the backtest engine:
  * xs_mom_top5_vt: weekly picks = top 5 by 28-day return (> 0) among coins with
    >= 120 consecutive daily closes, only if BTC close > SMA100.
  * btceth_trend_vt: holds an asset iff close > SMA50 > SMA200.
  * book Turtle: every entry fills at the 20/55-day Donchian level (or the
    worse open after a gap) and its initial stop is 2N away.
  * book MA cross / RSI 50 / MACD: every entry follows a cross on the bar
    that closed right before it.
"""
from datetime import date

from . import run as R
from . import strategies as S
from . import book_run as BR
from . import book_engine as E
from . import book_strategies as B
from . import data

A, Z = date(2023, 1, 1), date(2026, 11, 1)


def sma(xs, i, n):
    w = xs[i - n + 1:i + 1]
    return sum(w) / n if i - n + 1 >= 0 and None not in w else None


def audit_xs_mom(p):
    bad, checked = [], 0
    a, b = p.index_of(A), p.index_of(Z)
    for t in range(a, b):
        day = p.start_ms // 86_400_000 + t
        if (day - 17379) % 7:
            continue                                   # Tuesday grid only
        btc = p.c["BTC"]
        on = sma(btc, t, 100) is not None and btc[t] > sma(btc, t, 100)
        scored = []
        for x in p.assets:
            c = p.c[x]
            run = 0
            for k in range(t, max(-1, t - 130), -1):
                if c[k] is None:
                    break
                run += 1
            if run >= 120 and c[t - 28] is not None:
                scored.append((c[t] / c[t - 28] - 1, x))
        scored.sort(reverse=True)
        want = {x for r, x in scored[:5] if r > 0} if on else set()
        got = {x for x, w in S.xs_mom_top5_vt(p, t).items() if w > 1e-12}
        checked += 1
        if want != got:
            bad.append((p.date(t).isoformat(), sorted(want), sorted(got)))
    return checked, bad


def audit_trend(p):
    bad, checked = [], 0
    for t in range(p.index_of(A), p.index_of(Z)):
        want = set()
        for x in ("BTC", "ETH"):
            c = p.c[x]
            f, s = sma(c, t, 50), sma(c, t, 200)
            if f is not None and s is not None and c[t] > f > s:
                want.add(x)
        got = {x for x, w in S.btceth_trend_vt(p, t).items() if w > 1e-12}
        checked += 1
        if want != got:
            bad.append((p.date(t).isoformat(), sorted(want), sorted(got)))
    return checked, bad


def wilder_atr(bars, n=20):
    tr = [bars[0]["h"] - bars[0]["l"]] + [max(b["h"] - b["l"], b["h"] - a["c"], a["c"] - b["l"])
                                          for a, b in zip(bars, bars[1:])]
    out, v = [None] * len(bars), sum(tr[:n]) / n
    out[n - 1] = v
    for i in range(n, len(bars)):
        v = (v * (n - 1) + tr[i]) / n
        out[i] = v
    return out


class LoggedTurtle(B.Turtle):
    """Same Turtle; only records every fill (price, time, unit number, stop)."""

    def reset(self):
        super().reset()
        self.fills = []

    def on_fill(self, sl, od, px, t):
        super().on_fill(sl, od, px, t)
        self.fills.append({"t": t, "px": px, "unit": sl.pos.units, "stop": sl.pos.stop, "n": self.n_entry})


def audit_turtle(bars, hourly, sym):
    st = LoggedTurtle(bars)
    E.run(st, hourly, bars, E.SPOT, data._ms_of(A), data._ms_of(Z), capital=1.0)
    N = wilder_atr(bars)
    day_idx = {b["t"]: i for i, b in enumerate(bars)}
    slip = E.SPOT.slip
    bad, checked, last = [], {"first": 0, "add": 0}, None
    for f in st.fills:
        d = f["t"] - f["t"] % 86_400_000
        prev = day_idx[d] - 1                          # decision at the previous daily close
        o = hourly[f["t"]][0]
        if f["unit"] == 1:
            lv = [max(b["h"] for b in bars[prev - n + 1:prev + 1]) for n in (20, 55)]
            ok = any(abs(max(x, o) * (1 + slip) - f["px"]) / f["px"] < 1e-9 for x in lv)
            n_ok = abs(f["n"] - N[prev]) / N[prev] < 1e-9
            checked["first"] += 1
        else:
            lvl = last["px"] + 0.5 * last["n"]         # add every 1/2 N above the previous fill
            ok = abs(max(lvl, o) * (1 + slip) - f["px"]) / f["px"] < 1e-9
            n_ok = f["n"] == last["n"]
            checked["add"] += 1
        stop_ok = abs(f["stop"] - (f["px"] - 2 * f["n"])) < 1e-6 * f["px"]
        if not (ok and n_ok and stop_ok and f["unit"] <= 4):
            bad.append((sym, f, ok, n_ok, stop_ok))
        last = f
    return checked, bad


def ind_sma(xs, n):
    return [sum(xs[i - n + 1:i + 1]) / n if i >= n - 1 else None for i in range(len(xs))]


def ind_ema(xs, n):
    out, e, a = [], None, 2 / (n + 1)
    for i, x in enumerate(xs):
        e = x if e is None else a * x + (1 - a) * e
        out.append(e if i >= n - 1 else None)
    return out


def ind_rsi(c, n=14):
    out = [None] * len(c)
    up = [max(c[i] - c[i - 1], 0) for i in range(1, len(c))]
    dn = [max(c[i - 1] - c[i], 0) for i in range(1, len(c))]
    g, l = sum(up[:n]) / n, sum(dn[:n]) / n
    out[n] = 100 - 100 / (1 + g / l) if l else 100.0
    for i in range(n + 1, len(c)):
        g = (g * (n - 1) + up[i - 1]) / n
        l = (l * (n - 1) + dn[i - 1]) / n
        out[i] = 100 - 100 / (1 + g / l) if l else 100.0
    return out


def audit_cross(cls, bars, hourly, sym, tf, signal, must_enter=None):
    """Every entry follows a signal; with ``must_enter`` also every signal that
    occurs while flat produces an entry (no missed signals)."""
    sl, _ = E.run(cls(bars), hourly, bars, E.SPOT, data._ms_of(A), data._ms_of(Z), capital=1.0)
    close_idx = {b["close_ms"]: i for i, b in enumerate(bars)}
    entries = {tr["opened_ms"] for tr in sl.trades}
    bad, checked = [], 0
    for tr in sl.trades:
        i = close_idx.get(tr["opened_ms"])             # market entry at the open after the close
        if i is None:
            continue
        checked += 1
        if not signal(i):
            bad.append((sym, tf, tr["opened_ms"], "entry without signal"))
    missed = 0
    if must_enter:
        spans = [(tr["opened_ms"], tr["closed_ms"]) for tr in sl.trades]
        for i, b in enumerate(bars):
            # the engine's first decision is the bar closing one hour after the start
            if not (data._ms_of(A) + E.HOUR <= b["close_ms"] < data._ms_of(Z) - 86_400_000) or not must_enter(i):
                continue
            t = b["close_ms"]
            in_pos = any(o < t <= c for o, c in spans)
            if t not in entries and not in_pos:
                missed += 1
    return checked, bad, missed


def main():
    p = R.build_panel(date(2026, 11, 21))
    n, bad = audit_xs_mom(p)
    print(f"xs_mom_top5_vt weekly picks: {n} Tuesdays checked, mismatches {len(bad)}", bad[:3])
    n, bad = audit_trend(p)
    print(f"btceth_trend_vt daily holdings: {n} days checked, mismatches {len(bad)}", bad[:3])
    hourly, bars, _ = BR.load()
    for sym in BR.SYMBOLS:
        n, bad = audit_turtle(bars[sym]["1d"], hourly[sym], sym)
        print(f"Turtle {sym}: {n['first']} first entries + {n['add']} pyramid adds checked "
              f"(level, N, 2N stop, max 4 units), mismatches {len(bad)}", bad[:2])
        for tf in ("4h", "1d"):
            bb = bars[sym][tf]
            c = [x["c"] for x in bb]
            f, s_ = ind_sma(c, 21), ind_sma(c, 55)
            up = lambda i: i > 0 and None not in (f[i], s_[i], f[i - 1], s_[i - 1]) and f[i] > s_[i] and f[i - 1] <= s_[i - 1]
            n, bad, missed = audit_cross(lambda b: B.MACross(b, 21, 55), bb, hourly[sym], sym, tf, up, up)
            print(f"MA 21/55 {tf} {sym}: {n} entries, without signal {len(bad)}, missed signals {missed}")
            r = ind_rsi(c, 14)
            up = lambda i: i > 0 and r[i] is not None and r[i - 1] is not None and r[i] > 50 >= r[i - 1]
            n, bad, missed = audit_cross(B.RSI50, bb, hourly[sym], sym, tf, up, up)
            print(f"RSI 50 {tf} {sym}: {n} entries, without signal {len(bad)}, missed signals {missed}")
            e12, e26 = ind_ema(c, 12), ind_ema(c, 26)
            m = [x - y if x is not None and y is not None else None for x, y in zip(e12, e26)]
            sg = [sum(m[i - 8:i + 1]) / 9 if i >= 34 else None for i in range(len(m))]
            zero_up = lambda i: i > 0 and m[i] is not None and m[i - 1] is not None and m[i] > 0 >= m[i - 1]
            sig = lambda i: zero_up(i) or (i > 0 and m[i] is not None and m[i] > 0 and sg[i] is not None
                                           and sg[i - 1] is not None and m[i] > sg[i] and m[i - 1] <= sg[i - 1])
            n, bad, missed = audit_cross(B.MACD, bb, hourly[sym], sym, tf, sig, zero_up)
            print(f"MACD {tf} {sym}: {n} entries, without signal {len(bad)}, missed zero-cross signals {missed}")


if __name__ == "__main__":
    main()
