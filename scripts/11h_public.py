"""Where the public can fish: the banks that are public land, the stretches a state lists for the public, and the pull-offs the map
lacks (the user, 2026-12-28, asked for the parts DWR's website shows as public access outlined, the access pull-offs that are
not on the map, and the public land that borders the stream highlighted). A prototype for the test site, on lexington_va first. Run after 06_map.py, before 06p_pages.py, which adds the layers
(map_public.js) where this step's files are there.

  banks      publicbanks.py: along every drawn creek, whether the map's own land layer (11c_land.py, with the counties'
             parcels, 11d_parcels.py) has open public land at the left and at the right bank: public, unsure or none
  stretches  publicwaters.py: the state agency's list, carried from its line to the map's creek (within FOLLOW_M, the same
             name or no name, the same direction), and access_maps.geojson, the agency's own maps of a section's open and
             closed parts. Where the two disagree the closed part wins; where a list gives rules only and no bank is
             public land it is unsure
  points     pulloffs.py: parking and walk-in points by a creek that the map's points lack

Writes output/<area>/public.pmtiles (tiles: pb the banks where both are alike, p1 one bank, ps the stretches, pp the points), public_core.js (window.PUBLIC: the
words the card shows, per reach) and public_report.json with public_points.csv (the numbers, for checking; not
published). A run removes the old files first, so one that fails leaves the map without the layer."""
import collections, csv, datetime as dt, json, os, sys, time
import numpy as np, geopandas as gpd, pyogrio, shapely, shapely.ops
from shapely.geometry import box
from pyproj import Transformer
from config import REGIONS, CRS, EPSG, MAP_OUT, SHARED, SHARED_DERIVED, NATIONAL, WORKED_OUT, AREA
import areaclip, netfetch, pulloffs, publicbanks as pb, publicwaters, tiles, tilelib

HERE = os.path.dirname(os.path.abspath(__file__))
FOLLOW_M = 45         # the state's line and the map's creek are the same water this close, running the same way,
NAMED_M = 150         # or this close under the same name, between the line's ends (it is drawn by hand from an old map in places)
T0 = time.time()
say = lambda *a: print(f"[{time.time() - T0:4.0f} s]", *a, flush=True)
FILES = ["public.pmtiles", "public_core.js", "public_report.json", "public_points.csv"]
for f in FILES:
    if os.path.exists(f"{MAP_OUT}/{f}"):
        os.remove(f"{MAP_OUT}/{f}")
to_m, to_ll = Transformer.from_crs(4326, EPSG, always_xy=True), Transformer.from_crs(EPSG, 4326, always_xy=True)
proj = lambda g, T: shapely.transform(g, lambda c: np.c_[T.transform(c[:, 0], c[:, 1])])
MI = 1609.344
STATES = WORKED_OUT.get("states") or []


# ---- the map as built: its creeks, its land and its points ----
D = tiles.load_js(f"{MAP_OUT}/map3d_data.js")
S = D["streams"]["features"]
P = [f["properties"] for f in S]
G = proj(np.array([shapely.geometry.shape(f["geometry"]) for f in S], dtype=object), to_m)


def decode(strings):
    """many encoded rings at once (11c_land.py enc: 1e-5 degrees): their points in the map's metres, and each one's count"""
    b = np.frombuffer("".join(strings).encode("latin1"), np.uint8).astype(np.int64) - 63
    n = np.array([len(s) for s in strings])
    end = np.flatnonzero(b < 32)
    st = np.r_[0, end[:-1] + 1]
    ln = end - st + 1
    v = np.zeros(len(end), np.int64)
    for k in range(int(ln.max())):
        m = ln > k
        v[m] |= (b[st[m] + k] & 31) << (5 * k)
    d = np.where(v & 1, ~(v >> 1), v >> 1).reshape(-1, 2)
    ring = np.searchsorted(np.cumsum(n), st[::2], side="right")
    cnt = np.bincount(ring, minlength=len(n))
    s = np.cumsum(d, axis=0)
    base = np.r_[np.zeros((1, 2), np.int64), s][np.cumsum(cnt) - cnt]
    s -= np.repeat(base, cnt, axis=0)
    return np.c_[to_m.transform(s[:, 1] / 1e5, s[:, 0] / 1e5)], cnt


