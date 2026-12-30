"""One list of a map's wildfires out of several agencies' outlines, and what each fire burned of the land above a creek
(11_context.py; Dec 30, 2026, after an outside audit of the fires).

No agency's list is whole. The interagency history (NIFC) holds 2,555-3,533 perimeters a year for 2016-19, and still in
the southern Appalachians 23 of the 500-acre fires of those years are in neither it nor WFIGS (Rough Ridge, Rock Mountain,
Tellico, Party Rock ...). So the outlines are read in turn (CAL FIRE or NIFC, WFIGS, the Forest Service's final
perimeters, MTBS, BAER) and each fire that the list lacks is added. The rule is the same on every map:

  one fire    two records are one fire when they carry the same incident number (IRWIN's, or the unique fire ID), or have
              the same name and year and lie within NEAR_M, or when in one year each covers SAME of the other. The same
              name alone is not enough: "Creek" 2017 is a fire of 15,619 acres and another of 0.15, 87 km apart, which
              until then were one fire with their acres added up. NEAR_M: on the 14 maps the pieces of one fire lie up to
              0.7 km apart, different fires of one name and year 1.2 km and more
  known       a new outline is also left out where fires of its year already cover SAME of it: a part of a complex; one with
              neither a name nor a number also where fires of the year before or after do
  a fire that grew   an outline from its first days is replaced by a later source's where that one is GROWN times as
              large (Indigo Lane 2022: 119 acres in WFIGS, 2,150 in MTBS)
  acres       measured on the outline (ALBERS, equal-area), never the source's own field: that was empty for 22 fires on
              the ten maps outside California, 36 for one of 1,058 acres, 20,112 for one of 104
  names       clean(); of the names the sources give one fire the one most of them use (WFIGS's outline of the Bedrock
              Fire is called "South Fork"). A number is no name: "Unnamed"

above() counts, down the boxes' D8 directions (03b_stitch.py), the ground each fire burned above every reach, across the
boxes' shared edges, with the severity mapped there; card() says it in the card's one line. The fish score reads none
of this: its burn term is the latest fire at the reach (11_context.py's burn_year, burn_sev), as before."""
import re
from urllib.parse import unquote
import numpy as np, pandas as pd, geopandas as gpd, shapely
from numba import njit

ALBERS = "EPSG:5070"
ACRE = 4046.8564224
NEAR_M = 1000
SAME = 0.5
GROWN = 1.5
MIN_ACRES = 10
UNNAMED = "Unnamed"
# the card: a fire that doesn't reach the creek is named where it burned this much of the land above it; a fire at the
# creek is told by its share of the land above from here on too, below it by its share of the stretch
ABOVE_MIN = 0.05
STRETCH_MIN = 0.05
SEV_MIN = 0.3        # a severity is told where this much of the burned ground has one (as 11_context.py's burn_sev)

# ---- names ----
_KEEP_LOW = {"of", "the", "and", "on", "at", "in", "to", "a"}
_ABBR = {"mtn", "mtns", "rd", "st", "hwy", "mt", "dr", "ln", "ct", "ft", "pk", "nd", "th", "crk", "ck", "spg", "spgs", "blvd",
         "rdg", "br", "tr", "fk", "n", "s", "e", "w", "no", "sw", "nw", "se", "ne", "lk", "pt", "sq", "jr", "sr"}

_CAPS = {"ii", "iii", "iv", "vi", "vii", "viii", "ix", "nw", "sw", "ne", "se", "ohv", "afb", "ic"}      # Canyon II, Beale AFB


