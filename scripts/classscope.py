"""Whose class is it: a state's class or list speaks for the creek it is for, never for a creek that only meets it.

11_context.py reads the designated trout waters within 30 m of a reach, so at a mouth a side creek touched the line of the river it
joins and read the river's class: the x1.2 of trout water, brook trout's size, the card's words. Of 28 random creeks an outside check
found 6 with a neighbour's class (2026-12-29). speaks() keeps a class on a reach where

  name     it names the reach's own creek (waternames.same_water), however short the piece (the user, November 2026), or
  line     its line runs along the reach: ALONG_M or more of the creek, and it is no other reach's line there. The list draws the creek
           itself then, under whatever name ("Badger Creel", "Kettle Creek And All Tributaries", "South Fork Badger Creek"), or
  words    the list speaks for side creeks in its own words (data/class_scope.csv, with the words and where they stand), or the row's
           own text does (Virginia DEQ: "upstream including all named and unnamed tributaries"), and the reach flows into the creek of
           the class; or the class is drawn as an area (CDFW's "Piru Creek, including tributaries") and the reach lies inside it.

A scrap is not the creek's: a class of another name along less than SCRAP_M of a creek, and less than SCRAP of it, where the list's line has only its last
piece over the bigger water it flows into, or crosses the creek (scraps(); 2026-12-30: Pheasanty Run's wild rainbow trout on 130 ft of the
Cowpasture River, Back Creek's class on 270 ft of the James). A reach cut short at the mouth passed the rule of the line, which asks for half of the reach.

fill() then closes the gaps: a piece whose own creek has a class above it and below it has it too, where the list's line runs on from the
one to the other and only lies off ours between them (the braided Snake and Teton rivers, a bend cut on Piute Creek). Where the list's
line stops and starts again, as at a rule's two sections, the piece between has none.

An area (a catchment, a patch) is read as before: patch_own in 11_context.py. How the lines lie, measured on the 14 maps: a class of
another name touches a creek along 50 to 150 m at its mouth, or runs along all of it; between the two, another reach runs beside the
stretch along more than 0.9 of it (the river's own) or less than 0.3 (the creek's own line, which starts or ends on the reach)."""
import functools, os, re
import numpy as np, pandas as pd, shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
import statestreams
from waternames import one_creek, same_water

ALONG_M = 150           # of a creek its class's line must run along: more than the width of one crossing or joining it
OWN_SHARE = 0.5         # of a reach's own line, for a class to be its own by the line alone ...
STRETCH_M = 300         # ... or a stretch this long, where the class starts or ends on a longer reach
BESIDE = 0.5            # of the stretch where a class runs along a reach: another reach this much of it beside, and the line is that one's
BESIDE_M = 75.0         # ... lying this near (both within 30 m of a line drawn 25 m wide, one on each side)
WIDE_M = 500.0          # a polygon wider than this is an area (a watershed), not creeks drawn 25 m to each side with a lake among them
NEAR_M = 1000           # past a gap the list's line must run on this near our own (500 m did for 31 of 43 gaps; the Teton took 750, the Snake 1,000)
SCRAP_M, SCRAP = 400.0, 0.25    # a class of another name along less than a quarter mile of a creek, and less than a quarter of the creek, may be a scrap
DRAWN_M = 25.0          # a list's line is drawn this wide to each side
SEE_M = 2000.0          # how far round a scrap the list's line is followed, to see which way it goes
TOUCH_M = 5             # two parts of a list's line this near are one line
MEET_M = 15.0           # a reach's end lies this near the start of the reach it flows into
NO_TROUT = r"^No trout present"       # a class by which the state says that a creek holds none (Wyoming's "clear")
TABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "class_scope.csv")
_SIDE_WORDS = re.compile(r"(?i)\b(?:including|and)(?: all| any)?(?: of)?(?: the| its)?(?: named and unnamed)? tributaries\b|\bwatershed\b|\bdrainage\b")


def tells(text):
    """Whether a row's own words (Designation_Boundary) say that its class holds on the side creeks too: "Piru Creek, including
    tributaries, upstream of Pyramid Lake", "upstream including all named and unnamed tributaries"."""
    return isinstance(text, str) and bool(_SIDE_WORDS.search(text))


