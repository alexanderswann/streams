"""Facts per creek stretch that the page's creek list, drive time filter and creek card read (the user, 2026-12-28, after
trying Andrew's results list: "i like these a lot"), worked out from what the map already has. 06_map.py calls add() just
before it writes the map's data; tiles.py puts dm in the stream tiles and index.js, and creeks() in names.js.

  dm   the drive in minutes, from the reach's own access line ("Drive 52 min (31 mi) from ...")
  pf   is trout proven there, from the reach's own trout records ("tr"): comma-separated, the first one leads
         f2023BN  a survey or sample found trout, the latest year and the species it names (map_filter.js's letters)
         x2014    a survey found none (the latest year); after an f only when it is later than the find
         d2020K   trout DNA found in the water, later than any fish a survey found
         i2012    a sighting on the creek nearby (iNaturalist, an agency's staff), no survey
         w, m     listed or mapped by an agency as wild (or natural) trout water, or as trout water
         k2026    stocked
         t2020K   nothing but a DNA test that did not find the kinds it looked for (l: another way of looking)
       No survey is never held against a creek: a reach with none of these simply has no pf
  la   whose land the creek runs through, from the map's own land layer (land_data.js, parcels_data.js), read a little way out
       from the water on both sides every SAMPLE_M:
         o        open public or conservation land (at least 90 % of both banks)
         h1..h9   some of it is: tenths of the banks
         p        private (a county's parcel, or private land in the land layer); r limited: a permit, set hours, tribal
                  land or closed; none: not on record, which is not the same as open
  wi   the walk in, on a creek whose banks are public in whole or part: the feet of it off trails and roads that cross land not on
       record as open (of Andrew's wishes, the user, 2026-12-30: "public water, check the walk in"); none under WALK_FT. Land counts only
       where it is that EDGE_M round the spot too: a strip between two outlines (Grand Teton's and Jackson Lake's) is nobody's land.
       The parts on trails and roads aren't judged: many of them cross private land by right
  pm   the permit, pass or fee the land on its banks asks for ("0,2": places in lbl.permits, [words, whose word, its page, the day it was read]),
       from data/access_rules.csv's rows of the kind permit (accesswords.of_land), where at least a tenth of the banks lie in such land. A creek
       without one is said nothing of: it is not known that no permit is needed
The rule for open land is 11_context.py's and map_land.js's: public land that is open, or restricted land open on foot. A
county's private parcel wins over an outline of public land it overlaps (the outlines are good to 30-60 ft)."""
import json, os, re, time
import numpy as np
import shapely
from pyproj import Transformer

import accesswords, measuredwords, troutspecies

SAMPLE_M = 90
WALK_M, WALK_FT, EDGE_M = 25, 100, 40      # the walk in: asked every so far; less than this over other land isn't said; an outline's error
PERMIT_SHARE = 0.1            # of a stretch's banks in the land that asks for a permit, as _code()'s "some of it is open"
DRIVE = re.compile(r"\bDrive (\d+) min")
YEAR = re.compile(r"\b(?:19|20)\d\d\b")
STOCK = re.compile(r"\bstock(?:ed|ings?|s)\b|\bhatchery supported\b|\bdelayed harvest\b|\breleased\b", re.I)
HATCHERY = re.compile(r"\bstocked\b|\bhatchery\b", re.I)          # of one kind in a sample ("brown trout - hatchery")
SURVEY = re.compile(r"\b(?:survey|sample|sampled|sampling|collection|eDNA)\b|^[^:(]*\b(?:19|20)\d\d:", re.I)
WILD = re.compile(r"\b(?:wild|natural(?! resources)|native|self-sustaining|reproduc\w*|class a)\b", re.I)
NONE = re.compile(r"\bno (?:trout|fish)\b", re.I)
# "DNA test for brook trout and bull trout: not found, 2020" (troutdata.dna_words), "...: found, 2020 (USFS eDNAtlas; ...)"
TEST = re.compile(r"(.+?) for (.+?): (found|not found), ((?:19|20)\d\d)\b")
RECORD = re.compile(r"(.*?)\b((?:19|20)\d\d): (.*)")        # "VA DWR (now DWR) electrofishing 2014: rainbow trout (3), brown trout"
SEEN = re.compile(r"\b(?:saw|seen|sighting)\b", re.I)         # a sighting (troutdata.DOC_SEEN)


