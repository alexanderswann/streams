"""Overpass queries answered from local OpenStreetMap extracts (2026-12-10).

The public Overpass servers stopped serving this project on 2026-12-10 (osmsource.py says how). Every OSM step asks
netfetch.overpass(q) for the elements of an Overpass QL query; netfetch now answers from here, with the same
elements, in the same JSON shapes, from Geofabrik's state extracts (osmsource.py), so no step changes.

  query(q, date=None)   the elements of q, as Overpass's JSON "elements" list. date="261202": from Geofabrik's dated
                        extracts of that day instead of the current ones (the tests against saved Overpass answers).

What it understands is exactly the part of Overpass QL the steps use, and anything else raises Unsupported (an
answer is never silently wrong):
  [out:json][timeout:N]                     settings (the timeout is ignored)
  node / way / rel(ation) / nwr             queries, with
    ["k"]  ["k"="v"]  ["k"!="v"]  ["k"~"re"]  ["k"~"re",i]  ["k"!~"re"]     tag tests (keys and values quoted or not)
    (s,w,n,e)                               a box, as Overpass reads it: a node in it, a way with a node in it or a
                                            segment crossing it, a relation with a member node or way in it
    (bw.set)  (r.set)                       relations with a way of the set as member; ways that are members of the
                                            set's relations
    .set (after the type: rel._[...])       the elements of a set, filtered
    ->.set                                  the result into a set (else into "_")
  ( stmt; stmt; ... );                      a union, ->.set too
  [.set] out [body|tags] [geom|center|bb];  the set's elements: nodes, then ways, then relations, each by id, with
                                            the fields Overpass gives for that mode (ways' "nodes" lists aside: no
                                            step reads them, and they would double the size of the store)

The store: each state's extract is read once after each update (pyosmium, a few passes; California about 5 minutes)
into cells of 1 x 1 degree: every element with a tag some query asks for (STORE below), with its geometry, and every
member of such a relation. A query reads only the cells its boxes reach. A query whose tests reach past STORE (a key or
value it doesn't keep) raises Unsupported, naming what to add.
"""
import os, re, json, math, time, pickle, contextlib
import numpy as np

# The tags kept in the store, for each element type: key -> the values kept (None: every value). Every query must
# have, in each of its parts, one positive test (k, k=v, k~re) that this covers; a query asking for more raises.
_LIFE = ("disused", "abandoned", "was", "razed", "demolished", "historic", "removed")    # buried.py's LIFECYCLE
_WATERISH = {"natural": {"waterfall", "water", "beach"}, "landuse": {"reservoir"}, "amenity": {"parking"},
             "leisure": {"swimming_area", "bathing_place", "park", "nature_reserve"}, "sport": {"swimming"},
             "water": {"stream_pool"}, "tourism": {"attraction"}, "swimming": {"yes"}, "waterway": None}
STORE = {
    "node": dict(_WATERISH, highway={"trailhead"}),
    "way": dict(_WATERISH, highway=None, **{f"{p}:waterway": None for p in _LIFE}),
    "relation": dict(_WATERISH, route={"hiking", "foot"}),
}
STORE_VERSION = 1      # bump when STORE or the cell format changes: every cell is built again
CELL = 1.0             # degrees
TYPES = ("node", "way", "relation")
E7 = 1e-7


class Unsupported(ValueError):
    """A query outside what this answers (see the module's docstring)."""


def _cells_root():
    d = os.environ.get("OSM_CELLS") or os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw", "_national", "osm_cells")
    os.makedirs(d, exist_ok=True)
    return d


def _keep(kind, tags):
    """Whether STORE keeps an element of this kind with these tags."""
    for k, vals in STORE[kind].items():
        v = tags.get(k)
        if v is not None and (vals is None or v in vals):
            return True
    return False


# ---- building the store ----
def _cell_of(lat, lon):
    return int(math.floor(lat / CELL)), int(math.floor(lon / CELL))