@functools.lru_cache(None)
def table():
    """data/class_scope.csv: a list (match: its designations' words), whether it speaks for the side creeks (yes or no), its own words
    on it, where they stand and when they were read."""
    t = pd.read_csv(TABLE, dtype=str).fillna("")
    return [(re.compile(r.match), r.side_creeks.strip() == "yes") for r in t.itertuples()]


@functools.lru_cache(None)
def side_creeks(designation):
    """Whether a designation's list speaks for the side creeks of the waters it names; None where the table has no row for it."""
    return next((yes for rx, yes in table() if rx.search(str(designation))), None)


def unsaid(designations):
    """The lists of these designations that the table has no row for: a new source's words on side creeks are still to be read."""
    return sorted({str(d).split(":")[0] for d in designations if side_creeks(d) is None})


def names_it(a, b):
    """Whether a class's name is the reach's own creek: same_water, or the very same words ("Canyon Creek", whose words all say what
    kind of water it is)."""
    if not (isinstance(a, str) and isinstance(b, str) and a.strip() and b.strip()):
        return False
    return same_water(a, b) or a.strip().lower() == b.strip().lower()


_NOT_IT = re.compile(r"(?i)\b(?:fork|branch|prong|arm|tributar(?:y|ies)|trib|unt)\b(?! of )|-\d+T$")
_AND_SIDE = re.compile(r"(?i)^\W*(?:&|and\b)(?: all| its)?(?: named| unnamed)* tributaries\W*$")


def its_own(a, b):
    """Whether a class's name b is the creek a's, or that of a part of it, or its and its side creeks': "Little River Upper 2", "Cascades
    Creek & Tributaries", "Nantahala River Arm of Fontana Lake". Not "Little River Tributaries" nor "Murphy Creek, North Fork"."""
    if names_it(a, b):
        return True
    if not (isinstance(a, str) and isinstance(b, str) and a.strip()) or not re.match(re.escape(a.strip()) + r"\b", b.strip(), re.I):
        return False
    rest = b.strip()[len(a.strip()):]
    return bool(_AND_SIDE.search(rest)) or not _NOT_IT.search(rest)


def flows_into(s):
    """The row of the reach each reach of s (lines drawn downstream) flows into: the one that starts at its end, the biggest of them,
    else (a small creek drawn onto a river's line between its forks) the biggest whose line passes there; -1 where none does."""
    g = s.geometry.values
    lines = np.array([max(x.geoms, key=lambda y: y.length) if x.geom_type.startswith("Multi") else x for x in g], dtype=object)
    start, end = shapely.get_coordinates(shapely.get_point(lines, 0)), shapely.get_coordinates(shapely.get_point(lines, -1))
    size = s["area_km2"].to_numpy(float) if "area_km2" in s else np.zeros(len(s))
    out = np.full(len(s), -1)
    for i, near in enumerate(cKDTree(start).query_ball_point(end, MEET_M)):
        near = [k for k in near if k != i and size[k] >= size[i] - 1e-6]
        if near:
            out[i] = max(near, key=lambda k: size[k])
    left = np.flatnonzero(out < 0)
    a, b = shapely.STRtree(lines).query(shapely.points(end[left]), predicate="dwithin", distance=MEET_M)
    for i, k in zip(left[a], b):
        # (not one that ends there too: another creek of the same mouth)
        if k != i and size[k] >= size[i] - 1e-6 and np.hypot(*(end[k] - end[i])) > MEET_M and (out[i] < 0 or size[k] > size[out[i]]):
            out[i] = k
    return out


def creeks(s, line):
    """The creek each of the lines (a link, whole: creek_lines in 11_context.py) is a piece of, itself and those of its own name it
    flows into or that flow into it ("Big Run" is many creeks: only pieces that meet are one), and the line each flows into (-1: none).
    line: the reaches' lines, as numbers from 0."""
    up = list(range(line.max() + 1))
    def root(x):
        while up[x] != x:
            x = up[x]
        return x
    nm, into = s["name"].to_numpy(object) if "name" in s else np.full(len(s), None), np.full(len(up), -1)
    for i, k in enumerate(flows_into(s)):
        if k >= 0 and line[k] != line[i]:
            into[line[i]] = line[k]
            if names_it(nm[i], nm[k]):
                up[root(line[i])] = root(line[k])
    return np.array([root(x) for x in range(len(up))]), into