def drive(acc):
    m = DRIVE.search(acc or "")
    return int(m.group(1)) if m else None


def _letters(text):
    return "".join(sorted(troutspecies.CODE[s] for s in troutspecies.named(text) if s in troutspecies.CODE)).upper()


def proof(tr):
    """The code of a reach's trout records (the module's pf), or None."""
    found, fsp, none, seen, stocked, listed, dna, no_dna, looked = 0, {}, 0, None, None, "", {}, {}, {}
    for q in measuredwords.records(tr).split(" · "):
        ys = [int(y) for y in YEAR.findall(q)]
        y = max(ys, default=0)
        if not q:
            continue
        test, record = TEST.match(q), RECORD.match(q)
        if test:                               # looked for one kind and not found, or its DNA in the water: neither lists the creek
            how, what, got, y = test[1], test[2], test[3] == "found", int(test[4])
            if how == "DNA test":
                (dna if got else no_dna).setdefault(y, set()).update(_letters(what))
            elif got:
                found = max(found, y)
                fsp.setdefault(y, set()).update(_letters(what))
            else:
                looked.setdefault(y, set()).update(_letters(what))
        elif NONE.search(q):
            none = max(none, y)
        elif re.match(r"iNaturalist|GBIF", q) or record and SEEN.search(record[1]):
            seen = max(seen or 0, y)
        elif record and not STOCK.search(record[1]) and "trout" in record[3].lower():
            # an agency's sample of a year: the kinds it names, those of a hatchery as stocked
            y, kinds = int(record[2]), re.split(r",\s*", re.sub(r"\(.*?\)", "", record[3].split(";")[0]))
            wild = [k for k in kinds if not HATCHERY.search(k)]
            if len(wild) < len(kinds):
                stocked = max(stocked or 0, y)
            if any("trout" in k.lower() for k in wild):
                found = max(found, y)
                fsp.setdefault(y, set()).update(_letters(", ".join(wild)))
        elif STOCK.search(q):
            stocked = max(stocked or 0, y)
        elif y and SURVEY.search(q):
            found = max(found, y)
            fsp.setdefault(y, set()).update(_letters(q))
        else:
            listed = "w" if listed == "w" or WILD.search(q) else "m"
    out = []
    last = lambda k, d: f"{k}{max(d)}" + "".join(sorted(d[max(d)]))
    if found:
        out.append(f"f{found}" + "".join(sorted(fsp.get(found, ()))))         # (that survey's fish, not older ones')
    if none and none > found:
        out.insert(0 if not found else 1, f"x{none}")
    if dna and max(dna) > found:
        out.append(last("d", dna))
    if listed:
        out.append(listed)
    if seen is not None:
        out.append(f"i{seen or ''}")
    if stocked is not None:
        out.append(f"k{stocked or ''}")
    if not found and not none and not dna:                 # (said only where nothing says more)
        out += [last(k, d) for k, d in (("t", no_dna), ("l", looked)) if d][:1]
    return ",".join(out) or None


# ---- the land ----
def _rings(strings):
    """Many encoded rings (1e-5 degrees, 11c_land.py enc) at once: their lon/lat points, and each ring's count."""
    raw = "".join(strings)
    if not raw:
        return np.zeros((0, 2)), np.zeros(0, int)
    b = np.frombuffer(raw.encode("latin1"), np.uint8).astype(np.int64) - 63
    lens = np.array([len(s) for s in strings])
    end = np.flatnonzero(b < 32)
    start = np.r_[0, end[:-1] + 1]
    size = end - start + 1
    v = np.zeros(len(end), np.int64)
    for k in range(int(size.max())):
        m = size > k
        v[m] |= (b[start[m] + k] & 31) << (5 * k)
    d = np.where(v & 1, ~(v >> 1), v >> 1).reshape(-1, 2)
    ring = np.searchsorted(np.cumsum(lens), start[::2], side="right")
    n = np.bincount(ring, minlength=len(lens))
    first = np.r_[0, np.cumsum(n)[:-1]]
    c = np.cumsum(d, axis=0)
    base = np.where(first[:, None] > 0, c[np.maximum(first - 1, 0)], 0)
    return (c - np.repeat(base, n, axis=0))[:, ::-1] / 1e5, n


