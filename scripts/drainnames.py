"""The name of a drainage: the creek it drains, read on the line at its outlet (05c_drainages.py).

Until 2026-12-29 a drainage took the name with the most channel among the reaches that carry nearly its whole water, on any arm: a
feeder won where the river's own line was short, unnamed or left out of the map (the West Branch Susquehanna was "Winfield Creek",
the Tuckasegee "Caney Fork", Arroyo Calabasas "Dry Canyon Creek"). The rule now, from the outlet up the main stem (at each junction
the arm with the most water):

  1. the name NHDPlus gives its line at the outlet (matched by place and drainage), where the stem's lower half carries it;
  2. else the first name on the stem's lower half that runs RUN_M or more, or that goes on up another arm with a tenth of the water or
     more (the creek itself, joined there by a bigger one that has its own name). A shorter one is a side creek's last piece, drawn on the
     river it joins; or, where no other line of the drainage has its name, the outlet of a lake cut off by the map's edge: there the name
     of before stays;
     Not so, by either, where that name is only the mouth of the creek the stem goes on as: one with WHOLE of the water and twice the
     channel, which joins it from the side of the bigger arm (Malletts Creek, which our lines join to Allen Brook a little above the bay
     both run into) or takes over with no water added (the Raystown Branch, its last 2,100 ft drawn on the Juniata), or where the
     name is a slough's or another side water's and a creek of the stem brings LOW of the water (the Washougal River, not Camas Slough);
  3. where the reaches near the outlet are not on the map (outside its outline, in a lake), NHDPlus's name at the outlet, unless the
     water drawn is nearly all the drainage's own (the South Fork Shenandoah, whose North Fork is a drainage of its own); or, where
     that is a side water's, the creek with half the water or more that is drawn (Widow Valley Creek, not Bull Run Slough);
  4. else the old way: a feeder's name, of the biggest.
  A creek and its wash or channel ("Big Rock Creek", "Big Rock Wash") go by the name of the longer stretch. A tributary that is a drainage
  of its own takes no name of the river it joins, unless that name runs on up the whole of its lower stem: then it is the river's own
  upper course, and one drainage with it (the Little Tennessee in Fontana Lake).
"""
import re
from collections import defaultdict
import numpy as np, shapely
from waternames import channel_key as key

WHOLE = 0.75        # the stem's lowest reach carries this share of the drainage's water, or the reaches near the outlet are not on the map
LOW = 0.5           # the stem's lower part: the reaches that carry this share of the water at the outlet
RUN_M = 300.0       # a name on this much of the stem is the creek's there
SAME = 0.99         # no water added where the name changes: the lower name is not that of a river the two arms make
SIDE = re.compile(r"\b(?:slough|bayou|backwater|side channel|cutoff|oxbow|lagoon)\b", re.I)
ARM = 0.1           # a name that goes on up an arm with this share of the water at the junction is the creek's


def stem(geoms, names, area, channel=None):
    """The names up the main stem from the outlet: [name or None, length (m), area at its lower end, at its upper end, whether the
    name goes on up another arm (ARM), all the name's channel in the drainage (m)], one row for each stretch of one name. geoms: a drainage's reaches, drawn downstream; names: None
    where a reach has none that counts; area: the drainage at each one's lower end (km2); channel: {name: its channel in the whole drainage (m)},
    where its forks are not among these reaches."""
    if not len(geoms):
        return []
    area = np.asarray(area, float)
    at = lambda k: [(round(x), round(y)) for x, y in shapely.get_coordinates(shapely.get_point(np.asarray(geoms, dtype=object), k))]
    first, last, length = at(0), at(-1), shapely.length(np.asarray(geoms, dtype=object))
    ends, starts, all_of = defaultdict(list), defaultdict(list), defaultdict(float)
    for i in range(len(geoms)):
        ends[last[i]].append(i)
        starts[first[i]].append(i)
        all_of[names[i]] += length[i]
    i = int(np.argmax(area))
    seen = {i}
    while True:                                     # down to the last reach
        on = [k for k in starts.get(last[i], []) if k not in seen]
        if not on:
            break
        i = max(on, key=lambda k: area[k])
        seen.add(i)
    rows, seen = [], set()
    while i is not None:
        seen.add(i)
        up = [k for k in ends.get(first[i], []) if k not in seen]
        if rows and rows[-1][0] == names[i]:
            rows[-1][1] += length[i]
            rows[-1][3] = area[i]
        else:
            rows.append([names[i], length[i], area[i], area[i], False, max(all_of[names[i]], (channel or {}).get(names[i], 0.0))])
        on = max(up, key=lambda k: area[k]) if up else None
        if names[i] and any(names[k] == names[i] and k != on and area[k] >= ARM * area[i] for k in up):
            rows[-1][4] = True
        i = on
    return rows