def outlines(shapes):
    """[[ [ring, hole, ...], ...], ...] of encoded rings as valid multipolygons"""
    rings = [r for s in shapes for p in s for r in p]
    xy, cnt = decode(rings)
    keep = np.repeat(cnt >= 3, cnt)
    ok = np.flatnonzero(cnt >= 3)
    lr = shapely.linearrings(xy[keep], indices=np.repeat(np.arange(len(ok)), cnt[ok]))
    ring = np.full(len(rings), None, dtype=object); ring[ok] = lr
    out, k = [], 0
    for s in shapes:
        ps = []
        for p in s:
            rs = [r for r in ring[k:k + len(p)] if r is not None]; k += len(p)
            if rs:
                ps.append(shapely.Polygon(rs[0], rs[1:]))
        out.append(shapely.MultiPolygon(ps))
    out = np.array(out, dtype=object)
    bad = ~shapely.is_valid(out)
    out[bad] = shapely.buffer(out[bad], 0)
    return out


LAND = tiles.load_js(f"{MAP_OUT}/land_data.js")
pieces = LAND["f"]
land_g = outlines([p["r"] for p in pieces])
# open to the public by the land layer's own words (map_land.js accessText): public or conservation land with no
# restricted or no-access flag, recorded open (OA), or public land open on foot with rules on use (RA)
opened = np.array([p["c"] in (0, 1) and not p.get("g") and (p.get("a") == "OA" or (p["c"] == 0 and p.get("a") == "RA")) for p in pieces])
partly = np.array([p["c"] in (0, 1) and not o for p, o in zip(pieces, opened)])
sel = np.flatnonzero((opened | partly) & (shapely.area(land_g) > 0))
land, value = land_g[sel], np.where(opened[sel], pb.PUBLIC, pb.UNSURE)
PAR = tiles.load_js(f"{MAP_OUT}/parcels_data.js") or {"f": []}
private = outlines([f[0] for f in PAR["f"] if not (len(f) > 6 and f[6])]) if PAR["f"] else np.array([], dtype=object)
say(f"{len(S):,} reaches; {len(land):,} open or partly open pieces of land; {len(private):,} private parcels")

# wide water: NHD's river areas and the map's lakes, as 11c_land.py reads them
wat = [proj(gpd.read_file(f"{SHARED_DERIVED}/lakes.gpkg").to_crs(4326).geometry.values, to_m)]
boxes = shapely.union_all([box(*v["bbox"]) for v in REGIONS.values()])
bb = tuple(gpd.GeoSeries([boxes], crs=CRS).to_crs(4269).total_bounds)
for hu in sorted({h for v in REGIONS.values() for h in v["hu4"]}):
    p_ = f"{NATIONAL}/NHD_H_{hu}_HU4_GPKG.gpkg"
    if not os.path.exists(p_):
        netfetch.note(f"no NHD areas for {hu}: its wide rivers' banks are read from their centre line")
        continue
    lyr = next(l for l in pyogrio.list_layers(p_)[:, 0] if l.lower() == "nhdarea")
    a_ = gpd.read_file(p_, layer=lyr, bbox=bb, columns=["ftype"])
    a_.columns = [c.lower() if c != "geometry" else c for c in a_.columns]
    wat.append(shapely.force_2d(a_[a_.ftype == 460].to_crs(CRS).geometry.values))
water = shapely.make_valid(np.concatenate(wat))
say(f"{len(water):,} lakes and river areas")

# ---- the state's list, and the agency's access maps ----
W_, S_, E_, N_ = gpd.GeoSeries([boxes], crs=CRS).to_crs(4326).total_bounds


def layer(url, fields, where="1=1"):
    """an ArcGIS layer's features in the map's boxes, lon/lat; its last good copy when it can't be read"""
    def fetch():
        out, off = [], 0
        while True:
            r = netfetch.fetch("GET", f"{url}/query", tries=3, timeout=60, headers=publicwaters.UA, params=dict(
                where=where, geometry=f"{W_},{S_},{E_},{N_}", geometryType="esriGeometryEnvelope", inSR=4326, outFields=fields, outSR=4326,
                spatialRel="esriSpatialRelIntersects", geometryPrecision=6, f="geojson", resultOffset=off, resultRecordCount=1000),
                ok=lambda r: r.ok and "features" in r.json())
            js = r.json(); out += js["features"]; off += len(js["features"])
            if not netfetch.more(js, len(js["features"]), 1000):
                return out
    f = netfetch.last_good(f"public-{netfetch.key(url, where, fields, W_, S_, E_, N_)}", fetch, url.split("/services/")[-1])
    return gpd.GeoDataFrame.from_features(f, crs=4326) if f else gpd.GeoDataFrame({c: [] for c in fields.split(",")}, geometry=[], crs=4326)


