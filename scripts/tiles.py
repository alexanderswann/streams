"""Vector tiles for the area maps (tile-based loading, the user 2026-11-30: one map for a 3-3.5-hour drive from
Lexington, opening on a phone as fast as today's; "Move all maps to tiles"). Run at the end of 06_map.py on what it
wrote (map3d_data.js, map3d_layers.js, routes_data.js), into the same folder:
  map.pmtiles     the drawn layers as vector tiles (tilelib.py: MVT in one PMTiles file, read by HTTP range requests),
                  MapLibre zooms 5-13 (512 px tiles; deeper zooms reuse 13): each reach from the zoom its drainage or
                  fish score earns (stream_minzoom), with what the style, the filters, Similar streams, the hover label
                  and the profile link read; numbers as exact whole numbers (SCALE, xi/yi), the calendar colours as
                  24 characters (hm; hs the stocked score's, stocked.py);
  detail.pmtiles  what only a popup reads (the long texts, the score's and calendar's inputs, the route; the html of
                  drops, lakes, falls, trout records), gzip JSON per zoom-12 tile of the feature's point: one small
                  range request per tap. With the tile's properties it gives the very record the data has;
  map3d_core.js   the rest of MAP3D (labels, drainage list, gauges and the small layers), loaded at the start as now;
  land.pmtiles,   the land ownership layer's pieces and private parcels with their owners' names, and the tables
  land_core.js    its popups read (land(): map_land.js reads them once the layer is turned on);
  relief.pmtiles  the "DEM color relief" overlay, each range's hillshade.png as raster tiles (relief());
  index.js        per reach outside lakes: miles, fish score, drainage, flow, species, gradient, lower end, order (the
                  filters' and Similar streams' mile counts), loaded after the first view;
  names.js        the map search's names (mapsearch.py: streams, lakes, falls, access points, gauges, drainages, and
                  the Census's places and ZIP codes nearby), loaded the first time the search is used.
The pages read them through lib/streams/map_tiles.js. A layer added to TILED needs its own key there as the page's
source name (map3d.html: src(k, D[k])). Usage: tiles.py <area output folder>"""
import gzip, io, json, math, os, re, sys, time
import numpy as np
import shapely
from shapely.geometry import shape

sys.path.insert(0, os.path.dirname(__file__))
import accesswords
import deadlinks
import mapsearch
import tilelib
import troutcal
import stocked

# the layers drawn from tiles: name -> (minzoom, maxzoom, simplify, popup-only keys moved to detail)
TILED = {
    "trails": (10, 13, 2.0, ()),                     # per trail from its rank (map3d.html MINZ)
    "roads": (10, 13, 2.0, ()),                      # per road from its class (map3d.html ROAD)
    "parking": (11, 13, 0, ()),
    "trailheads": (11, 13, 0, ()),
    # the drops found in the terrain (06_map.py): the top's icon, label and filter keys in the tile, its card's with the
    # tap; its pool and the creek between them carry the drop's number (di) and its detail key (dk: below)
    "drops": (10, 13, 0, ("html", "cr", "akm", "run", "wc", "sn", "pm", "kf", "ucf", "why")),
    "drop_pools": (10, 13, 0, ()),
    "drop_links": (10, 13, 0, ()),
    "wild_trout_waters": (9, 13, 3.0, ()),
    "non_fs_land": (9, 13, 4.0, ()),
    "cpad_restricted": (10, 13, 4.0, ()),
    "lakes": (8, 13, 1.0, ("html",)),
    "forks": (5, 13, 2.0, ()),
    "divides": (5, 13, 2.0, ()),
    "pct": (6, 13, 2.0, ()),
    "closures": (9, 13, 2.0, ()),
    "lake_depth": (10, 13, 2.0, ()),
    "fires": (8, 13, 2.0, ()),
    "critical_habitat": (8, 13, 2.0, ()),
    # the waterfalls and swimming holes from the area's opening view (2026-12-01, the user's option 3 of falls-swim): a few
    # hundred points; the creek a card reads (06_map.py: cr, akm, wc, th, ap, dr) comes with the tap
    "falls": (5, 13, 0, ("html", "nb", "cr", "akm", "wc", "th", "ap", "dr", "wr", "wn")),
    # the unmapped finds (05f: wy its why, pl pm its pool); pq, pt: the profile their card's "See it on the creek
    # profile" opens and the drop's own point it opens at (06_map.py), with the tap
    "unmapped": (5, 13, 0, ("cr", "akm", "wc", "th", "ap", "dr", "wr", "wn", "run", "wy", "pl", "pm", "pq", "pt")),
    "trout": (10, 13, 0, ("html",)),
    "barriers": (10, 13, 0, ("html",)),              # the fish barriers (11g_barriers.py): thousands on a map
    "bedrock": (8, 13, 4.0, ()),                     # the rock classes (11f_bedrock.py), from zoom 8 as the land layers
}
# kept in map3d_core.js: gauges (map_gauges.js recolours them in place), springs, wilderness, closure_areas (small)
# a reach's own keys kept in its tile (style, filters, specs, Similar streams, hover label, profile link, detail key)
# the scores a choice colours the map by: the fish score, stocked, native, bigger, and one kind alone (troutkinds.py)
SCORES = ["fs", "ss", "ns", "bs", "kb", "kn", "kr", "kc"]
TILE_KEYS = ["n", "d", "k", "o", "c", *SCORES, "fl", "a", "q", "gr", "le", "sp", "ssp", "spn", "np", "g", "lk",
             "shut", "dm", "va"]                        # the drive in minutes (creekfacts.py), for the drive time filter
