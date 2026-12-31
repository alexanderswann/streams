"""A creek's usual late-summer low from the days somebody measured it, in any month of the year.

A visit found q (ln cfs). The gauges around, their rivers' others, say how the creeks stood that day against their usual (news),
and the model knows how far the season stands over the late-summer low (step); together x: how far over its low a creek like
this one should have stood. But creeks swing differently: one fed by springs hardly moves, one that loses its water into the
ground falls to nothing. So q = low + (1 + b) x + the day's own scatter, with b the creek's own, learned from its visits as far
as they tell. A dry bed counts in full: it says the flow was under the least a meter reads. A day in twelve may be anything
(a local storm, a gate, a slip of the pen). All lows and all b are weighed by how well they explain the visits; the answer is the
middle of what is left, with its spread. Tested on visits drawn at 351 gauges, their rivers hidden (steps/w12, w13)."""
import numpy as np

LEAST = np.log(.0101)                              # cfs: what a meter reads at the least; a dry bed is written down as .01
B = np.linspace(-.95, 4, 34)                       # how much more a creek swings than its like
STEP = .06


def _cdf(t):                                       # Student's t with 4 degrees of freedom
    u = t / np.sqrt(t * t + 4)
    return .5 + .75 * (u - u ** 3 / 3)


def _pdf(t):
    return .375 * (1 + t * t / 4) ** -2.5


def low(q, x, news, scatter=.28, wide=.3, odd=.08, own=(.25, .9, .25)):
    """q: ln cfs found; x, news: ln, above. Returns ln cfs of the usual low, its spread (ln), and b"""
    q, x, news = (np.atleast_1d(np.asarray(v, float)) for v in (q, x, news))
    q = np.maximum(q, np.log(.01))
    lo = np.arange(min(np.log(.003), (q - 3 * np.abs(x)).min() - 1), q.max() + 1.5, STEP)
    s = np.hypot(scatter, wide * np.abs(news))[None, None]
    mu = lo[:, None, None] + (1 + B)[None, :, None] * x[None, None]
    dry = q <= LEAST
    t = (q[None, None] - mu) / s
    p = np.where(dry[None, None], _cdf((LEAST - mu) / s), _pdf(t) / s)
    p = (1 - odd) * p + odd * np.where(dry[None, None], .1, .12)
    e1, e2, w = own
    prior = (1 - w) * np.exp(-.5 * (B / e1) ** 2) / e1 + w * np.exp(-.5 * (B / e2) ** 2) / e2
    l = np.log(p).sum(2) + np.log(prior)[None]
    l = np.exp(l - l.max())
    a, c = l.sum(1), l.sum(0)
    a /= a.sum()
    f = np.cumsum(a)
    m = np.interp(.5, f, lo)
    top, bottom = (max(np.interp(v, f, lo), np.log(.01)) for v in (.84, .16))      # (under .01 cfs is dry, however far under)
    return max(m, np.log(.01)), float((top - bottom) / 2), float((c * B).sum() / c.sum())


def flood(q, x, year):
    """visits that tell nothing of a low: over five times the creek's yearly mean (year, ln cfs) on a day it should stand high anyway.
    The same on a day of low water is no flood but water from elsewhere (springs, a ditch), and stays"""
    return (np.asarray(q) > np.log(5) + year) & (np.asarray(x) > .5)


def elsewhere(low, year):
    """a creek whose usual low is over twice the yearly mean its own basin gives carries water from elsewhere (or a wrong unit): it
    tells nothing of other creeks"""
    return low > np.log(2) + year