def page(url):
    return netfetch.last_good(f"public-page-{netfetch.key(url)}", lambda: netfetch.fetch("GET", url, tries=3, timeout=40, headers=publicwaters.UA).text, url)


listed, says = [], []                                 # the state's lines in metres, and what it says of each
for st in STATES:
    if st in publicwaters.SOURCES:
        for g, r in publicwaters.SOURCES[st]["read"](layer, page):
            if g is not None and not g.is_empty:
                listed.append(proj(g, to_m)); says.append(dict(r, st=st))
listed = np.array(listed, dtype=object)
amaps = [dict(f["properties"], g=proj(shapely.geometry.shape(f["geometry"]), to_m))
         for f in json.load(open(f"{HERE}/access_maps.geojson"))["features"] if f["properties"]["st"] in STATES and f["geometry"]["type"] == "LineString"]
say(f"{len(listed)} listed stretches in the boxes, {len(amaps)} pieces of access maps")

# ---- points along the creeks near any of it ----
near = np.zeros(len(G), bool)
lt = shapely.STRtree(pb.cells(land)[0])
near[np.unique(lt.query(G, predicate="dwithin", distance=60)[0])] = True
if len(listed):
    near[np.unique(shapely.STRtree(listed).query(G, predicate="dwithin", distance=NAMED_M)[0])] = True
R_ = np.flatnonzero(near)                             # the reaches looked at
lines = G[R_]
own, at, xy, nrm = pb.sample(lines)
step = (shapely.length(lines) / np.maximum(1, np.bincount(own, minlength=len(lines)) - 1))[own]
edge = pb.edges(xy, nrm, water)
say(f"{len(R_):,} reaches near public land or a listed stretch, {len(xy):,} points")
(ls, li, lc), (rs, ri, rc) = pb.sides(xy, nrm, edge, land, value, private)
ls, rs = pb.settle(ls, own, step), pb.settle(rs, own, step)
say("banks read")

# ---- the state's stretch at each point: the nearest of its lines within FOLLOW_M that runs along the creek ----
lab = np.full(len(xy), -1)
if len(listed):
    seg = [shapely.get_parts(shapely.line_merge(g)) for g in listed]
    segs, sown = np.concatenate(seg), np.repeat(np.arange(len(listed)), [len(s) for s in seg])
    q, t = shapely.STRtree(segs).query(shapely.points(xy), predicate="dwithin", distance=FOLLOW_M)
    pt = shapely.points(xy[q])
    d, m = shapely.distance(segs[t], pt), shapely.line_locate_point(segs[t], pt)
    a, b = (shapely.get_coordinates(shapely.line_interpolate_point(segs[t], np.clip(m + k, 0, shapely.length(segs[t])))) for k in (-15, 15))
    v = b - a
    along = np.abs(v[:, 0] * -nrm[q, 1] + v[:, 1] * nrm[q, 0]) >= 0.6 * np.hypot(*v.T)      # |cos|: nrm is the line turned left
    names = [P[i]["n"] for i in R_]
    same = np.array([names[own[i]] is None or publicwaters.like_water(names[own[i]], says[sown[k]]["name"], kind=True) for i, k in zip(q, t)], bool)
    # a name that differs (a side creek's mouth, or the state's other name for the water): only where nearly all of the reach
    # lies on the state's line
    n_pt = np.bincount(own, minlength=len(lines))
    ok = along & same
    near_line = np.unique(np.c_[own[q[along & (d < 25)]], sown[t[along & (d < 25)]], q[along & (d < 25)]], axis=0)
    share = collections.Counter(map(tuple, near_line[:, :2]))
    full = {k for k, c in share.items() if c >= 0.85 * n_pt[k[0]] and shapely.length(lines[k[0]]) > 300}
    ok |= along & ~same & np.array([(own[i], sown[k]) in full for i, k in zip(q, t)], bool)
    o = np.argsort(-d[ok], kind="stable")
    lab[q[ok][o]] = sown[t[ok][o]]
    # the same name, farther off: not past the line's ends
    left = np.flatnonzero(lab == -1)
    q2, t2 = shapely.STRtree(segs).query(shapely.points(xy[left]), predicate="dwithin", distance=NAMED_M)
    q2 = left[q2]
    p2 = shapely.points(xy[q2])
    d2, m2 = shapely.distance(segs[t2], p2), shapely.line_locate_point(segs[t2], p2)
    ok2 = (m2 > 5) & (m2 < shapely.length(segs[t2]) - 5) & np.array(
        [names[own[i]] is not None and publicwaters.like_water(names[own[i]], says[sown[k]]["name"]) for i, k in zip(q2, t2)], bool)
    o = np.argsort(-d2[ok2], kind="stable")
    lab[q2[ok2][o]] = sown[t2[ok2][o]]
    # gaps of up to 120 m within one reach between points of the same stretch are the lines' own wander; a run under 80 m
    # that isn't the whole reach is a side creek's mouth
    a_, b_ = pb.runs(own, lab)
    for i in range(1, len(a_) - 1):
        if lab[a_[i]] == -1 and own[a_[i - 1]] == own[a_[i]] == own[a_[i + 1]] and lab[a_[i - 1]] == lab[a_[i + 1]] and (b_[i] - a_[i]) * step[a_[i]] <= 120:
            lab[a_[i]:b_[i]] = lab[a_[i - 1]]
    a_, b_ = pb.runs(own, lab)
    for i, j in zip(a_, b_):
        if lab[i] >= 0 and (j - i) * step[i] < 80 and j - i < 0.8 * n_pt[own[i]]:
            lab[i:j] = -1
