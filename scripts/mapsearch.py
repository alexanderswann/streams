"""The map search's names (the user, 2026-11-26: search over streams, lakes, zip codes, cities and places, once the pages
were on MapLibre). tiles.py calls build() at the end of the map step and writes names.js beside the map's pages: one
compact list of the names the map can be searched for, loaded by map_search.js the first time the search is used
(and so kept for offline use with the rest of the area's files). It runs in the browser, with no outside service.

What it holds, each entry [kind, name, detail, lon, lat, where, id, minzoom]:
  kind     s stream, l lake, f waterfall (and cascades, rapids, gorges), w swimming hole, a fishing access or boat
           ramp, h trailhead, g stream gauge, d drainage, c city or town (Census places and county subdivisions),
           z ZIP code (Census ZCTA)
  name     as the map's popups name it (a stream's side channels go with it)
  detail   the short second line of a result ("12.3 mi · fish score 72 · Little River")
  lon, lat where its popup opens (a stream's best reach: its highest fish score, of its main channel when it has one, on open land when any is), or the place's interior point
  where    [w, s, e, n] the camera fits (a stream's every reach, a lake, a drainage), or the zoom it opens at (a point)
  id       the feature's id in its tile layer (tiles.py: a reach's number, a lake's, a fall's or an access point's
           own number), a gauge's place in D.gauges, -1 for a place
  minzoom  the first zoom its feature is in the tiles (a stream's best reach: tiles.stream_minzoom), else 0
"r" beside the list: the named creeks' stretches, for the page's creek list (creekfacts.creeks; map_shell.js).
The list is in order of weight (a stream's miles, a lake's area, a place's land), which breaks ties between equally
good matches.

A stream is every named reach of one name that touches another (union of reaches whose lines come within TOUCH_DEG):
two creeks of one name in different places are two entries, each with its drainage to tell them apart. An unnamed creek in a hollow or
canyon that a state's lines name ("va", statestreams.py) is found by that.
A stream is also found by the names the federal register of names holds for it beside today's (older_names()): "o" gives
them as numbers (key()), never as words, because some were changed for being offensive; the result says "found by another
name" and shows today's.
Places and ZIP codes come from the Census gazetteer (gazetteer.py), those inside the map's tiles' bounds widened by
NEAR_DEG; a ZIP code is named with its nearest place.
"""
import json, math, os, re, sys, unicodedata
from collections import Counter, defaultdict

import numpy as np
import shapely
from shapely.geometry import shape

sys.path.insert(0, os.path.dirname(__file__))
import creekfacts

IN = "Unnamed creek in "  # a creek without a name, by the hollow or canyon it lies in (map_specs.js title(); map_search.js isoSpec)
SCRAP_MI = 0.2          # a piece of a stream this short ...
SCRAP_DEG = 0.03        # ... this near (about 2 mi) a longer stretch of its name goes with it
LAKE_Z = 8               # the lakes' first zoom in the tiles (tiles.py TILED)
NEAR_DEG = 0.05          # places and ZIP codes this far outside the map's tiles (about 3 mi) are still offered
TOUCH_DEG = 0.006        # reaches of one name this close (about 0.4 mi) are one stream: its pieces are not always
                         # joined (cut at lakes, dry stretches not drawn), and two creeks of one name are farther apart
SIDE = re.compile(r" \(side channel\)$")
# the Census's words for what kind of place a name is ("Gatlinburg city", "Cherokee CDP", "Barre town", "Upper Darby
# township"): the trailing lowercase words, or CDP
KIND_WORDS = re.compile(r"( (?:[a-z][a-z()'-]*)(?: [a-z()'-]+)*| CDP)$")
# county subdivisions that are only statistical or election areas, not places people name
NOT_TOWN = re.compile(r"^(District|Precinct|Militia District|Supervisor'?s? District|Magisterial District|"
                      r"Election District|Township \d|Ward)\b|\bCCD$|^Unorganized|\bdistrict$", re.I)


def r5(v):
    return round(float(v), 5)


def bbox(b):
    return [round(b[0], 4), round(b[1], 4), round(b[2], 4), round(b[3], 4)]