def _word(w, end):
    """One word of a name written all in capitals or all in small letters, as a name is written."""
    low = w.lower()
    if not end and low in _KEEP_LOW:
        return low
    if low in _CAPS:
        return low.upper()
    m = re.match(r"^(\d+)(st|nd|rd|th)$", low)
    if m:
        return low
    if re.fullmatch(r"[a-z]{2,3}", low) and not re.search(r"[aeiouy]", low) and low not in _ABBR:
        return w.upper()                                        # letters that spell nothing: OHV, UDC, KNP
    low = re.sub(r"(^|[^a-z'])([a-z])", lambda m_: m_.group(1) + m_.group(2).upper(), low)      # Dick's, East-West
    return re.sub(r"\bMc([bcdfgjklmnpqrtvwyz])", lambda m_: "Mc" + m_.group(1).upper(), low)     # McGee


def _title(s):
    words = s.split(" ")
    caps = s.upper() == s or s.lower() == s
    return " ".join(_word(w, i in (0, len(words) - 1)) if caps or (w.islower() and w not in _KEEP_LOW) else w for i, w in enumerate(words))


def clean(n):
    """A fire's name as the card writes it before the word "fire": web codes read ("%23" is "#"), the word "fire" and
    the year at its end off (the card adds both), so are dispatch codes ("CA-SQF 002565 Fish Creek", "0143 TROUT CREEK",
    "BDU/RANCH", "3-8 DIXON"). "" where no name is left: none given, "Unknown", or a number ("2026017"), unless the source
    itself calls the fire by it ("224 Fire")."""
    if not isinstance(n, str):
        return ""
    s = " ".join(re.sub(r"[\s_]+", " ", unquote(n)).split())
    if re.fullmatch(r"(?i)[1-9]\d{1,3}\s+fire", s):
        return s.split()[0]
    s = re.sub(r"^INC\.?\s*\d+\s*/\s*", "", s, flags=re.I)
    s = re.sub(r"^[A-Z]{2}-[A-Z]{2,4}(?:-\s*|\s+(?=\d))(?:\d{4,}\s+)?", "", s)
    s = re.sub(r"^(?:ASSIST/|[A-Z]{3}/)+(?=[A-Z]{3})", "", s)
    if re.search(r"(?:^|\s)0\d{3}(?=\s|$)", s):                     # Oregon's dispatch: a number and a unit's two letters
        s = re.sub(r"(?:^|\s)0\d{3}(?:\s+[A-Z]{2})?(?=\s|$)|(?<=\S)\s+[A-Z]{2}$", " ", s).strip()
    s = re.sub(r"^\d{1,2}-\d{1,2}\s+(?=[A-Za-z])|(?<=[A-Za-z])\s+\d{1,2}-\d{1,2}$", "", s)
    s = re.sub(r"\s\d{1,2}/\d{1,2}/\d{2,4}\b.*$", "", s)
    while True:
        t = re.sub(r"[\s,;/-]*\b(?:(?:wild)?fire|wf|incident|(?:FY)?(?:19|20)\d\d|final|perimeter)$", "", s, flags=re.I).strip(" -/,;.")
        if t == s or not t:
            break
        s = t
    if not re.search(r"[A-Za-z]", s) or re.fullmatch(
            r"(?i)(un-?named|unknown|un-?identified|none|null|nan|n/?a|no name|test|(?:wild)?fire|incident)(?:\s*#?\d*)", s):
        return ""
    return _title(s)


def key(n):
    """A name to compare by: its letters and digits alone."""
    return re.sub(r"[^a-z0-9]", "", clean(n).lower())


def ids(*vals):
    """The incident numbers among vals: IRWIN's GUID, and the unique fire ID (2016-WYBTF-001823). A placeholder
    (2019-IDIFD-000000, a GUID of zeros) is none."""
    out = set()
    for v in vals:
        v = re.sub(r"[\s{}]", "", str(v)).upper() if isinstance(v, str) else ""
        if re.fullmatch(r"[0-9A-F]{8}(?:-[0-9A-F]{4}){3}-[0-9A-F]{12}", v) and re.search(r"[1-9A-F]", v):
            out.add(v)
        elif re.fullmatch(r"(?:19|20)\d\d-[A-Z0-9]{4,6}-\S+", v) and not re.search(r"-0+$", v):
            out.add(v)
    return frozenset(out)


