"""What kind of trout water a reach is, for the maps' cards: spring creek, limestone, freestone or tailwater, with what says
so; "not known" where the evidence is thin (the user, 2026-12-28; 12b_facts.py). It stands outside every score: scoring.py
reads none of it (it reads the limestone share and the tailwaters by itself, as before).

From what the map already has, the same rule on every map:
  T tailwater     tailwaters.py's: below the dam of a deep reservoir, with trout records or a trout designation
  S spring creek  springs with a measured flow (springs.py) above it give half or more of its usual late-summer flow
                  (dry_cfs), on limestone, a small (SPR_KM2) and gentle (SPR_GRAD) creek; or SPR_MOST times that
                  flow (a big spring draws on more ground than its creek's own watershed), up to a slope of SPR_STEEP. Where no spring was measured, no
                  creek is called one, however likely: the rock alone can't tell
  L limestone     LIME of its watershed or more on limestone or dolomite (bedrock.py's share), or LIME_ON where the creek
                  also runs on it
  F freestone     under FREE of its watershed on limestone and none under the creek, on a slope of FREE_GRAD or more
  ? not known     the rest, each with its reason: a watershed between the two (FREE to LIME), a slow lowland stream, a
                  watershed that lies partly outside the map (the share is a floor there), water below a big dam that is no
                  known tailwater, no rock map
Slope and the rock underfoot are evened along the creek (about a mile), so a type changes where the creek does, not from
one short reach to the next. The states' geologic maps are drawn at 1:250,000 to 1:500,000: a narrow limestone valley can be
missed, and a type here is the map's reading, not a visit.

Where the creek itself was measured, the measurement decides (measured.py; the user, 2026-12-28: "these classifications are
incredibly important for fish score too"; found by checking the first types against it). It speaks for the creek up and down
from the spot until the drainage has doubled or halved (CARRY): two sites that near differ by 2-3 F in their swing and stand
on the same side of 50 and 100 mg/L 76-86 times in 100 (Lexington)
  steady water    the summer (July-August) less the winter (December-February) median is STEADY of the map's usual swing or
                  less, with limestone in the watershed or under the creek (CLUE): a spring creek, listed springs or not. Half
                  of the years against the other half: 25 creeks steady in one in central Pennsylvania, 24 of them in the
                  other; Lexington 24, of which 14 steady and 5 more nearly, none ordinary. A swing of ORDINARY of the usual or
                  more is no spring creek, whatever springs are listed above it
  hard water      alkalinity of HARD mg/L or more is limestone water where the map has that clue too (dry country's water is
                  hard without any: 324 spots in the LA mountains); under SOFT it is not, whatever the rock map says; between
                  them the type stays, as "likely"
  a tailwater     whose own water measures WARM_F or more in summer is none (tailwaters.temperature)

why (one letter with the type, and the numbers in ev): the card's one line is made from them (map_facts.js)."""
import numpy as np, pandas as pd, shapely

LIME, LIME_ON, FREE = 0.40, 0.20, 0.10       # shares of the watershed on limestone or dolomite
SPR_SHARE, SPR_KM2, SPR_GRAD = 0.5, 80.0, 1.5     # of the late-summer flow; 31 sq mi; %
SPR_MOST, SPR_STEEP = 3.0, 3.5               # springs of three times that flow make the creek whatever its slope, up to this one
SPR_FED = 0.25                               # from this share the card adds "springs give about N % of its late-summer flow"
SPR_NEAR_M = 500.0                           # a spring this near a reach runs into it (its own run is often too short to be drawn)
FREE_GRAD = 0.4                              # %: 21 ft a mile; slower water with no limestone is a lowland stream, not a freestone
SEEN = 0.9                                   # share of the watershed the map sees the rock of
DAM_GROW = 2.0                               # below a big dam until the watershed doubles (tailwaters.MAX_GROWTH)
JOIN_M = 25.0
CARRY = 2.0                                  # a measured spot speaks for its creek until the drainage is this many times larger or smaller
STEADY, ORDINARY = 0.67, 0.9                 # of the map's usual summer-winter swing
CLUE = 0.05                                  # share of the watershed on limestone that lets steady water be a spring creek's
HARD, SOFT = 100.0, 50.0                     # mg/L of alkalinity as CaCO3
WARM_F = 71.0                                # 70 F is the warmest a stocked trout water may be (Virginia's class V: 21 C), and
                                             # a degree for what a few readings can be off (the Chattahoochee at Atlanta: 70.3)
