"""Hourly event-driven simulator for the book strategies (pure stdlib).

Historical simulation only: no keys, no orders. Rules of the simulator:

* Signals are computed on CLOSED bars of the strategy timeframe (H1/H4/D1,
  aggregated from complete hourly candles). Orders created at a bar close
  become active from the NEXT hour.
* Market orders fill at the next hour open. Stop orders fill when the hourly
  range reaches them, at max(level, open) for buys / min(level, open) for
  sells (gaps fill at the worse open). Limit orders fill at the limit or the
  better open.
* Pessimistic intrabar order: in one hour the protective stop is checked
  before the target; an entry and its stop in the same hour means stopped;
  a target is never filled in the hour of entry.
* Costs: taker fee + slippage on market/stop fills, maker fee on limit fills.
  Perpetuals pay/receive funding every 8h (longs pay positive rates).
* Sizing: risk a fixed fraction of the sleeve's equity between entry and
  stop, capped at 1x notional (no leverage beyond the sleeve's equity).
"""
import math

HOUR = 3_600_000


class Venue:
    def __init__(self, name, taker, maker, slip, allow_short, funding):
        self.name, self.taker, self.maker, self.slip = name, taker, maker, slip
        self.allow_short, self.funding = allow_short, funding


PERP = Venue("perp_long_short", taker=0.0005, maker=0.0002, slip=0.0002, allow_short=True, funding=True)
SPOT = Venue("spot_long_only", taker=0.0010, maker=0.0010, slip=0.0005, allow_short=False, funding=False)


def stressed(v, k=2.0):
    return Venue(v.name + f"_x{k:g}cost", v.taker * k, v.maker * k, v.slip * k, v.allow_short, v.funding)


