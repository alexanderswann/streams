"""Each OSM query of the pipeline, answered by osmlocal.py from Geofabrik's dated extract of a day, against the saved
Overpass answer of about the same day (2026-12-10; the public Overpass servers are never asked).

  AREA=<area> DATE=261202 python audit/scripts/osmlocal_diff.py [case ...]

For each query (the steps' own query text, rebuilt from config.py as the step builds it) and each saved copy of its
answer: elements in both and the same, elements that differ, and elements only on one side. Every difference is
checked against Geofabrik's daily change files between the extract's time and the copy's time: an element edited in
that window (or a way one of whose nodes moved in it) is "explained"; anything else is "UNEXPLAINED" and listed.
Ways' "nodes" lists are not compared (osmlocal leaves them out: no step reads them).

Copies kept as GeoPackages (02's osm_*.gpkg, 05_score's osm_waterways.gpkg, 09's osm_major_roads.gpkg, buried's
osm_waterways_tags.gpkg) are compared feature by feature: the local answer goes through the step's own conversion and
the same GeoPackage writer, and features are matched by their attributes and exact geometry.
Writes audit/tables/osmlocal_diff_<area>_<date>.txt (and prints it).
"""
import os, sys, re, json, gzip, glob, time, datetime as dt
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, f"{ROOT}/scripts")
sys.argv = sys.argv[:1] + [a for a in sys.argv[1:]]
CASES_ASKED = sys.argv[1:]
sys.argv = sys.argv[:1]
import geopandas as gpd, pandas as pd, shapely
from pyproj import Transformer
from config import REGIONS, CRS, SHARED, AREA, LONG_TRAILS, HOME, ROOT as CROOT
import osmlocal, osmsource, netfetch

DATE = os.environ.get("DATE", "261202")
RAWA = f"{CROOT}/data/raw/{AREA}"
out_lines = []


def say(s=""):
    print(s, flush=True)
    out_lines.append(s)


def tb(geom):
    return gpd.GeoSeries([geom], crs=CRS).to_crs(4326).total_bounds


# ---- the change files between the extract and a copy ----
_osc = {}


def _changes(region, seq):
    """{(type, id): timestamp} and {(lat7, lon7)} of nodes, in Geofabrik's change file `seq` of the region."""
    k = (region, seq)
    if k in _osc:
        return _osc[k]
    import osmium
    d = f"{osmsource.osm_dir()}/changes/{osmsource._base(region)}"
    os.makedirs(d, exist_ok=True)
    n = f"{seq:09d}"
    p = f"{d}/{n}.osc.gz"
    if not os.path.exists(p):
        base = osmsource.index()[region]["updates"]
        osmsource._download(f"{base}/{n[0:3]}/{n[3:6]}/{n[6:9]}.osc.gz", p)
    ids, coords = {}, set()
    for o in osmium.FileProcessor(p):
        t = o.type_str()
        ids[({"n": "node", "w": "way", "r": "relation"}[t], o.id)] = o.timestamp.timestamp()
        if t == "n" and o.location.valid():
            coords.add((round(o.location.lat, 7), round(o.location.lon, 7)))
    _osc[k] = (ids, coords)
    return _osc[k]


def window(regions, t_copy):
    """The elements edited between the extract (DATE) and t_copy (seconds), in any of the regions: ({(type, id)},
    {(lat, lon)} of nodes edited), from the daily change files that cover the window."""
    ids, coords = set(), set()
    for r in regions:
        seq0, ts = osmsource._header(osmsource.snapshot_file(r, DATE))
        t0 = dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
        lo, hi = sorted((t0, t_copy))
        days = int(np.ceil((hi - lo) / 86400)) + 1
        seqs = range(seq0 + 1, seq0 + days + 1) if t_copy > t0 else range(seq0 - days + 1, seq0 + 1)
        for s in seqs:
            try:
                i, c = _changes(r, s)
            except Exception as e:     # noqa: BLE001 (a change file not out yet)
                say(f"    (change file {r} {s} not read: {str(e)[:80]})")
                continue
            ids |= {k for k, v in i.items() if lo - 3600 <= v <= hi + 3600}
            coords |= c
    return ids, coords


