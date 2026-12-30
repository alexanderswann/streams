"""Owner names for the private parcels beside the water (the user, 2026-11-25: "the land ownership layer is horrible, i
want names of owners, clearly private land, clearly public land etc").

For each map: every parcel on the land layer's private land (11c_land.py's land_data.js) that touches a drawn stream or
a lake's shore within TOUCH_M, from the official parcel layers in scripts/parcel_sources.csv. Those are layers whose
terms allow reuse, and official layers that publish owner names openly with no reuse terms stated (the user's choice,
2026-11-25); never a layer whose terms restrict or forbid it, never a data broker.

What is kept: the parcel's outline, its owner's name as the source publishes it, the source and its date. Never a
mailing address, a phone number or an e-mail address. The popup links the county's official record (county_viewers.csv),
where the rest is. A parcel whose owner is a town, a county or another public body by its name (publicowner.py; PAD-US
lacks many of them) is marked, and drawn as publicly owned land whose access isn't recorded, not as private land. A name
that a source withholds by law (a protected owner's placeholder, such as Connecticut's "Current Owner") is shown as
withheld and never looked for elsewhere.

A parcel that lies on a conservation easement (the land layer's own piece under it) says so with the easement's holder, an organization or an
agency: the parcel is drawn over that piece, and its card alone was what a tap showed (2026-12-30). An easement doesn't open the land.

The servers are asked only for parcels near the water (an ArcGIS distance query along the map's streams and lake shores,
a cell at a time), and only for the owner fields. A source that can't be read leaves its parcels out with a NOTE.
Offline, its last good copy is used (netfetch.py).

Output: MAP_OUT/parcels_data.js (window.PARCELS), which map_land.js loads with the land layer. A run that fails leaves no
old file (build_stamp.py's publish gate).
"""
import os, re, sys, glob, json, math, datetime as dt
import numpy as np, geopandas as gpd, shapely, shapely.ops, shapely.geometry
from config import CRS, MAP_OUT, SHARED_DERIVED, AREA
import netfetch, parcelsrc, publicowner

TOUCH_M = 30            # a parcel within this of a drawn stream or a lake's shore (the parcels a fisher may need to cross)
SIMPLIFY_M = 3          # outlines drawn to about 3 m
CELL_M = 4000           # the water sent to a server a cell at a time
MAX_GEOM = 60000        # characters of geometry in one request at most; a bigger cell is asked for in quarters
NEAR_M = 2000           # a parcel on an easement the public may use, or in a pond, is of the county of the private land this near
FRESH_DAYS = 30         # a parcel layer fetched within this long is used again as it is: tax rolls change once a year
OUT = f"{MAP_OUT}/parcels_data.js"
if os.path.exists(OUT):
    os.remove(OUT)      # a run that fails leaves the map no parcels, never old ones
UA = {"User-Agent": "stream-map-research/0.1 (automated reader; academic)"}
# placeholders a source writes for an owner whose name the law withholds (besides the source's own, in the csv)
WITHHELD = re.compile(r"^(confidential|name withheld|withheld|protected|redacted|suppressed|not disclosed|exempt)$", re.I)
KEEP_UPPER = {"LLC", "LLP", "LP", "INC", "LTD", "PC", "PLLC", "II", "III", "IV", "USA", "US", "TR", "TRS", "DBA", "NA",
              "CT", "MA", "VT", "NY", "NC", "GA", "PA", "VA", "WY", "ID", "RI", "TN", "SC", "DE", "MD", "CA", "OR", "WA",
              "AK", "WV", "NJ"}


def dec(s):
    """a Google-encoded ring (1e-5 degrees) as [(lon, lat), ...]"""
    out, la, lo, i = [], 0, 0, 0
    while i < len(s):
        for k in (0, 1):
            sh = r = 0
            while True:
                b = ord(s[i]) - 63; i += 1; r |= (b & 31) << sh; sh += 5
                if b < 32:
                    break
            d = ~(r >> 1) if r & 1 else r >> 1
            if k == 0:
                la += d
            else:
                lo += d
        out.append((lo / 1e5, la / 1e5))
    return out


def enc(coords):
    """[(lon, lat), ...] as a Google-encoded ring at 1e-5 degrees"""
    out, pla, plo = [], 0, 0
    for lo, la in coords:
        a, b = int(round(la * 1e5)), int(round(lo * 1e5))
        for d in (a - pla, b - plo):
            v = ~(d << 1) if d < 0 else d << 1
            while v >= 0x20:
                out.append(chr((0x20 | (v & 0x1f)) + 63)); v >>= 5
            out.append(chr(v + 63))
        pla, plo = a, b
    return "".join(out)