def point_zoom(lat, km2):
    """The zoom at which a place of this land area fills about half of a phone's 375-px-wide screen (MapLibre zooms:
    512-px tiles), held to 10-14."""
    r = math.sqrt(max(km2, 0.3) / math.pi)
    width_km = 2.5 * 2 * r
    z = math.log2(40075 * math.cos(math.radians(lat)) * 375 / 512 / width_km)
    return round(max(10.0, min(14.0, z)), 1)


# ---- a stream's older names ----
OLD_DEG = 0.02           # the register's mouth or source of a stream lies this near its lines on the map (about 1.3 mi)
_JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "map_search.js"), encoding="utf-8").read()
CANON = dict(re.findall(r'(\w+): "(\w+)"', re.search(r"const CANON = \{(.*?)\};", _JS, re.S).group(1)))     # one list for both:
KINDS = set(re.search(r'const KINDS = "([^"]+)"', _JS).group(1).split())                                    # map_search.js's


def words(s):
    """map_search.js's words of a name, short ones written long (norm, canon)."""
    s = "".join(c for c in unicodedata.normalize("NFD", s) if not 0x300 <= ord(c) <= 0x36f).lower()
    return [CANON.get(w, w) for w in re.sub(r"[^a-z0-9]+", " ", re.sub(r"['’.]", "", s)).split()]


def key(ws):
    """map_search.js's number of a name's words (FNV-1a, 32 bits, base 36)."""
    h = 0x811c9dc5
    for c in " ".join(ws).encode("ascii"):
        h = (h ^ c) * 0x01000193 & 0xffffffff
    out = ""
    while True:
        h, d = divmod(h, 36)
        out = "0123456789abcdefghijklmnopqrstuvwxyz"[d] + out
        if not h:
            return out


def keys(name):
    """The numbers a name is found by: all its words, and those before its last when that says what it is ("creek")."""
    w = words(name)
    return [key(w)] * bool(w) + [key(w[:-1])] * (len(w) > 1 and w[-1] in KINDS)


def older_names(names, lines, bounds):
    """For each stream of the search (its name, its lines) the other names the federal register holds for it
    (gnisnames.other_names): the register's stream of that name whose mouth or source lies nearest its lines, within
    OLD_DEG, else the only one of that name whose way from mouth to source meets them (a river the map's edge cuts at both
    ends). A stream the map calls by one of the register's other names gets the register's own, where no other stream there
    has the map's name."""
    import gnisnames
    from config import AREA_STATES, WORKED_OUT
    w, s, e, n = bounds
    reg = gnisnames.register(WORKED_OUT.get("gnis_states", AREA_STATES))
    reg = reg[reg.cls.eq("Stream") & reg.lat.notna() & reg.lon.notna() & ~reg.name.map(gnisnames.historical)]
    x = reg[["lon", "slon"]].agg(["min", "max"], axis=1)
    y = reg[["lat", "slat"]].agg(["min", "max"], axis=1)
    reg = reg[(x["min"] <= e + OLD_DEG) & (x["max"] >= w - OLD_DEG) & (y["min"] <= n + OLD_DEG) & (y["max"] >= s - OLD_DEG)]
    other = gnisnames.other_names(reg.id)
    own, called = defaultdict(list), defaultdict(list)          # the register's rows by today's name, and by another
    for r in reg.itertuples():
        ends = [shapely.Point(r.lon, r.lat)] + ([shapely.Point(r.slon, r.slat)] if r.slon == r.slon and r.slat == r.slat else [])
        row = (r.id, r.name, ends)
        own[" ".join(words(r.name))].append(row)
        for v in other.get(r.id, ()):
            called[" ".join(words(v))].append(row)

    def of(rows, line):
        near = sorted((min(line.distance(p) for p in ends), i) for i, (_, _, ends) in enumerate(rows))
        if near and near[0][0] <= OLD_DEG:
            return rows[near[0][1]]
        across = [r for r in rows if len(r[2]) == 2 and shapely.LineString(r[2]).distance(line) <= OLD_DEG]
        return across[0] if len(across) == 1 else None
    out = []
    for name, line in zip(names, lines):
        me = " ".join(words(name))
        r = of(own[me], line) or of(called[me], line)
        out.append(sorted({v for v in [r[1]] + other.get(r[0], []) if " ".join(words(v)) not in ("", me)}) if r else [])
    return out