def _shapes(recs, tr):
    """records' [[ring, hole, ...] per polygon] of encoded rings as projected geometries."""
    strings, owner, poly, hole = [], [], [], []
    np_ = 0
    for i, r in enumerate(recs):
        for pl in r or []:
            for j, s in enumerate(pl):
                strings.append(s); owner.append(i); poly.append(np_); hole.append(j > 0)
            np_ += 1
    pts, n = _rings(strings)
    out = np.full(len(recs), None, dtype=object)
    if not len(n):
        return out
    xy = np.column_stack(tr.transform(pts[:, 0], pts[:, 1]))
    ok = n >= 3
    keep = np.repeat(ok, n)
    idx = np.repeat(np.cumsum(ok) - 1, n)[keep]
    ring = shapely.linearrings(xy[keep], indices=idx)
    owner, poly, hole = np.array(owner)[ok], np.array(poly)[ok], np.array(hole)[ok]
    has = np.zeros(np_, bool); has[poly[~hole]] = True                   # a hole whose outline is gone goes with it
    ring, owner, poly, hole = (a[has[poly]] for a in (ring, owner, poly, hole))
    at, pi = np.unique(poly, return_inverse=True)                        # (each polygon's outline comes first, then its holes)
    polys = shapely.polygons(ring, indices=pi)
    own = np.zeros(np_, int); own[poly] = owner
    own = own[at]
    mp = shapely.multipolygons(polys, indices=np.unique(own, return_inverse=True)[1])
    out[np.unique(own)] = shapely.make_valid(mp)
    return out


def _kind(p):
    """A land_data.js piece: 3 open, 2 private, 1 limited, 0 not on record."""
    c, a, flagged = p.get("c"), p.get("a"), bool(p.get("g"))
    if a == "L":
        return 0
    if c == 3:
        return 2
    if c == 2 or a == "XA" or flagged:
        return 1
    return 3 if a == "OA" or (a == "RA" and c == 0) else 1 if a == "RA" else 0


class Land:
    """The map's land layer, asked at points (metres). None is made where the map has no land layer (load())."""
    def __init__(self, L, P, tr):
        def pieces(recs):
            g = _shapes(recs, tr)
            ok = np.flatnonzero([x is not None for x in g])
            q, i = shapely.get_parts(g[ok], return_index=True)
            return q, ok[i]
        self.pc, src = pieces([p.get("r") for p in L["f"]])
        self.k = np.array([_kind(p) for p in L["f"]])[src]
        self.lake = np.array([p.get("a") == "L" for p in L["f"]])[src]
        self.src, self.names = src, [("", "") if p.get("x") or p.get("a") == "L" else accesswords.holding(L, p) for p in L["f"]]
        self.parcels = pieces([f[0] for f in (P or {}).get("f", []) if len(f) <= 6])[0]     # (a public body's parcel says
                                                                                             # nothing of access)

    def at(self, xy):
        # the outlines asked of the points, not the points of the outlines: each outline is indexed once for all its points
        tree, out = shapely.STRtree(shapely.points(xy)), np.zeros(len(xy), int)
        g, t = tree.query(self.pc, predicate="intersects")
        for v in (3, 2, 1):                                               # limited wins over private, private over open
            out[t[self.k[g] == v]] = v
        out[np.unique(tree.query(self.parcels, predicate="intersects")[1])] = 2
        return out


    def of(self, row):
        """The outlines (their places in pc) of the land a row of accesswords.table() is about."""
        hit = np.array([bool(accesswords.of_land(a, b, [row])) for a, b in self.names], bool)
        return np.flatnonzero(hit[self.src]) if len(self.src) else np.zeros(0, int)

    def shut(self, xy):
        """True where a walk leaves the land on record as open: neither there nor EDGE_M round it is open land or a lake."""
        ok = np.zeros(len(xy), bool)
        for d in ((0, 0), (EDGE_M, 0), (-EDGE_M, 0), (0, EDGE_M), (0, -EDGE_M)):
            q = np.flatnonzero(~ok)
            if len(q):
                p = xy[q] + np.array(d)
                o = self.at(p) == 3
                o[np.unique(shapely.STRtree(shapely.points(p)).query(self.pc[self.lake], predicate="intersects")[1])] = True
                ok[q] = o
        return ~ok