# the mailing parts some owner fields carry, cut off with all that follows them: a care-of or attention line, a P.O.
# box, a street address, a ZIP code (the popup links the county's record instead; never a mailing address)
MAILING = [re.compile(p, re.I) for p in (
    r"\s*[,;]?\s*\b(c/o|c / o|care of|attn:?|attention)\b.*$",
    r"\s*[,;]?\s*\bp\.?\s*o\.?\s*(box|bx|drawer)\b.*$",
    r"\s*[,;]?\s*\b\d{1,6}[a-z]?\s+(?:[nsew]\.?\s+)?(?:[a-z0-9'.-]+\s+){0,3}(st|street|rd|road|ave|avenue|ln|lane|dr|drive|"
    r"hwy|highway|blvd|boulevard|ct|court|way|pl|place|pike|tpke|turnpike|cir|circle|ter|terrace|pkwy|parkway|trl|trail|"
    r"route|rte|rt)\b\.?.*$",
    r"\s*[,;]?\s*\b\d{5}(-\d{4})?\s*$")]


def unmail(name):
    for rx in MAILING:
        name = rx.sub("", name)
    return name.strip(" ,;&-")


def ring_ok(coords):
    """a ring that still has an area at the 1e-5 degrees it is stored at (enc()): a sliver that rounds to a point or a
    line is left out (a Cameron County, PA parcel's 4-point ring did, 2026-12-10, and the land tiles' make_valid
    stopped on it: "Overlay input is mixed-dimension")"""
    r = [(round(x * 1e5), round(y * 1e5)) for x, y in coords]
    return len(set(r)) >= 3 and shapely.Polygon(r).area > 0


def pretty(name):
    """a name as a source spells it, in capitals or not; capitals are written as a name is (Smith John A & Mary B)"""
    n = " ".join(str(name).replace(" ", " ").split()).strip(" ,;")
    if not n or n.upper() != n or not re.search(r"[A-Z]", n):
        return n
    def word(w):
        core = re.sub(r"[^A-Za-z]", "", w)
        if core.upper() in KEEP_UPPER or (core and not re.search(r"[AEIOUY]", core.upper()) and len(core) > 1):
            return w
        w = w.lower().capitalize() if not w[:1].isdigit() else w.lower()
        w = re.sub(r"^(Mc)([a-z])", lambda m: m.group(1) + m.group(2).upper(), w)
        return re.sub(r"(['-])([a-z])", lambda m: m.group(1) + m.group(2).upper(), w)
    return " ".join(word(w) for w in n.split(" "))


def fill(tpl, props):
    """a template's {FIELD}s from a feature's properties, the field's case as the answer spells it (a layer's
    metadata may say Owner and its answers OWNER: Cherokee County, Georgia)"""
    low = {str(k).lower(): v for k, v in props.items()}
    def val(k):
        v = low.get(k.lower())
        return "" if v is None or v != v or not v else str(v).strip()   # v != v: a missing value read as NaN
    out = re.sub(r"\{([^}]+)\}", lambda m: val(m.group(1)), tpl or "")
    return " ".join(out.split())


# ---- the land layer's private land and its counties ----
LD = f"{MAP_OUT}/land_data.js"
if not os.path.exists(LD):
    print(f"{AREA}: no land_data.js (11c_land.py made none), so no parcels")
    sys.exit(0)
L = json.loads(open(LD).read().split("=", 1)[1].rstrip().rstrip(";"))
cty_names = [y[0] for y in L["y"]]
priv, priv_y, ease, ease_h, opened, others = [], [], [], [], [], []
for f in L["f"]:
    if f.get("c") != 3 or f.get("y") is None:
        # (an easement that lets the public in lies on land that is still its owner's; the rest is public land and the like)
        for q in f["r"]:
            rings = [dec(r) for r in q]
            if len(rings[0]) >= 3:
                (opened if f.get("e") and f.get("c") in (0, 1) else others).append(
                    shapely.make_valid(shapely.Polygon(rings[0], [r for r in rings[1:] if len(r) >= 3])))
        continue
    for q in f["r"]:
        rings = [dec(r) for r in q]
        if len(rings[0]) >= 3:
            priv.append(shapely.make_valid(shapely.Polygon(rings[0], [r for r in rings[1:] if len(r) >= 3])))
            priv_y.append(f["y"])
            if f.get("e"):
                ease.append(priv[-1])
                ease_h.append((L["s"][f["h"]] if f.get("h") is not None else "", L["s"][f["z"]] if f.get("z") is not None else ""))
priv = gpd.GeoSeries(priv, crs=4326).to_crs(CRS)
priv_y = np.asarray(priv_y)
ptree = shapely.STRtree(priv.values)