def streams(D, minzoom, lines=None):
    """The stream entries: [name, detail, lon, lat, bbox, id, minzoom, weight, its reaches' ids]. lines: a list that gets each one's lines."""
    S = D["streams"]["features"]
    L = (D.get("streams_lake") or {}).get("features", [])
    n0 = len(S)
    by = defaultdict(list)
    for i, f in enumerate(S + L):
        p = f["properties"]
        n = p.get("n") or (IN + p["va"] if p.get("va") else None)
        if n and f.get("geometry"):
            by[SIDE.sub("", n)].append(i)
    import tiles
    out = []
    feats = S + L
    for name, ids in by.items():
        geoms = [shape(feats[i]["geometry"]) for i in ids]
        # one stream per group of reaches that touch (union-find over a tree of their lines)
        tree = shapely.STRtree(geoms)
        a, b = tree.query(geoms, predicate="dwithin", distance=TOUCH_DEG)
        par = list(range(len(ids)))

        def root(x):
            while par[x] != x:
                par[x] = par[par[x]]
                x = par[x]
            return x
        for x, y in zip(a, b):
            rx, ry = root(x), root(y)
            if rx != ry:
                par[rx] = ry
        groups = defaultdict(list)
        for x in range(len(ids)):
            groups[root(x)].append(x)
        # a stray piece (under SCRAP_MI) goes with the nearest stretch of its name within SCRAP_DEG: the bits of a
        # river left in a reservoir's arms are not a creek of their own
        if len(groups) > 1:
            mi_of = {r: sum(tiles.miles(feats[ids[x]]["geometry"]) for x in xs if ids[x] < n0)
                     for r, xs in groups.items()}
            gl = {r: shapely.union_all([geoms[x] for x in xs]) for r, xs in groups.items()}
            for r in sorted(groups, key=lambda r: mi_of[r]):
                if mi_of[r] >= SCRAP_MI:
                    break
                near = [(gl[r].distance(gl[q]), q) for q in groups if q != r and groups[q]]
                near = [t for t in near if t[0] <= SCRAP_DEG]
                if near:
                    q = min(near)[1]
                    groups[q] += groups[r]
                    groups[r] = []
                    mi_of[q] += mi_of[r]
                    gl[q] = shapely.union_all([gl[q], gl[r]])
        for xs in [v for v in groups.values() if v]:
            own = [x for x in xs if ids[x] < n0] or xs           # the reaches outside lakes, when there are any
            # its card opens at its best reach: of its main channel's reaches when it has any (not a side channel's)
            main = [x for x in own if not SIDE.search(feats[ids[x]]["properties"].get("n") or "")] or own
            # ... and never on land closed to the public (closedwaters.py) while another reach is open: nobody is sent there
            shut = lambda x: feats[ids[x]]["properties"].get("shut") is not None
            best = max(main, key=lambda x: (not shut(x), feats[ids[x]]["properties"].get("fs") or 0,
                                            feats[ids[x]]["properties"].get("a") or 0))
            p = feats[ids[best]]["properties"]
            b = shapely.total_bounds(np.array([geoms[x] for x in xs], dtype=object))
            mi = sum(tiles.miles(feats[ids[x]]["geometry"]) for x in own if ids[x] < n0)
            closed = "" if not any(map(shut, own)) else "partly closed to the public" if not all(map(shut, own)) else "closed to the public"
            fs = p.get("fs") or 0                             # the score its card shows
            # its drainage: the one most of its miles are in
            dn = Counter()
            for x in own:
                q = feats[ids[x]]["properties"]
                dn[q.get("k") or q.get("d") or ""] += tiles.miles(feats[ids[x]]["geometry"])
            drain = dn.most_common(1)[0][0] if dn else ""
            det = [f"{mi:.1f} mi" if mi >= 0.1 else "under 0.1 mi"]
            if closed:                                         # (before the score: a phone cuts the row's end off)
                det.append(closed)
            if fs and not shut(best):
                det.append(f"fish score {round(fs)}")
            if drain and drain != name:
                det.append(drain)
            out.append([name, " · ".join(det), r5(p["x"]), r5(p["y"]), bbox(b), int(ids[best]),
                        int(minzoom(p)), mi + fs / 10, [ids[x] for x in xs]])
            if lines is not None:
                lines.append(shapely.union_all([geoms[x] for x in xs]))
    return out


