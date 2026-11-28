"""Extra frozen strategies for the 6-month forward paper test (2026-11-29 ->).

* ``regime_learned_frozen``: the regime -> strategy mapping learned on the
  2018-04..2022-12 development period (data/lab4/out/report-holdout.json),
  frozen here so it cannot change during the forward test.
* Placebos: same chassis as the real strategies (weekly Tuesday grid, BTC >
  SMA100 filter, 40% vol target) but the coins / the timing are chosen by a
  deterministic pseudo-random draw. They measure how good pure luck looks
  over the same six months. Draws depend only on (seed, UTC date, asset), so
  they are causal and independent of the panel start.
"""
import hashlib

from . import strategies as S

DAY = 86_400_000

LEARNED_MAP = {"bear|hi": "xs_mom_top5", "bear|lo": "xs_ridge_rank", "bull|hi": "xs_ridge_rank",
               "bull|lo": "xs_mom_top5", "transition|hi": None, "transition|lo": "xs_ridge_rank"}
_learned = S.make_regime_learned(LEARNED_MAP)


def regime_learned_frozen(p, t):
    return _learned(p, t)


def _u(seed, day, name):
    h = hashlib.sha256(f"{seed}|{day}|{name}".encode()).digest()
    return int.from_bytes(h[:8], "big") / 2 ** 64


def _random_top5(p, t, seed):
    anchor = S._grid_anchor(p, t, 7)
    day = p.start_ms // DAY + anchor

    def pick():
        if not S._btc_risk_on(p, anchor):
            return {}
        names = [a for a in p.assets if S._tradable(p, a, anchor)]
        chosen = sorted(names, key=lambda a: _u(seed, day, a))[:5]
        return {a: 1.0 / len(chosen) for a in chosen} if chosen else {}

    w = p.memo(("placebo_top5", seed, anchor), pick)
    w = {a: x for a, x in w.items() if p.c[a][t] is not None}
    return S._vol_scale(p, w, t) if w else {}


def _coinflip(p, t, seed):
    """Weekly coin flip per asset (BTC, ETH): hold or cash; inverse-vol, 40% vol target."""
    anchor = S._grid_anchor(p, t, 7)
    day = p.start_ms // DAY + anchor
    names = [a for a in ("BTC", "ETH") if p.c[a][t] is not None and _u(seed, day, a) < 0.5]
    return S._vol_scale(p, S._inv_vol(p, names, t), t) if names else {}


def _make(fn, seed):
    def f(p, t):
        return fn(p, t, seed)
    return f


# 8 random-selection placebos (seeds 1-8) and 2 random-timing placebos (11, 12)
PLACEBOS = {}
for _s in range(1, 9):
    PLACEBOS[f"placebo_random_top5_vt_s{_s}"] = _make(_random_top5, _s)
for _s in (11, 12):
    PLACEBOS[f"placebo_weekly_coinflip_btceth_s{_s}"] = _make(_coinflip, _s)
globals().update(PLACEBOS)
placebo_weekly_coinflip_btceth = PLACEBOS["placebo_weekly_coinflip_btceth_s11"]


# -- robustness variants of the best candidate (xs_mom_top5_vt) ----------------

def _xs_variant(p, t, **kw):
    w = S.xs_mom_top(p, t, **kw)
    if not w:
        return {}
    return S._vol_scale(p, {a: 1.0 / len(w) for a in w}, t)


def xs_mom_top3_vt(p, t):
    return _xs_variant(p, t, top=3)


def xs_mom_top7_vt(p, t):
    return _xs_variant(p, t, top=7)


def xs_mom_lb14_vt(p, t):
    return _xs_variant(p, t, lookback=14)


def xs_mom_lb56_vt(p, t):
    return _xs_variant(p, t, lookback=56)