def between(a, has, creek, into, ups):
    """The pieces of its own creek right above and right below line a that have the class (has: the lines with it), with those from the
    one to the other: [(the piece above, all the lines from it to the one below)]; [] where the creek has it on one side only."""
    path, k = [a], into[a]
    while k >= 0 and creek[k] == creek[a] and k not in path:
        path.append(k)
        if k in has:
            break
        k = into[k]
    else:
        return []
    out, todo = [], [(u, [u] + path) for u in ups.get(a, ()) if creek[u] == creek[a] and u not in path]
    while todo:
        u, way = todo.pop()
        if u in has:
            out.append((u, way))
        else:
            todo += [(x, [x] + way) for x in ups.get(u, ()) if creek[x] == creek[a] and x not in way]
    return out


def runs_on(shapes, g, way, buf):
    """Whether a list's line (shapes: drawn 25 m to each side) runs on, in one piece and never further than NEAR_M from ours, from the
    first of the lines `way` to the last."""
    ours = shapely.union_all(g[way])        # (with the two it lies between: the list's line is often off ours there too)
    x0, y0, x1, y1 = ours.bounds            # (cut to the box round it first: a list's river comes whole, 80,000 points of it)
    shapes = np.asarray(shapes, dtype=object)
    shapes = shapes[shapely.intersects(shapes, shapely.box(x0 - NEAR_M, y0 - NEAR_M, x1 + NEAR_M, y1 + NEAR_M))]
    shapes = shapely.make_valid(shapely.clip_by_rect(shapes, x0 - NEAR_M, y0 - NEAR_M, x1 + NEAR_M, y1 + NEAR_M))
    parts = shapely.get_parts(shapely.intersection(shapes, ours.buffer(NEAR_M)))
    parts = parts[~shapely.is_empty(parts)]
    if not len(parts):
        return False
    x, y = shapely.STRtree(parts).query(parts, predicate="dwithin", distance=TOUCH_M)
    one = connected_components(coo_matrix((np.ones(len(x)), (x, y)), shape=(len(parts),) * 2), directed=False)[1]
    ends = [set(one[shapely.dwithin(parts, g[k], buf)]) for k in (way[0], way[-1])]
    return bool(ends[0] & ends[1])