def acres(geoms, crs):
    """The outlines' acres, measured."""
    return gpd.GeoSeries(geoms, crs=crs).to_crs(ALBERS).area.to_numpy() / ACRE


# ---- the list ----
COLS = ["names", "year", "ids", "size", "src", "geometry"]


def layer(g, names, year, src, id_cols=(), size_cols=()):
    """An agency's layer as records of the list. g: its GeoDataFrame; names: its name columns, the outline's own first;
    year: its year column (a record without one is left out: no age, no fire of ours); size_cols: the acres it gives."""
    if not len(g):
        return gpd.GeoDataFrame({c: pd.Series(dtype=object) for c in COLS[:-1]}, geometry=[], crs=g.crs)
    y = pd.to_numeric(g[year], errors="coerce")
    g, y = g[y.notna().to_numpy()], y[y.notna()]
    geo = g.geometry.buffer(0)
    out = gpd.GeoDataFrame(dict(
        names=[[n for n in t if isinstance(n, str)] for t in zip(*(g[c] for c in names))], year=y.astype(int).to_numpy(),
        ids=[ids(*t) for t in zip(*(g[c] for c in id_cols))] if id_cols else [frozenset()] * len(g),
        size=g[list(size_cols)].apply(pd.to_numeric, errors="coerce").max(axis=1).fillna(0).to_numpy(float) if size_cols else 0.0, src=src),
        geometry=geo.to_numpy(), crs=g.crs)
    return out[~out.geometry.is_empty & out.geometry.notna()].reset_index(drop=True)


def _keys(names):
    return {k for k in map(key, names) if k}


def _pairs(a, b, dist):
    """Index pairs (i of a, j of b) of outlines within dist m of each other."""
    if not len(a) or not len(b):
        return np.empty(0, int), np.empty(0, int)
    return shapely.STRtree(b.geometry.values).query(a.geometry.values, predicate="dwithin", distance=dist)


def _one(ka, kb, ya, yb, ia, ib, ga, gb):
    """Are two records within NEAR_M of each other one fire (module docstring)?"""
    if ia & ib and abs(ya - yb) <= 1:
        return True
    if ya != yb:
        return False
    if ka & kb:
        return True
    big = max(shapely.area(ga), shapely.area(gb))
    if min(shapely.area(ga), shapely.area(gb)) < SAME * big:
        return False
    return shapely.area(shapely.intersection(ga, gb)) >= SAME * big


def whole(rec):
    """One row for each fire of one layer (module docstring, "one fire"): its records' outlines joined, all their names."""
    n = len(rec)
    if n < 2:
        return rec
    root = np.arange(n)

    def find(i):
        while root[i] != i:
            root[i] = root[root[i]]
            i = root[i]
        return i

    def tie(i, j):
        i, j = find(i), find(j)
        root[max(i, j)] = min(i, j)
    K, Y, I, G = [_keys(x) for x in rec.names], rec.year.to_numpy(), list(rec.ids), rec.geometry.values
    at = {}                                  # one incident number: one fire however far its pieces lie apart (a complex)
    for i in range(n):
        for v in I[i]:
            for j in at.setdefault(v, []):
                if abs(Y[i] - Y[j]) <= 1:
                    tie(i, j)
            at[v].append(i)
    for i, j in zip(*_pairs(rec, rec, NEAR_M)):
        if i < j and find(i) != find(j) and _one(K[i], K[j], Y[i], Y[j], I[i], I[j], G[i], G[j]):
            tie(i, j)
    r = np.array([find(i) for i in range(n)])
    if len(set(r)) == n:
        return rec
    rows = []
    for k in sorted(set(r)):
        m = np.flatnonzero(r == k)
        rows.append(dict(names=[x for i in m for x in rec.names.iloc[i]], year=int(Y[k]), ids=frozenset().union(*(I[i] for i in m)),
                         size=float(rec["size"].iloc[m].max()), src=rec.src.iloc[k], geometry=G[k] if len(m) == 1 else shapely.union_all(G[m])))
    return gpd.GeoDataFrame(rows, geometry="geometry", crs=rec.crs)