LOW_DROP = {"k", "fl", "np", "g"}                      # left out of the tiles below zoom 9 (the popup gets them from detail)
# numbers kept as whole numbers in the tiles (smaller, and exact: x / scale gives the very double JSON did); the page
# divides them back (map_tiles.js SCALE)
SCALE = {"a": 100, "q": 100, "gr": 10}
MINZ_TRAIL = {1: 10, 2: 11, 3: 12, 4: 13}
LO_SIMPLIFY = 8.0            # streams-lo: one pixel (tile units, 4096 to a 512 px tile), its lines being thin
LO_KEYS = ("o", "cd", *SCORES, "hm", "hs", "d")   # streams-lo: what map3d.html colours and widens it by, and the focus
# streams-lo's scores (fs, ss and each half-month's in hm, hs) are kept only as the step of the fish colours they fall in
# (map3d.html rampX: gray under LOW, then six steps to 100), as the step's middle: the same colour, a width within 0.1 px.
# Reaches that then draw alike are one feature in a tile (2026-12-28: the opening tile was 1.1 MB, nearly all this layer)
LO_LOW, LO_STEPS = 15, 6
MINZ_ROAD = {"dirt": 11}
# the trout calendar's "When" colours: each half-month's fish score x calendar score (map_calendar.js fishIn, the same
# sum in troutcal.calendar), 0-100, one character each (ALPHA[v]); map3d.html reads them with
# ["index-of", ["slice", ["get", "hm"], h, h + 1], ALPHA]
ALPHA = "".join(chr(c) for c in range(35, 126) if c != 92) + "".join(chr(c) for c in range(0xC0, 0xCB))
assert len(ALPHA) == 101
DETAIL_Z = 12


def lo_step(v):
    """The middle of the fish colours' step a score falls in (LO_STEPS above)."""
    w = (100 - LO_LOW) / LO_STEPS
    return LO_LOW // 2 if v < LO_LOW else int(round(LO_LOW + w * (min(LO_STEPS - 1, int((v - LO_LOW) / w)) + 0.5)))


LO_CHAR = {c: ALPHA[lo_step(i)] for i, c in enumerate(ALPHA)}


def lo_props(p):
    """A reach's props in streams-lo: LO_KEYS, its scores as steps."""
    r = {k: p[k] for k in LO_KEYS if k in p}
    for k in SCORES:
        if r.get(k) is not None:
            r[k] = lo_step(r[k])
    for k in ("hm", "hs"):
        if r.get(k):
            r[k] = "".join(LO_CHAR[c] for c in r[k])
    return r


def dam_groups(today, n, small):
    """the small streams (small: their numbers) below dams, grouped by the gauges today's look of them hangs on (today_data.js: the stretch's own
    or its river's, whether that one only warns, and the second one): [[numbers]]. Each group's zoomed-out lines carry its number in w,
    so the page grays just them where a gauge is silent. Without it such a line is known by all it carries (todaylive.small_lines),
    and 1 to 3 % of the ordinary small lines, alike in every field, turned gray with it (2026-12-30). [] without that file, or another map's"""
    if not today or today.get("n") != n:
        return []
    digit = {c: i for i, c in enumerate(c for c in map(chr, range(35, 126)) if c != "\\")}

    def by_river(rows):
        o = {}
        for r in rows or []:
            v = 0
            for d in r[1].split(","):
                v += int(d, 36)
                o[v] = (r[0], r[3] if len(r) > 3 else 0)
        return o
    own, rv, rv2 = {int(i): s for i, s in today["own"].items()}, by_river(today.get("rv")), by_river(today.get("rv2"))
    out = {}
    for i in map(int, small):
        if digit[today["cols"]["f"][i]] % 8 & 4:
            out.setdefault((own.get(i, ""), rv.get(i, ("", 0)), rv2.get(i, ("", 0))[0]), []).append(i)
    return [q for _, q in sorted(out.items())]


def load_js(path):
    """A data file 06_map.py writes ("window.X = {...};" or "if (...) Object.assign(..., {...});"), plain or packed."""
    for p in (path, path + ".gz"):
        if os.path.exists(p):
            raw = open(p, "rb").read()
            if raw[:2] == b"\x1f\x8b":
                raw = gzip.decompress(raw)
            s = raw.decode()
            i = s.index("{")
            return json.JSONDecoder().raw_decode(s, i)[0]
    return None


