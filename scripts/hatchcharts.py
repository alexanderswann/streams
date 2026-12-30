"""Hatch charts of the maps' own trout rivers (and of their regions) for the card's hatches (troutcal.py fly_table(),
map_calendar.js fly()): when each insect hatches there, as fly shops, magazines and Trout Unlimited publish it. Facts only
(insect, first and last half-month), read 2026-12-29 from open pages, each with its address:

  data/hatch_chart_list.csv  a row a chart: the map, side of the continent and river it is of (no river: the region's), whose it is, kind (table;
                             text: months named in prose; region), family (charts whose text one author or shop reuses: one
                             voice), the river's box and least drainage on the map (so another creek of the name isn't taken
                             for it; none, and no map: a river off the maps), tailwater (yes, no; blank: either), its spring water (F, mid March to mid May, the
                             calendar's median on the river's best trout reaches)
  data/hatch_charts.csv      chart, insect (as FLY_GROUPS names it; "caddis": which kind isn't said), begin, end

Two uses:
  windows()       the season of each hatch in the East and in the West, fitted to the charts: its first and last half-month,
                  and how much earlier each comes on water that is warmer in spring. One voice a family. Used where at least
                  MIN_FAMILIES speak; the other hatches keep troutcal.py's water windows.
  river_charts()  a map's own rivers: where a chart of the river itself lists an insect, its months stand there and the
                  card names the chart.
Adding a chart to the two files is all it takes; `tools/hatch_check.py` holds whole rivers back and scores the result."""
import csv
import os

import numpy as np

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
MIN_FAMILIES = 3
S0 = 10.0            # C: the spring water a window's first and last half-month are given at
RIDGE = 6.0          # C^2: how far a few charts can move the shift with spring water (as so many charts 1 C off, without one)
K_MAX = 1.0          # half-months a degree C, at most
S_MAX = 5.0          # C from S0: no shift beyond
RANK_MIN = 0.15      # the share of charts a hatch counts as listed by, at least
SCARCE, SCARCE_RIVERS = 1 / 3, 5
FULL = 8             # insects: a river's charts together list its hatches, not only the main ones


def _rows(name):
    with open(os.path.join(DATA, name), newline="") as f:
        return list(csv.DictReader(f))


def half(s):
    """'Apr 16' -> 7 (the half-month a day is in)"""
    m, d = s.split()
    return MON.index(m) * 2 + (int(d) > 15)


def charts(skip=lambda c: False):
    """[chart: its row, c["on"] = {insect: [(first, last half-month), ...]}], without those skip() says to hold back"""
    on = {}
    for r in _rows("hatch_charts.csv"):
        on.setdefault(r["chart"], {}).setdefault(r["insect"], []).append((half(r["begin"]), half(r["end"])))
    return [dict(c, on=on.get(c["chart"], {})) for c in _rows("hatch_chart_list.csv") if not skip(c)]


def _line(s, y):
    """(value at S0, change a degree C) of y on spring water s: the shift held toward none where few charts speak, the level
    by the median"""
    s, y = np.array(s) - S0, np.array(y, float)
    k = float(((s - s.mean()) * (y - y.mean())).sum() / (((s - s.mean()) ** 2).sum() + RIDGE))
    k = max(-K_MAX, min(K_MAX, k))
    return round(float(np.median(y - k * s)), 2), round(k, 3)


def windows(west, cs=None):
    """{insect: [[first, its shift, last, its shift, families], ...]} on one side of the continent: half-months at S0 spring
    water and half-months a degree C warmer. The blue-winged olives have two seasons, spring's and fall's."""
    by = {}
    for c in cs if cs is not None else charts():
        if (c["side"] == "west") != west or not c["spring_water_f"]:
            continue
        s = (float(c["spring_water_f"]) - 32) / 1.8
        for name, sp in c["on"].items():
            if name in ("midges", "caddis"):
                continue
            v = [(a - 24 if a > 17 and b < a else a, b) for a, b in sp]
            if name == "BWOs":
                v = [(a, b, 0 if b <= 12 else 1) for a, b in v if b <= 12 or a >= 13]
            else:
                a, b = max(v, key=lambda x: x[1] - x[0])
                v = [(a, b, 0)]
            for a, b, i in v:
                by.setdefault((name, i), {}).setdefault(c["family"], []).append((s, a, b))
    out = {}
    for (name, i), fam in sorted(by.items()):
        if len(fam) < MIN_FAMILIES:
            continue
        m = np.array([np.mean(v, axis=0) for v in fam.values()])
        out.setdefault(name, []).append([*_line(m[:, 0], m[:, 1]), *_line(m[:, 0], m[:, 2]), len(fam)])
    return out