def _cells_of_box(s, w, n, e):
    a0, o0 = _cell_of(s, w)
    a1, o1 = _cell_of(n, e)
    return [(a, o) for a in range(a0, a1 + 1) for o in range(o0, o1 + 1)]


def build(src, dst):
    """The store of one extract (src, .osm.pbf) as cell files in the directory dst (written beside it, then renamed).
    Four passes with pyosmium: the relations STORE keeps; the nodes it keeps; the ways it keeps, with their nodes'
    locations; then the members of the kept relations that aren't kept already."""
    import osmium
    t0 = time.time()
    keys = sorted({k for kind in TYPES for k in STORE[kind]})
    rels = {}
    for o in osmium.FileProcessor(src, osmium.osm.RELATION).with_filter(osmium.filter.KeyFilter(*keys)):
        tags = dict(o.tags)
        if _keep("relation", tags):
            rels[o.id] = (tags, [(m.type, m.ref, m.role) for m in o.members])
    m_nodes = {r for _, ms in rels.values() for t, r, _ in ms if t == "n"}
    m_ways = {r for _, ms in rels.values() for t, r, _ in ms if t == "w"}
    nodes = {}                                                    # id -> (lat e7, lon e7, tags)
    for o in osmium.FileProcessor(src, osmium.osm.NODE).with_filter(osmium.filter.KeyFilter(*keys)):
        tags = dict(o.tags)
        if _keep("node", tags) and o.location.valid():
            nodes[o.id] = (o.location.y, o.location.x, tags)
    ways = {}                                                     # id -> (tags, lat e7 array, lon e7 array)

    def take(o, tags):
        la, lo = [], []
        for nd in o.nodes:
            if nd.location.valid():
                la.append(nd.location.y)
                lo.append(nd.location.x)
        ways[o.id] = (tags, np.array(la, dtype=np.int32), np.array(lo, dtype=np.int32))
    for o in osmium.FileProcessor(src, osmium.osm.NODE | osmium.osm.WAY).with_locations() \
            .with_filter(osmium.filter.EntityFilter(osmium.osm.WAY)).with_filter(osmium.filter.KeyFilter(*keys)):
        tags = dict(o.tags)
        if _keep("way", tags):
            take(o, tags)
    rest_w = m_ways - set(ways)
    if rest_w:
        for o in osmium.FileProcessor(src, osmium.osm.NODE | osmium.osm.WAY).with_locations() \
                .with_filter(osmium.filter.EntityFilter(osmium.osm.WAY)).with_filter(osmium.filter.IdFilter(rest_w)):
            take(o, dict(o.tags))
    rest_n = m_nodes - set(nodes)
    if rest_n:
        for o in osmium.FileProcessor(src, osmium.osm.NODE).with_filter(osmium.filter.IdFilter(rest_n)):
            if o.location.valid():
                nodes[o.id] = (o.location.y, o.location.x, dict(o.tags))
    # into cells: a node in its cell, a way in every cell its box reaches, a relation in every cell its members' box
    # reaches, with that box (all its members found in this extract) for out bb / out center
    cells = {}

    def put(c, kind, i, rec):
        cells.setdefault(c, ({}, {}, {}))[TYPES.index(kind)][i] = rec
    wbox = {}
    for i, (la, lo, tags) in nodes.items():
        put(_cell_of(la * E7, lo * E7), "node", i, (la, lo, tags))
    for i, (tags, la, lo) in ways.items():
        if len(la) == 0:
            continue
        b = (int(la.min()), int(lo.min()), int(la.max()), int(lo.max()))
        wbox[i] = b
        for c in _cells_of_box(b[0] * E7, b[1] * E7, b[2] * E7, b[3] * E7):
            put(c, "way", i, (tags, la, lo))
    for i, (tags, ms) in rels.items():
        bs = [wbox[r] for t, r, _ in ms if t == "w" and r in wbox] + \
             [(nodes[r][0], nodes[r][1], nodes[r][0], nodes[r][1]) for t, r, _ in ms if t == "n" and r in nodes]
        if not bs:
            continue
        b = (min(x[0] for x in bs), min(x[1] for x in bs), max(x[2] for x in bs), max(x[3] for x in bs))
        for c in _cells_of_box(b[0] * E7, b[1] * E7, b[2] * E7, b[3] * E7):
            put(c, "relation", i, (tags, ms, b))
    tmp = f"{dst}.part{os.getpid()}"
    os.makedirs(tmp, exist_ok=True)
    for (a, o), recs in cells.items():
        with open(f"{tmp}/{a}_{o}.pkl", "wb") as f:
            pickle.dump(recs, f, protocol=5)
    with open(f"{tmp}/built.json", "w") as f:
        json.dump({"src": os.path.basename(src), "src_mtime": os.path.getmtime(src), "store": STORE_VERSION,
                   "cells": len(cells), "nodes": len(nodes), "ways": len(ways), "relations": len(rels),
                   "seconds": round(time.time() - t0)}, f)
    if os.path.isdir(dst):
        old = f"{dst}.old{os.getpid()}"
        os.replace(dst, old)
        os.replace(tmp, dst)
        import shutil
        shutil.rmtree(old, ignore_errors=True)
    else:
        os.replace(tmp, dst)
    print(f"OSM store {os.path.basename(dst)}: {len(nodes):,} nodes, {len(ways):,} ways, {len(rels):,} relations in "
          f"{len(cells)} cells ({time.time() - t0:.0f} s)", flush=True)