MI = 1609.344


def links(g, area):
    """per reach the one it runs into (-1: none): the biggest reach starting within JOIN_M of its end"""
    st, en = shapely.get_point(shapely.line_merge(g.geometry.values), 0), shapely.get_point(shapely.line_merge(g.geometry.values), -1)
    ok = ~(shapely.is_missing(st) | shapely.is_missing(en))
    ix = np.flatnonzero(ok)
    t = shapely.STRtree(st[ix])
    a, b = t.query(en[ix], predicate="dwithin", distance=JOIN_M)
    a, b = ix[a], ix[b]
    keep = (a != b) & (area[b] >= 0.8 * area[a])
    d = pd.DataFrame(dict(a=a[keep], b=b[keep], s=area[b[keep]])).sort_values(["a", "s"]).drop_duplicates("a", keep="last")
    down = np.full(len(g), -1)
    down[d.a.to_numpy()] = d.b.to_numpy()
    return down


def _order(down, area):
    """the reaches from the top down (a reach before the one it runs into; a loop is cut where it closes)"""
    n, deg = len(down), np.zeros(len(down), int)
    np.add.at(deg, down[down >= 0], 1)
    q, out, seen = list(np.flatnonzero(deg == 0)), [], np.zeros(n, bool)
    while q:
        i = q.pop()
        if seen[i]:
            continue
        seen[i] = True
        out.append(i)
        d = down[i]
        if d >= 0:
            deg[d] -= 1
            if deg[d] == 0:
                q.append(d)
    return out


def _even(v, w, down, area, times=3):
    """v averaged along the creek, by length w: each round with the reach below and the main one above"""
    up = np.full(len(down), -1)
    o = np.argsort(area, kind="stable")
    o = o[down[o] >= 0]
    up[down[o]] = o                                    # (the biggest comes last and stays)
    ok = ~np.isnan(v)
    x, y = np.where(ok, v, 0.0) * w, ok * w
    for _ in range(times):
        nx, ny = x.copy(), y.copy()
        for nb in (down, up):
            h = nb >= 0
            nx[h] += x[nb[h]]
            ny[h] += y[nb[h]]
        x, y = nx, ny
    return np.divide(x, y, out=np.full(len(v), np.nan), where=y > 0)


def carried(value, down, area, w):
    """value (per reach, NaN where none was measured) carried along its creek: up the main stem and down it, until the drainage
    is CARRY times larger or smaller; where two spots reach a stretch the nearer one's. Returns (values, metres to the spot)"""
    v, far = np.asarray(value, float).copy(), np.where(np.isnan(value), np.inf, 0.0)
    up = np.full(len(down), -1)
    o = np.argsort(area, kind="stable")
    o = o[down[o] >= 0]
    up[down[o]] = o
    for i in np.flatnonzero(~np.isnan(np.asarray(value, float))):
        for nb in (down, up):
            j, d, seen = nb[i], w[i] / 2, {i}
            while j >= 0 and j not in seen and 1 / CARRY <= area[j] / max(area[i], 1e-6) <= CARRY:
                seen.add(j)
                if d + w[j] / 2 >= far[j]:
                    break
                far[j], v[j] = d + w[j] / 2, value[i]
                d += w[j]
                j = nb[j]
    return v, far