def resample(hourly, hours):
    """Complete TF bars from an hourly dict {t: (o,h,l,c,qv)}.
    Returns list of dicts with t (open ms), o,h,l,c, close_ms (end of last hour)."""
    step = hours * HOUR
    groups = {}
    for t, bar in hourly.items():
        groups.setdefault(t // step, []).append((t, bar))
    out = []
    for g in sorted(groups):
        rows = sorted(groups[g])
        if len(rows) != hours:
            continue  # incomplete (exchange gap): no synthetic bars
        o = rows[0][1][0]
        h = max(r[1][1] for r in rows)
        l = min(r[1][2] for r in rows)
        c = rows[-1][1][3]
        out.append({"t": g * step, "o": o, "h": h, "l": l, "c": c, "close_ms": g * step + step})
    return out


class Position:
    def __init__(self):
        self.qty = 0.0          # signed asset quantity
        self.entry = 0.0        # average entry price
        self.stop = None
        self.target = None
        self.opened_ms = None
        self.units = 0
        self.tag = None         # strategy-defined (e.g. turtle system)
        self.be_trigger = None  # move stop to entry when price reaches this
        self.nbe_trigger = None  # move target to entry when price reaches this
        self.entry_hour = None

    @property
    def side(self):
        return 0 if self.qty == 0 else (1 if self.qty > 0 else -1)


class Sleeve:
    """One instrument, its own capital, one net position."""

    def __init__(self, capital, venue, risk=0.01, max_lev=1.0):
        self.cash = capital
        self.venue = venue
        self.risk = risk
        self.max_lev = max_lev
        self.pos = Position()
        self.pending = []        # entry orders
        self.trades = []         # closed trades
        self.fees = 0.0
        self.funding_paid = 0.0
        self.last_px = None

    def equity(self, px=None):
        px = self.last_px if px is None else px
        if self.pos.qty == 0 or px is None:
            return self.cash
        return self.cash + self.pos.qty * (px - self.pos.entry)

    def _fee(self, notional, maker):
        f = abs(notional) * (self.venue.maker if maker else self.venue.taker)
        self.cash -= f
        self.fees += f

    def size_for(self, entry, stop, equity, risk=None):
        risk = self.risk if risk is None else risk
        dist = abs(entry - stop)
        if dist <= 0 or equity <= 0:
            return 0.0
        qty = risk * equity / dist
        return min(qty, self.max_lev * equity / entry)

    def open(self, side, qty, price, t, maker=False, stop=None, target=None, tag=None):
        if qty <= 0:
            return
        if self.pos.qty == 0:
            self.pos.entry, self.pos.opened_ms, self.pos.units = price, t, 0
            self.pos.entry_hour = t
            self.pos.tag = tag
        else:  # pyramid add: same side only
            total = abs(self.pos.qty) + qty
            self.pos.entry = (self.pos.entry * abs(self.pos.qty) + price * qty) / total
        self.pos.qty += side * qty
        self.pos.units += 1
        if stop is not None:
            self.pos.stop = stop
        if target is not None:
            self.pos.target = target
        self._fee(qty * price, maker)

    def close(self, price, t, reason, maker=False):
        if self.pos.qty == 0:
            return
        pnl = self.pos.qty * (price - self.pos.entry)
        self.cash += pnl
        self._fee(abs(self.pos.qty) * price, maker)
        self.trades.append({"side": self.pos.side, "entry": self.pos.entry, "exit": price,
                            "opened_ms": self.pos.opened_ms, "closed_ms": t, "reason": reason,
                            "pnl": pnl, "units": self.pos.units, "tag": self.pos.tag,
                            "ret_on_notional": (price / self.pos.entry - 1) * self.pos.side})
        self.pos = Position()


def run(strategy, hourly, tf_bars, venue, start_ms, end_ms, capital=1.0, risk=0.01,
        funding=None):
    """Simulate ``strategy`` on one instrument. Returns (sleeve, daily equity list)."""
    sl = Sleeve(capital, venue, risk)
    strategy.reset()
    # Map: hour open ms -> list of TF bar indices that CLOSE at the end of this hour.
    closes_at = {}
    for i, b in enumerate(tf_bars):
        closes_at.setdefault(b["close_ms"] - HOUR, []).append(i)
    hours = sorted(t for t in hourly if start_ms <= t < end_ms)
    daily, last_day = [], None
    for t in hours:
        o, h, l, c = hourly[t][:4]
        day = t // 86_400_000
        if last_day is not None and day != last_day:
            daily.append((last_day, sl.equity()))
        last_day = day
        # 1) funding settlement at 00/08/16 UTC on the open position (perps)
        if venue.funding and funding and sl.pos.qty != 0 and (t // HOUR) % 8 == 0:
            rate = funding.get(t)
            if rate is not None:
                pay = sl.pos.qty * o * rate      # long pays positive funding
                sl.cash -= pay
                sl.funding_paid += pay
        entered_now = False
        # 2a) signal exits (market at this hour's open), before any entry
        if getattr(sl, "exit_next", False):
            sl.exit_next = False
            if sl.pos.qty != 0:
                s = sl.pos.side
                sl.close(o * (1 - s * venue.slip), t, "signal")
                strategy.on_exit(sl, "signal", t)
        # 2b) pending entry orders
        keep = []
        oco_hit = False
        for od in sl.pending:
            if oco_hit:
                break  # one-cancels-other: remaining entry orders are dropped
            if od["expires"] is not None and t >= od["expires"]:
                continue
            side = od["side"]
            if sl.pos.qty != 0 and sl.pos.side != side:
                continue  # opposite position open: drop
            if od["kind"] == "market":
                px = o * (1 + side * venue.slip)
                maker = False
            elif od["kind"] == "stop":
                lvl = od["price"]
                hit = h >= lvl if side > 0 else l <= lvl
                if not hit:
                    keep.append(od)
                    continue
                px = (max(lvl, o) if side > 0 else min(lvl, o)) * (1 + side * venue.slip)
                maker = False
            else:  # limit
                lvl = od["price"]
                hit = l <= lvl if side > 0 else h >= lvl
                if not hit:
                    keep.append(od)
                    continue
                px = min(lvl, o) if side > 0 else max(lvl, o)
                maker = True
            eq = sl.equity(px)
            stop = od.get("stop")
            if od.get("stop_offset") is not None:       # stop defined relative to fill
                stop = px - side * od["stop_offset"]
            if stop is not None and (stop - px) * side >= 0:
                continue  # price gapped through the planned stop: no trade
            qty = od["qty"] if od.get("qty") is not None else sl.size_for(px, stop, eq, od.get("risk"))
            if od.get("qty") is not None:
                room = sl.max_lev * eq / px - abs(sl.pos.qty)
                qty = max(0.0, min(qty, room))
            if qty <= 0:
                continue
            target = od.get("target")
            sl.open(side, qty, px, t, maker=maker, stop=stop, target=target, tag=od.get("tag"))
            if od.get("be") and target is not None:
                sl.pos.be_trigger = px + (target - px) / 2
            if od.get("nbe") and stop is not None:
                sl.pos.nbe_trigger = px - (px - stop) / 2
            strategy.on_fill(sl, od, px, t)
            entered_now = True
            if od.get("oco"):
                oco_hit = True
        sl.pending = keep
        # 3) protective stop / target / trade management (pessimistic order)
        p = sl.pos
        if p.qty != 0:
            s = p.side
            if p.stop is not None and ((s > 0 and l <= p.stop) or (s < 0 and h >= p.stop)):
                px = (min(p.stop, o) if s > 0 else max(p.stop, o)) * (1 - s * venue.slip)
                sl.close(px, t, "stop")
                strategy.on_exit(sl, "stop", t)
            elif (p.target is not None and not entered_now
                  and ((s > 0 and h >= p.target) or (s < 0 and l <= p.target))):
                px = max(p.target, o) if s > 0 else min(p.target, o)
                sl.close(px, t, "target", maker=True)
                strategy.on_exit(sl, "target", t)
            else:
                if p.be_trigger is not None and ((s > 0 and h >= p.be_trigger) or (s < 0 and l <= p.be_trigger)):
                    p.stop, p.be_trigger = p.entry, None
                if p.nbe_trigger is not None and ((s > 0 and l <= p.nbe_trigger) or (s < 0 and h >= p.nbe_trigger)):
                    p.target, p.nbe_trigger = p.entry, None
        sl.last_px = c
        # 4) strategy decisions at TF bar closes (effective from next hour)
        for i in closes_at.get(t, []):
            for act in strategy.on_bar(i, sl) or []:
                apply_action(sl, act, t + HOUR)
    if last_day is not None:
        daily.append((last_day, sl.equity()))
    return sl, daily


def apply_action(sl, act, active_from):
    kind = act["do"]
    if kind == "exit":
        if sl.pos.qty != 0:
            sl.exit_next = True
        return
    if kind == "cancel":
        sl.pending = []
        return
    if kind == "move_stop":
        if sl.pos.qty != 0:
            sl.pos.stop = act["price"]
        return
    if kind == "set_target":
        if sl.pos.qty != 0:
            sl.pos.target = act["price"]
        return
    if kind == "enter":
        if act["side"] < 0 and not sl.venue.allow_short:
            return
        od = dict(act)
        od["kind"] = act.get("type", "market")
        od["expires"] = act.get("expires")
        sl.pending.append(od)