def _store(region, date):
    """The directory of a region's store, built (again) when missing, older than its extract, or of an older STORE."""
    import osmsource
    src = osmsource.snapshot_file(region, date) if date else osmsource.state_file(region)
    name = osmsource._base(region) + (f"-{date}" if date else "")
    dst = f"{_cells_root()}/{name}"

    def current():
        try:
            with open(f"{dst}/built.json") as f:
                b = json.load(f)
            return b["store"] == STORE_VERSION and b["src_mtime"] == os.path.getmtime(src)
        except (OSError, ValueError, KeyError):
            return False
    if not current():
        with osmsource._lock(f"cells-{name}"):
            if not current():
                build(src, dst)
    return dst


# ---- the query language ----
class _P:
    """A small reader of Overpass QL statements."""
    def __init__(self, s):
        self.s, self.i = s, 0

    def ws(self):
        while self.i < len(self.s) and self.s[self.i].isspace():
            self.i += 1

    def peek(self, t):
        self.ws()
        return self.s.startswith(t, self.i)

    def eat(self, t):
        if not self.peek(t):
            raise Unsupported(f"expected {t!r} at {self.s[self.i:self.i + 40]!r}")
        self.i += len(t)

    def word(self):
        self.ws()
        m = re.compile(r"[A-Za-z_][A-Za-z0-9_:]*").match(self.s, self.i)
        if not m:
            raise Unsupported(f"expected a name at {self.s[self.i:self.i + 40]!r}")
        self.i = m.end()
        return m.group(0)

    def string(self):
        """A quoted string (" or ') with Overpass's escapes, or a bare word."""
        self.ws()
        q = self.s[self.i] if self.i < len(self.s) else ""
        if q not in "\"'":
            return self.word()
        self.i += 1
        out = []
        while self.i < len(self.s) and self.s[self.i] != q:
            c = self.s[self.i]
            if c == "\\" and self.i + 1 < len(self.s):
                n = self.s[self.i + 1]
                # \b is a backspace in Overpass's strings, not a word boundary: 02f's [Ff]alls?\b never matched
                # there (six VT parks and ponds named "... Falls ..." are missing from the saved answers exactly so)
                out.append({"n": "\n", "t": "\t", "b": "\b", '"': '"', "'": "'", "\\": "\\"}.get(n, "\\" + n))
                self.i += 2
                continue
            out.append(c)
            self.i += 1
        self.eat(q)
        return "".join(out)


