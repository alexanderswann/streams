"""Shared helpers for the audit scripts. Read-only on the project: nothing here writes outside audit/ or a scratchpad.

Sides to measure are picked by environment variables:
    SITE_DIR      folder holding <area>/map3d_data.js as published (default: the site clone's docs/ folder, the gh-pages
                  branch of github.com/alexanderswann/streams; before 2026-11-23 the maps were in the personal site's streams/);
                  the site keeps it as map3d_data.js.gz since 2026-11-25 (sitefile.py reads either)
    SITE_NAME     a label for the tables (default: the site clone's gh-pages commit)
    AUDIT_TABLES  folder the tables are written to (default: audit/tables)
    TABLES_DIR    (fish_score_audit.py, falls_lakes_checks.py) folder with <area>/stream_reaches_ranked.csv etc.,
                  tried before output/<area>/
config.py is not imported (it creates folders): its AREAS table is read from the source text.
"""
import ast, gzip, json, os, pickle, hashlib, re, subprocess, sys, warnings
import numpy as np
import sitefile                       # a map file, plain or as the site keeps it (<name>.gz)

warnings.filterwarnings("ignore")
# the project this folder is in (a scratch copy's own, when run from one: the new-area test)
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCR = f"{ROOT}/scripts"
# the build being judged, whose data/ the checks read (area.json, gauges, lakes, NHD units): a scratch root's maps are
# judged on its own data, so a map only that root holds (one a laptop built, not promoted yet) has its own (run_all.sh
# sets it from the maps folder; 2026-12-02: the live12 batch's checks failed on the four new maps, KeyError 'crs')
BROOT = os.environ.get("AUDIT_BUILD_ROOT") or ROOT
CLONE = f"{ROOT}/publish/streams-site"
SITE_DIR = os.environ.get("SITE_DIR", f"{CLONE}/docs")
TABLES = os.environ.get("AUDIT_TABLES", f"{ROOT}/audit/tables")
# parsed maps (cached_parse): the project's audit/cache (gitignored), AUDIT_CACHE where a run wants another. Until
# 2026-12-03 the Mac's default was one session's scratchpad, which a restart or a cleanup can wipe.
CACHE = os.environ.get("AUDIT_CACHE", f"{ROOT}/audit/cache")
os.makedirs(TABLES, exist_ok=True)
os.makedirs(CACHE, exist_ok=True)