def areal(geoms):
    """valid polygons only: a line or a point left over from a repaired outline stops an overlay ("mixed-dimension")"""
    g = shapely.make_valid(np.asarray(geoms, dtype=object))
    for i in np.flatnonzero(~np.isin(shapely.get_type_id(g), (3, 6))):
        g[i] = shapely.union_all([p for p in shapely.get_parts(shapely.get_parts(g[i])) if p.geom_type == "Polygon"] or [shapely.Polygon()])
    return g


def flat(geoms):
    return areal(gpd.GeoSeries(geoms, crs=4326).to_crs(CRS).values) if len(geoms) else np.asarray([], dtype=object)


opened, others = flat(opened), flat(others)


def share(geoms, pieces):
    """the area of each parcel that lies on these pieces, square metres"""
    out = np.zeros(len(geoms))
    if len(geoms) and len(pieces):
        geoms, pieces = areal(geoms), areal(pieces)
        a, b = shapely.STRtree(pieces).query(geoms, predicate="intersects")
        np.add.at(out, a, shapely.area(shapely.intersection(geoms[a], pieces[b], grid_size=0.01)))
    return out


def on_private(geoms):
    """For each parcel the number of the county whose private land it is on, or -1 where it isn't private land. Its middle on
    private land decides. A middle that isn't (in a pond, which the land layer leaves blank: a parcel of 11 acres at Langers
    Pond, Connecticut, wasn't drawn, 2026-12-30; or on an easement the public may use, whose ground is still its owner's)
    is asked by area: no less of the parcel on private land or such an easement than on public land."""
    on = np.full(len(geoms), -1)
    pi, gi = ptree.query(shapely.point_on_surface(geoms), predicate="within")
    on[pi] = priv_y[gi]
    rest = np.flatnonzero(on < 0)
    if len(rest) and len(priv_y):
        g = np.asarray(geoms, dtype=object)[rest]
        mine, public_ = share(g, priv.values) + share(g, opened), share(g, others)
        ix = ptree.query_nearest(g, max_distance=NEAR_M, all_matches=False)
        ok = (mine >= public_)[ix[0]]
        on[rest[ix[0][ok]]] = priv_y[ix[1][ok]]
    return on
ease = flat(ease)
etree = shapely.STRtree(ease)


def easements(geoms):
    """For each parcel, (the holder of the easement on most of it, whether on part of it only, what kind it is where it isn't a
    conservation easement), or None. An easement counts from a tenth
    of the parcel, or 2 acres of it."""
    out = [None] * len(geoms)
    if not len(ease) or not len(geoms):
        return out
    a, b = etree.query(geoms, predicate="intersects")
    # (on a 1 cm grid, of valid outlines: two edges a hair apart stopped the whole step on lexington_va's 142,755 parcels, 2026-12-30)
    ar = shapely.area(shapely.intersection(areal(geoms)[a], ease[b], grid_size=0.01))
    by = {}
    for i, j, x in zip(a.tolist(), b.tolist(), ar.tolist()):
        d = by.setdefault(i, {})
        d[ease_h[j]] = d.get(ease_h[j], 0) + x
    for i, d in by.items():
        whole, x = shapely.area(geoms[i]), sum(d.values())
        if x >= min(0.1 * whole, 8094):
            h, z = max(d, key=d.get)
            out[i] = (h, x < 0.9 * whole, z)
    return out
here = set(cty_names[i] for i in set(priv_y.tolist()))

# ---- the water: the map's streams (05_score's reaches, every range) and its lakes' shores ----
water = []
for p in glob.glob(f"{MAP_OUT}/*/streams_scored.gpkg"):
    water += list(gpd.read_file(p, columns=[]).to_crs(CRS).geometry.values)
if os.path.exists(f"{SHARED_DERIVED}/lakes.gpkg"):
    water += list(gpd.read_file(f"{SHARED_DERIVED}/lakes.gpkg", columns=[]).to_crs(CRS).geometry.boundary.values)
water = [g for g in water if g is not None and not g.is_empty]
wtree = shapely.STRtree(water)
x0, y0, x1, y1 = shapely.total_bounds(np.asarray(water, dtype=object)) if water else (0, 0, 0, 0)