# ---- comparing element lists ----
def norm(e):
    e = {k: v for k, v in e.items() if k != "nodes"}
    if "members" in e:
        e["members"] = [dict(m) for m in e["members"]]
    return e


def explain(e_old, e_new, ids, coords):
    for e in (e_old, e_new):
        if e is None:
            continue
        if (e["type"], e["id"]) in ids:
            return "edited"
        for g in e.get("geometry") or []:
            if (round(g["lat"], 7), round(g["lon"], 7)) in coords:
                return "node moved"
        for m in e.get("members") or []:
            if (m["type"], m["ref"]) in ids:
                return "member edited"
    return None


def compare_elements(label, saved, local, regions, t_copy, data=None):
    a = {(e["type"], e["id"]): norm(e) for e in saved}
    b = {(e["type"], e["id"]): norm(e) for e in local}
    same = [k for k in a if k in b and a[k] == b[k]]
    diff = [k for k in a if k in b and a[k] != b[k]]
    only_a = [k for k in a if k not in b]
    only_b = [k for k in b if k not in a]
    ids, coords = window(regions, t_copy) if (diff or only_a or only_b) else (set(), set())
    bad = []
    for k in diff + only_a + only_b:
        why = explain(a.get(k), b.get(k), ids, coords)
        if why is None and data is not None and k[0] == "relation" and k in b:
            # a relation's bounds or center move when a member way's nodes move
            r = data.el["relation"].get(k[1])
            if r and any((mt == "w" and ("way", ref) in ids) or (mt == "n" and ("node", ref) in ids)
                         for mt, ref, _ in r[1]):
                why = "member edited"
        if why is None:
            bad.append((k, "differs" if k in diff else "only saved" if k in only_a else "only local",
                        {f: (a.get(k, {}).get(f) == b.get(k, {}).get(f)) for f in set(a.get(k, {})) | set(b.get(k, {}))}
                        if k in diff else ""))
    when = dt.datetime.fromtimestamp(t_copy).strftime("%m-%d %H:%M")
    say(f"  {label:42s} copy {when}  saved {len(a):6d}  local {len(b):6d}  same {len(same):6d}  differ {len(diff):4d}  "
        f"only saved {len(only_a):4d}  only local {len(only_b):4d}  explained {len(diff) + len(only_a) + len(only_b) - len(bad):4d}  "
        f"UNEXPLAINED {len(bad)}")
    for k, kind, d in bad[:12]:
        say(f"      UNEXPLAINED {k[0]} {k[1]}: {kind} {d}")
    return len(bad)


def _cell(lat, lon):
    """A 2e-6 degree grid cell (a moved node matched within about 8 in after a reprojection there and back)."""
    return (int(np.floor(lat / 2e-6)), int(np.floor(lon / 2e-6)))