def land_letter(p):
    """Whose land a reach's banks are, in a letter, for the page's public access filter (map_filter.js): creekfacts.py's "la" without
    its share (o public, h part public, p private, r limited), c where the land is closed to the public. None: no land record."""
    return "c" if p.get("shut") is not None else (p.get("la") or "")[:1] or None


# what the page's widths, filters, focus and similar streams read of a reach (map3d.html, map_filter.js), for lines that follow a creek from tiles of
# their own (11h_public.py's banks): they carry the reach's number as their id too, which the filters by type and by the state's list go by
ALONG = ("n", "d", "k", "o", *SCORES, "a", "q", "gr", "le", "sp", "ssp", "spn", "dm", "ld")


def along(p):
    return {k: v for k, v in {**p, "ld": land_letter(p)}.items() if k in ALONG and v not in (None, "")}


def stream_minzoom(p):
    """The zoom a reach is first drawn from (MapLibre zooms, 512 px tiles): every reach from 10; before that by drainage
    (km2) and fish score (or stocked score, the better), sized so a phone's view holds at most about 7,000 reaches at the Lexington map's density
    (z6 view ~280,000 km2: a >= 1,500; z7 ~71,000: >= 600; z8 ~18,000: >= 40 or fish 85+; z9 ~4,400: >= 5 or fish 65+)."""
    a, fs = p.get("a") or 0, max(p.get("fs") or 0, p.get("ss") or 0)      # the better of the two scores (stocked.py)
    z = 10
    for zz, km2 in ((9, 5), (8, 40), (7, 600), (6, 1500), (5, 3000)):
        if a >= km2:
            z = zz
    for zz, f in ((9, 65), (8, 85)):
        if fs >= f:
            z = min(z, zz)
    return z


def small_from(lines, orders, first):
    """The zoom each small creek's own thin line begins at (streams-lo): the first of all, but a headwater (order 1) only where it is a pixel long,
    all its reaches together with those they meet (judged reach by reach, 17 % of Vermont's creeks by length were missing at zoom 7, 2026-12-30).
    The user keeps the small creeks visible at every zoom (2026-12-01; again 2026-12-30, against Andrew's "hide until zoomed in"):
    tests/test_small_creeks.py holds it."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    merc, z = tilelib.to_merc(lines), np.full(len(lines), first)
    one = np.flatnonzero([(o or 1) <= 1 for o in orders])
    if len(one):
        ends = np.concatenate([shapely.get_coordinates(shapely.get_point(merc[one], k)) for k in (0, -1)])
        node = np.unique(np.round(ends, 1), axis=0, return_inverse=True)[1].ravel()
        a, b, n = node[:len(one)], node[len(one):], int(node.max()) + 1
        water = connected_components(coo_matrix((np.ones(len(one)), (a, b)), shape=(n, n)), directed=False)[1][a]
        long = np.bincount(water, shapely.length(merc[one]))[water]
        z[one] = np.clip(np.ceil(np.log2(2 * tilelib.HALF / (512 * np.maximum(long, 1.0)))), first, 13).astype(int)
    return z


IDX = [*SCORES, "a", "q", "sp", "ssp", "spn", "gr", "le", "o", "dm", "ld", "shut"]      # (shut: closed to the public, which the creek list leaves out)


def miles(g):
    """map_filter.js count(): the reach's length in miles, the same sum."""
    parts = g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]] if g["type"] == "LineString" else []
    s = 0.0
    for c in parts:
        for i in range(1, len(c)):
            k = math.cos((c[i - 1][1] + c[i][1]) * math.pi / 360)
            s += math.hypot((c[i][0] - c[i - 1][0]) * 69.172 * k, (c[i][1] - c[i - 1][1]) * 68.703)
    return s


def mix(h, t):
    """map3d.html's colour toward white by t (until 2026-11-30 worked out in the page; JavaScript's Math.round)."""
    return "#" + "".join(f"{math.floor(v + (255 - v) * t + 0.5):02x}" for v in (int(h[i:i + 2], 16) for i in (1, 3, 5)))


def dark(h, t):
    """map3d.html's label colour: the colour darkened by t (Math.round, as there)."""
    return "#" + "".join(f"{math.floor(v * (1 - t) + 0.5):02x}" for v in (int(h[i:i + 2], 16) for i in (1, 3, 5)))


