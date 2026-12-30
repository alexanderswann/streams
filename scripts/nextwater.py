"""The next water a reach's creek flows into, for its card ("Flows into North Yuba River"): the first different water down the drawn
lines (06_map.py). A card names the reach's drainage, and for a creek with a drainage of its own that is the creek itself: 23 % of the
named cards said no more than the name (2026-12-29).

  - Down the lines from reach to reach (barriers.network() and joins(), and over the edge two boxes share), past the creek's own name
    and its unnamed pieces, to the first other name. A name that gives way to the creek's own again further down was a piece of line that
    took a neighbour's name: it is passed over.
  - A creek that ends in a named lake flows into the lake; one whose name goes on below the lake doesn't.
  - Never the creek itself, also not by its channel's name ("Big Rock Creek", "Big Rock Wash"), nor a canal or aqueduct that crosses it.
  - Nothing is said where the lines do not tell: where the way ends at the map's edge or at a dead end, or where the creek runs into a
    bigger water that has no name."""
import re
import numpy as np, shapely
import barriers
from waternames import channel_key as key

BUILT = re.compile(r"aqueduct|canal|ditch|diversion|drain\b|conduit|spreading|feeder|lateral|flume|penstock|pipeline", re.I)
EDGE_M = 16.0       # a line cut at the edge two boxes share goes on this near in the next box (a cell and a half of 10 m)
GAP_M = 5000.0      # a creek's name that comes back within this much line is the same creek's (a longer stretch away: another of the name)
BIGGER = 2.0        # an unnamed reach that drains more than this many times the creek above it is another water


def links(s, box):
    """The reach each reach flows into (-1: none). s: the reaches (projected, drawn downstream; area_km2); box: each one's box."""
    down, _, _ = barriers.network(s)
    first, last = shapely.get_point(s.geometry.values, 0), shapely.get_point(s.geometry.values, -1)
    end = np.flatnonzero(down < 0)
    i, j = shapely.STRtree(first).query(last[end], predicate="dwithin", distance=EDGE_M)
    i = end[i]
    ok = np.asarray(box, object)[i] != np.asarray(box, object)[j]
    area = s.area_km2.fillna(0).to_numpy(float)
    for a, b in sorted(zip(i[ok], j[ok]), key=lambda q: -area[q[1]]):
        if down[a] < 0 and not _reaches(down, b, a):
            down[a] = b
    return barriers.joins(s, down)[0]


def _reaches(down, i, target):
    n = 0
    while i >= 0 and n < 100_000:
        if i == target:
            return True
        i, n = down[i], n + 1
    return False


def next_water(names, down, area, length, lake=None):
    """Each reach's next water, or None. names: the reaches' names (None: unnamed); down: links(); area: their drainage (km2), with what
    comes from elsewhere; length (m); lake: the name of the lake a reach lies in ("": one without a name; None: in none)."""
    n = len(names)
    nm = [x if isinstance(x, str) and x and not BUILT.search(x) else None for x in names]
    ky = [key(x) if x else None for x in nm]
    lk = [x if isinstance(x, str) else None for x in (lake if lake is not None else [None] * n)]
    area = np.maximum(np.nan_to_num(np.asarray(area, float)), 0.01)
    down, order, done = np.array(down), barriers.downstream_first(np.asarray(down)), np.zeros(n, bool)
    for i in order:                                 # (a loop is cut where it closes)
        if down[i] >= 0 and not done[down[i]]:
            down[i] = -1
        done[i] = True
    # the dry-land way from each reach to its outlet, and the last reach of its own creek: over at most GAP_M of other or unnamed line
    way, own_end, by_name = np.zeros(n), np.arange(n), [None] * n
    for i in order:
        j = down[i]
        if j < 0:
            by_name[i] = {}
        else:
            way[i] = way[j] + (0.0 if lk[j] is not None else length[j])
            by_name[i] = by_name[j]
        if ky[i]:
            m = by_name[i].get(ky[i])
            if m is not None and way[i] - way[m] - (0.0 if lk[m] is not None else length[m]) <= GAP_M:
                own_end[i] = own_end[m]
            by_name[i] = {**by_name[i], ky[i]: i} if len(by_name[i]) < 400 else {ky[i]: i}
    del by_name
    memo = {}
    def below(e):
        k, prev, other = down[e], e, None
        while k >= 0:
            if lk[k] and not lk[e]:
                return lk[k]
            if nm[k] and ky[k] != ky[e]:
                if area[k] < 0.5 * area[prev] or other is not None and area[k] > BIGGER * other:
                    return None                     # a line that can't hold the creek; or beyond a bigger water without a name
                return nm[k]
            if area[k] > BIGGER * (area[prev] if other is None else other):
                if other is not None:
                    return None
                other = area[k]
            if other is None:
                prev = k
            k = down[k]
        return None
    out = [None] * n
    for i in range(n):
        e = own_end[i]
        if lk[e] and not lk[i]:
            out[i] = lk[e]
            continue
        if e not in memo:
            memo[e] = below(e)
        out[i] = memo[e]
    return out


def card(name, drainage, fork, water):
    """The water to name on a card: None where the card's own name or its drainage says it already."""
    if not water or water in (drainage, fork) or isinstance(name, str) and name.lower().endswith(f" to {water.lower()}"):
        return None
    return water


def lake_names(geoms, in_lake, path):
    """The name of the lake each reach lies in, by its middle point ("": one without a name; None: in none). path: lakes.gpkg."""
    import geopandas as gpd
    in_lake = np.asarray(in_lake, bool)
    out = [("" if w else None) for w in in_lake]
    try:
        lakes = gpd.read_file(path, columns=["name"])
    except Exception:                       # noqa: BLE001 (a map without a lakes file)
        return out
    lakes = lakes.to_crs(geoms.crs)
    at = np.flatnonzero(in_lake)
    i, j = shapely.STRtree(lakes.geometry.values).query(shapely.line_interpolate_point(geoms.values[at], 0.5, normalized=True), predicate="within")
    for a, b in zip(i, j):
        if isinstance(lakes.name.iat[b], str):
            out[at[a]] = lakes.name.iat[b]
    return out


def of_map(s, area, box, lakes):
    """{sid: next water} for a map's reaches s (05_score.py's streams_scored.gpkg, projected). area: their drainage with what comes from
    elsewhere (km2); box: each one's box; lakes: the path of lakes.gpkg."""
    s = s.reset_index(drop=True)
    length = shapely.length(s.geometry.values)
    lake = lake_names(s.geometry, s.in_lake.fillna(False).astype(bool) if "in_lake" in s else np.zeros(len(s), bool), lakes)
    return dict(zip(s.sid, next_water(s.name.tolist(), links(s, box), area, length, lake)))
