"""How far a record of trout speaks along its creek (11_context.py's trout_attrs).

A find counts for the creek of its name up to 3.1 miles from its site (record_hits). It does not speak past a survey that
took every fish, in the same year or later, and found no trout: not for the piece that survey sampled, nor for those
beyond it (answered; 2026-12-29). Rock Run in Pine Creek gorge: brook trout at river mile 2.14, no
fish at all 1,000 ft below on the same day in 2005, under a mine's drainage; the find had made the mile and a half
below trout water.
"""
import collections, heapq
import numpy as np, pandas as pd
from shapely.geometry import Point

FAR_M = 12000       # along the creek: more than any record goes (5 km in a straight line)
SAME_M = 50         # two records this near each other on one piece were taken at one place
DNA_KM2 = 51.8      # 20 sq mi: DNA alone raises no bigger stream (adrift)
BY_LINE = 1.15      # where the drawn lines do not meet (a lake between): a survey on the same creek is between where the way
                    # over it is no more than this much longer


def network(s):
    """{sid: {sid it meets: metres from middle to middle}} by the pieces' ends."""
    ends, near = collections.defaultdict(set), collections.defaultdict(dict)
    for sid, g in zip(s.sid, s.geometry):
        for line in getattr(g, "geoms", [g]):
            for c in (line.coords[0], line.coords[-1]):
                ends[round(c[0]), round(c[1])].add(sid)
    long = dict(zip(s.sid, s.geometry.length))
    for v in ends.values():
        for a in v:
            for b in v - {a}:
                near[a][b] = (long[a] + long[b]) / 2
    return near


def ways(near, home):
    """{sid: the piece before it on the way from home}, as far as FAR_M."""
    far, came, todo = {home: 0.0}, {home: None}, [(0.0, home)]
    while todo:
        d, a = heapq.heappop(todo)
        if d > far[a]:
            continue
        for b, m in near[a].items() if a in near else ():
            if d + m <= FAR_M and d + m < far.get(b, np.inf):
                far[b], came[b] = d + m, a
                heapq.heappush(todo, (d + m, b))
    return came


def answered(s, h, ev, none, find):
    """Which rows of h (record_hits': sid, e the record's index in ev, year) are finds (find: a mask) carried to a piece
    that a survey with no trout (none: a mask) of the same year or later sampled, or that lies beyond that survey's site. A find on
    its own piece always speaks there. A record that names its NHDPlus line and no point is carried nowhere."""
    out = np.zeros(len(h), bool)
    none, find = np.asarray(none, bool), np.asarray(find, bool)
    if not none.any() or not find.any():
        return out
    geom, name = dict(zip(s.sid, s.geometry)), dict(zip(s.sid, s["name"]))
    comid = ev.comid.notna() if "comid" in ev else pd.Series(False, index=ev.index)
    def homes(rows):
        """{record: the pieces it was taken on}: the nearest it counts for, or all on its NHDPlus line."""
        return {e: set(v) if comid[e] else {min(v, key=lambda k: geom[k].distance(ev.geometry[e]))}
                for e, v in rows.groupby("e").sid.agg(list).items()}
    at_none = homes(h[none])
    n = pd.DataFrame(dict(e=list(at_none), year=[ev.year[e] for e in at_none], x=[ev.geometry[e].x for e in at_none], y=[ev.geometry[e].y for e in at_none]))
    near, came = None, {}
    row = pd.Series(np.arange(len(h)), index=h.index)
    for e, g in h[find].groupby("e"):
        if comid[e] or len(g) < 2:
            continue
        p, year = ev.geometry[e], ev.year[e]
        c = n[(n.year >= year) & (np.hypot(n.x - p.x, n.y - p.y) <= FAR_M)]
        if not len(c):
            continue
        near = near or network(s)
        home, = homes(g).get(e)
        if home not in came:
            came[home] = ways(near, home)
        back, sites = came[home], [(ev.geometry[k], at_none[k]) for k in c.e]
        on = set().union(*(v for _, v in sites))
        for sid, i in zip(g.sid, row[g.index]):
            if sid == home:
                continue
            if sid in on:
                out[i] = True
            elif sid in back:
                way = [sid]
                while back[way[-1]] is not None:
                    way.append(back[way[-1]])
                out[i] = bool(on & set(way[:-1])) or _on_the_way(geom, home, geom[way[-2]], p, [q for q, v in sites if home in v])
            else:
                d = geom[sid].distance(p)
                out[i] = _on_the_way(geom, home, geom[sid], p, [q for q, v in sites if home in v]) or any(
                    home not in v and name[sid] in {name[k] for k in v} and q.distance(p) + geom[sid].distance(q) <= BY_LINE * d
                    for q, v in sites)
    return out


def _on_the_way(geom, home, onward, p, sites):
    """Whether one of the sites on the find's own piece lies between the find (p) and the piece's end that meets onward."""
    g = geom[home]
    if not sites or g.geom_type != "LineString":
        return False
    first = Point(g.coords[0]).distance(onward) <= Point(g.coords[-1]).distance(onward)
    left = lambda q: g.project(q) if first else g.length - g.project(q)
    return any(left(q) < left(p) - SAME_M for q in sites)


def adrift(s, h, ev, dna, km2):
    """Which rows of h (as in answered) are DNA (dna: a mask) that says too little of its stream: DNA drifts down from the creeks
    above, so in a river it need not mean that trout live there. km2: {sid: its whole drainage}. Measured on the 14 maps
    (2026-12-29), DNA of a trout beside a survey that caught or counted fish on the same creek within a mile and 5 years: the
    nets had trout at 17 of 18 tests under 5 sq mi and 12 of 12 at 5 to 20, at the one test between 20 and 50, and at 11 of 16
    over 50 (Piru Creek, 295 to 372 sq mi). Within 3.1 miles, as far as a find speaks, and 10 years: 44 of 45 under 20, 2 of 2 and
    25 of 35. So a test counts where nets bear out 9 in 10 and there are enough to say so: taken on 20 sq mi or less, for the pieces
    of 20 sq mi or less. By summer water temperature: 30 of 31 up to 72 F, Piru Creek's 11 of 16 above it, the same streams again."""
    out = np.asarray(dna, bool).copy()
    if out.any():
        geom, small = dict(zip(s.sid, s.geometry)), {k for k, v in km2.items() if v <= DNA_KM2}
        at = {e: min(v, key=lambda k: geom[k].distance(ev.geometry[e])) for e, v in h[out].groupby("e").sid.agg(list).items()}
        out &= ~np.array([k in small and at.get(e) in small for k, e in zip(h.sid, h.e)], bool)
    return out