def lakes(D):
    out = []
    for j, f in enumerate((D.get("lakes") or {}).get("features", [])):
        if not f.get("geometry"):
            continue
        parts = str(f["properties"].get("tip") or "").split(" · ")
        name = parts[0].strip()
        if not name or name.lower().startswith("unnamed"):
            continue
        g = shape(f["geometry"])
        pt = g.representative_point()
        acres = 0.0
        if len(parts) > 1:
            m = re.match(r"([\d,.]+) acres", parts[1])
            acres = float(m.group(1).replace(",", "")) if m else 0.0
        out.append([name, " · ".join(["Lake"] + [x for x in parts[1:3] if x]), r5(pt.x), r5(pt.y),
                    bbox(g.bounds), j, LAKE_Z, acres])
        aka = f["properties"].get("aka")          # the name its agency has for it (lakeaccess.other_names: Hall Pond is Rose Valley Lake)
        if aka and aka.lower() != name.lower():
            out.append([aka, " · ".join(["Lake", f"{name} on this map", *(x for x in parts[1:2] if x)]), *out[-1][2:]])
    return out


def falls(D):
    out = []
    for j, f in enumerate((D.get("falls") or {}).get("features", [])):
        p = f["properties"]
        name = (p.get("name") or "").strip()
        if not name or name.endswith(", unnamed") or not f.get("geometry"):          # (a survey's code stood there: fallnotes.py)
            continue
        x, y = f["geometry"]["coordinates"][:2]
        kind = (p.get("kind") or "waterfall")
        k, what = "w" if kind == "swimming hole" else "f", kind[:1].upper() + kind[1:]
        out.append([k, name, what, r5(x), r5(y), 14, j, 0])
        # a fall's other names (02f_known_falls.py's "Also called ..."): USGS's High Falls stands on the map as Little Rock Creek Falls, and
        # under its official name nobody could find it
        aka = re.search(r"(?:^| )Also called (.+?)\.(?= [A-Z][a-z]+:|$)", p.get("note") or "")
        for other in dict.fromkeys(o.strip(" ,") for o in re.split(r", (?![^(]*\))", aka[1])) if aka else ():
            if other and other.lower() != name.lower():
                out.append([k, other, f"{what} · {name} on this map", r5(x), r5(y), 14, j, 0])
    return out


def access(D):
    out = []
    for j, f in enumerate((D.get("parking") or {}).get("features", [])):
        p = f["properties"]
        name = (p.get("n") or "").strip()
        if p.get("k") not in ("access", "trailhead") or not name or not f.get("geometry"):
            continue
        x, y = f["geometry"]["coordinates"][:2]
        shut = "closed" if "closed" in str(p.get("st") or "") else None
        if p["k"] == "access":
            det = " · ".join(str(v) for v in ((p.get("t") or "fishing access").capitalize(), shut, p.get("w"), p.get("src"))
                             if v)
            out.append(["a", name, det, r5(x), r5(y), 14, j, 0])
        else:
            out.append(["h", name, "Trailhead" + (" · closed" if shut else "") + (f" · {p['src']}" if p.get("src") else ""), r5(x), r5(y), 14, j, 0])
    return out


def gauges(D):
    out = []
    for j, f in enumerate((D.get("gauges") or {}).get("features", [])):
        p = f["properties"]
        tip = str(p.get("tip") or "")
        m = re.match(r"(.*?)\s*\(([^()]*gauge[^()]*)\)\s*$", tip)
        name, what = (m.group(1), m.group(2)) if m else (tip, "gauge")
        site = re.search(r"data-gauge=['\"]([^'\"]+)", p.get("html") or "")
        if not name or not f.get("geometry"):
            continue
        x, y = f["geometry"]["coordinates"][:2]
        det = what[:1].upper() + what[1:] + (f" {site.group(1)}" if site else "")
        out.append(["g", name, det, r5(x), r5(y), 14, j, 0])
    return out