def join(fires, rec, min_acres=MIN_ACRES):
    """The list with the fires of one more layer that it lacks (module docstring): (the list, how many were added, how
    many of its outlines grew). A layer's fires under min_acres are left out, by their outline and by the acres the layer gives
    (Little Granite 2021: an outline of 5 acres, 22 reported)."""
    rec = whole(rec)
    if len(rec):
        rec = rec[np.maximum(acres(rec.geometry, rec.crs), rec["size"].to_numpy(float)) >= min_acres].reset_index(drop=True)
    if not len(fires):
        return rec, len(rec), 0
    fires = fires.reset_index(drop=True).copy()
    K, Y, I, G = [_keys(x) for x in fires.names], fires.year.to_numpy(), list(fires.ids), fires.geometry.values.copy()
    names, src = list(fires.names), list(fires.src)
    near = {}
    for i, j in zip(*_pairs(rec, fires, NEAR_M)):
        near.setdefault(int(i), []).append(int(j))
    by_id = {}
    for j, v in enumerate(I):
        for q in v:
            by_id.setdefault(q, set()).add(j)
    add, grew = [], 0
    for i, r in enumerate(rec.itertuples()):
        k = _keys(r.names)
        far = {j for q in r.ids for j in by_id.get(q, ()) if abs(Y[j] - r.year) <= 1}
        same = sorted(far | {j for j in near.get(i, ()) if _one(k, K[j], r.year, Y[j], r.ids, I[j], r.geometry, G[j])})
        if same:
            j = max(same, key=lambda q: shapely.area(G[q]))
            names[j] = names[j] + list(r.names)
            if shapely.area(r.geometry) > GROWN * shapely.area(G[j]) and shapely.area(r.geometry) > GROWN * shapely.area(
                    shapely.union_all(G[same])):
                G[j], src[j] = shapely.union(r.geometry, G[j]), r.src
                grew += 1
            continue
        # (an outline with neither a name nor a number: the year before's and after's too. The Thomas Fire of December 2017 has
        # an "Unknown" of 2018, 359 acres, inside it)
        there = [G[j] for j in near.get(i, ()) if Y[j] == r.year or not k and not r.ids and abs(Y[j] - r.year) == 1]
        if there and shapely.area(shapely.intersection(shapely.union_all(there), r.geometry)) >= SAME * shapely.area(r.geometry):
            continue
        add.append(i)
    fires = gpd.GeoDataFrame(dict(names=names, year=Y, ids=I, size=fires["size"].to_numpy(float), src=src), geometry=G, crs=fires.crs)
    if add:
        fires = gpd.GeoDataFrame(pd.concat([fires, rec.iloc[add][COLS]], ignore_index=True), crs=fires.crs)
    return fires, len(add), grew


def _settled(names):
    """Of the names the sources give one fire, the one to go by, as its source writes it: the name most of them use; between
    equals one without a digit ("Dragon Brook", not "Smoke check 95"), then the first. None where none is a name."""
    got = {}
    for i, n in enumerate(names):
        k = key(n)
        if k:
            got.setdefault(k, [0, i, n])[0] += 1
    return min(got.values(), key=lambda v: (-v[0], bool(re.search(r"\d", clean(v[2]))), v[1]))[2] if got else None


def name_of(names):
    n = _settled(names)
    return clean(n) if n else UNNAMED