def compare_frames(label, saved_path, local_df, local_ids, regions, t_copy, cols, data_store=None):
    """Feature by feature: (attributes, exact geometry) of the saved GeoPackage against the local answer converted the
    step's way, written and read back through the same GeoPackage writer."""
    tmp = f"/tmp/osmlocal_diff_{os.getpid()}.gpkg"
    local_df.to_file(tmp, driver="GPKG")
    loc = gpd.read_file(tmp)
    os.remove(tmp)
    old = gpd.read_file(saved_path)

    def keys(g):
        # geometry to the mm (or 1e-8 degree): the same coordinates reprojected on another machine (the laptop) or by
        # another PROJ differ in the last bits; the key is the type with the rounded coordinates
        dec = 8 if g.crs.is_geographic else 3
        gk = [(gm.geom_type, np.round(shapely.get_coordinates(gm), dec).tobytes()) for gm in g.geometry.values]
        return [tuple(None if (isinstance(v, float) and np.isnan(v)) else v for v in r) + (w,)
                for r, w in zip(g[cols].itertuples(index=False, name=None), gk)]
    ka, kb = keys(old), keys(loc)
    from collections import Counter
    ca, cb = Counter(ka), Counter(kb)
    only_a = list((ca - cb).elements())
    same = sum((ca & cb).values())
    extra_b = cb - ca
    only_b_i = [i for i, k in enumerate(kb) if k in extra_b]
    # a pair left over only because a coordinate sits on the rounding edge (identical to 1e-9 of a unit, but one side
    # rounds up and the other down) is the same feature
    tol = 1e-6 if old.crs.is_geographic else 0.01
    left = {}
    for i in only_b_i:
        left.setdefault(kb[i][:-1] + (kb[i][-1][0], len(kb[i][-1][1])), []).append(i)
    keep_a, used = [], set()
    for k in only_a:
        cand = left.get(k[:-1] + (k[-1][0], len(k[-1][1])), [])
        xa = np.frombuffer(k[-1][1])
        hit = next((i for i in cand if i not in used and np.abs(np.frombuffer(kb[i][-1][1]) - xa).max() < tol), None)
        if hit is None:
            keep_a.append(k)
        else:
            used.add(hit)
            same += 1
    only_a = keep_a
    only_b_i = [i for i in only_b_i if i not in used]
    ids, coords = window(regions, t_copy) if (only_a or only_b_i) else (set(), set())
    to_ll = Transformer.from_crs(old.crs, 4326, always_xy=True)
    grid = {_cell(c[0] + dy, c[1] + dx) for c in coords for dy in (-2e-6, 0, 2e-6) for dx in (-2e-6, 0, 2e-6)}
    bad = []
    for i in only_b_i:                                   # local only: the element is known
        e = local_ids[i]
        if (e[0], e[1]) not in ids and not any(c in coords for c in e[2]):
            bad.append(("only local", e[0], e[1]))
    by_geom = {}
    if only_a and data_store is not None:                # saved only: the way of that geometry in the extract
        for i, (tags, la, lo) in data_store.el["way"].items():
            by_geom.setdefault((round(la[0] * 1e-7, 6), round(lo[0] * 1e-7, 6), round(la[-1] * 1e-7, 6),
                                round(lo[-1] * 1e-7, 6)) if len(la) else None, []).append(i)
    for k in only_a:
        gt, raw = k[-1]
        xy = np.frombuffer(raw).reshape(-1, 2)
        g = shapely.Point(xy[0]) if gt == "Point" else shapely.LineString(xy) if len(xy) > 1 else shapely.Point(xy[0])
        lon, lat = to_ll.transform(xy[:, 0], xy[:, 1])
        pts = {(round(y, 7), round(x, 7)) for x, y in zip(lon, lat)}
        near = any(_cell(y, x) in grid for y, x in pts)
        cand = by_geom.get((round(lat[0], 6), round(lon[0], 6), round(lat[-1], 6), round(lon[-1], 6)), []) \
            if len(lat) and by_geom else []
        if near or any(("way", c) in ids for c in cand):
            continue
        bad.append(("only saved", k[:-1], f"{lat[0]:.6f},{lon[0]:.6f}" + (f" way {cand}" if cand else "")))
    when = dt.datetime.fromtimestamp(t_copy).strftime("%m-%d %H:%M")
    say(f"  {label:42s} copy {when}  saved {len(ka):6d}  local {len(kb):6d}  same {same:6d}  "
        f"only saved {len(only_a):4d}  only local {len(only_b_i):4d}  explained {len(only_a) + len(only_b_i) - len(bad):4d}  "
        f"UNEXPLAINED {len(bad)}")
    for b_ in bad[:12]:
        say(f"      UNEXPLAINED {b_}")
    return len(bad)


def regions_of(q):
    st = osmlocal._parse(q)
    bs = osmlocal._boxes(st)
    return osmsource.states_for((min(b[1] for b in bs), min(b[0] for b in bs), max(b[3] for b in bs),
                                 max(b[2] for b in bs)))


def data_of(q):
    st = osmlocal._parse(q)
    bs = osmlocal._boxes(st)
    return osmlocal._Data([osmlocal._store(r, DATE) for r in regions_of(q)], bs)