mark = np.full(len(xy), -1)                           # the access map's piece at each point
RANK = {"open": 0, "right": 1, "left": 1, "claimed": 2, "closed": 3}
rname = [P[i]["n"] for i in R_]
for k in sorted(range(len(amaps)), key=lambda k: RANK[amaps[k]["kind"]]):
    if amaps[k]["kind"] == "open":
        continue
    c = np.flatnonzero(shapely.dwithin(shapely.points(xy), amaps[k]["g"], 25))
    mark[[i for i in c if publicwaters.same_water(rname[own[i]], amaps[k]["water"])]] = k
say(f"{(lab >= 0).sum():,} points on a listed stretch, {(mark >= 0).sum():,} on a marked part")

# ---- what each point is: c closed, q unsure, p permit, o listed ----
bank = (ls == pb.PUBLIC) | (rs == pb.PUBLIC)
cat = np.full(len(xy), "", dtype="<U1")
for i in np.flatnonzero((lab >= 0) | (mark >= 0)):
    r = says[lab[i]] if lab[i] >= 0 else None
    k = amaps[mark[i]]["kind"] if mark[i] >= 0 else None
    cat[i] = ("c" if k == "closed" else "q" if k == "claimed" else "" if r is None else "q" if r["removed"] and not bank[i] else
              "p" if r["kind"] == "permit" else "o" if r["kind"] == "stocked" or bank[i] else "q")

WORDS, windex = [], {}


def words(i):
    """the card's words for point i's stretch (an index into WORDS)"""
    r = says[lab[i]] if lab[i] >= 0 else None
    m = amaps[mark[i]] if mark[i] >= 0 else None
    key = (lab[i], mark[i] if m is None else (m["kind"], m["url"]), cat[i])
    if key in windex:
        return windex[key]
    ag = publicwaters.SOURCES[(r or m)["st"]]
    w = dict(c=cat[i], n=(r or {}).get("name") or m["water"], t=(r or {}).get("title"), x=(r or {}).get("text"), r=(r or {}).get("rules"),
             u=(r or {}).get("url"), l=(r or {}).get("link"), a=ag["agency"])
    if r and r["season"]:
        w["y"] = "Where the land is private, its owners let people fish October 1 to June 15."
    if r and r["notice"]:
        w["o"], w["v"] = r["notice"], r["nurl"]
    when = dt.date.fromisoformat(m["date"]).strftime("%B %Y") if m else None
    if m and m["kind"] == "closed":
        w.update(t="Closed to the public here", x=f"{ag['agency']}'s map ({when}) marks this part \"{m['words']}\". Stay off it.", u=m["url"],
                 l=f"{ag['agency']}'s map of this section", r=None); w.pop("y", None)
    elif m and m["kind"] == "claimed":
        w.update(t="Ask before you fish here", x=f"Owners have won court cases against people fishing this part. {ag['agency']} says to ask the "
                 "riverfront owner first, and to stay off the banks.", u=m["url"], l=f"{ag['agency']}'s map ({when})")
    elif m and m["kind"] in ("right", "left"):
        w.update(b=f"Fish from the {m['kind']} bank only (facing downstream): {ag['agency']}'s map ({when}).", m=m["url"])
    elif r and cat[i] == "o" and r["kind"] == "rules":
        w.update(t="Public land, special trout rules", x=f"The land records show public land on the bank. {ag['agency']} sets special rules here.")
    elif r and r["removed"] and cat[i] == "q":
        w.update(t="Taken off the state's list", x=f"{ag['agency']} has taken this water off its stocking program: ask the owner first.")
    elif r and cat[i] == "q":
        w.update(t="Access not sure", x=f"{ag['agency']} sets special trout rules here, which is not a right to be on the banks. No public land on record: "
                 "use a public access point, or ask the owner.")
    windex[key] = len(WORDS)
    WORDS.append({k: v for k, v in w.items() if v})
    return windex[key]