def finish(fires):
    """The list as context/fires.gpkg holds it: fid, fire (its name), year, acres (measured), src, geometry. Fires that
    turn out to have one name, year and place once the names are settled are one."""
    if not len(fires):
        return gpd.GeoDataFrame({"fid": pd.Series(dtype=int), "fire": pd.Series(dtype=str), "year": pd.Series(dtype=int),
                                 "acres": pd.Series(dtype=float), "src": pd.Series(dtype=str)}, geometry=[], crs=fires.crs)
    one = whole(fires.assign(names=[[n] if n else [] for n in map(_settled, fires.names)]))
    out = gpd.GeoDataFrame(dict(fire=[name_of(x) for x in one.names], year=one.year.astype(int).to_numpy(),
                                acres=np.round(acres(one.geometry, one.crs), 1), src=one.src.to_numpy()),
                           geometry=one.geometry.values, crs=one.crs)
    out = out.iloc[np.lexsort((out.geometry.bounds.minx, out.acres, out.fire, out.year))].reset_index(drop=True)
    out.insert(0, "fid", np.arange(1, len(out) + 1))
    return out


# ---- what each fire burned of the land above a reach ----
def _exits(fd, T):
    """The cells on the box's edge whose way leads out of it, and the centre of the cell each leads to."""
    from crossbox import D8
    H, W = fd.shape
    rim = np.zeros(fd.shape, bool)
    rim[0], rim[-1], rim[:, 0], rim[:, -1] = True, True, True, True
    r, c = np.nonzero(rim & (fd > 0))
    dr, dc = np.zeros(256, np.int64), np.zeros(256, np.int64)
    for k, (i, j) in D8.items():
        dr[k], dc[k] = i, j
    tr, tc = r + dr[fd[r, c]], c + dc[fd[r, c]]
    out = (tr < 0) | (tr >= H) | (tc < 0) | (tc >= W)
    x, y = T * (tc[out] + 0.5, tr[out] + 0.5)
    return r[out] * W + c[out], np.asarray(x, float), np.asarray(y, float)


def _cells(T, H, W, x, y):
    """The flat cell of each x, y in a box's grid, -1 outside it."""
    c, r = ~T * (np.asarray(x, float), np.asarray(y, float))
    r, c = np.floor(r).astype(np.int64), np.floor(c).astype(np.int64)
    return np.where((r >= 0) & (r < H) & (c >= 0) & (c < W), r * W + c, -1)


def _burned(fire, year, sev, lab, n, T, H, W, km2):
    """One fire in one box: a row for each of its n labels, [km2 burned, severity x km2, km2 by each severity source], from
    the cells inside the outline; None where it has none there."""
    from rasterio import features
    x0, y0, x1, y1 = fire.bounds
    (c0, r0), (c1, r1) = ~T * (x0, y1), ~T * (x1, y0)
    r0, c0, r1, c1 = max(int(r0) - 1, 0), max(int(c0) - 1, 0), min(int(r1) + 2, H), min(int(c1) + 2, W)
    if r1 <= r0 or c1 <= c0:
        return None
    t = T * T.translation(c0, r0)

    def inside(shapes):
        return features.rasterize(((g, 1) for g in shapes), out_shape=(r1 - r0, c1 - c0), transform=t, fill=0, dtype="uint8") == 1
    L = lab.reshape(H, W)[r0:r1, c0:c1]
    m = inside([fire]) & (L >= 0)
    if not m.any():
        return None
    row = np.zeros((n, 2 + len(sev)))
    row[:, 0] = np.bincount(L[m], minlength=n) * km2
    val, who = np.zeros(L.shape, np.float32), np.full(L.shape, -1, np.int8)
    for s in range(len(sev) - 1, -1, -1):                       # the preferred source last, over the others
        q = sev[s][1]
        q = q[(q.year == year).to_numpy()] if len(q) else q
        q = q[q.intersects(fire).to_numpy()] if len(q) else q
        for v, e in (q.groupby("sev") if len(q) else ()):
            k = inside(e.geometry)
            val[k], who[k] = v, s
    has = m & (who >= 0)
    if has.any():
        row[:, 1] = np.bincount(L[has], weights=val[has], minlength=n) * km2
        for s in range(len(sev)):
            row[:, 2 + s] = np.bincount(L[m & (who == s)], minlength=n) * km2
    return row