def mtime(p):
    return os.path.getmtime(p)


def ids_of(els):
    return [(e["type"], e["id"], [(round(g["lat"], 7), round(g["lon"], 7)) for g in e.get("geometry") or []]
             or ([(e["lat"], e["lon"])] if "lat" in e else [])) for e in els]


# ---- the cases: each step's query, as the step builds it ----
def case_02():
    bad = 0
    for rng, R in REGIONS.items():
        if os.path.exists(f"{RAWA}/{rng}/osm_roads.gpkg"):
            bad += _case_02(rng, R)
        else:
            say(f"  02 {rng}: no saved copy")
    return bad


def _case_02(rng, R):
    W, S, E, N = gpd.GeoSeries([shapely.box(*R["bbox"]).segmentize(1000)], crs=CRS).to_crs(4326).total_bounds
    q = f"""[out:json][timeout:300];
(way["highway"~"^((motorway|trunk|primary|secondary|tertiary)(_link)?|unclassified|residential|service|track)$"]({S},{W},{N},{E});
 way["highway"~"^(path|footway|bridleway)$"]({S},{W},{N},{E});
 node["waterway"="waterfall"]({S},{W},{N},{E});
 node["natural"="waterfall"]({S},{W},{N},{E});
 node["waterway"~"dam|weir"]({S},{W},{N},{E}); way["waterway"~"dam|weir"]({S},{W},{N},{E}););
out geom;"""
    els = osmlocal.query(q, DATE)
    roads, trails, falls, dams = [], [], [], []
    for el in els:                                     # 02_download_vectors.py's conversion
        tags = el.get("tags", {})
        if re.search("dam|weir", tags.get("waterway", "")):
            lon, lat = (el["lon"], el["lat"]) if el["type"] == "node" else (el["geometry"][0]["lon"], el["geometry"][0]["lat"])
            dams.append((el, {"type": "Feature", "properties": {"name": tags.get("name")},
                              "geometry": {"type": "Point", "coordinates": [lon, lat]}}))
            continue
        if el["type"] == "node":
            falls.append((el, {"type": "Feature", "properties": {"name": tags.get("name")},
                               "geometry": {"type": "Point", "coordinates": [el["lon"], el["lat"]]}}))
            continue
        hw = tags.get("highway", "")
        if not hw or len(el.get("geometry") or []) < 2:
            continue
        f = {"type": "Feature", "properties": {"highway": hw, "name": tags.get("name"),
             "access": tags.get("access"), "motor_vehicle": tags.get("motor_vehicle")},
             "geometry": {"type": "LineString", "coordinates": [[g["lon"], g["lat"]] for g in el["geometry"]]}}
        (trails if hw in ("path", "footway", "bridleway") else roads).append((el, f))
    regs = regions_of(q)
    data = data_of(q)
    bad = 0
    for name, feats, cols in [("osm_roads", roads, ["highway", "name", "access", "motor_vehicle"]),
                              ("osm_trails", trails, ["highway", "name", "access", "motor_vehicle"]),
                              ("osm_waterfalls", falls, ["name"]), ("osm_dams", dams, ["name"])]:
        p = f"{RAWA}/{rng}/{name}.gpkg"
        g = gpd.GeoDataFrame.from_features([f for _, f in feats], crs=4326).to_crs(CRS) if feats else \
            gpd.GeoDataFrame({c: [] for c in cols}, geometry=[], crs=CRS)
        bad += compare_frames(f"02 {rng}/{name}", p, g, ids_of([e for e, _ in feats]), regs, mtime(p), cols, data)
    return bad