widx = np.full(len(xy), -1)
a_, b_ = pb.runs(own, lab, mark, cat)
for i, j in zip(a_, b_):
    if cat[i]:
        widx[i:j] = words(i)
# a stretch's own word can change with the bank for a point or two: keep each to runs of 60 m and more, except a closed part
a_, b_ = pb.runs(own, widx)
for i, j in zip(a_, b_):
    if widx[i] >= 0 and (j - i) * step[i] < 60 and cat[i] not in "c" and i and own[i - 1] == own[i] and widx[i - 1] >= 0:
        widx[i:j] = widx[i - 1]; cat[i:j] = cat[i - 1]


# ---- the pieces drawn ----
def pieces_of(*cols):
    """each run's part of its reach's line (from halfway to the point before to halfway to the point after)"""
    a, b = pb.runs(own, *cols)
    f = np.where((a > 0) & (own[a] == own[np.maximum(a - 1, 0)]), (at[a] + at[np.maximum(a - 1, 0)]) / 2, 0)
    L = shapely.length(lines)[own[a]]
    nxt = np.minimum(b, len(own) - 1)
    t = np.where((b < len(own)) & (own[nxt] == own[a]), (at[nxt] + at[b - 1]) / 2, L)
    return a, f, t


def cut(i, f, t):
    ln = lines[own[i]]
    return ln if f <= 0 and t >= ln.length - 1e-6 else shapely.ops.substring(ln, f, t)


minz = np.array([tiles.stream_minzoom(P[i]) for i in R_])
ts = tilelib.TileSet(maxzoom=13)
# what the page's widths, filters, focus and similar streams read of a reach (map3d.html), so the lines follow its creek
KEEP = ("n", "d", "k", "o", "fs", "ss", "a", "q", "gr", "le", "sp", "ssp", "spn")
W = lambda i: {k: P[R_[own[i]]][k] for k in KEEP if P[R_[own[i]]].get(k) not in (None, "")}
a_, f_, t_ = pieces_of(ls, rs, widx >= 0)
bminz = np.where(np.array([P[i]["o"] for i in R_]) >= 3, 10, 11)          # farther out they are a green blur
same_ = [j for j in range(len(a_)) if ls[a_[j]] and ls[a_[j]] == rs[a_[j]]]
other = [j for j in range(len(a_)) if ls[a_[j]] != rs[a_[j]]]
Q = lambda j: {"q": 1} if widx[a_[j]] >= 0 else {}                         # inside the state's outline: the green stands outside it
# the same on both banks: pb, drawn as a casing on the creek's own line
ts.add_layer("pb", proj(np.array([cut(a_[j], f_[j], t_[j]) for j in same_], dtype=object), to_ll),
             [dict(W(a_[j]), v=int(ls[a_[j]]), **Q(j)) for j in same_], minzoom=np.maximum(minz, bminz)[own[a_[same_]]], simplify=2.0)
# one bank, or two that differ: p1, one line per bank, drawn beside the creek. A line drawn beside a crooked one folds over
# itself at every bend tighter than the shift, so these are smoothed, more the farther out
SMOOTH = [(10, 11, 30), (12, 12, 20), (13, 13, 9)]                       # zooms from, to, metres