ABOVE_COLS = ["region", "i", "fid", "km2", "share", "sev_n", "sev", "sev_src"]


def above(points, fires, sev, regions, grid, km2_full=None):
    """What each fire burned of the land above each point: (a table region, i (the point's number), fid, km2 (burned), share
    (of the point's whole drainage), sev_n (the share of the burned ground whose severity is mapped), sev (its mean, 0-1),
    sev_src; {region: the km2 the grids gather at each point}). points: {region: (n, 2) x, y}; sev: [(source, polygons
    with year, sev)] in order of preference; grid(region): (flow directions, transform); km2_full: {region: each point's
    whole drainage, km2}, which counts where it is larger than what the grids gather (water from outside the map, or from
    above a dam): the share is then a floor.

    Every cell goes to the first point down its way, or to the cell its water leaves the box by; a fire's cells are
    counted there, and the counts handed on from point to point and from box to box."""
    from crossbox import D8
    from patchshare import _next
    fires = fires[~fires.geometry.is_empty].reset_index(drop=True)
    regions, S = list(regions), len(sev)
    out_at = {}
    for r in regions:
        fd, T = grid(r)
        out_at[r] = _exits(np.where(np.isin(fd, list(D8)), fd, 0).astype(np.uint8), T)
    n0, node, links, burned, own = 0, {}, [], {}, []
    for r in regions:
        fd, T = grid(r)
        fd = np.where(np.isin(fd, list(D8)), fd, 0).astype(np.uint8)
        (H, W), km2 = fd.shape, abs(T.a * T.e) / 1e6
        pts = np.asarray(points.get(r, np.empty((0, 2))), float).reshape(-1, 2)
        pc = _cells(T, H, W, pts[:, 0], pts[:, 1])
        cells = np.unique(np.concatenate([pc[pc >= 0], out_at[r][0]]))
        n = len(cells)
        nxt = _next(fd)
        del fd
        lab = np.full(H * W, -1, np.int32)
        lab[cells] = np.arange(n, dtype=np.int32)
        _drain(nxt, lab)
        below = nxt[cells]
        k = np.flatnonzero((below != cells) & (lab[below] >= 0))
        links.append(np.c_[n0 + k, n0 + lab[below[k]]])
        del nxt
        node[r] = dict(n0=n0, pt=np.where(pc >= 0, n0 + np.searchsorted(cells, np.maximum(pc, 0)), -1),
                       ex=n0 + np.searchsorted(cells, out_at[r][0]))
        node[r]["into"] = {}
        for o in regions:                                       # the water the other boxes hand to this one
            if o != r and len(out_at[o][0]):
                c = _cells(T, H, W, *out_at[o][1:])
                node[r]["into"][o] = np.where(c >= 0, lab[np.maximum(c, 0)], -1)
        own.append(np.bincount(lab[lab >= 0], minlength=n) * km2)
        box = shapely.box(T.c, T.f + H * T.e, T.c + W * T.a, T.f)
        for f in np.flatnonzero(fires.geometry.intersects(box).to_numpy()):
            row = _burned(fires.geometry.values[f], fires.year[f], sev, lab, n, T, H, W, km2)
            if row is not None:
                z = np.flatnonzero(row[:, 0])
                burned.setdefault(int(f), []).append((n0 + z, row[z]))
        del lab
        n0 += n
    for r in regions:
        for o, to in node[r]["into"].items():
            w = np.flatnonzero(to >= 0)
            links.append(np.c_[node[o]["ex"][w], node[r]["n0"] + to[w]])
    links = np.unique(np.vstack(links), axis=0).astype(np.int64) if links else np.empty((0, 2), np.int64)
    order, ptr, kids = _order(links, n0)
    tot = np.concatenate(own) if own else np.zeros(0)
    _pour(tot, order, ptr, kids)
    gathered = {r: np.where(node[r]["pt"] >= 0, tot[np.maximum(node[r]["pt"], 0)] if n0 else np.nan, np.nan) for r in regions}
    out = []
    for f, parts in sorted(burned.items()):
        x = np.zeros((2 + S, n0))
        for at, row in parts:
            x[:, at] += row.T
        for c in range(2 + S):
            _pour(x[c], order, ptr, kids)
        for r in regions:
            i = np.flatnonzero(node[r]["pt"] >= 0)
            i = i[x[0][node[r]["pt"][i]] > 0]
            if not len(i):
                continue
            v = x[:, node[r]["pt"][i]]
            full = gathered[r][i]
            if km2_full is not None and r in km2_full:
                full = np.fmax(full, np.asarray(km2_full[r], float)[i])
            seen = v[2:].sum(0) if S else np.zeros(len(i))
            out.append(pd.DataFrame(dict(
                region=r, i=i, fid=fires.fid[f], km2=v[0], share=np.minimum(v[0] / full, 1.0), sev_n=np.minimum(seen / v[0], 1.0),
                sev=np.where(seen > 0, v[1] / np.where(seen > 0, seen, 1.0), np.nan),
                sev_src=[sev[j][0] if q > 0 else None for j, q in zip(v[2:].argmax(0), seen)] if S else None)))
    return (pd.concat(out, ignore_index=True)[ABOVE_COLS] if out else pd.DataFrame(columns=ABOVE_COLS)), gathered