def case_02c():
    PAD_M = 60000
    area = gpd.GeoSeries([shapely.box(*v["bbox"]) for v in REGIONS.values()], crs=CRS).union_all().envelope.buffer(PAD_M)
    W, S, E, N = gpd.GeoSeries([area], crs=CRS).to_crs(4326).total_bounds
    bad = 0
    for NAME, REF, NAME_RE in LONG_TRAILS:
        q = f"""[out:json][timeout:300];
(relation["route"="hiking"]["ref"="{REF}"]({S},{W},{N},{E});
 relation["route"="hiking"]["name"~"{NAME_RE}",i]({S},{W},{N},{E}););
rel._["route"="hiking"]->.r;
.r out body;
way(r.r)({S},{W},{N},{E});
out geom;"""
        k = netfetch.key(q)
        ps = [f"{SHARED}/netcache/overpass-trail-{k}.json.gz"] + \
             [f"{SHARED}/netcache/overpass-trail-{o}.json.gz" for kk, o in netfetch._LEGACY.items() if kk == k]
        p = next((x for x in ps if os.path.exists(x)), None)
        if p is None:
            say(f"  02c {NAME}: no saved copy")
            continue
        with gzip.open(p, "rt") as f:
            old = json.load(f)
        t = dt.datetime.fromisoformat(old["fetched"]).timestamp()
        bad += compare_elements(f"02c {NAME}", old["data"], osmlocal.query(q, DATE), regions_of(q), t, data_of(q))
    return bad


def _range_boxes():
    return {k: gpd.GeoSeries([shapely.box(*r["bbox"])], crs=CRS).to_crs(4326).total_bounds for k, r in REGIONS.items()}


def case_02d():
    bad = 0
    for key, (W, S, E, N) in _range_boxes().items():
        p = f"{SHARED}/cache/trails_osm_{key}.json"
        if not os.path.exists(p):
            say(f"  02d {key}: no saved copy")
            continue
        q = f"""[out:json][timeout:600];
way["highway"~"^(path|footway|bridleway|track|steps)$"]({S},{W},{N},{E})->.w;
.w out geom;
rel(bw.w)["route"~"^(hiking|foot)$"];
out body;"""
        bad += compare_elements(f"02d {key}", json.load(open(p)), osmlocal.query(q, DATE), regions_of(q), mtime(p),
                                data_of(q))
    return bad


def case_02e():
    bad = 0
    for key, (W, S, E, N) in _range_boxes().items():
        p = f"{SHARED}/cache/access_osm_{key}.json"
        if not os.path.exists(p):
            say(f"  02e {key}: no saved copy")
            continue
        q = f"""[out:json][timeout:600];
(way["highway"~"^(primary|secondary|tertiary|unclassified|track)$"]({S},{W},{N},{E});
 way["highway"~"^(residential|service)$"]["surface"~"^(unpaved|gravel|fine_gravel|compacted|dirt|earth|ground|sand|rock)$"]({S},{W},{N},{E});
 way["highway"~"^(residential|service)$"]["tracktype"]({S},{W},{N},{E}););
out geom;
(nwr["amenity"="parking"]({S},{W},{N},{E}); node["highway"="trailhead"]({S},{W},{N},{E}););
out center tags;"""
        bad += compare_elements(f"02e {key}", json.load(open(p)), osmlocal.query(q, DATE), regions_of(q), mtime(p),
                                data_of(q))
    return bad