def site_name():
    if os.environ.get("SITE_NAME"):
        return os.environ["SITE_NAME"]
    if SITE_DIR.startswith(CLONE):
        return subprocess.run(["git", "-C", CLONE, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    return os.path.basename(SITE_DIR.rstrip("/"))


def _worked_out(area):
    """What 00_area.py worked out for an area (data/derived/<area>/_shared/area.json, as config.py's _worked_out reads
    it); {} before it has run."""
    try:
        with open(f"{BROOT}/data/derived/{area}/_shared/area.json") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def _filled(area, a):
    """An entry with crs and ranges, the way config.py completes AREAS[AREA]: an entry given only a label, a home and an
    outline (the new areas, the new-area test's places) takes them from what 00_area.py worked out. Left as it is
    before 00_area.py has run."""
    if "crs" in a and "ranges" in a and all("hu4" in r for r in a["ranges"].values()):
        return a
    w = _worked_out(area)
    a = dict(a)
    if "crs" not in a and "crs" in w:
        a["crs"] = w["crs"]
    if "ranges" not in a and "ranges" in w:
        a["ranges"] = {k: dict(label=r["label"], hu4=tuple(r.get("hu4", ())), bbox=tuple(r["bbox"]))
                       for k, r in w["ranges"].items()}
    elif "ranges" in a:                            # boxes laid by hand: a box without hu4 takes the worked-out one
        dr = w.get("ranges", {})
        a["ranges"] = {k: (r if "hu4" in r else dict(r, hu4=tuple(dr.get(k, {}).get("hu4", ()))))
                       for k, r in a["ranges"].items()}
    return a


def _areas():
    tree = ast.parse(open(f"{SCR}/config.py").read())
    tables = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in ("AREAS", "NEW_AREAS"):
            ns = {}
            exec(compile(ast.Module([node], []), "config_AREAS", "exec"), {"dict": dict}, ns)
            tables.update(ns)
    if "AREAS" not in tables:
        raise SystemExit("AREAS not found in config.py")
    areas = tables["AREAS"]
    if os.environ.get("AREAS_FILE"):          # the new-area test's places (config.py reads them the same way)
        with open(os.environ["AREAS_FILE"]) as f:
            for k, v in json.load(f).items():
                areas.setdefault(k, v)
    # a new area (config.py's NEW_AREAS) joins only when a run names it, as config.py adds it for its own build: the
    # checks of a build of it (run_area.sh passes its one area) judge it, and a plain run lists the published maps only
    named = set(" ".join(os.environ.get(v, "") for v in ("AUDIT_AREAS", "AREAS", "AREA")).replace(",", " ").split())
    for k, v in tables.get("NEW_AREAS", {}).items():
        if k in named:
            areas.setdefault(k, v)
    return {k: _filled(k, v) for k, v in areas.items()}


AREAS = _areas()
NAMES = list(AREAS)


def epsg(area):
    return AREAS[area]["crs"]


def boxes(area):
    return AREAS[area]["ranges"]


CACHE_KEEP = int(os.environ.get("AUDIT_CACHE_KEEP", "4"))   # parsed maps kept per kind and area, last used first


def cached_parse(kind, area, raw, parse):
    """parse(raw), kept in CACHE as a gzip'd pickle named by kind, area and raw's hash. A hit marks the file used; a
    new one leaves the CACHE_KEEP most recently used of its kind and area and deletes the rest. Until 2026-12-03 the
    pickles were plain and never deleted: 24 GB in 11 days, 84 % of it maps no build or site held any more (a plain
    .pkl from then is still read). gzip, not zstd: the standard library has it on the Mac and the Linux worker."""
    stem = f"{CACHE}/{kind}_{area}_{hashlib.sha1(raw).hexdigest()[:16]}"
    for pk, op in ((f"{stem}.pkl.gz", gzip.open), (f"{stem}.pkl", open)):
        try:
            with op(pk, "rb") as f:
                d = pickle.load(f)
            os.utime(pk)
            return d
        except (FileNotFoundError, EOFError, pickle.UnpicklingError, gzip.BadGzipFile):
            pass                                           # not there, or another run deleted it or is writing it
    d = parse(raw)
    tmp = f"{stem}.{os.getpid()}.tmp"
    with gzip.open(tmp, "wb", compresslevel=3) as f:
        pickle.dump(d, f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp, f"{stem}.pkl.gz")
    own = re.compile(rf"{kind}_{re.escape(area)}_[0-9a-f]{{16}}\.pkl(\.gz)?")     # not another area's (ne_ct, not ne)
    mine = [os.path.join(CACHE, x) for x in os.listdir(CACHE) if own.fullmatch(x)]
    def used(p):
        try:
            return os.stat(p).st_mtime
        except FileNotFoundError:
            return 0
    for old in sorted(mine, key=used, reverse=True)[CACHE_KEEP:]:
        try:
            os.remove(old)
        except FileNotFoundError:
            pass
    return d


def load_map(area, site_dir=None):
    """The MAP3D object of an area's published map3d_data.js (cached as a pickle keyed by the file's hash)."""
    path = f"{site_dir or SITE_DIR}/{area}/map3d_data.js"
    def parse(raw):
        s = raw.decode("utf-8")
        return json.loads(s[s.index("{"):s.rindex("}") + 1])
    return cached_parse("map", area, sitefile.read_bytes(path), parse)


def streams_gdf(area, layer="streams", site_dir=None, project=True):
    """A layer of the published map as a GeoDataFrame in the area's UTM zone (or lon/lat)."""
    import geopandas as gpd, shapely
    d = load_map(area, site_dir)
    feats = d[layer]["features"]
    props = [f["properties"] for f in feats]
    geoms = []
    for f in feats:
        g = f["geometry"]
        if g["type"] == "LineString":
            geoms.append(shapely.LineString(g["coordinates"]))
        elif g["type"] == "MultiLineString":
            geoms.append(shapely.MultiLineString(g["coordinates"]))
        else:
            geoms.append(shapely.geometry.shape(g))
    gdf = gpd.GeoDataFrame(props, geometry=geoms, crs=4326)
    return gdf.to_crs(epsg(area)) if project else gdf


def seg_midpoints(geoms, step=25.0):
    """Cut every line into pieces of at most `step` metres: (x, y, length, index of the line) per piece."""
    import shapely
    g = shapely.segmentize(np.asarray(geoms, dtype=object), step)
    parts, pidx = shapely.get_parts(g, return_index=True)
    xy, idx = shapely.get_coordinates(parts, return_index=True)
    same = idx[1:] == idx[:-1]
    a, b = xy[:-1][same], xy[1:][same]
    ln = np.hypot(*(b - a).T)
    mid = (a + b) / 2
    return mid[:, 0], mid[:, 1], ln, pidx[idx[:-1][same]]


def nearest_dist(px, py, tree_geoms, maxd=500.0):
    """Distance from each point to the nearest of tree_geoms (inf beyond maxd), and that geometry's index (-1)."""
    import shapely
    tree = shapely.STRtree(np.asarray(tree_geoms, dtype=object))
    pts = shapely.points(px, py)
    (pi, ti), dist = tree.query_nearest(pts, max_distance=maxd, return_distance=True, all_matches=False)
    d = np.full(len(pts), np.inf)
    j = np.full(len(pts), -1)
    d[pi] = dist
    j[pi] = ti
    return d, j


def nhd_lines(area):
    """NHD HR flowlines of every box of an area, in the area's UTM zone, duplicates across boxes dropped."""
    import geopandas as gpd, pandas as pd
    out = []
    for r in boxes(area):
        p = f"{BROOT}/data/raw/{area}/{r}/nhd_flowlines.gpkg"
        if os.path.exists(p):
            g = gpd.read_file(p)
            g["box"] = r
            out.append(g.to_crs(epsg(area)))
    g = pd.concat(out, ignore_index=True)
    g["wkb"] = g.geometry.to_wkb()
    g = g.drop_duplicates("wkb").drop(columns="wkb").reset_index(drop=True)
    return gpd.GeoDataFrame(g, geometry="geometry", crs=epsg(area))


def area_box_union(area):
    import shapely
    return shapely.union_all([shapely.box(*b["bbox"]) for b in boxes(area).values()])


MI = 1609.344
FT = 0.3048


def surveys(tr):
    """streams_traced.gpkg's (survey picked, survey read) per reach, as plain arrays of str: the read one is the pick where
    05e kept none (before 2026-12-21) or read a point cloud ("PC:...", whose name holds no year; the pick's does). In
    plain Python: pandas 3 keeps text in its own array type, which numpy's text functions refuse (2026-12-25:
    lidar_currency.py stopped on kenai_test, the first map traced since 05e writes sv_read)."""
    text = lambda c: np.array(["" if v is None or v != v else str(v) for v in tr[c]], dtype=object)
    sv = text("sv")
    if "sv_read" not in tr.columns:
        return sv, sv
    return sv, np.array([p if r == "" or r.startswith("PC:") else r for p, r in zip(sv, text("sv_read"))], dtype=object)