def _parse(q):
    """The statements of q: ("query", types, inset, tests, boxes, recurse, outset), ("union", [query ...], outset),
    ("out", set, modes)."""
    p, stmts = _P(q), []
    while p.peek("["):                                   # settings
        m = re.compile(r"\[\s*(\w+)\s*:\s*([^\]]*?)\s*\]").match(p.s, p.i)
        if not m:
            raise Unsupported(f"setting at {p.s[p.i:p.i + 40]!r}")
        p.i = m.end()
        k, v = m.groups()
        if k == "out" and v != "json":
            raise Unsupported(f"[out:{v}]: only [out:json]")
    if p.peek(";"):
        p.eat(";")
    while True:
        p.ws()
        if p.i >= len(p.s):
            break
        stmts.append(_statement(p))
        p.eat(";")
    return stmts


def _outset(p):
    if p.peek("->"):
        p.eat("->")
        p.eat(".")
        return p.word()
    return "_"


def _statement(p):
    if p.peek("("):
        p.eat("(")
        parts = []
        while not p.peek(")"):
            parts.append(_statement(p))
            if parts[-1][0] != "query":
                raise Unsupported("only queries inside a union")
            p.eat(";")
        p.eat(")")
        return ("union", parts, _outset(p))
    inset = "_"
    if p.peek("."):
        p.eat(".")
        inset = p.word()
        if p.word() != "out":
            raise Unsupported("a set may only be followed by out here")
        return ("out", inset, _modes(p))
    w = p.word()
    if w == "out":
        return ("out", "_", _modes(p))
    types = {"node": ("node",), "way": ("way",), "rel": ("relation",), "relation": ("relation",),
             "nwr": TYPES}.get(w)
    if types is None:
        raise Unsupported(f"statement {w!r}")
    tests, boxes, rec, own = [], [], None, None
    if p.peek("."):
        p.eat(".")
        own = p.word()
    while True:
        if p.peek("["):
            p.eat("[")
            neg_key = p.peek("!")
            if neg_key:
                raise Unsupported("[!key] tests")
            k = p.string()
            if p.peek("]"):
                tests.append((k, "has", None, False))
            else:
                p.ws()
                for op in ("!=", "!~", "=", "~"):
                    if p.s.startswith(op, p.i):
                        p.i += len(op)
                        break
                else:
                    raise Unsupported(f"tag test at {p.s[p.i:p.i + 30]!r}")
                v = p.string()
                ci = False
                if p.peek(","):
                    p.eat(",")
                    if p.word() != "i":
                        raise Unsupported("regex flags other than i")
                    ci = True
                tests.append((k, op, v, ci))
            p.eat("]")
        elif p.peek("("):
            p.eat("(")
            p.ws()
            m = re.compile(r"(bw|r)\.([A-Za-z_][A-Za-z0-9_]*)\s*\)").match(p.s, p.i)
            if m:
                if rec:
                    raise Unsupported("two recurse filters")
                rec = (m.group(1), m.group(2))
                p.i = m.end()
                continue
            nums = []
            for k in range(4):
                p.ws()
                m = re.compile(r"-?\d+(\.\d+)?").match(p.s, p.i)
                if not m:
                    raise Unsupported(f"filter at {p.s[p.i:p.i + 30]!r}")
                nums.append(float(m.group(0)))
                p.i = m.end()
                if k < 3:
                    p.eat(",")
            p.eat(")")
            boxes.append(tuple(nums))                    # (s, w, n, e)
        else:
            break
    if rec and rec[0] == "bw" and types != ("relation",) or rec and rec[0] == "r" and types != ("way",):
        raise Unsupported(f"{w}({rec[0]}.{rec[1]})")
    if own is None and rec is None and not boxes:
        raise Unsupported("a query without a box")
    if own is None and (rec is None or rec[0] == "bw"):
        for t in types:                                  # the store has to hold what it asks for
            if not any(_covered(t, k, op, v, ci) for k, op, v, ci in tests):
                raise Unsupported(f"{t} query {tests}: no tag test the store (osmlocal.STORE) covers")
    return ("query", types, own, tests, boxes, rec, _outset(p))