def smooth(g, tol):
    c = shapely.get_coordinates(shapely.simplify(g, tol))
    for _ in range(2):                                                    # Chaikin: the corners cut
        if len(c) > 2:
            m_ = np.empty((2 * (len(c) - 1), 2)); m_[0::2], m_[1::2] = .75 * c[:-1] + .25 * c[1:], .25 * c[:-1] + .75 * c[1:]
            c = np.r_[c[:1], m_[1:-1], c[-1:]]
    return shapely.LineString(c)


og, op, on_, ox = [], [], [], []
for j in other:
    g = cut(a_[j], f_[j], t_[j])
    for z0, z1, tol in SMOOTH:
        if z1 < bminz[own[a_[j]]]:
            continue
        h = smooth(g, tol)
        for sd, v in ((-1, ls[a_[j]]), (1, rs[a_[j]])):
            if v:
                og.append(h); op.append(dict(W(a_[j]), v=int(v), sd=sd, **Q(j))); on_.append(max(z0, minz[own[a_[j]]], bminz[own[a_[j]]])); ox.append(z1)
ts.add_layer("p1", proj(np.array(og, dtype=object), to_ll), op, minzoom=np.array(on_), maxzoom=np.array(ox), simplify=1.0)
sa, sf, st_ = pieces_of(widx)
ks = [j for j in range(len(sa)) if widx[sa[j]] >= 0]
sg = np.array([cut(sa[j], sf[j], st_[j]) for j in ks], dtype=object)
ts.add_layer("ps", proj(sg, to_ll), [dict(W(sa[j]), u=str(cat[sa[j]]), w=int(widx[sa[j]])) for j in ks], minzoom=np.minimum(minz[own[sa[ks]]], 8), simplify=2.0)
say(f"{len(same_):,} pieces alike on both banks, {len(other):,} not, {len(ks):,} pieces of listed stretches")

# ---- points the map lacks ----
have = D["parking"]["features"]
hg = proj(shapely.points([f["geometry"]["coordinates"] for f in have]), to_m)
hp = [f["properties"] for f in have]
src = [("agency map", lambda: pulloffs.agency_maps(f"{HERE}/access_maps.geojson", STATES)),
       ("agency page", lambda: pulloffs.agency_pages(f"{HERE}/access_points_read.csv", STATES))]
if "VA" in STATES:
    src.append(("DWR site table", lambda: pulloffs.dwr_sites(layer)))