def speaks(t, gdf, key, buf, waters, line, listed=None):
    """Which rows of t (attrs' designated waters per reach: key, index_right into waters, Designation, Name) speak for their reach, by
    the module's rules, as a boolean array. line: the reaches' links (creek_lines): a link cut at a lake's shore is measured whole, as
    attrs reads it. listed: the creeks a state's schedule gives another class (list: the designation's words, Name, geometry), which a
    rule for side creeks "not listed" does not reach."""
    n = len(t)
    if not n:
        return np.ones(0, bool)
    ids, uniq = pd.factorize(line)
    at = ids[t[key].map({k: i for i, k in enumerate(gdf[key])}).to_numpy(int)]
    names = gdf["name"].to_numpy(object) if "name" in gdf else np.full(len(gdf), None)
    col = lambda c: t[c].fillna(False).astype(bool).to_numpy() if c in t else np.zeros(n, bool)
    des, nam, j = t.Designation.astype(str).to_numpy(object), t.Name.fillna("").astype(str).to_numpy(object), t.index_right.to_numpy()
    free = col("broad") | col("_sal")
    # (a name that only a state's lines give the reach is held to the letter: one_creek)
    given = dict(zip(gdf[key], statestreams.given(gdf)))
    keep = free | col("_line_own") | np.array([names_it(a, w) and (not given[k] or a.strip().lower() == w.strip().lower() or one_creek(a, w))
                                               for k, a, w in zip(t[key], t[key].map(dict(zip(gdf[key], names))), nam)], bool)
    if keep.all():
        return keep
    creek, into = creeks(gdf, ids)
    pieces = pd.Series(range(len(gdf))).groupby(ids).agg(list)
    g = np.array([gdf.geometry.values[k[0]] if len(k) == 1 else shapely.union_all(gdf.geometry.values[k]) for k in pieces], dtype=object)
    called = [next((names[i] for i in k if isinstance(names[i], str)), None) for k in pieces]
    # each class (a list's designation and the name on it) on each line once, however many pieces its own line comes in
    c = pd.DataFrame(dict(at=at, des=des, nam=nam, j=j, keep=keep))[~free].groupby(["at", "des", "nam"], sort=False).agg(
        js=("j", lambda v: tuple(dict.fromkeys(v))), keep=("keep", "any")).reset_index()
    # (each class cut out round the line first: a list's river comes whole, 80,000 points of it)
    geom, ln = waters.geometry, g[c["at"].to_numpy()]
    size = pd.DataFrame(dict(area=shapely.area(geom.values), length=shapely.length(geom.values)), index=geom.index)
    wide = np.array([size.area.loc[list(k)].sum() > WIDE_M * size.length.loc[list(k)].sum() / 2 for k in c.js], bool)
    drawn = np.array([shapely.union_all(shapely.make_valid(shapely.clip_by_rect(geom.loc[list(k)].values, x0 - 3 * buf, y0 - 3 * buf, x1 + 3 * buf, y1 + 3 * buf)))
                      for k, (x0, y0, x1, y1) in zip(c.js, shapely.bounds(ln))], dtype=object)
    seg = shapely.intersection(ln, shapely.buffer(drawn, buf))
    c["on"], c["share"] = shapely.length(seg), shapely.length(seg) / np.maximum(shapely.length(ln), 1e-9)
    c["within"] = shapely.length(shapely.intersection(ln, drawn))           # inside the class's own line as drawn (25 m of it)
    c["creek"] = creek[c["at"].to_numpy()]
    c["run"] = c.groupby(["creek", "des", "nam"]).on.transform("sum")
    # inside an area drawn as one (a watershed "including tributaries", a lake), not beside its edge
    text = waters["Designation_Boundary"] if "Designation_Boundary" in waters else pd.Series(None, index=waters.index, dtype=object)
    side = np.array([any(tells(text.loc[x]) for x in k) for k in c.js], bool)
    half = (c.share >= OWN_SHARE - 1e-9).to_numpy()
    sure = c.keep.to_numpy() | (wide & (c.within >= OWN_SHARE * shapely.length(ln)).to_numpy())
    # by its line: along ALONG_M of the creek, and half of the reach or a stretch that long; not where another creek's reach runs beside
    may = ~sure & ~wide & (c.run >= ALONG_M).to_numpy() & (half | (c.on >= STRETCH_M).to_numpy())
    sure |= may & half & (c.within >= c.on / 2).to_numpy()
    by = c[sure].groupby(["des", "nam"])["at"].agg(list).to_dict()
    for i in np.flatnonzero(may & ~sure):
        there = [k for k in by.get((c.des[i], c.nam[i]), ()) if creek[k] != c.creek[i] and shapely.distance(g[k], seg[i]) < BESIDE_M]
        beside = shapely.length(shapely.intersection(seg[i], shapely.buffer(shapely.union_all(g[there]), BESIDE_M))) / c.on[i] if there else 0.0
        sure[i] = beside < BESIDE
    km2 = np.array([gdf.area_km2.to_numpy(float)[k].max() for k in pieces]) if "area_km2" in gdf else np.zeros(len(g))
    last = (into >= 0) & (creek[into] == creek) & (km2[into] >= SIDE_X * km2)     # (a side creek's last piece under the river's name: its list is its own)
    sure &= ~scraps(c, sure & ~last[c["at"].to_numpy()], wide, side, creek, into, called, g, seg, geom)
    # by its list's words: a side creek that flows into the creek of the class
    has = set(zip(c["at"][sure], c.des[sure], c.nam[sure]))
    for i in np.flatnonzero(~sure & ~wide):
        a, d = c["at"][i], c.des[i]
        sure[i] = bool(side[i] or side_creeks(d)) and into[a] >= 0 and (into[a], d, c.nam[i]) in has and not otherwise(g[a], called[a], d, listed, buf)
    good = set(zip(c["at"][sure], c.des[sure], c.nam[sure]))
    return keep | np.array([k in good for k in zip(at, des, nam)], bool)