def load(out, bounds):
    import tiles
    L = tiles.load_js(f"{out}/land_data.js")
    if not L or not L.get("f"):
        return None, None
    lon, lat = (bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2
    tr = Transformer.from_crs(4326, f"+proj=laea +lat_0={lat:.3f} +lon_0={lon:.3f} +units=m", always_xy=True)
    return Land(L, tiles.load_js(f"{out}/parcels_data.js"), tr), tr


def _code(v):
    n, o, p, r = len(v), (v == 3).mean(), (v == 2).mean(), (v == 1).mean()
    if o >= 0.9:
        return "o"
    if o >= 0.1:
        return f"h{min(9, max(1, round(o * 10)))}"
    return "p" if p >= 0.5 else "r" if r >= 0.5 else "p" if p + r >= 0.5 else None


def banks(geoms, km2, tr):
    """Points on the banks of each line (lon/lat), both sides, every SAMPLE_M, in metres, and the line each belongs to (in order)."""
    g = shapely.transform(geoms, lambda c: np.column_stack(tr.transform(c[:, 0], c[:, 1])))
    parts, own = shapely.get_parts(g, return_index=True)
    ln = shapely.length(parts)
    n = np.maximum(2, np.ceil(ln / SAMPLE_M).astype(int))
    w = np.repeat(np.arange(len(parts)), n)
    k = np.arange(len(w)) - np.repeat(np.cumsum(n) - n, n)
    s = (k + 0.5) * ln[w] / n[w]
    P = lambda d: shapely.get_coordinates(shapely.line_interpolate_point(parts[w], np.clip(d, 0, ln[w])))
    t = P(s + 12) - P(s - 12)
    t /= np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-6)[:, None]
    nrm = np.column_stack([-t[:, 1], t[:, 0]])
    # half the creek's width, from its drainage (about 10 ft at 0.4 sq mi, 160 ft at 400), and 50 ft of bank
    off = (15 + 1.5 * np.maximum(np.asarray(km2, float)[own[w]], 0.1) ** 0.4)[:, None]
    mid = P(s)
    o2 = np.r_[own[w], own[w]]
    order = np.argsort(o2, kind="stable")
    return np.r_[mid + off * nrm, mid - off * nrm][order], o2[order]


def reaches(geoms, km2, land, tr, at=None):
    """la of each line (lon/lat): the land at the bank (at: banks()' points, where they are known)."""
    xy, o2 = at or banks(geoms, km2, tr)
    v = land.at(xy)
    cut = np.flatnonzero(np.r_[True, o2[1:] != o2[:-1]])
    out = [None] * len(geoms)
    for a, b in zip(cut, np.r_[cut[1:], len(o2)]):
        out[o2[a]] = _code(v[a:b])
    return out


def permits(names, at, land, tr, rows, states=None):
    """pm of each line, and lbl.permits: which of the rows (accesswords.table(), kind permit) its banks lie in the land of. names: the creeks' (a row
    can leave some out); at: banks()' points; states(lon/lat points): the state of each (troutkinds.state_at), asked for a row that holds in one."""
    xy, own = at
    n, out, said = np.bincount(own, minlength=len(names)), [[] for _ in names], []
    for r in rows:
        i = land.of(r)
        if not len(i):
            continue
        t = np.unique(shapely.STRtree(shapely.points(xy)).query(land.pc[i], predicate="intersects")[1])
        t = t[land.at(xy[t]) != 2]                                       # (a county's private parcel inside the outline is not that land)
        k = np.flatnonzero(np.bincount(own[t], minlength=len(names)) >= np.maximum(1, PERMIT_SHARE * n))
        if r.get("not_creek"):
            k = k[[not re.search(r["not_creek"], str(names[j] or "").lower()) for j in k]]
        if r.get("state") and len(k):
            # the state at the banks that lie in the land: a stretch's own first one (a stretch is a mile or so; a state line is rarely crossed)
            first = np.array([t[np.searchsorted(own[t], j)] for j in k])
            k = k[np.asarray(states(tr.transform(*xy[first].T, direction="INVERSE"))) == r["state"]]
        if len(k):
            for j in k:
                out[j].append(len(said))
            said.append([r["words"], r["src"], r["url"], r["read"]])
    return [",".join(map(str, o)) or None for o in out], said


def _states(lonlat):
    import geopandas as gpd, troutkinds
    return troutkinds.state_at(gpd.GeoSeries(gpd.points_from_xy(*lonlat), crs=4326))