src += [("USFS", lambda: pulloffs.forest_sites(layer)), ("OpenStreetMap", lambda: pulloffs.osm_lots(f"{SHARED}/cache"))]
year = np.array(["year-round" in (p["fl"] or "") for p in P]); year[R_[np.unique(own[lab >= 0])]] = True
yt = shapely.STRtree(G[year]); yi = np.flatnonzero(year)
out_shape = areaclip.outline()                         # what the map keeps of its boxes
out_shape = boxes if out_shape is None else shapely.intersection(boxes, out_shape)
shapely.prepare(out_shape)
oland = np.flatnonzero(value == pb.PUBLIC)
ocell, osrc = pb.cells(land[oland])
opent = shapely.STRtree(ocell)
NG = G[yi]; gnames = [P[i]["n"] for i in yi]
listpt = shapely.STRtree(shapely.points(xy[(widx >= 0) & np.isin(cat, ["o", "p"])]))
POINTS, tally = [], {}
nm_ = lambda j: next((LAND["s"][pieces[sel[j]][k]] for k in ("n", "o", "m") if pieces[sel[j]].get(k) is not None and LAND["s"][pieces[sel[j]][k]]), "public land")
for what, read in src:
    try:
        rows = read()
    except netfetch.FetchError as ex:
        netfetch.note(f"{what}: not read ({str(ex)[:90]})"); tally[what] = dict(read=0, note=str(ex)[:120]); continue
    c = collections.Counter(read=len(rows))
    if rows:
        g = pulloffs._gdf(rows, CRS)
        gm = g.geometry.values
        limit = 400 if what.startswith("agency") else pulloffs.NEAR_M
        ni, nd = yt.query_nearest(gm, max_distance=limit, return_distance=True, all_matches=False)
        creek = np.full(len(g), -1); creek[ni[0]] = yi[ni[1]]; far = np.full(len(g), np.inf); far[ni[0]] = nd
        onpub = np.full(len(g), -1); q_, t_ = opent.query(gm, predicate="dwithin", distance=15); onpub[q_] = oland[osrc[t_]]
        by = collections.defaultdict(set)               # the named creeks within reach of each point
        for a, b in zip(*yt.query(gm, predicate="dwithin", distance=limit)):
            by[a].add(gnames[b])
        onlist = np.zeros(len(g), bool); onlist[np.unique(listpt.query(gm, predicate="dwithin", distance=120)[0])] = True
        ht = shapely.STRtree(hg)
        rec = g.drop(columns="geometry").to_dict("records")
        dup = np.zeros(len(g), bool)
        for i, j in zip(*ht.query(gm, predicate="dwithin", distance=pulloffs.SAME_NAME_M)):
            d, official = shapely.distance(gm[i], hg[j]), what != "OpenStreetMap" and hp[j]["k"] != "parking"
            dup[i] |= d < pulloffs.SAME_M or official and (d < pulloffs.SAME_SITE_M or bool(
                pulloffs.words(rec[i]["name"], rec[i]["water"]) & pulloffs.words(hp[j]["n"], rec[i]["water"])))
        for i, r in enumerate(rec):
            if creek[i] < 0:
                c["no creek by it"] += 1; continue
            if dup[i]:
                c["on the map already"] += 1; continue
            if what == "OpenStreetMap" and not P[creek[i]]["n"]:            # a town park's lot by a ditch is no way to fish
                c["its creek has no name"] += 1; continue
            if what == "OpenStreetMap" and onpub[i] < 0:
                c["not on public land"] += 1; continue
            # the agency names the water, and no creek of that name is there: the point is misplaced
            if r["water"] and not any(n and publicwaters.same_water(n, r["water"]) for n in by[i]):
                c["not by the water it names"] += 1; say("   not by its water:", r["name"], "|", r["water"], "| there:", sorted(filter(None, by[i]))); continue
            if any(shapely.distance(gm[i], q["g"]) < pulloffs.SAME_M for q in POINTS):
                c["given by a better source"] += 1; continue
            POINTS.append(dict(r, g=gm[i], creek=P[creek[i]]["n"], far=float(far[i]), pub=nm_(onpub[i]) if onpub[i] >= 0 else None, list=bool(onlist[i])))
            c["added"] += 1
    tally[what] = dict(c)
    say(what, dict(c))
KIND = {"boat ramp": "Boat ramp", "hand launch": "Hand launch", "walk-in access": "Fishing access", "parking": "Parking"}
props = []
for q in POINTS:
    t = KIND.get(q["kind"], q["kind"].capitalize())
    props.append({k: v for k, v in dict(n=q["name"], t=t, w=q["water"] or q["creek"], s=q["source"], u=q["url"], no=q["note"], p=1 if q["parking"] else None,
                                        f=int(round(q["far"] * 3.28084 / 10) * 10), l=q["pub"]).items() if v is not None and v == v})
if POINTS:
    ts.add_layer("pp", proj(np.array([q["g"] for q in POINTS], dtype=object), to_ll), props, minzoom=10, simplify=0)
ts.write_pmtiles(f"{MAP_OUT}/public.pmtiles", name="public")

# ---- the card's facts, per reach ----
S_n = LAND["s"]
NAMES, nidx = [], {}


def nm(j):
    p = pieces[sel[j]]
    s = next((S_n[p[k]] for k in ("n", "o", "m") if p.get(k) is not None and S_n[p[k]]), "Public land")
    if s not in nidx:
        nidx[s] = len(NAMES); NAMES.append(s)
    return nidx[s]


recs = {}
order = np.flatnonzero(np.r_[True, own[1:] != own[:-1]])
for a, b in zip(order, np.r_[order[1:], len(own)]):
    l, r, w = ls[a:b], rs[a:b], widx[a:b]
    if not (l.any() or r.any() or (w >= 0).any()):
        continue
    mi = step[a] * (b - a - 1) / MI / (b - a)
    both, left, right = ((l == 2) & (r == 2)).sum(), ((l == 2) & (r != 2)).sum(), ((r == 2) & (l != 2)).sum()
    uns = ((l != 2) & (r != 2) & ((l == 1) | (r == 1))).sum()
    c = collections.Counter(int(x) for x in np.r_[li[a:b][l == 2], ri[a:b][r == 2]] if x >= 0)
    top = [nm(j) for j, _ in c.most_common(8)]
    rec = [round(mi * (b - a), 2), *(round(float(x * mi), 2) for x in (both, left, right, uns)), list(dict.fromkeys(top))[:2]]
    if (w >= 0).any():
        rec.append([[int(x), round(float(n * mi), 2)] for x, n in collections.Counter(w[w >= 0].tolist()).most_common()])
    recs[int(R_[own[a]])] = rec