def ranks(west, cs=None):
    """{insect: rank}: which hatches the card names first where more are on than it has room for: those the side's charts list
    more often (the root of their share, a voice a family) and those with a short season (the root of 6 half-months over it),
    so a long summer hatch gives way in the few weeks another has. The two roots, and map_calendar.js giving way toward a
    season's ends (FLY_END), did best of 36 ways on rivers held back (2026-12-29), all within a few points."""
    cs = cs if cs is not None else charts()
    fam, by = set(), {}
    for c in cs:
        if (c["side"] == "west") == west:
            fam.add(c["family"])
            for k in c["on"]:
                by.setdefault(k, set()).add(c["family"])
    dur = {k: sum(x[2] - x[0] + 1 for x in v) / len(v) for k, v in windows(west, cs).items()}
    by = {k: v for k, v in by.items() if k not in ("midges", "caddis")}
    return {k: round(max(RANK_MIN, len(v) / len(fam)) ** 0.5 * (6 / max(1, dur.get(k, 6))) ** 0.5, 3) for k, v in sorted(by.items())}


def scarce_below_dams(west, cs=None):
    """The hatches fewer than SCARCE of one side's tailwater rivers have on their charts (each river once, its charts together),
    where at least SCARCE_RIVERS are known: on a tailwater they need a sample of the creek itself, or its own chart. In the
    East: Quill Gordons, Blue Quills, green drakes, March Browns, the stoneflies... (its cold, even water suits few insects)."""
    rv = {}
    for c in cs if cs is not None else charts():
        if (c["side"] == "west") == west and c["tailwater"] == "yes":
            rv.setdefault(c["river"], set()).update(c["on"])
    if len(rv) < SCARCE_RIVERS:
        return []
    known = {k for c in (cs if cs is not None else charts()) if (c["side"] == "west") == west for k in c["on"]} - {"midges", "caddis"}
    return sorted(k for k in known if sum(k in v for v in rv.values()) < SCARCE * len(rv))


def river_charts(area, cs=None):
    """The table's charts of a map's own rivers: [{n river, b box, a least drainage km2, tw 1 / 0 / None, src [whose],
    full: they list the river's hatches, any: caddis whose kind they don't say, g: {insect: [[first, last], ...]}}], charts of
    one river together: each insect's months the mean of those that list it"""
    rv = {}
    for c in cs if cs is not None else charts():
        if c["map"] == area and c["river"] and c["kind"] != "region" and c["west"]:
            rv.setdefault((c["river"], c["tailwater"], c["west"]), []).append(c)
    out = []
    for (n, tw, _), v in sorted(rv.items()):
        g = {}
        for name in sorted({k for c in v for k in c["on"]} - {"midges", "caddis"}):
            sp = [c["on"][name] for c in v if name in c["on"]]
            if name == "BWOs" or max(len(x) for x in sp) > 1:           # two seasons: every half-month half the charts give
                on = [sum(any((h - a) % 24 <= (b - a) % 24 for a, b in x) for x in sp) * 2 >= len(sp) for h in range(24)]
                g[name] = _spans(on)
            else:
                u = [(a - 24 if b < a else a, b) for x in sp for a, b in x]
                g[name] = [[int(np.floor(np.mean([a for a, _ in u]) + .5)) % 24, int(np.floor(np.mean([b for _, b in u]) + .5))]]
        out.append(dict(n=n, b=[float(v[0][k]) for k in ("west", "south", "east", "north")],
                        a=round(float(v[0]["min_sq_mi"]) * 2.58999, 1), tw=dict(yes=1, no=0).get(tw),
                        src=sorted({c["source"] for c in v}), full=int(len(g) >= FULL),
                        any=int(any("caddis" in c["on"] for c in v)), g=g))
    return out


def _spans(on):
    if all(on):
        return [[0, 23]]
    r = []
    for h in range(24):
        if on[h] and not on[h - 1]:
            e = h
            while on[(e + 1) % 24]:
                e = (e + 1) % 24
            r.append([h, e])
    return r


if __name__ == "__main__":
    for w in (False, True):
        for k, v in windows(w).items():
            print("west" if w else "east", k, v)