def _decode(strings):
    """approach_routes.encode's segments, many at once: their (lat, lon) differences in 1e-5 degrees, and each one's count."""
    b = np.frombuffer("".join(strings).encode("latin1"), np.uint8).astype(np.int64) - 63
    n = np.array([len(s) for s in strings])
    end = np.flatnonzero(b < 32)
    st = np.r_[0, end[:-1] + 1]
    v = np.zeros(len(end), np.int64)
    for k in range(int((end - st).max(initial=-1)) + 1):
        m = end - st >= k
        v[m] |= (b[st[m] + k] & 31) << (5 * k)
    d = np.where(v & 1, ~(v >> 1), v >> 1).reshape(-1, 2)
    return d, np.bincount(np.searchsorted(np.cumsum(n), st[::2], side="right"), minlength=len(n))


def walks(R, land, tr):
    """wi of each route of R (approach_routes.pack's dict): feet or None, over the segments off trails and roads (its kinds 2 and 3)
    from the trailhead to the creek."""
    par = np.arange(len(R["p"])) - np.asarray(R["p"], int)
    root = par == np.arange(len(par))
    d, cnt = _decode(R["g"])
    # a segment starts at its parent's end (a first one at 0, 0: its first difference is its place), so the ends add up from parent to child
    first = np.r_[0, np.cumsum(cnt)[:-1]]
    cum = np.vstack([np.zeros((1, 2), np.int64), np.cumsum(d, axis=0)])
    own = cum[first + cnt] - cum[first]
    ends = np.zeros((len(par), 2), np.int64)
    for i in range(len(par)):                                    # (a parent comes before its segments)
        ends[i] = own[i] if root[i] else ends[par[i]] + own[i]
    start = np.where(root[:, None], 0, ends[np.where(root, 0, par)])
    kind = np.frombuffer(R["k"].encode(), np.uint8) - 48
    off = np.flatnonzero(kind >= 2)
    bad = np.zeros(len(par))
    if len(off):
        seg = np.repeat(np.arange(len(par)), cnt)
        ll = cum[1:] - cum[first][seg] + start[seg]
        pts, at = [], []
        for i in off:
            a = ll[first[i]:first[i] + cnt[i]]
            pts.append(a if root[i] else np.vstack([start[i], a])); at.append(i)
        n = np.array([len(p) for p in pts])
        xy = np.vstack(pts) / 1e5
        x, y = tr.transform(xy[:, 1], xy[:, 0])
        keep = np.repeat(n >= 2, n)
        g = shapely.linestrings(np.column_stack([x, y])[keep], indices=np.repeat(np.cumsum(n >= 2) - 1, n)[keep])
        at = np.array(at)[n >= 2]
        ln = shapely.length(g)
        m = np.maximum(1, np.ceil(ln / WALK_M).astype(int))
        w = np.repeat(np.arange(len(g)), m)
        s = (np.arange(len(w)) - np.repeat(np.cumsum(m) - m, m) + 0.5) * ln[w] / m[w]
        np.add.at(bad, at[w], np.where(land.shut(shapely.get_coordinates(shapely.line_interpolate_point(g[w], s))), ln[w] / m[w], 0))
    for i in range(len(par)):
        if not root[i]:
            bad[i] += bad[par[i]]
    ft = [int(round(b * 3.28084 / 50) * 50) for b in bad]
    return [ft[s] if s >= 0 and ft[s] >= WALK_FT else None for s, _ in R["r"]]


def spots(lonlat, land, tr):
    """la of points (the falls): o where the spot and most of what is round it is open."""
    xy = np.column_stack(tr.transform(*np.asarray(lonlat, float).T))
    ring = [(0, 0)] + [(25 * np.cos(a), 25 * np.sin(a)) for a in np.arange(6) * np.pi / 3]
    v = np.array([land.at(xy + np.array(d)) for d in ring])
    out = []
    for c in v.T:
        out.append("o" if (c == 3).sum() >= 5 else "h1" if (c == 3).any() else "p" if (c == 2).sum() >= 4 else "r" if (c == 1).sum() >= 4 else None)
    return out