def cells():
    """the ground within TOUCH_M of the water, CELL_M by CELL_M, as (the cell, its band as an Esri polygon in degrees)
    (a cell with too much in it as four smaller ones). The 30 m band is drawn here, valid, and sent as it is: a server asked to buffer the lines
    itself (a distance query) refused some cells, its own buffer being invalid ("24144: ... the instance is not valid",
    ArcGIS Online, 2026-11-25), even where the cell held no parcel at all"""
    def esri(bx):
        ix = wtree.query(bx.buffer(TOUCH_M), predicate="intersects")
        if not len(ix):
            return []
        band = shapely.union_all([water[i] for i in ix]).simplify(5).buffer(TOUCH_M, quad_segs=4)
        band = shapely.make_valid(shapely.intersection(band, bx).simplify(4))
        band = gpd.GeoSeries([band], crs=CRS).to_crs(4326).iloc[0]
        try:
            band = shapely.set_precision(band, 1e-6)          # what is sent: to 1e-6 degrees, valid
        except shapely.errors.GEOSException:                # a hole GEOS can't place on that grid: sent as it is
            pass
        band = shapely.make_valid(band)
        rings = []
        for part in getattr(band, "geoms", [band]):
            if part.geom_type != "Polygon" or part.is_empty:
                continue
            part = shapely.geometry.polygon.orient(part, sign=-1.0)       # Esri: outer rings clockwise, holes not
            rings += [[[round(x, 6), round(y, 6)] for x, y in r.coords] for r in [part.exterior, *part.interiors]]
        if not rings:
            return []
        js = json.dumps({"rings": rings, "spatialReference": {"wkid": 4326}}, separators=(",", ":"))
        if len(js) <= MAX_GEOM or bx.length < 800:
            return [(bx, js)]
        a, b, c, d = bx.bounds
        mx, my = (a + c) / 2, (b + d) / 2
        return [j for q in (shapely.box(a, b, mx, my), shapely.box(mx, b, c, my), shapely.box(a, my, mx, d),
                            shapely.box(mx, my, c, d)) for j in esri(q)]
    out = []
    for x in np.arange(x0, x1, CELL_M):
        for y in np.arange(y0, y1, CELL_M):
            out += esri(shapely.box(x, y, x + CELL_M, y + CELL_M))
    return out


_INFO = {}


def layer_info(url):
    """(answers GeoJSON, pages, object id field): what the layer's server can do. An older ArcGIS Server (10.31: Clinton
    County, PA, 2026-12-10) answers only Esri JSON ("Output format not supported") and may not page; asked as for
    GeoJSON, each cell went through every retry and pause, hours a map. Some servers refuse a field list without the
    object id field (Spotsylvania County, VA, 11.5, 2026-12-10: "Failed to execute query" for outFields=FULLNAME, the
    same query answered with FULLNAME,ESRI_OID), so every query asks for it too. Unreadable: (GeoJSON, paged, None)."""
    if url not in _INFO:
        try:
            js = netfetch.fetch("GET", url, tries=2, pause=5, timeout=60, headers=UA, params={"f": "json"},
                                ok=lambda r: r.ok and isinstance(r.json(), dict) and "error" not in r.json()).json()
            fmts = str(js.get("supportedQueryFormats", "")).lower()
            adv = js.get("advancedQueryCapabilities")
            pages = adv.get("supportsPagination", True) if isinstance(adv, dict) else not js.get("currentVersion")
            oid = js.get("objectIdField") or next((f.get("name") for f in js.get("fields") or []
                                                   if f.get("type") == "esriFieldTypeOID"), None)
            _INFO[url] = ("geojson" in fmts or not fmts, bool(pages), oid)
        except (netfetch.FetchError, netfetch.NetworkDown, ValueError):
            _INFO[url] = (True, True, None)
    return _INFO[url]


def esri_geojson(js):
    """Esri JSON features as GeoJSON ones: polygons from rings (clockwise rings outer, the others holes of the outer
    ring that holds them), the attributes as properties, the object id as the feature's id"""
    oid = js.get("objectIdFieldName") or "OBJECTID"
    out = []
    for f in js.get("features", []):
        a, g = f.get("attributes") or {}, f.get("geometry") or {}
        outer, holes = [], []
        for ring in g.get("rings") or []:
            if len(ring) < 4:
                continue
            lr = shapely.LinearRing(ring)
            (holes if lr.is_ccw else outer).append(ring)
        polys = [[o] for o in outer]
        for h in holes:
            hp = shapely.Point(h[0])
            tgt = next((p for p in polys if shapely.Polygon(p[0]).contains(hp)), None)
            (tgt.append(h) if tgt is not None else polys.append([h[::-1]]))
        geom = None if not polys else ({"type": "Polygon", "coordinates": polys[0]} if len(polys) == 1
                                       else {"type": "MultiPolygon", "coordinates": polys})
        out.append({"type": "Feature", "id": a.get(oid), "properties": a, "geometry": geom})
    return out


def with_oid(url, params):
    """params with the layer's object id field added to outFields (see layer_info)"""
    oid, fl = layer_info(url)[2], params.get("outFields", "")
    if not oid or fl == "*" or oid in fl.split(","):
        return params
    return dict(params, outFields=f"{fl},{oid}" if fl else oid)