CORE = dict(built=f"{dt.date.today():%B} {dt.date.today().day}, {dt.date.today().year}", n0=len(S), w=WORDS, n=NAMES, r=recs, src=LAND["src"], pts=len(POINTS),
            ag=[dict(a=publicwaters.SOURCES[s]["agency"], f=publicwaters.SOURCES[s]["full"], u=publicwaters.SOURCES[s]["map"]) for s in STATES if s in publicwaters.SOURCES])
with open(f"{MAP_OUT}/public_core.js", "w") as f:
    f.write("window.PUBLIC=" + json.dumps(CORE, separators=(",", ":"), ensure_ascii=False) + ";\n")

# ---- the numbers ----
m = step * 1.0
m /= MI
n_of = np.bincount(own)[own]; m = m * (n_of - 1) / n_of                # a reach's points share its length
Lp, Rp = ls == 2, rs == 2
hit = shapely.STRtree(sg) if len(sg) else None
kindof = np.array([says[k]["kind"] if k >= 0 else "" for k in lab])
cover = []                                            # how much of each listed line inside the map the drawn stretches carry
for g, r in zip(listed, says):
    n_ = [p for q in shapely.get_parts(g) for p in shapely.line_interpolate_point(q, np.arange(0, q.length, 40))]
    n_ = np.array([p for p in n_ if shapely.contains(out_shape, p)], dtype=object)
    if len(n_):
        ok_ = np.zeros(len(n_), bool); ok_[np.unique(hit.query(n_, predicate="dwithin", distance=NAMED_M)[0])] = True
        cover.append([r["name"], r["county"], r["kind"], round(shapely.intersection(g, out_shape).length / MI, 2), round(float(ok_.mean()), 2)])
rep = dict(area=AREA, built=CORE["built"], listed_lines=len(cover), listed_line_miles=round(sum(c[3] for c in cover), 1),
           listed_line_miles_by_kind={k: round(sum(c[3] for c in cover if c[2] == k), 1) for k in ("stocked", "permit", "rules")},
           listed_matched=round(sum(c[3] * c[4] for c in cover), 1), miles_looked_at=round(float(m.sum())), miles_drawn=round(float(shapely.length(G).sum() / MI)),
           listed={c: round(float(m[cat == c].sum()), 1) for c in "opqc"}, listed_all=round(float(m[widx >= 0].sum()), 1),
           listed_by_kind={f"{a} {b}": round(float(m[(kindof == a) & (cat == b)].sum()), 1) for a in ("stocked", "permit", "rules") for b in "opqc"},
           listed_public_bank=round(float(m[(widx >= 0) & (Lp | Rp)].sum()), 1), listed_both=round(float(m[(widx >= 0) & Lp & Rp].sum()), 1),
           banks=dict(both=round(float(m[Lp & Rp].sum()), 1), one=round(float(m[Lp ^ Rp].sum()), 1), unsure_only=round(float(m[~Lp & ~Rp & ((ls == 1) | (rs == 1))].sum()), 1)),
           banks_year_round={k: round(float(m[v & year[R_[own]]].sum()), 1) for k, v in dict(both=Lp & Rp, one=Lp ^ Rp, unsure_only=~Lp & ~Rp & ((ls == 1) | (rs == 1))).items()},
           parcel_clash_points=int((lc | rc).sum()), points=tally, points_added=len(POINTS), stretches=cover)
json.dump(rep, open(f"{MAP_OUT}/public_report.json", "w"), indent=1)
with open(f"{MAP_OUT}/public_points.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow("name,kind,creek,ft_from_creek,on_public_land,on_listed_stretch,source,why_missing,url,lat,lon".split(","))
    for q in POINTS:
        lo, la = to_ll.transform(q["g"].x, q["g"].y)
        w.writerow([q["name"], q["kind"], q["water"] or q["creek"], round(q["far"] * 3.28084), q["pub"], q["list"], q["source"], q["why"], q["url"], round(la, 6), round(lo, 6)])
say({k: v for k, v in rep.items() if k not in ("stretches",)})
for f in FILES[:2]:
    say(f, f"{os.path.getsize(f'{MAP_OUT}/{f}'):,} bytes")