def case_02f():
    p = f"{SHARED}/osm_falls.json"
    if not os.path.exists(p):
        say("  02f: no saved copy")
        return 0
    old = json.load(open(p))
    FW = "[Ff]alls?\\b|[Cc]ascades?|[Cc]ataract|[Pp]otholes?|[Ff]lume|[Pp]unch ?[Bb]owl|[Ss]wimming [Hh]ole"

    def osm_query(bb):
        return f"""[out:json][timeout:600];
(nwr["waterway"="waterfall"]{bb}; nwr["natural"="waterfall"]{bb}; nwr["waterway"="rapids"]["name"]{bb};
 nwr["leisure"~"^(swimming_area|bathing_place)$"]{bb};
 nwr["sport"="swimming"]["leisure"!~"^(sports_centre|swimming_pool|fitness_centre|sports_hall|water_park|pitch|common)$"]["amenity"!="swimming_pool"]{bb};
 nwr["water"="stream_pool"]{bb};
 nwr["name"~"{FW}"]["leisure"~"^(park|nature_reserve)$"]{bb};
 nwr["name"~"{FW}"]["tourism"="attraction"]{bb};
 nwr["name"~"{FW}|[Ss]wim"]["natural"~"^(water|beach)$"]{bb};);
out tags bb;"""
    boxes = gpd.GeoSeries([shapely.box(*R["bbox"]) for R in REGIONS.values()], crs=CRS)
    W, S, E, N = gpd.GeoSeries([boxes.union_all().envelope.segmentize(1000)], crs=CRS).to_crs(4326).total_bounds
    step = 0.5
    nx, ny = max(1, int(np.ceil((E - W) / step))), max(1, int(np.ceil((N - S) / step)))
    els, qs = {}, []
    for i in range(nx):
        for j in range(ny):
            w_, e_ = W + (E - W) * i / nx, W + (E - W) * (i + 1) / nx
            s_, n_ = S + (N - S) * j / ny, S + (N - S) * (j + 1) / ny
            q = osm_query(f"({s_:.5f},{w_:.5f},{n_:.5f},{e_:.5f})")
            qs.append(q)
            for el in osmlocal.query(q, DATE):
                els[(el["type"], el["id"])] = el
    regs = sorted({r for q in qs for r in regions_of(q)})
    return compare_elements("02f osm_falls", old["data"], list(els.values()), regs, mtime(p), data_of(qs[0]))


def case_05_score():
    bad = 0
    for rng, R in REGIONS.items():
        p = f"{RAWA}/{rng}/osm_waterways.gpkg"
        if not os.path.exists(p):
            say(f"  05_score {rng}: no saved copy")
            continue
        w0, s0, e0, n0 = gpd.GeoSeries([shapely.box(*R["bbox"])], crs=CRS).to_crs(4326).total_bounds
        q = (f'[out:json][timeout:600];way["waterway"~"^(river|stream)$"]["name"]'
             f'({s0:.5f},{w0:.5f},{n0:.5f},{e0:.5f});out geom;')
        els = [e for e in osmlocal.query(q, DATE) if len(e.get("geometry") or []) >= 2]
        g = gpd.GeoDataFrame({"name": [e["tags"]["name"] for e in els]}, crs=4326,
                             geometry=[shapely.LineString([(q_["lon"], q_["lat"]) for q_ in e["geometry"]]) for e in els]
                             ).to_crs(CRS)
        bad += compare_frames(f"05_score {rng}/osm_waterways", p, g, ids_of(els), regions_of(q), mtime(p), ["name"],
                              data_of(q))
    return bad


def case_05d():
    p = f"{SHARED}/cache/osm_water.json"
    if not os.path.exists(p):
        say("  05d: no saved copy")
        return 0
    boxes = gpd.GeoSeries([shapely.box(*v["bbox"]) for v in REGIONS.values()], crs=CRS)
    w_, s_, e_, n_ = boxes.to_crs(4326).total_bounds
    q = (f'[out:json][timeout:300];(way["natural"="water"]({s_},{w_},{n_},{e_});'
         f'way["landuse"="reservoir"]({s_},{w_},{n_},{e_}););out tags geom;')
    return compare_elements("05d osm_water", json.load(open(p)), osmlocal.query(q, DATE), regions_of(q), mtime(p))


def case_08():
    bad = 0
    for rng, R in REGIONS.items():
        p = f"{SHARED}/cache/cycleways_{rng}.json"
        if not os.path.exists(p):
            say(f"  08 {rng}: no saved copy")
            continue
        W_, S_, E_, N_ = gpd.GeoSeries([shapely.box(*R["bbox"])], crs=CRS).to_crs(4326).total_bounds
        q = f'[out:json][timeout:300];way["highway"="cycleway"]({S_},{W_},{N_},{E_});out geom;'
        bad += compare_elements(f"08 {rng} cycleways", json.load(open(p)), osmlocal.query(q, DATE), regions_of(q),
                                mtime(p))
    return bad