def pick(rows, whole, nhdplus=None, taken=(), parent=None, feeder=None, own=None):
    """The name of the drainage whose stem reads `rows` (stem()), or None. whole: the drainage's water at its outlet (km2); nhdplus: the
    name of NHDPlus's line there; taken: names it can't take; parent: the river a promoted tributary joins; feeder: (name, km2, m of channel) of the
    biggest feeder, for a stem that a pond breaks; own: the water that is not of tributaries with drainages of their own (km2)."""
    nhdplus = None if nhdplus and "," in nhdplus else nhdplus           # ("Platte River, La")
    if rows and rows[0][2] >= WHOLE * min(whole, own or whole):
        low = [r for r in rows if r[0] and r[2] >= LOW * whole]
        free = [r for r in low if r[0] not in taken]
        def longest(name):
            run = defaultdict(float)
            for r in free:
                if key(r[0]) == key(name):
                    run[r[0]] += r[1]
            return max(run, key=run.get)
        def creek(k):
            """The name of row k, or of the creek whose mouth that name's stretch only is."""
            f = free[k]
            more = [[feeder[0], 0.0, feeder[1], feeder[1], False, feeder[2]]] if feeder and feeder[0] not in {*taken, *(r[0] for r in rows)} else []
            for r in free[k + 1:] + more:
                if key(r[0]) == key(f[0]) or SIDE.search(r[0]):
                    continue
                if SIDE.search(f[0]) or r[2] >= WHOLE * whole and r[5] >= 2 * f[5] and (f[4] or r[2] >= SAME * f[3]):
                    return longest(r[0]) if any(r is q for q in free) else r[0]
            return longest(f[0])
        at = next((k for k, r in enumerate(free) if nhdplus and key(r[0]) == key(nhdplus)), None)
        if at is None:
            f = free[0] if free else None
            if f is rows[0] and f[1] < RUN_M and f[5] < f[1] + 1:       # a short piece of a name of its own: nothing says which
                return feeder[0] if feeder and feeder[0] in {r[0] for r in free} else longest(f[0])
            at = next((k for k, r in enumerate(free) if r[1] >= RUN_M or r[4]), None)
        if at is not None:
            return creek(at)
        for name, length, _, top, *_ in low:
            if name == parent and length >= RUN_M and top >= LOW * whole:
                return name
        if len({r[0] for r in free}) == 1:
            return free[0][0]
    elif nhdplus and SIDE.search(nhdplus):
        big = [r[0] for r in rows if r[0] and r[0] not in taken and r[2] >= LOW * whole]
        return big[0] if big else None
    return nhdplus if nhdplus and nhdplus not in taken else None


def nhdplus_names(points, areas, v2):
    """The name of NHDPlus's line at each point (metres), matched by place and drainage (flowlib.match_points; None: no match or no name)."""
    from flowlib import match_points
    com = match_points(points, areas, v2, max_dist=300, lo=0.5, hi=2.0)
    name = v2.drop_duplicates("comid").set_index("comid").gnis_name
    out = [name.get(int(c)) if np.isfinite(c) else None for c in com.values]
    return [n if isinstance(n, str) and n else None for n in out]