def drainages(D):
    out = []
    for d in D.get("drains") or []:
        b = d.get("b")
        if not d.get("name") or not b:
            continue
        (s, w), (n, e) = b
        lat, lon = d.get("lab") or [(s + n) / 2, (w + e) / 2]
        sq = (d.get("km2") or 0) * 0.386102
        det = "Drainage · " + (f"{sq:,.0f} sq mi" if sq >= 10 else f"{sq:.1f} sq mi")
        out.append(["d", d["name"], det, r5(lon), r5(lat), bbox([w, s, e, n]), -1, 0, d.get("km2") or 0])
    return out


def towns(bounds, far=1.2):
    """The town names the page draws itself while zoomed out (map3d.html "towns"): [name, lon, lat, the zoom it shows
    from, 2 a city, 1 a town, 0 another place], the same Census places as the search's. The biggest first, each at the
    first zoom that leaves it room among those already there, so any map gets as many as it can hold. The gazetteer
    lists no people, so a place's size here is its land times the ZIP code areas inside it, a small one (a dense
    town's) counting for more than a wide country one, and far out only the biggest few in a hundred are let in. Round the map (`far` degrees) cities only."""
    w, s, e, n = bounds
    near, seen, rows = places((w - far, s - far, e + far, n + far)), set(), []
    zs = np.array([(r[3], r[4], min(1.0, 25 / max(r[8] * 100, 1))) for r in near if r[0] == "z"] or [(0, 0, 0)])
    for r in near:
        if r[0] != "c" or (r[1], r[3], r[4]) in seen:
            continue
        seen.add((r[1], r[3], r[4]))
        kind = r[2].split(",")[0]
        if kind not in ("City", "Town", "Borough", "Village", "Place") or re.search(r", | UT$", r[1]):    # no township
            continue
        name = re.sub(r"[-/][A-Z][\w ]* County$", "", r[1])                  # Augusta-Richmond County: Augusta
        k = 2 if kind == "City" else 1 if kind in ("Town", "Borough", "Village") else 0
        reach = max(2.0, 1.15 * math.sqrt(r[8] / math.pi))                 # km: the place as a circle of its land
        d = np.hypot((zs[:, 0] - r[3]) * 111.3 * math.cos(math.radians(r[4])), (zs[:, 1] - r[4]) * 111.0)
        km2 = 8 if k == 1 and r[8] > 30 else min(r[8], 1500)          # New England's towns: mostly woods, not houses
        rows.append((-math.sqrt(km2) * (0.3 + float(zs[d < reach, 2].sum())) * (0.5, 0.8, 1)[k], k, name, r[3], r[4]))
    rows.sort()
    out, left, on = [], [(i / max(len(rows), 1), r) for i, r in enumerate(rows)], []
    for z, share in ((5, 0.03), (6, 0.06), (7, 0.12), (8, 0.25), (9, 0.6), (10, 1)):
        px, rest = 512 * 2 ** z / 360, []
        for q, r in left:
            _, k, name, x, y = r
            c = math.cos(math.radians(y))
            if q > share or any(abs(x - a) * px < 100 and abs(y - b) * px / c < 46 for a, b in on):
                rest.append((q, r))
            elif (z <= 8 and k == 2) or (w - 0.1 <= x <= e + 0.1 and s - 0.1 <= y <= n + 0.1):
                on.append((x, y))
                out.append([name, round(x, 4), round(y, 4), z, k])
        left = rest
    return out