def _alternatives(v):
    """The values a regex like ^(a|b|c)$ or ^a$ matches, or None for any other regex."""
    m = re.fullmatch(r"\^\(?([A-Za-z0-9_:| ]+)\)?\$", v)
    return set(m.group(1).split("|")) if m else None


def _covered(kind, k, op, v, ci):
    if k not in STORE[kind]:
        return False
    vals = STORE[kind][k]
    if vals is None:
        return op in ("has", "=", "~")
    if op == "=":
        return v in vals
    if op == "~" and not ci:
        alt = _alternatives(v)
        return alt is not None and alt <= vals
    return False


def _modes(p):
    ms = []
    while not p.peek(";"):
        ms.append(p.word())
    bad = set(ms) - {"body", "tags", "geom", "center", "bb", "qt", "asc"}
    if bad:
        raise Unsupported(f"out {' '.join(sorted(bad))}")
    if len({"geom", "center", "bb"} & set(ms)) > 1:
        raise Unsupported("two geometry modes")
    return ms


# ---- evaluating ----
def _test(tags, test, _re={}):
    k, op, v, ci = test
    have = tags.get(k)
    if op == "has":
        return have is not None
    if op == "=":
        return have == v
    if op == "!=":
        return have != v
    rx = _re.get((v, ci))
    if rx is None:
        rx = _re[(v, ci)] = re.compile(v, re.I if ci else 0)
    hit = have is not None and rx.search(have) is not None
    return hit if op == "~" else not hit


def _way_in(la, lo, box):
    """Overpass's test for a way in a box: a node in it, or a segment crossing it. la, lo in 1e-7 degrees."""
    s, w, n, e = box
    s7, w7, n7, e7 = s * 1e7, w * 1e7, n * 1e7, e * 1e7
    if la.size == 0 or la.max() < s7 or la.min() > n7 or lo.max() < w7 or lo.min() > e7:
        return False
    if ((la >= s7) & (la <= n7) & (lo >= w7) & (lo <= e7)).any():
        return True
    if la.size < 2:
        return False
    import shapely
    return shapely.intersects(shapely.LineString(np.c_[lo * E7, la * E7]), shapely.box(w, s, e, n))


class _Data:
    """The elements of the cells a query's boxes reach, from every state's store that reaches them."""
    def __init__(self, stores, boxes):
        self.el = {t: {} for t in TYPES}
        want = {c for b in boxes for c in _cells_of_box(*b)}
        for st in stores:
            for a, o in want:
                p = f"{st}/{a}_{o}.pkl"
                if os.path.exists(p):
                    with open(p, "rb") as f:
                        recs = pickle.load(f)
                    for t, d in zip(TYPES, recs):
                        for i, r in d.items():
                            self.el[t].setdefault(i, r)

    def tags(self, t, i):
        r = self.el[t][i]
        return r[2] if t == "node" else r[0]

    def inbox(self, t, i, box):
        r = self.el[t][i]
        if t == "node":
            s, w, n, e = box
            return s <= r[0] * E7 <= n and w <= r[1] * E7 <= e
        if t == "way":
            return _way_in(r[1], r[2], box)
        for mt, ref, _ in r[1]:
            if mt == "n" and ref in self.el["node"] and self.inbox("node", ref, box):
                return True
            if mt == "w" and ref in self.el["way"] and self.inbox("way", ref, box):
                return True
        return False