def routes_resolver(R):
    """map_routes.js's route(): a reach's runs [{k, g (encoded polyline of [lat, lon] 1e-5)}] and its text."""
    if not R:
        return lambda lake, i: None
    segs = {}
    up = lambda s: s - R["p"][s] if R["p"][s] else -1

    def dec(st, lat, lon):
        out, i = [], 0
        while i < len(st):
            vals = []
            for _ in range(2):
                r = sh = 0
                while True:
                    b = ord(st[i]) - 63; i += 1
                    r |= (b & 31) << sh; sh += 5
                    if b < 32:
                        break
                vals.append(~(r >> 1) if r & 1 else r >> 1)
            lat += vals[0]; lon += vals[1]
            out.append((lat, lon))
        return out

    def seg(s):
        chain, x = [], s
        while x >= 0 and x not in segs:
            chain.append(x); x = up(x)
        for x in reversed(chain):
            p = up(x)
            base = segs[p][0] if p >= 0 else (0, 0)
            q = dec(R["g"][x], base[0], base[1])[::-1]
            if p >= 0:
                q.append(base)
            segs[x] = q
        return segs[s]

    def enc(pts):
        out, plat, plon = [], 0, 0
        for la, lo in pts:
            for v, pv in ((la, plat), (lo, plon)):
                d = v - pv
                d = ~(d << 1) if d < 0 else d << 1
                while d >= 0x20:
                    out.append(chr((0x20 | (d & 0x1F)) + 63)); d >>= 5
                out.append(chr(d + 63))
            plat, plon = la, lo
        return "".join(out)

    def route(lake, i):
        ri = (R["l"] if lake else R["s"])[i]
        if ri is None or ri < 0:
            return None
        s0, t = R["r"][ri]
        runs = []
        s = s0
        while s >= 0:
            k, q = int(R["k"][s]), seg(s)
            if runs and runs[-1][0] == k:
                runs[-1][1].extend(q[1:])
            else:
                runs.append([k, list(q)])
            s = up(s)
        return {"runs": [{"k": k, "g": enc(q)} for k, q in runs], "text": R["t"][t]}
    return route


def polyline(st):
    """Google's encoded polyline (1e-5 degrees, as 11c_land.py and 11d_parcels.py write rings) -> [(lon, lat)]."""
    out, i, lat, lon = [], 0, 0, 0
    while i < len(st):
        vals = []
        for _ in range(2):
            r = sh = 0
            while True:
                b = ord(st[i]) - 63; i += 1
                r |= (b & 31) << sh; sh += 5
                if b < 32:
                    break
            vals.append(~(r >> 1) if r & 1 else r >> 1)
        lat += vals[0]; lon += vals[1]
        out.append((lon / 1e5, lat / 1e5))
    return out


def rings_shape(polys):
    """[[ring, hole, ...] per polygon] of encoded rings -> a MultiPolygon (each ring closed as map_land.js closes it)."""
    ps = []
    for pl in polys:
        rs = [polyline(r) for r in pl]
        rs = [r for r in rs if len(r) >= 3]
        if rs:
            ps.append(shapely.Polygon(rs[0], rs[1:]))
    return shapely.MultiPolygon(ps) if ps else None


RELIEF_PX, RELIEF_Z, RELIEF_Q = 512, (4, 12), 75      # 512-px tiles: zoom 12 has zoom 13's 19 m pixels (the images' 30 m)


