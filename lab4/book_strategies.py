"""Strategies from Várkuti Géza: Forex stratégiák, mechanised for crypto.

Each class reads only CLOSED bars of its timeframe (index <= i in on_bar)
and returns actions for lab4.book_engine. Where the book leaves a number
open, the value chosen here is stated in the docstring and in lab4/BOOK.md;
nothing was tuned on results.
"""
import math

BUFFER_ATR = 0.1   # "a stop legalább 1 spreadnyivel távolabb": buffer = 0.1 x ATR14


# -- indicators ------------------------------------------------------------------

def sma(xs, n):
    out, s = [None] * len(xs), 0.0
    for i, x in enumerate(xs):
        s += x
        if i >= n:
            s -= xs[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def ema(xs, n):
    out, e, a = [None] * len(xs), None, 2.0 / (n + 1)
    for i, x in enumerate(xs):
        if x is None:
            continue
        e = x if e is None else a * x + (1 - a) * e
        out[i] = e
    for i in range(min(n - 1, len(xs))):
        out[i] = None
    return out


def rsi(c, n=14):
    out, g, l = [None] * len(c), 0.0, 0.0
    for i in range(1, len(c)):
        ch = c[i] - c[i - 1]
        up, dn = max(ch, 0.0), max(-ch, 0.0)
        if i <= n:
            g += up / n
            l += dn / n
            if i == n:
                out[i] = 100.0 if l == 0 else 100 - 100 / (1 + g / l)
        else:
            g, l = (g * (n - 1) + up) / n, (l * (n - 1) + dn) / n
            out[i] = 100.0 if l == 0 else 100 - 100 / (1 + g / l)
    return out


def rsi_state(c, n=14):
    """Wilder averages after each bar, to build provisional (MTF) RSI values."""
    g, l, out = 0.0, 0.0, [None] * len(c)
    for i in range(1, len(c)):
        ch = c[i] - c[i - 1]
        up, dn = max(ch, 0.0), max(-ch, 0.0)
        if i <= n:
            g += up / n
            l += dn / n
            if i == n:
                out[i] = (g, l)
        else:
            g, l = (g * (n - 1) + up) / n, (l * (n - 1) + dn) / n
            out[i] = (g, l)
    return out


def true_range(b):
    out = [b[0]["h"] - b[0]["l"]]
    for i in range(1, len(b)):
        pc = b[i - 1]["c"]
        out.append(max(b[i]["h"] - b[i]["l"], b[i]["h"] - pc, pc - b[i]["l"]))
    return out


def wilder(xs, n):
    out = [None] * len(xs)
    if len(xs) < n:
        return out
    v = sum(xs[:n]) / n
    out[n - 1] = v
    for i in range(n, len(xs)):
        v = (v * (n - 1) + xs[i]) / n
        out[i] = v
    return out


def cci(b, n=14):
    tp = [(x["h"] + x["l"] + x["c"]) / 3 for x in b]
    out = [None] * len(b)
    for i in range(n - 1, len(b)):
        w = tp[i - n + 1:i + 1]
        m = sum(w) / n
        md = sum(abs(x - m) for x in w) / n
        out[i] = (tp[i] - m) / (0.015 * md) if md > 0 else 0.0
    return out


def fractals(vals, k=2, kind="low"):
    """Index i is a swing if it is the strict extreme of i-k..i+k; usable from i+k."""
    out = [False] * len(vals)
    for i in range(k, len(vals) - k):
        w = vals[i - k:i + k + 1]
        if any(v is None for v in w):
            continue
        x = vals[i]
        others = w[:k] + w[k + 1:]
        out[i] = all(x < v for v in others) if kind == "low" else all(x > v for v in others)
    return out


class Base:
    name = "base"

    def __init__(self, bars):
        self.b = bars
        self.o = [x["o"] for x in bars]
        self.h = [x["h"] for x in bars]
        self.l = [x["l"] for x in bars]
        self.c = [x["c"] for x in bars]
        self.atr = wilder(true_range(bars), 14)
        self.sw_lo = fractals(self.l, 2, "low")
        self.sw_hi = fractals(self.h, 2, "high")

    def reset(self):
        pass

    def on_fill(self, sl, od, px, t):
        pass

    def on_exit(self, sl, reason, t):
        pass

    def chart_stop(self, i, side):
        """Last confirmed swing beyond price (book: stop below the correction low
        plus a spread); fallback 2 x ATR if no swing within 100 bars."""
        a = self.atr[i] or 0.0
        px = self.c[i]
        for j in range(i - 2, max(-1, i - 100), -1):
            if side > 0 and self.sw_lo[j] and self.l[j] < px:
                return self.l[j] - BUFFER_ATR * a
            if side < 0 and self.sw_hi[j] and self.h[j] > px:
                return self.h[j] + BUFFER_ATR * a
        return px - side * 2 * a

    def reverse_to(self, sl, i, side):
        acts = []
        if sl.pos.side == side:
            return acts
        if sl.pos.side != 0:
            acts.append({"do": "exit"})
        acts.append({"do": "cancel"})
        if self.atr[i]:
            acts.append({"do": "enter", "side": side, "type": "market", "stop": self.chart_stop(i, side)})
        return acts


# -- 1. Turtle System 1 / System 2 (book p.17-24) ----------------------------------

class Turtle(Base):
    """20/55-day Donchian breakouts (S1/S2), 2N stop, 10/20-day exits, adds every
    1/2 N up to 4 units, 1 unit = 1% of equity per 1 N. S1 is skipped after a
    winning (or would-have-been winning) S1 breakout; S2 is then used."""
    name = "turtle"

    def __init__(self, bars, s1=20, s1x=10, s2=55, s2x=20):
        super().__init__(bars)
        self.s1, self.s1x, self.s2, self.s2x = s1, s1x, s2, s2x
        self.N = wilder(true_range(bars), 20)
        lens = {s1, s1x, s2, s2x}
        self.hi = {n: self._roll(self.h, n, max) for n in lens}
        self.lo = {n: self._roll(self.l, n, min) for n in lens}

    @staticmethod
    def _roll(xs, n, fn):
        return [fn(xs[i - n + 1:i + 1]) if i >= n - 1 else None for i in range(len(xs))]

    def reset(self):
        self.skip_s1 = False
        self.shadow = None
        self.last_add = None
        self.n_entry = None
        self.n_stop = None

    def on_fill(self, sl, od, px, t):
        side = od["side"]
        if sl.pos.units == 1:
            self.n_entry = od["n"]
        self.last_add = px
        self.n_stop = px - side * 2 * self.n_entry      # all units share the newest 2N stop
        sl.pos.stop = self.n_stop

    def on_exit(self, sl, reason, t):
        tr = sl.trades[-1]
        if tr["tag"] == "S1":
            self.skip_s1 = tr["pnl"] > 0
        self.last_add = self.n_entry = self.n_stop = None

    def _update_shadow(self, i):
        """Hypothetical S1 trade used only to decide whether S1 is skipped."""
        if self.shadow is None:
            return
        side, entry, stop = self.shadow
        exit_lvl = self.lo[self.s1x][i - 1] if side > 0 else self.hi[self.s1x][i - 1]
        if (side > 0 and self.l[i] <= stop) or (side < 0 and self.h[i] >= stop):
            self.skip_s1, self.shadow = False, None
        elif (side > 0 and self.l[i] <= exit_lvl) or (side < 0 and self.h[i] >= exit_lvl):
            self.skip_s1, self.shadow = (exit_lvl - entry) * side > 0, None

    def on_bar(self, i, sl):
        if i < self.s2 + 5 or self.N[i] is None:
            return []
        n = self.N[i]
        acts = [{"do": "cancel"}]
        self._update_shadow(i)
        if sl.pos.side == 0:
            if self.skip_s1 and self.shadow is None:
                for side, lvl in ((1, self.hi[self.s1][i - 1]), (-1, self.lo[self.s1][i - 1])):
                    if (side > 0 and self.h[i] >= lvl) or (side < 0 and self.l[i] <= lvl):
                        self.shadow = (side, lvl, lvl - side * 2 * n)
                        break
            unit = 0.01 * sl.equity() / n
            orders = []
            if not self.skip_s1:
                orders += [(1, self.hi[self.s1][i], "S1"), (-1, self.lo[self.s1][i], "S1")]
            orders += [(1, self.hi[self.s2][i], "S2"), (-1, self.lo[self.s2][i], "S2")]
            for side, lvl, tag in orders:
                acts.append({"do": "enter", "side": side, "type": "stop", "price": lvl,
                             "stop_offset": 2 * n, "qty": unit, "tag": tag, "n": n, "oco": True,
                             "expires": self.b[i]["close_ms"] + 86_400_000})
            return acts
        side, tag = sl.pos.side, sl.pos.tag
        ex = (self.lo[self.s1x][i] if side > 0 else self.hi[self.s1x][i]) if tag == "S1" else \
             (self.lo[self.s2x][i] if side > 0 else self.hi[self.s2x][i])
        stop = max(self.n_stop, ex) if side > 0 else min(self.n_stop, ex)
        acts.append({"do": "move_stop", "price": stop})
        if sl.pos.units < 4 and self.last_add is not None:
            lvl = self.last_add + side * 0.5 * self.n_entry
            acts.append({"do": "enter", "side": side, "type": "stop", "price": lvl,
                         "stop_offset": 2 * self.n_entry, "qty": 0.01 * sl.equity() / self.n_entry,
                         "tag": tag, "n": self.n_entry, "expires": self.b[i]["close_ms"] + 86_400_000})
        return acts


# -- 2. Moving-average crossover (book p.34-35) ---------------------------------------

class MACross(Base):
    """SMA fast/slow cross; entry at the cross, exit at the opposite cross (the
    'obvious' exit the author warns about), chart-based protective stop."""

    def __init__(self, bars, fast, slow):
        super().__init__(bars)
        self.name = f"ma_cross_{fast}_{slow}"
        self.f, self.s = sma(self.c, fast), sma(self.c, slow)

    def on_bar(self, i, sl):
        if i < 1 or None in (self.f[i], self.s[i], self.f[i - 1], self.s[i - 1]):
            return []
        if self.f[i] > self.s[i] and self.f[i - 1] <= self.s[i - 1]:
            return self.reverse_to(sl, i, 1)
        if self.f[i] < self.s[i] and self.f[i - 1] >= self.s[i - 1]:
            return self.reverse_to(sl, i, -1)
        return []


# -- 3. RSI 50 cross, plain and multi-timeframe (book p.36) --------------------------

class RSI50(Base):
    name = "rsi50"

    def __init__(self, bars, n=14):
        super().__init__(bars)
        self.r = rsi(self.c, n)

    def on_bar(self, i, sl):
        if i < 1 or self.r[i] is None or self.r[i - 1] is None:
            return []
        if self.r[i] > 50 >= self.r[i - 1]:
            return self.reverse_to(sl, i, 1)
        if self.r[i] < 50 <= self.r[i - 1]:
            return self.reverse_to(sl, i, -1)
        return []


class RSI50MTF(Base):
    """H1 execution: entry when the (provisional, forming-bar) H4 RSI crosses 50,
    exit when the H1 RSI crosses 50 against the position (book: 'a zárási
    jelhez vissza kell kapcsolni H1-re')."""
    name = "rsi50_mtf_h4_on_h1"

    def __init__(self, bars_h1, bars_h4, n=14):
        super().__init__(bars_h1)
        self.n = n
        self.r1 = rsi(self.c, n)
        st = rsi_state([x["c"] for x in bars_h4], n)
        h4_close_ms = {x["close_ms"]: k for k, x in enumerate(bars_h4)}
        h4_index_of_t = {x["t"]: k for k, x in enumerate(bars_h4)}
        self.r4 = [None] * len(bars_h1)
        for j, x in enumerate(bars_h1):
            g = h4_index_of_t.get(x["t"] - x["t"] % (4 * 3_600_000))
            if g is None:
                continue
            if x["close_ms"] in h4_close_ms:          # H4 bar completes now
                k = h4_close_ms[x["close_ms"]]
                s = st[k]
                if s:
                    self.r4[j] = 100.0 if s[1] == 0 else 100 - 100 / (1 + s[0] / s[1])
                continue
            if g == 0 or st[g - 1] is None:
                continue
            gain, loss = st[g - 1]
            ch = x["c"] - bars_h4[g - 1]["c"]
            gp = (gain * (n - 1) + max(ch, 0.0)) / n
            lp = (loss * (n - 1) + max(-ch, 0.0)) / n
            self.r4[j] = 100.0 if lp == 0 else 100 - 100 / (1 + gp / lp)

    def on_bar(self, i, sl):
        if i < 1 or None in (self.r4[i], self.r4[i - 1], self.r1[i], self.r1[i - 1]):
            return []
        side = sl.pos.side
        acts = []
        if side > 0 and self.r1[i] < 50 <= self.r1[i - 1]:
            acts.append({"do": "exit"})
            side = 0
        elif side < 0 and self.r1[i] > 50 >= self.r1[i - 1]:
            acts.append({"do": "exit"})
            side = 0
        if self.r4[i] > 50 >= self.r4[i - 1] and side <= 0:
            if side < 0:
                acts.append({"do": "exit"})
            acts += [{"do": "cancel"}, {"do": "enter", "side": 1, "type": "market", "stop": self.chart_stop(i, 1)}]
        elif self.r4[i] < 50 <= self.r4[i - 1] and side >= 0:
            if side > 0:
                acts.append({"do": "exit"})
            acts += [{"do": "cancel"}, {"do": "enter", "side": -1, "type": "market", "stop": self.chart_stop(i, -1)}]
        return acts


# -- 4. MACD (MT4 semantics) zero cross with signal-line re-entry (book p.40) ------

class MACD(Base):
    """MT4 MACD: histogram = EMA12-EMA26, signal = SMA9 of it. Long at the first
    positive bar, short at the first negative; when flat after a stop, re-enter
    when the histogram crosses its signal line in the trend direction."""
    name = "macd"

    def __init__(self, bars):
        super().__init__(bars)
        e12, e26 = ema(self.c, 12), ema(self.c, 26)
        self.m = [a - b if a is not None and b is not None else None for a, b in zip(e12, e26)]
        vals = [x if x is not None else 0.0 for x in self.m]
        sg = sma(vals, 9)
        self.sig = [sg[i] if i >= 34 else None for i in range(len(vals))]

    def on_bar(self, i, sl):
        if i < 36 or self.sig[i] is None or self.sig[i - 1] is None:
            return []
        m0, m1 = self.m[i - 1], self.m[i]
        if m1 > 0 >= m0:
            return self.reverse_to(sl, i, 1)
        if m1 < 0 <= m0:
            return self.reverse_to(sl, i, -1)
        if sl.pos.side == 0:
            if m1 > 0 and m1 > self.sig[i] and m0 <= self.sig[i - 1]:
                return self.reverse_to(sl, i, 1)
            if m1 < 0 and m1 < self.sig[i] and m0 >= self.sig[i - 1]:
                return self.reverse_to(sl, i, -1)
        return []


# -- 5. Engulfing at a turning point (book p.41-44, robot rules p.96-97) -----------

class Engulfing(Base):
    """Body engulfs the previous opposite body; engulfing body >= 1.3x the previous
    body and >= 0.5 ATR (the book's 'certain %' and 'minimum size' left open);
    turning point = the pattern holds the extreme of the last 7 bars (6 before).
    Entry at the close, stop beyond the turning point + buffer, target = the
    engulfing body length (classic definition)."""
    name = "engulfing"

    def on_bar(self, i, sl):
        if i < 8 or self.atr[i] is None or sl.pos.side != 0:
            return []
        o, c, h, l = self.o, self.c, self.h, self.l
        body, pbody = abs(c[i] - o[i]), abs(c[i - 1] - o[i - 1])
        if body < 0.5 * self.atr[i] or body < 1.3 * pbody:
            return []
        hi_i, lo_i = max(o[i], c[i]), min(o[i], c[i])
        hi_p, lo_p = max(o[i - 1], c[i - 1]), min(o[i - 1], c[i - 1])
        if not (hi_i >= hi_p and lo_i <= lo_p):
            return []
        buf = BUFFER_ATR * self.atr[i]
        if c[i] > o[i] and c[i - 1] < o[i - 1]:
            turn = min(l[i], l[i - 1])
            if min(l[i - 6:i + 1]) < turn:
                return []
            return [{"do": "enter", "side": 1, "type": "market", "stop": turn - buf, "target": c[i] + body}]
        if c[i] < o[i] and c[i - 1] > o[i - 1]:
            turn = max(h[i], h[i - 1])
            if max(h[i - 6:i + 1]) > turn:
                return []
            return [{"do": "enter", "side": -1, "type": "market", "stop": turn + buf, "target": c[i] - body}]
        return []


# -- 6. CCI divergence (book p.37-39, exit p.56-57) -------------------------------

class CCIDivergence(Base):
    """Bearish: price makes a higher high while CCI makes a lower peak; short when
    CCI breaks the CCI trough between the two peaks. Exit after CCI reaches -100
    and crosses back above it (book's exit); stop above the second price high.
    Bullish mirrored. Peaks/troughs: 2-bar fractals on CCI, at most 30 bars
    apart; a setup stays valid for 15 bars."""
    name = "cci_divergence"

    def __init__(self, bars, n=14):
        super().__init__(bars)
        self.cc = cci(bars, n)
        self.pk = fractals(self.cc, 2, "high")
        self.tr = fractals(self.cc, 2, "low")

    def reset(self):
        self.armed = False

    def on_exit(self, sl, reason, t):
        self.armed = False

    def _setup(self, i, side):
        marks = self.pk if side < 0 else self.tr
        idx = [j for j in range(max(0, i - 60), i - 1) if marks[j]]
        if len(idx) < 2:
            return None
        p1, p2 = idx[-2], idx[-1]
        if p2 - p1 > 30 or i - (p2 + 2) > 15:
            return None
        cc = self.cc
        if side < 0:
            if not (cc[p2] < cc[p1] and self.h[p2] > self.h[p1]):
                return None
            level = min(cc[p1:p2 + 1])
            return level, max(self.h[p2 - 2:p2 + 3])
        if not (cc[p2] > cc[p1] and self.l[p2] < self.l[p1]):
            return None
        level = max(cc[p1:p2 + 1])
        return level, min(self.l[p2 - 2:p2 + 3])

    def on_bar(self, i, sl):
        if i < 70 or self.cc[i] is None or self.cc[i - 1] is None or self.atr[i] is None:
            return []
        cc0, cc1 = self.cc[i - 1], self.cc[i]
        side = sl.pos.side
        if side != 0:
            if side > 0:
                if cc1 > 100:
                    self.armed = True
                elif self.armed and cc1 < 100 <= cc0:
                    return [{"do": "exit"}]
            else:
                if cc1 < -100:
                    self.armed = True
                elif self.armed and cc1 > -100 >= cc0:
                    return [{"do": "exit"}]
            return []
        buf = BUFFER_ATR * self.atr[i]
        for s in (1, -1):
            st = self._setup(i, s)
            if not st:
                continue
            level, extreme = st
            if (s > 0 and cc1 > level >= cc0) or (s < 0 and cc1 < level <= cc0):
                self.armed = False
                return [{"do": "cancel"}, {"do": "enter", "side": s, "type": "market",
                                           "stop": extreme - s * buf}]
        return []


# -- 7. The author's favourite: Dow trend + Fibonacci target (book p.58-64, 108-112) --

class DowFib(Base):
    """Dow trend from 2-bar fractal swings (higher highs AND higher lows = up).
    After a correction low C in an up-trend, buy stop above the correction's
    starting peak P; stop below C; target from the trend start S and first halt
    P1: S + m*(P1-S), m = 2.618 after the 1st correction, 2.0 after the 2nd,
    1.618 from the 3rd on (book: early 38.2% -> 261.8, later 50% -> 200,
    late 61.8% -> 161.8). Down-trends mirrored."""
    name = "dow_fib"

    def reset(self):
        self.swings = []     # (index, 'H'/'L', price)
        self.next_j = 2

    def _collect(self, i):
        """Add every fractal confirmed by bar i (j <= i-2), catching up history."""
        for j in range(self.next_j, i - 1):
            if self.sw_hi[j]:
                self.swings.append((j, "H", self.h[j]))
            if self.sw_lo[j]:
                self.swings.append((j, "L", self.l[j]))
        self.next_j = max(self.next_j, i - 1)
        # keep alternating sequence: merge consecutive same-type swings to the extreme
        out = []
        for s in self.swings:
            if out and out[-1][1] == s[1]:
                keep = max(out[-1], s, key=lambda x: x[2]) if s[1] == "H" else min(out[-1], s, key=lambda x: x[2])
                out[-1] = keep
            else:
                out.append(s)
        self.swings = out[-60:]

    def _trend(self):
        """Return (side, S, P1, corrections, P, C) for the current Dow trend."""
        sw = self.swings
        if len(sw) < 4:
            return None
        hs = [s for s in sw if s[1] == "H"]
        ls = [s for s in sw if s[1] == "L"]
        if len(hs) < 2 or len(ls) < 2:
            return None
        for side in (1, -1):
            # walk back while the sequence keeps rising (side=1) / falling (side=-1)
            start = len(sw) - 1
            while start - 2 >= 0 and (sw[start][2] - sw[start - 2][2]) * side > 0:
                start -= 1
            seq = sw[start:]
            lows = [s for s in seq if s[1] == ("L" if side > 0 else "H")]
            highs = [s for s in seq if s[1] == ("H" if side > 0 else "L")]
            if len(lows) >= 2 and len(highs) >= 1:
                S = lows[0]
                after = [s for s in seq if s[0] > S[0] and s in highs]
                if not after:
                    continue
                P1 = after[0]
                corrections = len([s for s in lows if s[0] > S[0]])
                if seq[-1] in lows and corrections >= 1:
                    C = seq[-1]
                    prev_peaks = [s for s in highs if s[0] < C[0]]
                    if prev_peaks:
                        return side, S[2], P1[2], corrections, prev_peaks[-1][2], C[2]
        return None

    def on_bar(self, i, sl):
        if i < 10 or self.atr[i] is None:
            return []
        self._collect(i)
        if sl.pos.side != 0:
            return []
        tr = self._trend()
        if not tr:
            return [{"do": "cancel"}]
        side, S, P1, corr, P, C = tr
        m = 2.618 if corr == 1 else 2.0 if corr == 2 else 1.618
        target = S + m * (P1 - S)
        buf = BUFFER_ATR * self.atr[i]
        entry = P + side * buf
        if (target - entry) * side <= 0 or (self.c[i] - entry) * side >= 0:
            return [{"do": "cancel"}]
        return [{"do": "cancel"}, {"do": "enter", "side": side, "type": "stop", "price": entry,
                                   "stop": C - side * buf, "target": target,
                                   "expires": self.b[i]["close_ms"] + (self.b[i]["close_ms"] - self.b[i]["t"])}]