def add(X, out, routes=None):
    """dm, pf, la, pm and wi (routes: approach_routes.pack's dict, none: no wi) into the reaches of X (06_map.py's X3D, or a map's data read back), and [dm, la] onto each row of
    its falls list (fs_list: a known fall's row filled to the length of a find's first)."""
    from shapely.geometry import shape
    t0 = time.time()
    feats = X["streams"]["features"] + ((X.get("streams_lake") or {}).get("features") or [])
    geoms = np.array([shape(f["geometry"]) for f in feats], dtype=object)
    land, tr = load(out, shapely.total_bounds(geoms))
    la = pm = [None] * len(feats)
    if land:
        at = banks(geoms, [f["properties"].get("a") or 0 for f in feats], tr)
        la = reaches(geoms, None, land, tr, at)
        pm, said = permits([f["properties"].get("n") for f in feats], at, land, tr, [r for r in accesswords.table() if r["kind"] == "permit"], _states)
        if isinstance(X.get("lbl"), dict):
            X["lbl"].pop("permits", None)
            X["lbl"].update({"permits": said} if said else {})
    memo = {}
    wi = [None] * len(feats)
    if land and routes and len(routes["s"]) + len(routes["l"]) == len(feats):
        W = walks(routes, land, tr)
        wi = [W[i] if i >= 0 and (l or "")[:1] in ("o", "h") else None for i, l in zip(routes["s"] + routes["l"], la)]
    for f, l, w, m in zip(feats, la, wi, pm):
        p = f["properties"]
        t = p.get("tr") or ""
        if t not in memo:
            memo[t] = proof(t)
        for k, v in (("dm", drive(p.get("acc"))), ("pf", memo[t]), ("la", l), ("wi", w), ("pm", m)):
            if v is not None:
                p[k] = v
            else:
                p.pop(k, None)
    L = X.get("fs_list") or {}
    for key, layer in (("f", "falls"), ("u", "unmapped")):
        rows = L.get(key) or []
        fs = ((X.get(layer) or {}).get("features") or [])
        dr = [q["properties"].get("dr") for q in fs] if len(fs) == len(rows) else [None] * len(rows)
        lf = spots([r[:2] for r in rows], land, tr) if land and rows else [None] * len(rows)
        for r, d, l in zip(rows, dr, lf):
            r[:] = (r + [None] * 12)[:12] + [d, l]      # (10 and 11: closed, and its rule, 06_map.py)
    n = len(feats)
    say = lambda k: sum(1 for f in feats if f["properties"].get(k)) / max(n, 1)
    print(f"creek facts: {n:,} reaches; drive {say('dm'):.0%}, trout records {say('pf'):.0%}, land {say('la'):.0%}, a walk in over other land {say('wi'):.0%}, a permit or pass {say('pm'):.0%} "
          f"({time.time() - t0:.0f} s)", flush=True)


def creeks(D, groups, least=15):
    """names.js's "r": the stretches of each named creek for the page's list, those scoring `least` or more (the maps' gray is
    under 15) by any of their scores, and outside lakes. groups: (the creek's place in names.js, its reaches' ids). Columns: k how many stretches each
    creek has, c its place, i ids (differences), x, y a point of each in 1e-4 degrees (differences), l its la (with a w: check the walk in), p its pf without
    the species: the list says "trout found 2023", t its kinds of trout in short (troutkinds.short; left out on a map without them)."""
    import tiles, troutkinds
    S = D["streams"]["features"]
    c, k, i, x, y, l, p, t = [], [], [], [], [], [], [], []
    top = lambda q: max(q.get(z) or 0 for z in tiles.SCORES)
    for at, ids in groups:
        ids = [j for j in sorted(ids) if j < len(S) and top(S[j]["properties"]) >= least]
        if not ids:
            continue
        c.append(at); k.append(len(ids)); i += ids
        for j in ids:
            q = S[j]["properties"]
            x.append(round(q["x"] * 1e4)); y.append(round(q["y"] * 1e4)); l.append((q.get("la") or "") + ("w" if q.get("wi") else "")); p.append(q.get("pf") or ""); t.append(troutkinds.short(q.get("tk")))
    d = lambda a: [int(v) for v in np.diff(np.array(a, dtype=np.int64), prepend=0)] if a else []
    look = lambda a: (lambda t: [t, [t.index(v) for v in a]])(sorted(set(a)))
    return {"c": d(c), "k": k, "i": d(i), "x": d(x), "y": d(y), "l": look(l), "p": look(p), **({"t": look(t)} if any(t) else {})}