def relief(src, out, ranges):
    """relief.pmtiles: the "DEM color relief" overlay (05_score.py's hillshade.png per range, EPSG:3857, its bounds in
    hillshade_bounds.json; 06_map.py D.relief lists the map's ranges) as raster tiles, 512 px WebP with alpha, zooms
    4-12 (MapLibre's 5-13), the ranges painted in their order where they overlap. The page reads only the tiles in
    view, and only once the layer is on: one image per range loaded every image at the start, on or off (18 MB on the
    2-hour Lexington map). Returns the file's zoom range, bounds and mean tile bytes by zoom, or None (no ranges)."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    path = f"{out}/relief.pmtiles"
    if not ranges:
        if os.path.exists(path):
            os.remove(path)
        return None
    R0 = 6378137.0
    W0 = 2 * math.pi * R0
    mx = lambda lon: math.radians(lon) * R0
    my = lambda lat: R0 * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
    rs = []
    for r in ranges:
        w, s, e, n = r["b"]
        rs.append((f"{src}/{r['u']}", mx(w), my(s), mx(e), my(n)))
    blobs = {}
    for z in range(RELIEF_Z[0], RELIEF_Z[1] + 1):        # one zoom's RGBA tiles in memory at a time
        ts = W0 / 2 ** z                                  # a tile's width in metres
        tiles = {}
        for p, x0, y0, x1, y1 in rs:
            im = Image.open(p).convert("RGBA")
            k = RELIEF_PX / ts                            # tile pixels per metre at this zoom
            w2, h2 = max(1, round((x1 - x0) * k)), max(1, round((y1 - y0) * k))
            if w2 < im.size[0]:                           # shrink first (no aliasing), then cut the tiles
                im = im.resize((w2, h2), Image.LANCZOS, reducing_gap=3.0)
            W, H = im.size
            for tx in range(int((x0 + W0 / 2) // ts), int((x1 + W0 / 2) // ts) + 1):
                for ty in range(int((W0 / 2 - y1) // ts), int((W0 / 2 - y0) // ts) + 1):
                    ex = [(tx * ts - W0 / 2 - x0) / (x1 - x0) * W, ((tx + 1) * ts - W0 / 2 - x0) / (x1 - x0) * W]
                    ey = [(y1 - (W0 / 2 - ty * ts)) / (y1 - y0) * H, (y1 - (W0 / 2 - (ty + 1) * ts)) / (y1 - y0) * H]
                    t = im.transform((RELIEF_PX, RELIEF_PX), Image.EXTENT, (ex[0], ey[0], ex[1], ey[1]), Image.BILINEAR)
                    if not t.getbbox():
                        continue
                    key = (z, tx, ty)
                    tiles[key] = Image.alpha_composite(tiles[key], t) if key in tiles else t
        for key, t in tiles.items():
            if not t.getchannel("A").getbbox():
                continue
            b = io.BytesIO()
            t.save(b, "WEBP", quality=RELIEF_Q, alpha_quality=50, method=4)
            blobs[key] = b.getvalue()
    bounds = (min(r["b"][0] for r in ranges), min(r["b"][1] for r in ranges),
              max(r["b"][2] for r in ranges), max(r["b"][3] for r in ranges))
    info = tilelib.write_pmtiles(path, blobs, tile_type=4, tile_compression=1, meta={"name": "relief"},
                                 bounds=bounds, minzoom=RELIEF_Z[0], maxzoom=RELIEF_Z[1])
    print("relief.pmtiles", {k: v for k, v in info.items() if k != "zb"}, len(rs), "ranges")
    return {"z": list(RELIEF_Z), "px": RELIEF_PX, "b": [round(v, 5) for v in bounds], "zb": info["zb"]}


def land(src, out):
    """land.pmtiles and land_core.js from 11c_land.py's land_data.js and 11d_parcels.py's parcels_data.js (map_land.js,
    the land ownership layer, reads them once it is turned on: its own vector source, so the map's other tiles carry
    none of it). Layers: land (each piece's properties as land_data.js has them, its rings drawn), land-lbl (its name
    points, from zoom 13: t its name, c its class), parcels (from zoom 13, as map_land.js shows them: n, src, y as parcels_data.js has them, and nm,
    the owner's name, so the names' table needn't load whole; pb publicowner.kind(); eh, ep the easement's holder and whether on part of it), parcels-pb (those alone, at every zoom:
    they are drawn over private land's stripes), parcels-lbl (t, the owner's name; pb). land_core.js keeps
    LAND's tables (s, o, y, g: the popups' words) and PARCELS' sources, without their shapes."""
    L = load_js(f"{src}/land_data.js")
    for f in ("land.pmtiles", "land_core.js"):
        if not L and os.path.exists(f"{out}/{f}"):
            os.remove(f"{out}/{f}")
    if not L:
        return None
    P = load_js(f"{src}/parcels_data.js")
    accesswords.rules_again(L)                     # what the agencies ask for on their land, as the table has it today (a map's land may be older)
    for t in (L, P):                               # the links of its cards (contacts, county viewers, rules, terms) that are dead: not the shapes
        deadlinks.clean({k: v for k, v in (t or {}).items() if k != "f"})
    lt = tilelib.TileSet(maxzoom=13, minzoom=5)
    S = lambda i: L["s"][i] if isinstance(i, int) and 0 <= i < len(L["s"]) else ""
    g, pr, lg, lp = [], [], [], []
    for p in L["f"]:
        shp = rings_shape(p.get("r") or [])
        if shp is None:
            continue
        g.append(shp)
        pr.append({k: json.dumps(v) if isinstance(v, (list, dict)) else v for k, v in p.items() if k not in ("r", "l")})   # g: JSON (map_land.js arr())
        t = S(p.get("n")) or S(p.get("o"))
        if t:
            for la, lo in p.get("l") or []:
                lg.append(shapely.Point(lo / 1e5, la / 1e5))
                lp.append({"t": t, "c": p.get("c"), "r": 2 if p.get("c") == 3 else 0, **({"x": 1} if p.get("x") else {})})
    n = {}
    if g:
        n["land"] = lt.add_layer("land", np.array(g, dtype=object), pr, minzoom=5, simplify=2.0, ids=np.arange(len(g)))
    if lg:
        n["land-lbl"] = lt.add_layer("land-lbl", np.array(lg, dtype=object), lp, minzoom=13, simplify=0)
    if P and P.get("f"):
        g, pr, lg, lp = [], [], [], []
        for i_, f in enumerate(P["f"]):
            shp = rings_shape(f[0])
            if shp is None:
                continue
            nm = P["s"][f[3]] if isinstance(f[3], int) and 0 <= f[3] < len(P["s"]) else ""
            g.append(shp)
            pb = {"pb": f[6]} if len(f) > 6 else {}
            ez = (P.get("ez") or {}).get(str(i_))           # the easement it lies on: its holder, and whether on part of it only
            pr.append({"n": f[3], "src": f[4], "y": f[5], "nm": nm, **pb, **({"eh": ez[0], "ep": ez[1]} if ez else {}), **({"ek": ez[2]} if ez and len(ez) > 2 else {})})
            if nm:
                lg.append(shapely.Point(f[2] / 1e5, f[1] / 1e5))
                lp.append({"t": nm, **pb})
        own = [i for i, q in enumerate(pr) if q.get("pb")]
        if own:
            n["parcels-pb"] = lt.add_layer("parcels-pb", np.array([g[i] for i in own], dtype=object), [pr[i] for i in own],
                                           minzoom=5, simplify=2.0, ids=np.array(own))
        if g:
            n["parcels"] = lt.add_layer("parcels", np.array(g, dtype=object), pr, minzoom=13, simplify=1.0, ids=np.arange(len(g)))
        if lg:
            n["parcels-lbl"] = lt.add_layer("parcels-lbl", np.array(lg, dtype=object), lp, minzoom=13, simplify=0)
    info = lt.write_pmtiles(f"{out}/land.pmtiles", name="land")
    n["zb"], n["maxzoom"] = info["zb"], lt.maxzoom
    core = "window.LAND=" + json.dumps({k: v for k, v in L.items() if k != "f"}, separators=(",", ":"))
    if P:
        core += ";\nwindow.PARCELS=" + json.dumps({**{k: v for k, v in P.items() if k not in ("f", "s", "ez")}, "s": []}, separators=(",", ":"))
    open(f"{out}/land_core.js", "w").write(core.replace("</", "<\\/") + ";\n")
    print("land.pmtiles", info, n, "| land_core.js", len(core), "bytes", flush=True)
    return n