def scraps(c, sure, wide, side, creek, into, called, g, seg, geom):
    """Which rows of c (speaks(): a class on a line) are scraps, among those that speak by their line (sure): the class has another name than the
    creek, lies along less than SCRAP_M of it and less than SCRAP of it, and
      - a creek of the class's name that has it is drawn within NEAR_M (the list's line is that creek's), or
      - another creek that has it runs beside the stretch along BESIDE of it (its mouth), or
      - most of the list's line round here (SEE_M) goes elsewhere, and the water our creek flows into has not the class: it came down a side
        creek. (Where it has, the class runs up our creek from there, as a trout population does. And where the list or our creek has no name,
        one line of it that stays with our creek for SCRAP_M is our creek's.)
    A line that stays with our creek is its own, under whatever name and however short; and a list that speaks for side creeks in its own words
    (side: the row's text; side_creeks) holds on every piece of one that flows into its water."""
    out = np.zeros(len(c), bool)
    long = pd.Series(shapely.length(g)).groupby(creek).sum()
    own = np.array([its_own(called[a], n) for a, n in zip(c["at"], c.nam)], bool) | c.keep.to_numpy()
    own = pd.Series(own).groupby([c.creek.to_numpy(), c.des.to_numpy(), c.nam.to_numpy()]).transform("any").to_numpy(bool)
    may = sure & ~own & ~wide & (c.run < SCRAP_M).to_numpy() & (c.run < SCRAP * c.creek.map(long)).to_numpy()
    if not may.any():
        return out
    homes = {k: v.index.to_numpy() for k, v in c[sure & ~may].groupby(["des", "nam"])}
    for (d, n, k), v in c[may].groupby(["des", "nam", "creek"]):
        i = v.index.to_numpy()
        here = shapely.union_all(seg[i])
        there = homes.get((d, n), np.zeros(0, int))
        there = there[c.creek.to_numpy()[there] != k]
        a, seen = v["at"].iloc[0], set()
        while a >= 0 and creek[a] == k and a not in seen:
            seen.add(a)
            a = into[a]
        below = a >= 0 and creek[a] in set(c.creek.to_numpy()[there])        # (the water our creek flows into has it)
        if below and (side[i].any() or side_creeks(d)):
            continue
        ln = g[c["at"].to_numpy()[there]]
        near = there[shapely.dwithin(ln, here, NEAR_M)]
        by = ln[shapely.dwithin(ln, here, BESIDE_M)]
        if n and any(names_it(called[x], n) for x in c["at"].to_numpy()[near]) or len(by) and shapely.length(
                shapely.intersection(here, shapely.buffer(shapely.union_all(by), BESIDE_M))) >= BESIDE * here.length:
            out[i] = True
            continue
        if below:
            continue
        x0, y0, x1, y1 = here.bounds
        parts = shapely.get_parts(shapely.make_valid(shapely.clip_by_rect(geom.loc[sorted({j for js in v.js for j in js})].values, x0 - SEE_M, y0 - SEE_M, x1 + SEE_M, y1 + SEE_M)))
        parts = shapely.union_all(parts[shapely.dwithin(parts, here, BESIDE_M)])
        ours = shapely.union_all(shapely.clip_by_rect(g[creek == k], x0 - SEE_M, y0 - SEE_M, x1 + SEE_M, y1 + SEE_M))
        stays = shapely.area(shapely.intersection(shapely.get_parts(parts), shapely.buffer(ours, BESIDE_M)))        # (of each line for itself)
        nameless = not n or not isinstance(called[v["at"].iloc[0]], str)
        out[i] = stays.sum() < BESIDE * parts.area and not (nameless and stays.max(initial=0) >= 2 * DRAWN_M * SCRAP_M)
    return out