# ---- the card ----
CARD = ["fire_fid", "fire_name", "fire_year", "fire_above", "fire_here", "fire_sev", "fire_sev_src"]


def pick(ab, here, fires, key="sid"):
    """The fire each reach's card names: the one that burned most of the land above it, where that is ABOVE_MIN or more;
    else, of the fires that touch the reach, the one that burned most of the stretch. Between equals (to 1 %) the later
    one. ab: key, fid, share, sev_n, sev, sev_src (above()); here: key, fid, here (the share of the reach's line inside
    the outline, 0 where the fire only comes within the reach's 30 m). A table key + CARD, a row for each reach with a
    fire to name."""
    t = ab.merge(here, on=[key, "fid"], how="outer") if len(ab) or len(here) else pd.DataFrame(columns=[key, "fid"])
    for c in ("share", "here", "sev_n", "sev"):
        t[c] = pd.to_numeric(t[c], errors="coerce") if c in t else np.nan
    if "sev_src" not in t:
        t["sev_src"] = None
    big = t.share.fillna(0) >= ABOVE_MIN
    t = t[big | t.here.notna()].assign(_b=big, _y=t.fid.map(fires.set_index("fid").year))
    t["_s"] = np.where(t._b, t.share.fillna(0).round(2), t.here.fillna(0).round(2))
    t = t.sort_values([key, "_b", "_s", "_y", "fid"], ascending=[True, False, False, False, True], kind="mergesort").drop_duplicates(key)
    known = (t.sev_n.fillna(0) >= SEV_MIN).to_numpy()
    f = fires.set_index("fid")
    return pd.DataFrame({key: t[key].to_numpy(), "fire_fid": t.fid.astype(int).to_numpy(), "fire_name": t.fid.map(f.fire).to_numpy(),
                         "fire_year": t._y.astype(int).to_numpy(), "fire_above": t.share.round(4).to_numpy(), "fire_here": t.here.round(3).to_numpy(),
                         "fire_sev": np.where(known, t.sev.round(2), np.nan), "fire_sev_src": np.where(known, t.sev_src, None)})


def severity_words(v):
    """Burn severity, 0-1, as the card says it."""
    if v is None or not v == v:
        return "severity not known"
    return ("mostly at high severity" if v >= 0.85 else "at moderate to high severity" if v >= 0.6
            else "at low to moderate severity" if v >= 0.3 else "at very low severity")