def query(url, params, what):
    """every feature an ArcGIS layer answers to params (POST), page by page (Esri JSON, converted, where the server
    answers no GeoJSON)"""
    conv = params.get("f") == "geojson" and not layer_info(url)[0]
    params = with_oid(url, params)
    if conv:
        params = dict(params, f="json")
    feats, off, size = [], 0, 1000
    while True:
        try:
            r = netfetch.fetch("POST", f"{url}/query", tries=4, timeout=300, headers=UA,
                               data=dict(params, resultOffset=off, resultRecordCount=size),
                               ok=lambda r: r.ok and ("features" in r.json()))
        except netfetch.FetchError:
            if size <= 50:
                raise
            size //= 4
            continue
        js = r.json()
        fs = esri_geojson(js) if conv else js["features"]
        feats += fs
        more = js.get("exceededTransferLimit") or js.get("properties", {}).get("exceededTransferLimit")
        if len(fs) < size and not more:
            return feats
        if not fs:
            return feats
        off += len(fs)


def by_ids(url, params):
    """A cell's parcels by their ids, for a server that refuses the cell as a whole: ArcGIS Online can't hand over a
    parcel whose stored outline is invalid within a spatial query ("24144: ... the instance is not valid"), but takes
    the same parcels by id. A chunk it still refuses is halved until the parcel it can't give is alone, and that one
    is left out. A first chunk refused parcel by parcel is the query itself refused, not single parcels: FetchError
    then, at once, instead of a try for every parcel of the map (hours)."""
    params = with_oid(url, params)
    js = netfetch.fetch("POST", f"{url}/query", tries=3, timeout=300, headers=UA,
                        data=dict(params, returnIdsOnly="true", returnGeometry="false", f="json"),
                        ok=lambda r: r.ok and "objectIds" in r.json()).json()
    ids, out, lost = sorted(js.get("objectIds") or []), [], []
    gj = layer_info(url)[0]
    def get(chunk):
        try:
            r = netfetch.fetch("POST", f"{url}/query", tries=2, pause=5, timeout=300, headers=UA,
                               data=dict(objectIds=",".join(map(str, chunk)), outFields=params["outFields"],
                                         returnGeometry="true", outSR=4326, f="geojson" if gj else "json"),
                               ok=lambda r: r.ok and "features" in r.json())
            out.extend(r.json()["features"] if gj else esri_geojson(r.json()))
        except netfetch.FetchError:
            if len(chunk) == 1:
                lost.append(chunk[0])
            else:
                get(chunk[:len(chunk) // 2]); get(chunk[len(chunk) // 2:])
    for i in range(0, len(ids), 200):
        get(ids[i:i + 200])
        if i == 0 and len(ids) > 1 and len(lost) == min(200, len(ids)):
            raise netfetch.FetchError(f"{url}: no parcel of the first {len(lost)} ids answered")
    return out, lost


def fields_of(*tpls):
    return sorted({m for t in tpls for m in re.findall(r"\{([^}]+)\}", t or "")})


def fetch_source(src, geoms, only=()):
    """the source's parcels near the water: GeoJSON features in the map's CRS. only: the counties the cells were
    picked for, when they are fewer than the map's (part of the copy's name, so a county added later is fetched)"""
    join_poly = (src["join"] or "").split("=")[0] if src["table"] else ""
    flds = ",".join(fields_of(src["owner"], src["co_owner"]) if not src["table"] else [join_poly])
    def run():
        got, seen, unread, dropped = [], set(), 0, 0
        for n, g in enumerate(geoms):
            # in degrees: ArcGIS Online can't project a parcel whose stored outline is invalid ("24144: ... the
            # instance is not valid"), and then refuses the whole cell; it hands the same parcels over in degrees
            params = dict(where=src["where"] or "1=1", geometry=g, geometryType="esriGeometryPolygon", inSR=4326,
                          spatialRel="esriSpatialRelIntersects", outFields=flds, returnGeometry="true", outSR=4326,
                          f="geojson")
            fs = None
            try:
                if not layer_info(src["url"])[1]:       # a server that can't page: by ids from the start
                    raise netfetch.FetchError("no paging")
                fs = query(src["url"], params, src["key"])
            except netfetch.FetchError:
                try:                        # the cell refused as a whole: its parcels one chunk of ids at a time
                    fs, lost = by_ids(src["url"], params)
                    dropped += len(lost)
                except netfetch.FetchError:
                    fs = None
            if fs is None:
                unread += 1
                if unread > max(3, len(geoms) // 10):
                    raise netfetch.FetchError(f"{unread} of the first {n + 1} cells unread")
                continue
            for f in fs:
                k = f.get("id") if f.get("id") is not None else json.dumps(f.get("geometry"))[:200]
                if k not in seen:
                    seen.add(k); got.append(f)
            netfetch.wait(0.2, src["url"])  # gently: one server, hundreds of cells
        if dropped:
            netfetch.note(f"{src['name']}: {dropped} parcels the server can't hand over (invalid outlines) left out")
        if unread:
            netfetch.note(f"{src['name']}: {unread} of {len(geoms)} cells of water unread; parcels there have no names")
        return netfetch.Partial(got, f"{unread} cells unread") if unread else got
    whole = f"parcels-{netfetch.key(src['url'], src['where'], flds, AREA, TOUCH_M, 4326)}"     # every cell of the map
    name = f"parcels-{netfetch.key(src['url'], src['where'], flds, AREA, TOUCH_M, 4326, *sorted(only))}" if only else whole
    got = netfetch.fresh_copy(name, FRESH_DAYS)
    src["read"] = name
    if got is None and only:          # a copy asked for every cell holds these too (11d before 2026-12-03)
        got = netfetch.fresh_copy(whole, FRESH_DAYS)
        src["read"] = name if got is None else whole
    return got if got is not None else netfetch.last_good(name, run, f"{src['name']} ({src['publisher']})",
                                                          also=[whole] if only else [])


def join_table(src, feats):
    """the owner fields of a joined table, onto each feature by its key. join "POLY=TABLE", with ~dash: the table's key
    is spaced where the polygons' is dashed (the whole table is read once); with ~num: the key is a number field, sent
    to the server unquoted (VGIN's VGIN_QPID: a quoted number is refused, HTTP 400, 2026-12-03)"""
    pf, rest = src["join"].split("=")
    tf, dash, num = rest.split("~")[0], rest.endswith("~dash"), rest.endswith("~num")
    def norm(v):
        v = str(v if v is not None else "").strip()
        if num:
            try:
                return str(int(float(v)))
            except ValueError:
                return ""
        return "-".join(v.split()) if dash else v
    keys = sorted({norm(f["properties"].get(pf)) for f in feats} - {""})
    tflds = ",".join(sorted(set(fields_of(src["owner"], src["co_owner"])) | {tf}))
    def run():
        rows = {}
        if dash:          # a spaced key can't be matched in SQL: the whole table, once
            for f in query(src["table"], dict(where="1=1", outFields=tflds, returnGeometry="false", f="json"), src["key"]):
                a = f.get("attributes", {})
                rows.setdefault(norm(a.get(tf)), a)
        else:
            for i in range(0, len(keys), 150):
                part = ",".join(k if num else "'" + k.replace("'", "''") + "'" for k in keys[i:i + 150])
                for f in query(src["table"], dict(where=f"{tf} IN ({part})", outFields=tflds, returnGeometry="false",
                                                  f="json"), src["key"]):
                    a = f.get("attributes", {})
                    rows.setdefault(norm(a.get(tf)), a)
        return {"keys": "*" if dash else keys, "rows": rows}
    name = f"parcels-{netfetch.key(src['table'], tflds, AREA)}"
    got = netfetch.fresh_copy(name, FRESH_DAYS)        # a copy asked for these parcels' keys, or the whole table
    if got is None or not (got.get("keys") == "*" or set(keys) <= set(got.get("keys") or [])):
        got = netfetch.last_good(name, run, f"{src['name']}: owner table")
    rows = got["rows"]
    for f in feats:
        f["properties"].update(rows.get(norm(f["properties"].get(pf)), {}))
    return feats


def as_of(src, mine):
    """The day of the record for each of these counties, {county: words}: the source row's own (as_of), or what its fields say
    (day, parcelsrc.day_ask), or the day the layer's data were last changed (dataLastEditDate; lastEditDate moves when
    somebody changes a setting: DeKalb County's data are of June 2025, its settings of August 2026), or the day it was
    read. One small request a layer."""
    if src["as_of"]:
        return dict.fromkeys(mine, src["as_of"])
    read = netfetch.copy_day(src.get("read") or "") or dt.date.today()
    none = f"read {read:%b} {read.day}, {read.year}"
    ask = parcelsrc.day_ask(src)
    names = sorted(parcelsrc.short(c) for c in mine)

    def stats(by, where="1=1", geom=None, out=None):
        q = {"f": "json", "where": where, "returnGeometry": "false", "groupByFieldsForStatistics": ",".join(by), "outStatistics": json.dumps(out)}
        if geom:
            q |= {"geometry": geom, "geometryType": "esriGeometryEnvelope", "inSR": 4326, "spatialRel": "esriSpatialRelIntersects"}
        js = netfetch.fetch("GET", f"{src['url']}/query", tries=2, timeout=90, headers=UA, params=q).json()
        if "features" not in js:
            raise netfetch.FetchError(str(js.get("error"))[:120])
        return [{k.lower(): v for k, v in f["attributes"].items()} for f in js["features"]]

    def run():
        if ask and ask[0] == "years":
            b = gpd.GeoSeries([shapely.box(x0, y0, x1, y1)], crs=CRS).to_crs(4326).total_bounds
            return {"rows": stats(ask[1], geom=",".join(f"{v:.4f}" for v in b), out=[{"statisticType": "count", "onStatisticField": ask[1][0], "outStatisticFieldName": "n"}])}
        if ask:
            where = f"{ask[2]} in ({','.join(chr(39) + n.replace(chr(39), chr(39) * 2) + chr(39) for n in names)})" if ask[2] else "1=1"
            return {"rows": stats([ask[2]] if ask[2] else [], where, out=[{"statisticType": "max", "onStatisticField": ask[1][0], "outStatisticFieldName": "newest"}])}
        js = netfetch.fetch("GET", src["url"], tries=3, timeout=60, headers=UA, params={"f": "json"}).json()
        e = js.get("editingInfo") or {}
        return {"t": e.get("dataLastEditDate") or e.get("lastEditDate")}
    try:
        name = f"parcels-day-{netfetch.key(src['url'], src.get('day') or '', *(names if ask and ask[2] else [AREA] if ask else []))}"
        got = netfetch.fresh_copy(name, FRESH_DAYS) or netfetch.last_good(name, run, f"{src['name']}: its date")
    except Exception as e:          # noqa: BLE001 (the date is a nicety)
        netfetch.note(f"{src['name']}: no day of its record ({type(e).__name__}: {str(e)[:100]})")
        return dict.fromkeys(mine, none)
    says, today = lambda ms: parcelsrc.day_says(ms, read, today) or none, dt.date.today()
    if ask and ask[0] == "years":
        a, b = (f.lower() for f in ask[1])
        return dict.fromkeys(mine, parcelsrc.years_say(got["rows"], a, b, today.year) or none)
    if ask and ask[2]:
        by = {str(r.get(ask[2].lower()) or "").strip().lower(): r.get("newest") for r in got["rows"]}
        return {c: says(by.get(parcelsrc.short(c).lower())) for c in mine}
    return dict.fromkeys(mine, says(got["rows"][0].get("newest") if ask and got["rows"] else got.get("t")))


# ---- each source used for a county under this map: named in its row, or a statewide row's state ("*, NC": every
# county of it the land layer finds, so a new map needs no list; parcelsrc.py) ----
GAPS = parcelsrc.gaps()
SRC = [s for s in parcelsrc.sources() if any(parcelsrc.covers(s, c, GAPS) for c in here)]
for c in sorted(here):
    st_, why = parcelsrc.status(c, SRC, GAPS)
    if st_ == "missing":
        netfetch.note(f"{c}: no parcel layer in parcel_sources.csv and no reason in parcel_gaps.csv (owner names missing)")
if not SRC or not water:
    print(f"{AREA}: no parcel source for its counties" if water else f"{AREA}: no water, so no parcels")
    sys.exit(0)
cells_ = cells()
geoms = [j for _, j in cells_]
ctree = shapely.STRtree([b for b, _ in cells_])
print(f"{AREA}: {len(geoms):,} cells of water; sources: {', '.join(s['key'] for s in SRC)}")


def cells_for(mine):
    """the cells holding private land of these counties: a county's layer is asked only about its own ground (a map of
    67 counties and some 30 county layers would send each layer every cell otherwise); all cells -> ()"""
    ys = [i for i, n in enumerate(cty_names) if n in mine]
    hit = sorted(set(ctree.query(priv.values[np.isin(priv_y, ys)], predicate="intersects")[1].tolist()))
    return (geoms, ()) if len(hit) == len(geoms) else ([geoms[i] for i in hit], tuple(sorted(mine)))
S_, SI = [], {}
def s_(x):
    if x not in SI:
        SI[x] = len(S_); S_.append(x)
    return SI[x]
sources, out, stats = [], [], []
under = {}          # a parcel's number: [the holder of the easement it lies on, 1 where on part of it]
yn = {}             # county: [parcels named, withheld], for the audit's parcel_coverage.py (kept in land_core.js)
for src in SRC:
    mine = {c for c in here if parcelsrc.covers(src, c, GAPS)}
    try:
        g_, only = cells_for(mine)
        feats = fetch_source(src, g_, only) if g_ else []
        if src["table"]:
            feats = join_table(src, feats)
    except Exception as e:          # noqa: BLE001 (a source that can't be read: its parcels are left out)
        netfetch.note(f"{src['name']} ({src['publisher']}) not read ({type(e).__name__}: {str(e)[:120]}); "
                      "its counties show private land without owner names")
        continue
    if not feats:
        stats.append((src["key"], 0, 0)); continue
    g = gpd.GeoDataFrame.from_features(feats, crs=4326).to_crs(CRS)
    g = g[g.geometry.notna() & ~g.geometry.is_empty].copy()
    g["geometry"] = shapely.make_valid(g.geometry.values)
    g = g[g.geometry.geom_type.isin(["Polygon", "MultiPolygon"])]
    on = on_private(g.geometry.values)
    withheld = set(w.strip().lower() for w in src["withheld"].split(";") if w.strip())
    held, days = easements(g.geometry.values), as_of(src, mine)
    # a publisher's attribution sentence with the day the layer was read in it (Colorado asks for "accessed on [DATE]")
    lic = src["licence"].replace("[DATE]", f"{dt.date.today():%B} {dt.date.today().day}, {dt.date.today().year}")
    # (a statewide layer's counties hand their parcels in on days of their own: a row for each day)
    si, row_ = {}, {}
    for c in sorted(mine):
        if days[c] not in row_:
            row_[days[c]] = len(sources)
            sources.append([src["name"], src["publisher"], lic, days[c], src["terms"], src["key"]])
        si[c] = row_[days[c]]
    keep, names = [], []
    for i, (props, y) in enumerate(zip(g.drop(columns="geometry").to_dict("records"), on)):
        if y < 0 or cty_names[y] not in mine:
            continue
        o, co = fill(src["owner"], props), fill(src["co_owner"], props)
        if not o:
            continue
        if o.lower() in withheld or WITHHELD.match(o):
            names.append("")               # withheld by law: the popup says so
        else:
            o = re.sub(r"\s*(&|\band)\s*$", "", unmail(o), flags=re.I)  # an owner field that runs on into the next
            co = re.sub(r"^\s*(&|and\b)\s*", "", unmail(co), flags=re.I)
            if not o:
                continue                       # the owner field held only a mailing address: no name to show
            names.append(pretty(o) + (" & " + pretty(co) if co and co.lower() not in o.lower() else ""))
        keep.append(i)
    # in 2D: a layer may answer with heights (x, y, z), which the rings below are not written with
    simp = shapely.simplify(shapely.force_2d(g.geometry.values[keep]), SIMPLIFY_M)
    labs = [shapely.ops.polylabel(max(getattr(p, "geoms", [p]), key=lambda q: q.area), 2) if not p.is_empty
            else shapely.Point() for p in simp]
    G = gpd.GeoSeries(simp, crs=CRS).to_crs(4326).values
    P = gpd.GeoSeries(labs, crs=CRS).to_crs(4326).values
    kept = 0
    for gi_, lab, name, i in zip(G, P, names, keep):
        rings = []
        for part in getattr(gi_, "geoms", [gi_]):
            if part.is_empty or part.geom_type != "Polygon" or not ring_ok(part.exterior.coords):
                continue
            rings.append([enc(part.exterior.coords[:-1])] + [enc(r.coords[:-1]) for r in part.interiors if ring_ok(r.coords)])
        if not rings or lab.is_empty:
            continue
        if held[i]:
            under[str(len(out))] = [held[i][0], int(held[i][1])] + ([held[i][2]] if held[i][2] else [])
        out.append([rings, round(lab.y * 1e5), round(lab.x * 1e5), s_(name), si[cty_names[int(on[i])]], int(on[i])])
        yn.setdefault(cty_names[int(on[i])], [0, 0])[0 if name else 1] += 1
        kept += 1
    stats.append((src["key"], len(g), kept))

if not out:
    print(f"{AREA}: no parcels kept"); sys.exit(0)
data = {"built": dt.date.today().isoformat(), "touch_m": TOUCH_M, "s": S_, "src": sources, "yn": yn, "ez": under, "f": out}
public = publicowner.mark(data)     # a town's, county's or other public body's parcel that PAD-US lacks: drawn as public
with open(OUT, "w") as f:
    f.write("window.PARCELS=" + json.dumps(data, separators=(",", ":"), ensure_ascii=False) + ";\n")
named = sum(1 for p in out if S_[p[3]])
print(f"{AREA}: parcels_data.js {os.path.getsize(OUT) / 1e6:.2f} MB: {len(out):,} parcels ({named:,} named, "
      f"{len(out) - named:,} withheld), {len(S_):,} names, {public:,} a public body's, a base's or a tribe's, {len(under):,} on an easement | " + "; ".join(f"{k} {n:,} fetched, {m:,} kept" for k, n, m in stats))