def classify(g, sp):
    """g: the reaches (metric CRS; index 0..n-1) with area (km2), seen (share of the watershed inside the map), grad (%), carb
    (share), on (1 limestone under it, 0.5 mixed, 0 other, NaN not mapped), rock (class), dry (cfs), tail (reservoir's name or
    None), dam (a big dam's name above it, or None), len_m; and where they were measured (measured.on_reaches; the columns may
    be missing) swing (of the map's usual), alk (mg/L) and tail_f (a tailwater's summer water, F). sp: springs.read(). Returns a DataFrame: type, sure (True, or
    False: "likely"), why, cfs (measured springs above it), share (of its late-summer flow), n (springs measured),
    lo and hi (what those springs gave at the least and the most of their measurements), again (how many were measured twice or more)"""
    n = len(g)
    area = g["area"].to_numpy(float)
    down = links(g, np.nan_to_num(area))
    w = np.maximum(g.len_m.to_numpy(float), 1.0)
    grad, on = _even(g["grad"].to_numpy(float), w, down, area), _even(g["on"].to_numpy(float), w, down, area)
    q, cnt, lo, hi, again = (np.zeros(n) for _ in range(5))
    m = sp[pd.to_numeric(sp.q, errors="coerce") > 0]
    if len(m):
        t = shapely.STRtree(g.geometry.values)
        (a, b), d = t.query_nearest(m.geometry.values, max_distance=SPR_NEAR_M, return_distance=True, all_matches=False)
        np.add.at(q, b, m.q.to_numpy(float)[a])
        np.add.at(cnt, b, 1)
        own = lambda c: pd.to_numeric(m[c], errors="coerce").fillna(m.q).to_numpy(float)[a] if c in m else m.q.to_numpy(float)[a]
        np.add.at(lo, b, own("lo"))
        np.add.at(hi, b, own("hi"))
        np.add.at(again, b, (pd.to_numeric(m["n"]).to_numpy(float)[a] >= 2) if "n" in m else 0)
    for i in _order(down, area):
        if down[i] >= 0:
            for v in (q, cnt, lo, hi, again):
                v[down[i]] += v[i]
    dry = np.maximum(g.dry.to_numpy(float), 0.0)
    share = np.where(q > 0, q / np.maximum(np.fmax(dry, q), 1e-6), 0.0)
    carb, seen = np.round(g.carb.to_numpy(float), 2), g.seen.to_numpy(float)     # (as the card gives it: 40 % is 40 %)
    typ, why, sure = np.full(n, "?", object), np.full(n, "", object), np.ones(n, bool)
    lime = (carb >= LIME) | (carb >= LIME_ON) & (on >= 0.5)
    tail, dam = g["tail"].notna().to_numpy(), g["dam"].notna().to_numpy()
    rock = g.rock.fillna("").to_numpy()
    none = np.full(n, np.nan)
    swing = carried(g["swing"].to_numpy(float) if "swing" in g else none, down, area, w)[0]
    alk = carried(g["alk"].to_numpy(float) if "alk" in g else none, down, area, w)[0]
    tail_f = g["tail_f"].to_numpy(float) if "tail_f" in g else none
    clue = (carb >= CLUE) | (on >= 0.5)
    for i in range(n):
        if tail[i] and tail_f[i] >= WARM_F:
            why[i] = "warm"
        elif tail[i]:
            typ[i], why[i] = "T", "dam"
        elif dam[i]:
            why[i] = "below"
        elif np.isnan(carb[i]) or rock[i] in ("", "wat") and np.isnan(on[i]):
            why[i] = "norock"
        elif swing[i] <= STEADY and clue[i] and not alk[i] < SOFT:
            typ[i], why[i] = "S", "steady"
        elif q[i] > 0 and area[i] <= SPR_KM2 and not swing[i] >= ORDINARY and not alk[i] < SOFT and (lime[i] and share[i] >= SPR_SHARE and grad[i] <= SPR_GRAD
                                     or carb[i] >= LIME_ON and q[i] >= SPR_MOST * dry[i] and grad[i] <= SPR_STEEP):
            typ[i], why[i], sure[i] = "S", "springs", bool(share[i] >= 0.75 and carb[i] >= LIME)
        elif alk[i] >= HARD and clue[i]:
            typ[i], why[i] = "L", "hard"
        elif lime[i] and alk[i] < SOFT:
            why[i] = "soft"
        elif lime[i]:
            typ[i], why[i], sure[i] = "L", "lime", bool(carb[i] >= LIME) and not alk[i] < HARD
        elif alk[i] < SOFT and grad[i] >= FREE_GRAD:
            typ[i], why[i], sure[i] = "F", "softwater", True
        elif seen[i] < SEEN:
            why[i] = "outside"
        elif carb[i] >= FREE or on[i] >= 0.5:
            why[i] = "between"
        elif np.isnan(grad[i]) or grad[i] < FREE_GRAD:
            why[i] = "slow"
        else:
            typ[i], why[i], sure[i] = "F", "free", bool(grad[i] >= 1.0 and carb[i] < 0.05) and not alk[i] >= SOFT
    return pd.DataFrame(dict(type=typ, sure=sure, why=why, cfs=q, share=share, n=cnt.astype(int), lo=lo, hi=hi, again=again.astype(int), grad=grad, swing=swing, alk=alk), index=g.index)