def _part(x, what):
    return f"all {what}" if x >= 0.995 else f"{max(round(100 * x), 1)}% of {what}"


def words(name, year, share, here, sev):
    """"Riverside fire 2020 burned 47% of the land above, at moderate to high severity"."""
    x = lambda v: 0.0 if v is None or not v == v else float(v)
    how = ("burned " + _part(x(share), "the land above") if x(share) >= ABOVE_MIN
           else "burned " + _part(x(here), "this stretch") if x(here) >= STRETCH_MIN else "burned beside this stretch")
    return f"{name} fire {int(year)} {how}, {severity_words(sev)}"


def line(r, factor=None):
    """The card's fire line for one reach (r: its CARD, burn_fire, burn_year, burn_fid, burn_sev columns), "" where it has
    none. Where another fire than the one named lowers the fish score (factor: the burn term, under 1) the line says so:
    the score reads the latest fire at the reach."""
    g = lambda c: getattr(r, c, None)
    has = lambda v: v is not None and v == v
    if not has(g("fire_year")):
        if not has(g("burn_year")):
            return ""
        return f"{g('burn_fire')} fire {int(g('burn_year'))}" + (       # tables from before Dec 30, 2026: the latest fire at the reach
            f", {severity_words(g('burn_sev'))}" if has(g("burn_sev")) else "")
    same = has(g("burn_fid")) and int(g("burn_fid")) == int(g("fire_fid"))
    sev = g("fire_sev") if has(g("fire_sev")) else g("burn_sev") if same else None
    t = words(g("fire_name"), g("fire_year"), g("fire_above"), g("fire_here"), sev)
    if not same and has(g("burn_sev")) and has(factor) and factor < 1:
        t += f" · the score counts the {g('burn_fire')} fire {int(g('burn_year'))} at this stretch"
    return t


@njit(cache=True)
def _drain(nxt, lab):
    """Every cell's label: its own, or that of the first labelled cell down its way; -1 where there is none, -2 seen."""
    n = nxt.size
    stack = np.empty(n, np.int64)
    for i in range(n):
        if lab[i] != -1:
            continue
        top, j = 0, i
        while lab[j] == -1:
            lab[j] = -3
            stack[top] = j
            top += 1
            if nxt[j] == j:
                break
            j = nxt[j]
        v = lab[j] if lab[j] != -3 else -2
        while top > 0:
            top -= 1
            lab[stack[top]] = v


@njit(cache=True)
def _order(edges, n):
    """(the nodes, each after all that drain into it; the start of each node's children in kids; kids)."""
    ptr = np.zeros(n + 1, np.int64)
    ind = np.zeros(n, np.int64)
    for a in range(edges.shape[0]):
        ptr[edges[a, 0] + 1] += 1
        ind[edges[a, 1]] += 1
    for i in range(n):
        ptr[i + 1] += ptr[i]
    kids = np.empty(edges.shape[0], np.int64)
    fill = ptr[:-1].copy()
    for a in range(edges.shape[0]):
        kids[fill[edges[a, 0]]] = edges[a, 1]
        fill[edges[a, 0]] += 1
    order = np.empty(n, np.int64)
    m = 0
    for i in range(n):
        if ind[i] == 0:
            order[m] = i
            m += 1
    k = 0
    while k < m:
        i = order[k]
        k += 1
        for q in range(ptr[i], ptr[i + 1]):
            j = kids[q]
            ind[j] -= 1
            if ind[j] == 0:
                order[m] = j
                m += 1
    return order[:m], ptr, kids                # (a node on a loop between two boxes' overlapping edges hands nothing on)


@njit(cache=True)
def _pour(x, order, ptr, kids):
    for k in range(order.size):
        i = order[k]
        for q in range(ptr[i], ptr[i + 1]):
            x[kids[q]] += x[i]