def case_09():
    p = f"{SHARED}/osm_major_roads.gpkg"
    if not os.path.exists(p) or not os.path.exists(p + ".extent.json"):
        say("  09: no saved copy")
        return 0
    W, S, E, N = json.load(open(p + ".extent.json"))
    q = f"""[out:json][timeout:600];
    way["highway"~"^(motorway|trunk|primary|secondary)(_link)?$"]({S},{W},{N},{E}); out geom;"""
    els = [el for el in osmlocal.query(q, DATE) if el["type"] == "way"]
    feats = [{"type": "Feature", "properties": {"highway": el["tags"].get("highway"), "name": el["tags"].get("name"),
              "oneway": el["tags"].get("oneway")},
              "geometry": {"type": "LineString", "coordinates": [[g["lon"], g["lat"]] for g in el["geometry"]]}}
             for el in els]
    g = gpd.GeoDataFrame.from_features(feats, crs=4326).to_crs(CRS)
    return compare_frames("09 osm_major_roads", p, g, ids_of(els), regions_of(q), mtime(p),
                          ["highway", "name", "oneway"], data_of(q))


def case_buried():
    bad = 0
    WATERWAYS = "river|stream|brook|canal|ditch|drain|tidal_channel|culvert"
    LIFECYCLE = ("disused", "abandoned", "was", "razed", "demolished", "historic", "removed")
    for rng, R in REGIONS.items():
        p = f"{RAWA}/{rng}/osm_waterways_tags.gpkg"
        if not os.path.exists(p) or not os.path.exists(p + ".extent.json"):
            say(f"  buried {rng}: no saved copy")
            continue
        X0, Y0, X1, Y1 = json.load(open(p + ".extent.json"))
        epsg = gpd.read_file(p, rows=1).crs
        g_ = shapely.segmentize(shapely.box(X0, Y0, X1, Y1), 500)
        xy = shapely.get_coordinates(g_)
        x, y = Transformer.from_crs(epsg, 4326, always_xy=True).transform(xy[:, 0], xy[:, 1])
        w, s, e, n = float(np.min(x)), float(np.min(y)), float(np.max(x)), float(np.max(y))
        bb = f"({s:.5f},{w:.5f},{n:.5f},{e:.5f})"
        keys = [f'"waterway"~"^({WATERWAYS})$"'] + [f'"{k}:waterway"' for k in LIFECYCLE]
        q = f"[out:json][timeout:600];({''.join(f'way[{k}]{bb};' for k in keys)});out tags geom;"
        els = osmlocal.query(q, DATE)
        to = Transformer.from_crs(4326, epsg, always_xy=True)
        rows, lines, kept = [], [], []
        for el in els:                                 # buried.py's conversion
            qq = el.get("geometry") or []
            if len(qq) < 2:
                continue
            t = el.get("tags", {})
            xx, yy = to.transform([v["lon"] for v in qq], [v["lat"] for v in qq])
            life = [v for k, v in t.items() if k.endswith(":waterway")]
            hidden = (bool(life) or t.get("tunnel") in ("yes", "culvert", "flooded") or t.get("covered") == "yes"
                      or t.get("location") == "underground" or t.get("waterway") == "culvert")
            rows.append({"name": t.get("name"), "waterway": t.get("waterway") or life[0], "open": not hidden})
            lines.append(shapely.LineString(np.c_[xx, yy]))
            kept.append(el)
        g = gpd.GeoDataFrame(pd.DataFrame(rows, columns=["name", "waterway", "open"]), geometry=lines, crs=epsg)
        bad += compare_frames(f"buried {rng}/osm_waterways_tags", p, g, ids_of(kept), regions_of(q), mtime(p),
                              ["name", "waterway", "open"], data_of(q))
    return bad


def case_trailrules():
    bad = 0
    for key, (W, S, E, N) in _range_boxes().items():
        p = f"{SHARED}/cache/access_osm_cycleway_{key}.json"
        if not os.path.exists(p):
            say(f"  trailrules {key}: no saved copy")
            continue
        q = f'[out:json][timeout:300];way["highway"="cycleway"]({S},{W},{N},{E});out geom;'
        bad += compare_elements(f"trailrules {key} cycleways", json.load(open(p)), osmlocal.query(q, DATE),
                                regions_of(q), mtime(p))
    return bad