def _run(stmts, data):
    sets, out = {"_": set()}, []

    def query(st):
        _, types, own, tests, boxes, rec, _o = st
        if own is not None:
            cand = [(t, i) for t, i in sets.get(own, set()) if t in types]
        elif rec and rec[0] == "bw":
            ws = {i for t, i in sets.get(rec[1], set()) if t == "way"}
            cand = [("relation", i) for i, r in data.el["relation"].items()
                    if any(mt == "w" and ref in ws for mt, ref, _ in r[1])]
        elif rec and rec[0] == "r":
            ms = {ref for t, i in sets.get(rec[1], set()) if t == "relation"
                  for mt, ref, _ in data.el["relation"][i][1] if mt == "w"}
            if not boxes:
                raise Unsupported("way(r.set) without a box")
            cand = [("way", i) for i in ms if i in data.el["way"]]
        else:
            cand = [(t, i) for t in types for i in data.el[t]]
        return {(t, i) for t, i in cand
                if all(_test(data.tags(t, i), x) for x in tests) and all(data.inbox(t, i, b) for b in boxes)}
    for st in stmts:
        if st[0] == "query":
            sets[st[-1]] = query(st)
        elif st[0] == "union":
            r = set()
            for q in st[1]:
                got = query(q)
                if q[-1] != "_":
                    sets[q[-1]] = got
                r |= got
            sets[st[-1]] = r
        else:
            els = sorted(sets.get(st[1], set()), key=lambda x: (TYPES.index(x[0]), x[1]))
            out.extend(_element(data, t, i, st[2]) for t, i in els)
    return out


def _ll(la, lo):
    return round(la * E7, 7), round(lo * E7, 7)


def _bounds(b):
    return {"minlat": round(b[0] * E7, 7), "minlon": round(b[1] * E7, 7),
            "maxlat": round(b[2] * E7, 7), "maxlon": round(b[3] * E7, 7)}


def _center(b):
    """The center of a box of 1e-7 degree integers, computed as Overpass does: it keeps coordinates as unsigned
    integers ((lat + 90) and (lon + 180) x 1e7), turns each back to degrees as a double, takes the mean and prints 7
    decimals. A plain midpoint differs from its centers in the last digit about one time in four; this matched every
    one of 2,242 saved centers (central_vt and smokies, 2026-12-10)."""
    def mid(a, c, off, deg):
        return float("%.7f" % ((((int(a) + off) / 1e7 - deg) + ((int(c) + off) / 1e7 - deg)) / 2))
    return {"lat": mid(b[0], b[2], 900000000, 90.0), "lon": mid(b[1], b[3], 1800000000, 180.0)}


def _element(data, t, i, modes):
    r = data.el[t][i]
    e = {"type": t, "id": i}
    geom = "geom" in modes
    if t == "node":
        e["lat"], e["lon"] = _ll(r[0], r[1])
        tags = r[2]
    elif t == "way":
        tags, la, lo = r
        b = (int(la.min()), int(lo.min()), int(la.max()), int(lo.max())) if la.size else None
        if geom and b:
            e["bounds"] = _bounds(b)
            e["geometry"] = [{"lat": a, "lon": o} for a, o in zip(np.round(la * E7, 7).tolist(),
                                                                  np.round(lo * E7, 7).tolist())]
        elif "bb" in modes and b:
            e["bounds"] = _bounds(b)
        elif "center" in modes and b:
            e["center"] = _center(b)
    else:
        tags, ms, b = r
        if geom:
            raise Unsupported("out geom for relations")
        if "bb" in modes:
            e["bounds"] = _bounds(b)
        elif "center" in modes:
            e["center"] = _center(b)
        if "tags" not in modes:
            e["members"] = [{"type": {"n": "node", "w": "way", "r": "relation"}[mt], "ref": ref, "role": role}
                            for mt, ref, role in ms]
    if tags:
        e["tags"] = dict(tags)
    return e


def _boxes(stmts):
    bs = []
    for st in stmts:
        for q in (st[1] if st[0] == "union" else [st] if st[0] == "query" else []):
            bs.extend(q[4])
    return bs


def query(q, date=None):
    """The elements of the Overpass QL query q, from the local extracts (date: Geofabrik's dated ones, "261202")."""
    import osmsource
    stmts = _parse(q)
    boxes = _boxes(stmts)
    if not boxes:
        raise Unsupported("no box anywhere in the query")
    w, s = min(b[1] for b in boxes), min(b[0] for b in boxes)
    e, n = max(b[3] for b in boxes), max(b[2] for b in boxes)
    regions = osmsource.states_for((w, s, e, n))
    if not regions:
        raise Unsupported(f"no Geofabrik US state under the box {w, s, e, n}")
    stores = [_store(r, date) for r in regions]
    return _run(stmts, _Data(stores, boxes))