def fill(t, gdf, key, buf, waters, line):
    """t (attrs' rows that speak for their reach) and, marked _between, a row for each piece of a named creek that lies between two pieces
    of it with the same class: the same list's designation, on the creek's name or on no name, or on one other name above and below.
    No piece in a lake gets one, nor any from an area (broad) or a salmon list (_sal)."""
    rows = np.flatnonzero(~(t["broad"].fillna(False).astype(bool) | (t["_sal"].fillna(False).astype(bool) if "_sal" in t else False)).to_numpy())
    if not len(rows) or "name" not in gdf:
        return t
    ids, _ = pd.factorize(line)
    names = gdf["name"].to_numpy(object)
    lake = gdf["in_lake"].fillna(False).astype(bool).to_numpy() if "in_lake" in gdf else np.zeros(len(gdf), bool)
    creek, into = creeks(gdf, ids)
    pieces = pd.Series(range(len(gdf))).groupby(ids).agg(list)
    called = [next((names[i] for i in k if isinstance(names[i], str)), None) for k in pieces]
    g = np.array([gdf.geometry.values[k[0]] if len(k) == 1 else shapely.union_all(gdf.geometry.values[k]) for k in pieces], dtype=object)
    ups, members = {}, {}
    for a, k in enumerate(into):
        ups.setdefault(k, []).append(a)
        members.setdefault(creek[a], []).append(a)
    # the lines that have each class, by creek: {(creek, designation, name or ""): {line: its row of t}}, and the names the list writes there
    row_of, on, spelt = {k: i for i, k in enumerate(gdf[key])}, {}, {}
    des, nam = t.Designation.astype(str).to_numpy(object), t.Name.fillna("").astype(str).to_numpy(object)
    for r, k in zip(rows, t[key].to_numpy()[rows]):
        a = ids[row_of[k]]
        m = (creek[a], des[r], "" if not nam[r] or names_it(called[a], nam[r]) else nam[r])
        on.setdefault(m, {}).setdefault(a, r)
        spelt.setdefault(m, set()).add(nam[r])
    wd, wn, wb = waters.Designation.astype(str).to_numpy(object), waters.Name.fillna("").astype(str).to_numpy(object), waters["broad"].fillna(False).astype(bool).to_numpy()
    new = []
    for m, has in on.items():
        shapes, runs = None, {}         # (runs: whether the line runs on between two pieces, for all the pieces between them)
        for a in members[m[0]]:
            if a in has or not isinstance(called[a], str) or lake[pieces[a]].all():
                continue
            for _, way in between(a, has, creek, into, ups):
                if shapes is None:
                    x0, y0, x1, y1 = shapely.total_bounds(g[members[m[0]]])
                    box = (x0 - NEAR_M, y0 - NEAR_M, x1 + NEAR_M, y1 + NEAR_M)
                    called_ = spelt[m] | ({""} if m[2] == "" else set())
                    js = [j for j in waters.sindex.query(shapely.box(*box)) if wd[j] == m[1] and wn[j] in called_ and not wb[j]]
                    shapes = shapely.make_valid(shapely.clip_by_rect(waters.geometry.values[js], *box))
                    shapes = shapes[~shapely.is_empty(shapes)]
                ends = (way[0], way[-1])
                if ends not in runs:
                    runs[ends] = runs_on(shapes, g, way, buf)
                if runs[ends]:
                    new += [(i, has[way[-1]]) for i in pieces[a] if not lake[i]]
                    break
    if not new:
        return t
    at, src = [i for i, _ in new], [r for _, r in new]
    add = t.iloc[src].assign(**{key: gdf[key].to_numpy()[at], "geometry": shapely.buffer(gdf.geometry.values[at], buf), "_between": True}).set_axis(gdf.index[at])
    for c, v in (("cover", 0.0), ("_line_own", False)):      # (what the row it is copied from has of its own line)
        if c in add:
            add[c] = v
    return pd.concat([t.assign(_between=False), add])


SMALL_KM2 = 25.9        # (10 sq mi) under it a class drawn along a creek of another name may still be that creek's: a list writes names its own way
SIDE_X = 10             # a reach that runs into one draining this much more is a side creek there, not the same creek further up
_SIDE_NAME = re.compile(r"\b\d\d[A-Z]{3}-\d+T$")      # Virginia's code of a side creek, under the name of the creek it runs into: "Laurel Fork, 07LAR-01T"