def build(src, out=None, D=None, R=None):
    """src: the area's output folder; out: where to write (default src); D, R: the data already loaded (tests)."""
    out = out or src
    t0 = time.time()
    if D is None:
        D = load_js(f"{src}/map3d_data.js")
        D.update(load_js(f"{src}/map3d_layers.js") or {})
        R = load_js(f"{src}/routes_data.js")
    route = routes_resolver(R)
    os.makedirs(out, exist_ok=True)
    ts = tilelib.TileSet(maxzoom=13, minzoom=5)
    detail = {}                                         # (z, x, y) -> {"s": {reach id: record}, layer: {id: record}}
    cal = (D.get("lbl") or {}).get("cal")
    cols = {k: [] for k in ["mi"] + IDX}

    # ---- streams: the reaches, then those lying in a lake (lk), in the order the pages number them (generateId)
    S = D["streams"]["features"]
    L = (D.get("streams_lake") or {}).get("features", [])
    n0 = len(S)
    feats = S + L
    geoms, props, mz = [], [], []
    for i, f in enumerate(feats):
        p = dict(f["properties"])
        if i >= n0:
            p["lk"] = 1
        o = max(1, min(7, p.get("o") or 1))
        tp = {k: p[k] for k in TILE_KEYS if k in p and p[k] is not None and p[k] != ""}
        tp["cd"] = mix(p["c"], 0.22) if o == 1 else mix(p["c"], 0.1) if o == 2 else p["c"]
        tp["lc"] = dark(p["c"], 0.25)
        ld = land_letter(p)
        if ld:
            tp["ld"] = ld
        for k, m in SCALE.items():
            if k in tp:
                tp[k] = int(round(tp[k] * m))
        tp["xi"], tp["yi"] = int(round(p["x"] * 1e5)), int(round(p["y"] * 1e5))
        assert tp["xi"] / 1e5 == p["x"] and tp["yi"] / 1e5 == p["y"], (p["x"], p["y"])
        if i < n0:                                   # map_filter.js / map_specs.js count miles on the reaches outside lakes
            cols["mi"].append(round(miles(f["geometry"]), 4))
            for k in IDX:
                cols[k].append(ld if k == "ld" else p.get(k))
        if cal:
            c = troutcal.calendar(p, cal)
            if c:
                tp["hm"] = "".join(ALPHA[max(0, min(100, int(math.floor((p.get("fs") or 0) * h["score"] / 100 + 0.5))))] for h in c)
                # the stocked score's (stocked.when_values: in its season, and its holdover fish outside it)
                hv = stocked.when_values(p.get("ss"), p.get("sx"), c)
                if hv:
                    tp["hs"] = "".join(ALPHA[max(0, min(100, v))] for v in hv)
        # the detail record: every key the tile doesn't carry exactly (nulls and empty strings included), so the popup's
        # record (tile + detail) is the data's own
        rec = {k: v for k, v in p.items() if k not in TILE_KEYS or k in LOW_DROP or k in SCALE or v is None or v == ""}
        r = route(i >= n0, i - n0 if i >= n0 else i)
        if r:
            rec["rt"] = r
        key = tilelib.lonlat_tile(p["x"], p["y"], DETAIL_Z)
        detail.setdefault(key, {"s": {}})["s"][i] = rec
        geoms.append(shape(f["geometry"]))
        props.append(tp)
        mz.append(stream_minzoom(p))
    mz = np.array(mz)
    nf = ts.add_layer("streams", np.array(geoms, dtype=object), props, minzoom=mz, maxzoom=13, simplify=2.0,
                      ids=np.arange(len(feats)), drop_props={9: LOW_DROP})
    box = shapely.box(*shapely.total_bounds(np.array(geoms, dtype=object))).buffer(0.25)   # the other layers: this map only
    print(f"streams {len(feats):,} reaches -> {nf:,} tile features; by first zoom",
          dict(zip(*np.unique(mz, return_counts=True))), f"{time.time() - t0:.0f} s", flush=True)
    # the smaller streams before their own zoom (the user, 2026-12-01: "when i zoom out i dont wan the smaller streams
    # to dissapear, i like how it shows how much water there is around"; then "why when im zoomed out the smaller
    # streams still dissapear"): each reach outside lakes as a thinner line in streams-lo up to the zoom before its own
    # line in streams, with what its colour and width read in every colour mode (LO_KEYS), so the zoomed-out map looks
    # like the zoomed-in one. From the first zoom, but a headwater (order 1) only from the zoom its length
    # reaches a pixel at (small_from): a creek or river of short reaches stays whole. The geometry simplified to LO_SIMPLIFY
    lo = np.flatnonzero(mz[:n0] > ts.minzoom)
    dams = []
    if len(lo):
        g = np.array(geoms, dtype=object)[lo]
        z0 = small_from(g, [props[i].get("o") for i in lo], ts.minzoom)
        dams = dam_groups(load_js(f"{src}/today_data.js"), len(feats), lo)
        w = {i: k for k, q in enumerate(dams, 1) for i in q}
        print(f"streams-lo: {len(w):,} reaches below dams in {len(dams)} groups by their gauges")
        nl = ts.add_layer("streams-lo", g, [dict(lo_props(props[i]), w=w[i]) if i in w else lo_props(props[i]) for i in lo],
                          minzoom=z0, maxzoom=mz[lo] - 1, simplify=LO_SIMPLIFY, merge=True)
        print(f"streams-lo {len(lo):,} reaches -> {nl:,} tile features; by first zoom",
              dict(zip(*np.unique(z0[z0 < mz[lo]], return_counts=True))), f"{time.time() - t0:.0f} s", flush=True)

    # ---- the other tiled layers
    drop_dk = {}                                    # a drop's number -> its detail key
    for name, (z0, z1, simp, moved) in TILED.items():
        fc = D.get(name)
        if not fc or not fc.get("features"):
            continue
        g, pr, js = [], [], []                        # js: each feature's own number (its id, and its detail key)
        if name in ("drop_pools", "drop_links"):      # a drop's pool and line open the drop's card: its detail key
            fc = {"features": [dict(f, properties=dict(f["properties"], dk=drop_dk.get(f["properties"]["di"])))
                               for f in fc["features"]]}
        for j, f in enumerate(fc["features"]):
            if not f.get("geometry"):
                continue
            p = dict(f["properties"])
            if moved:
                pt = shape(f["geometry"]).representative_point()
                key = tilelib.lonlat_tile(pt.x, pt.y, DETAIL_Z)
                detail.setdefault(key, {"s": {}}).setdefault(name, {})[j] = {k: p.pop(k) for k in moved if k in p}
                p["dk"] = f"{key[1]}/{key[2]}"
            gg = shape(f["geometry"])
            if name not in ("divides", "forks") and not gg.within(box):
                gg = gg.intersection(box)
                if gg.is_empty:
                    continue
            g.append(gg)
            pr.append(p)
            js.append(j)
        if name == "trails":
            z0 = np.array([MINZ_TRAIL.get(q.get("rk"), 10) for q in pr])
        if name == "roads":
            z0 = np.array([MINZ_ROAD.get(q.get("c"), 10) for q in pr])
        if not g:
            continue
        nf = ts.add_layer(name, np.array(g, dtype=object), pr, minzoom=z0, maxzoom=z1, simplify=simp,
                          ids=np.array(js))
        if name == "drops":
            drop_dk.update({j: q.get("dk") for j, q in zip(js, pr)})
        print(f"{name} {len(g):,} -> {nf:,} tile features, {time.time() - t0:.0f} s", flush=True)

    info = ts.write_pmtiles(f"{out}/map.pmtiles", name=os.path.basename(src.rstrip("/")))
    print("map.pmtiles", info, flush=True)
    blobs = {k: gzip.compress(json.dumps(v, separators=(",", ":")).encode(), 9, mtime=0) for k, v in detail.items()}
    dinfo = tilelib.write_pmtiles(f"{out}/detail.pmtiles", blobs, tile_type=0, tile_compression=2,
                                  meta={"name": "detail", "z": DETAIL_Z}, bounds=ts.bounds, minzoom=DETAIL_Z,
                                  maxzoom=DETAIL_Z)
    print("detail.pmtiles", dinfo, "chunks gz: median", int(np.median([len(b) for b in blobs.values()])), "max",
          max(len(b) for b in blobs.values()), flush=True)

    # ---- the rest, loaded at the start as today
    core = {k: v for k, v in D.items() if k not in TILED and k not in ("streams", "streams_lake", "relief")}
    cls = {"roads": sorted({f["properties"].get("c") for f in (D.get("roads") or {}).get("features", [])} - {None}),
           "trails": sorted({(f["properties"].get("rk"), f["properties"].get("k")) for f in (D.get("trails") or {}).get("features", [])}, key=str),
           "parking": sorted({f["properties"].get("k") for f in (D.get("parking") or {}).get("features", [])} - {None}),
           "drops": sorted({f["properties"].get("s") for f in (D.get("drops") or {}).get("features", [])} - {None}),
           "species": sorted({ch.upper() for f in feats for ch in (f["properties"].get("sp") or "") if ch.isalpha()}
                             | {t.split(":")[0] for f in feats for t in (f["properties"].get("spn") or "").split(",") if t}),
           # the kinds (subspecies, runs: 06_map.py "ssp") some reach names, by their ids (map_filter.js's kinds row)
           "kinds": sorted({re.sub(r"\d", "", t).lower() for f in feats
                            for t in (f["properties"].get("ssp") or "").split(",") if t}),
           "access": sorted({land_letter(f["properties"]) for f in feats} - {None}),      # (the public access filter: only where some reach has one)
           "flow": any(f["properties"].get("q") is not None for f in feats),
           "drive": max((f["properties"].get("dm") or 0 for f in feats), default=0)}      # the longest drive (0: none known)
    for k in TILED:
        if D.get(k):
            core[k] = {"type": "FeatureCollection", "features": []}     # drawn from the tiles
    core["streams"] = {"type": "FeatureCollection", "features": []}
    dv = D.get("divides") or {}
    view = list(shapely.total_bounds(np.array([shape(f["geometry"]) for f in dv.get("features", [])], dtype=object))) \
        if dv.get("features") else list(ts.bounds)
    # (a score this map doesn't have, or no closed land: no column of nothing)
    cols = {k: v for k, v in cols.items() if k not in (*SCORES[4:], "shut") or any(x is not None for x in v)}
    ij = "window.STREAMS_INDEX=" + json.dumps(cols, separators=(",", ":")) + ";\n"
    open(f"{out}/index.js", "w").write(ij)
    print("index.js", len(ij), "bytes; gz", len(gzip.compress(ij.encode(), 9)))
    # the map search's names (mapsearch.py), loaded by the page the first time the search is used
    cnt, nb = mapsearch.build(D, out, tuple(shapely.total_bounds(np.array(geoms, dtype=object))), stream_minzoom)
    print("names.js", nb, "bytes;", ", ".join(f"{k} {v}" for k, v in sorted(cnt.items())))
    layers = sorted(m["id"] for m in ts.layers_meta)
    lnd = land(src, out)
    rel = relief(src, out, D.get("relief"))
    core["towns"] = mapsearch.towns(view)       # the town names the page draws while zoomed out (map3d.html)
    # (each group's reaches, as their distance from the one before, base 36: map_today.js small())
    b36 = lambda v: np.base_repr(int(v), 36).lower()
    lod = [",".join(b36(i - j) for i, j in zip(q, [0, *q])) for q in dams]
    core["tiles"] = {**({"lod": lod} if lod else {}), "view": view, "classes": cls, "alpha": ALPHA, "scale": SCALE, "n0": n0, "n": len(feats),
                     "land": bool(lnd),
                     "relief": rel and {k: v for k, v in rel.items() if k != "zb"},       # relief.pmtiles (relief())
                     # mean tile bytes by zoom of each tile file (map_tiles.js estimate(): a view's size before saving)
                     "zb": {"map.pmtiles": info["zb"], "detail.pmtiles": dinfo["zb"], **({"land.pmtiles": lnd["zb"]} if lnd else {}),
                            **({"relief.pmtiles": rel["zb"]} if rel else {})},
                     "detail_z": DETAIL_Z, "layers": layers, "bounds": ts.bounds,
                     # the deepest zoom of the vector tiles that hold icons and labels (map.pmtiles, land.pmtiles): the
                     # 3D page's terrain elevation goes no deeper (map3d.html TILE_Z: else every icon floats off its creek)
                     "maxzoom": min([ts.maxzoom] + ([lnd["maxzoom"]] if lnd else []))}
    js = "window.MAP3D=" + json.dumps(core, separators=(",", ":")).replace("</", "<\\/").replace("<!--", "<\\u0021--") + ";\n"
    open(f"{out}/map3d_core.js", "w").write(js)
    print("map3d_core.js", len(js), "bytes; gz", len(gzip.compress(js.encode(), 9)), f"; {time.time() - t0:.0f} s")


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