def places(bounds):
    """Census places, towns and ZIP codes near the map: [kind, name, detail, lon, lat, zoom, -1, 0, weight]."""
    import gazetteer
    w, s, e, n = bounds
    rows = gazetteer.rows((w - NEAR_DEG, s - NEAR_DEG, e + NEAR_DEG, n + NEAR_DEG))
    towns = []
    for kind, name, st, lon, lat, km2 in rows:
        if kind == "zip":
            continue
        m = KIND_WORDS.search(name)
        base = name[:m.start()] if m else name
        what = (m.group(1).strip() if m else "place")
        if kind == "town" and (NOT_TOWN.search(name) or NOT_TOWN.search(base)):
            continue
        what = {"CDP": "place", "city and borough": "city"}.get(what, what)
        towns.append([base, what, st, lon, lat, km2, kind])
    # a town of the same name as a place within ~6 mi (Woodstock town and Woodstock village) is one: the place
    towns.sort(key=lambda t: (t[6] != "place", -t[5]))
    kept = []
    for t in towns:
        if any(k[0] == t[0] and k[2] == t[2] and abs(k[3] - t[3]) < 0.12 and abs(k[4] - t[4]) < 0.09 for k in kept):
            continue
        kept.append(t)
    out = [["c", t[0], f"{t[1][:1].upper() + t[1][1:]}, {t[2]}", r5(t[3]), r5(t[4]), point_zoom(t[4], t[5]), -1, 0,
            t[5]] for t in kept]
    for kind, code, _, lon, lat, km2 in rows:
        if kind != "zip":
            continue
        # named with the nearest city, village or other Census place within about 6 mi, else the nearest town
        d2 = lambda t: (t[3] - lon) ** 2 + ((t[4] - lat) * 1.25) ** 2
        k = min((t for t in kept if t[6] == "place"), key=d2, default=None)
        if k is None or d2(k) > 0.1 ** 2:
            k = min(kept, key=d2, default=None)
        det = "ZIP code" + (f" · near {k[0]}, {k[2]}" if k else "")
        out.append(["z", code, det, r5(lon), r5(lat), point_zoom(lat, km2), -1, 0, km2 / 100])
    return out


def build(D, out, bounds, minzoom):
    """names.js for the map in `out`. D: the map's data (map3d_data.js + map3d_layers.js); bounds: its tiles' (w, s,
    e, n); minzoom(properties): the first zoom of a reach in the tiles. Returns {kind: count}."""
    E = []                                   # [kind, name, detail, lon, lat, where, id, minzoom, weight, rank, older names]
    lines = []
    S = streams(D, minzoom, lines)
    try:
        olds = older_names([r[0] for r in S], lines, bounds)
    except Exception as x:                   # noqa: BLE001 (no network and no copy of the register: a search without them)
        print(f"NOTE: the register's other names not read ({x}); the search has no older names", flush=True)
        olds = [[]] * len(S)
    own = {}                                 # a stream's reaches, by its best one's id (creekfacts.creeks)
    for r, old in zip(S, olds):
        own[r[5]] = r.pop()
        E.append(["s"] + r + [0, old])
    for r in lakes(D):
        E.append(["l"] + r + [1])
    for r in falls(D) + access(D) + gauges(D):
        E.append(r + [0, 2])
    for r in drainages(D):
        E.append(r + [3])
    for r in places(bounds):
        E.append(r + [4 if r[0] == "c" else 5])
    # in order of weight within each kind, the kinds in the order above
    E.sort(key=lambda e: (e[9], -e[8]))
    rows = [e[:8] for e in E]
    # (the page's creek list is of named creeks: map_list.js says so at its foot)
    r = creekfacts.creeks(D, [(j, own[e[6]]) for j, e in enumerate(rows) if e[0] == "s" and not e[1].startswith(IN)])
    old = defaultdict(list)                  # a stream's older names, as numbers: {number: [places in the list]}
    for i, e in enumerate(E):
        for k in sorted({k for v in (e[10] if len(e) > 10 else ()) for k in keys(v)} - set(keys(e[1]))):
            old[k].append(i)
    js = "window.STREAMS_NAMES=" + json.dumps({"v": 1, "e": rows, "r": r, "o": old}, separators=(",", ":"), ensure_ascii=False) + ";\n"
    js = js.replace("</", "<\\/")
    with open(f"{out}/names.js", "w", encoding="utf-8") as f:
        f.write(js)
    return {**Counter(e[0] for e in rows), "with an older name": sum(1 for e in E if len(e) > 10 and e[10])}, len(js.encode())