def own_class(t, gdf, key, buf, near, waters, line, size, klass, rank):
    """The state's class of trout water (klass: a designation's words -> its key or None; rank: key -> how good) that is each reach's own, as
    {reach: key}: what the fish score may read of it (scoring.RIVER_SCORE). Stricter than speaks(), whose x1.2 only asks whether trout water
    is there: the best class closes half of the gap to 100, so a class counts on a reach only where its line runs along OWN_SHARE of it, and
      - it names the reach's creek (read within `near` of the line), or
      - the reach or the class has no name, or the two differ on a creek under SMALL_KM2 along STRETCH_M of it; never where the reach runs into
        the creek of that name and drains a tenth of it, unless the name says a side creek (Virginia's code, "UNT to Spruce Run").
    So a creek has no class from the river it joins (the Hoback and Cottonwood Creek read the Snake's blue ribbon at their mouths), nor a
    river one from a creek that joins it (the West Branch Susquehanna, 5,179 sq mi, read Aughanbaugh Run's Class A). Two classes that both
    run along a reach: the one along more of it, the better of two alike. fill() then closes the gaps on a braided river, as for the others.
    t: attrs' rows that speak for their reach. size: the drainage of the stream each reach of gdf is a piece of, km2 (stream_size)."""
    from waternames import long_name, short_name, side_stream
    kind = t.Designation.map({d: klass(d) for d in t.Designation.unique()})
    on = kind.notna().to_numpy() & ~t["broad"].fillna(False).astype(bool).to_numpy()
    q = t[on].assign(_class=kind.to_numpy()[on])
    if not len(q):
        return {}
    row = {k: i for i, k in enumerate(gdf[key])}
    names, size, g = gdf["name"].to_numpy(object) if "name" in gdf else np.full(len(gdf), None), np.asarray(size, float), gdf.geometry.values
    into = flows_into(gdf)
    said = lambda n: isinstance(n, str) and bool(n.strip())
    same = lambda a, b: names_it(a, b) or said(a) and said(b) and (set(long_name(a).split()) == set(long_name(b).split()) or short_name(a, b) or short_name(b, a))
    side = functools.lru_cache(None)(lambda n: bool(_SIDE_NAME.search(n)) or side_stream(n) is not None)
    by_name = functools.lru_cache(None)(lambda k, n: same(names[row[k]], n) and not side(n))
    q["_n"] = [None if by_name(k, n) else n for k, n in zip(q[key], q.Name.fillna("").astype(str))]     # (None: the reach's own name, however it is written)
    got = {}
    for (k, c, n), v in q.groupby([key, "_class", "_n"], sort=False, dropna=False):
        i, mine = row[k], not isinstance(n, str)
        d, other = int(into[i]), not mine and said(names[i]) and said(n) and not same(names[i], n)
        if other and size[i] >= SMALL_KM2 or not mine and not side(n) and d >= 0 and same(names[d], n) and size[d] >= SIDE_X * size[i]:
            continue
        x0, y0, x1, y1 = g[i].bounds
        far = near if mine else buf
        w = shapely.make_valid(shapely.clip_by_rect(waters.geometry.loc[list(dict.fromkeys(v.index_right))].values, x0 - 3 * far, y0 - 3 * far, x1 + 3 * far, y1 + 3 * far))
        along = shapely.intersection(g[i], shapely.buffer(shapely.union_all(w), far)).length
        if along >= OWN_SHARE * g[i].length - 1e-6 and (not other or along >= STRETCH_M):
            got.setdefault(k, []).append((round(along / max(g[i].length, 1e-9), 2), rank(c), c))
        elif mine and "_between" in v and v["_between"].fillna(False).astype(bool).any():
            got.setdefault(k, []).append((0.0, rank(c), c))     # (fill()'s, for attrs: any class whose line does run along it comes first)
    if not got:
        return {}
    best = {k: max(v) for k, v in got.items()}
    # the gaps of a braided river, between two pieces that have it (fill: by the list's designation and name)
    held = q[[k in best and best[k][0] > 0 and best[k][2] == c for k, c in zip(q[key], q._class)]].drop(columns="_between", errors="ignore")
    more = fill(held, gdf, key, buf, waters, line)
    more = more[more["_between"].astype(bool)] if "_between" in more else more[:0]
    out = {k: v[2] for k, v in best.items()}
    for k, c in zip(more[key], more["_class"]):
        if k not in best and (k not in out or rank(c) > rank(out[k])):
            out[k] = c
    return out


def says_none(classes, waters, key):
    """The reaches the state says hold no trout ("No trout present"): those with such a class (classes: the rows that speak for their
    reach, label), but for one a trout water of its own creek is on too (waters: attrs' rows; _lbl: by the name or the line, _share:
    along half of the reach): the two disagree, and the trout water stands."""
    own = waters["_lbl"] | (waters["_share"] >= OWN_SHARE) & ~waters["broad"]
    return set(classes[key][classes.label.str.contains(NO_TROUT)]) - set(waters[key][own])


def otherwise(line, name, designation, listed, buf):
    """Whether a state's schedule lists the creek itself, with another class: by its line along half of the reach, or by its name on a
    line it touches. (North Carolina's rule for side creeks is for those "not listed in a river basin classification schedule".)"""
    if listed is None or not len(listed):
        return False
    q = listed.iloc[listed.sindex.query(line.buffer(buf), predicate="intersects")]
    q = q[[m in designation for m in q["list"]]]
    if not len(q):
        return False
    return any(names_it(name, w) for w in q.Name) or line.intersection(q.geometry.buffer(buf).union_all()).length >= OWN_SHARE * line.length