def _audit_tiles(step):
    t = Transformer.from_crs(CRS, 4326, always_xy=True)
    xs, ys = [], []
    for b in REGIONS.values():
        x0, y0, x1, y1 = b["bbox"]
        for x, y in ((x0, y0), (x0, y1), (x1, y0), (x1, y1)):
            lo, la = t.transform(x, y)
            xs.append(lo)
            ys.append(la)
    w, s, e, n = min(xs) - 0.01, min(ys) - 0.01, max(xs) + 0.01, max(ys) + 0.01
    nx, ny = max(1, int(np.ceil((e - w) / step))), max(1, int(np.ceil((n - s) / step)))
    for i in range(nx):
        for j in range(ny):
            yield (s + (n - s) * j / ny, w + (e - w) * i / nx, s + (n - s) * (j + 1) / ny, w + (e - w) * (i + 1) / nx)


def case_audit_swim():
    p = f"{CROOT}/audit/reference/{AREA}/osm_swim.json"
    if not os.path.exists(p):
        say("  audit swim: no saved copy")
        return 0
    els, qs = {}, []
    for s, w, n, e in _audit_tiles(0.5):
        bb = f"({s:.5f},{w:.5f},{n:.5f},{e:.5f})"
        q = f"""[out:json][timeout:300];
(nwr["leisure"~"^(swimming_area|bathing_place)$"]{bb};
 nwr["sport"="swimming"]["leisure"!~"^(sports_centre|swimming_pool|fitness_centre|sports_hall|water_park|pitch)$"]["amenity"!="swimming_pool"]{bb};
 nwr["water"="stream_pool"]{bb}; nwr["natural"="water"]["swimming"="yes"]{bb}; nwr["swimming"="yes"]["natural"!="water"]["leisure"!="swimming_pool"]{bb};);
out tags center;"""
        qs.append(q)
        for el in osmlocal.query(q, DATE):
            els[(el["type"], el["id"])] = el
    regs = sorted({r for q in qs for r in regions_of(q)})
    return compare_elements("audit osm_swim", json.load(open(p)), list(els.values()), regs, mtime(p), data_of(qs[0]))


def case_audit_waterways():
    p = f"{CROOT}/audit/reference/{AREA}/osm_waterways.gpkg"
    if not os.path.exists(p):
        say("  audit waterways: no saved copy (the query is parsed and answered only)")
        for s, w, n, e in list(_audit_tiles(0.25))[:1]:
            q = f'[out:json][timeout:300];way["waterway"~"^(river|stream)$"]({s:.5f},{w:.5f},{n:.5f},{e:.5f});out tags geom;'
            say(f"    one tile answered: {len(osmlocal.query(q, DATE))} ways")
        return 0
    say("  audit waterways: copy found but not compared (not written by this test)")
    return 0


CASES = {"02": case_02, "02c": case_02c, "02d": case_02d, "02e": case_02e, "02f": case_02f, "05_score": case_05_score,
         "05d": case_05d, "08": case_08, "09": case_09, "buried": case_buried, "trailrules": case_trailrules,
         "audit_swim": case_audit_swim, "audit_waterways": case_audit_waterways}

if __name__ == "__main__":
    say(f"# osmlocal against saved Overpass answers: {AREA}, Geofabrik extracts of {DATE} "
        f"({dt.datetime.now():%Y-%m-%d %H:%M})")
    total = 0
    for name in (CASES_ASKED or CASES):
        t0 = time.time()
        say(f"== {name}")
        try:
            total += CASES[name]()
        except osmlocal.Unsupported as e:
            say(f"  UNSUPPORTED: {e}")
            total += 1
        say(f"  ({time.time() - t0:.0f} s)")
    say(f"UNEXPLAINED in all: {total}")
    os.makedirs(f"{ROOT}/audit/tables", exist_ok=True)
    with open(f"{ROOT}/audit/tables/osmlocal_diff_{AREA}_{DATE}.txt", "w") as f:
        f.write("\n".join(out_lines) + "\n")
