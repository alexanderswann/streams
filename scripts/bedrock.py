"""Bedrock under the creeks, from the USGS State Geologic Map Compilation (SGMC): rock classes, the rock under each
reach and the share of each reach's watershed on limestone or dolomite (the user, 2026-11-30: the "Bedrock (USGS)"
overlay and the popups' "Bedrock" and "Drains" lines; patch 2: the cooling credit, watertemp.py). 11f_bedrock.py
writes the step's files with it; watertemp.py reads carbonate_share() at its measured sites.

Source: Horton, J.D., 2017, The State Geologic Map Compilation (SGMC) geodatabase of the conterminous United States
(ver. 1.1, August 2017): U.S. Geological Survey data release, https://doi.org/10.5066/F7WH2N65 (methods: USGS Data
Series 1052). Public domain; USGS asks for credit, a note of what was changed and no claim that USGS approved it
(credits.py). It joins the 48 state geologic maps (1:50,000 to 1:1,000,000; most here 1:250,000-1:500,000), so a unit's
edge can be off by a few hundred feet and a narrow valley missed: a picture of the rock, not a spring finder. The
436 MB geodatabase is read once into data/raw/_national/sgmc/ and kept (a data release: it doesn't change).

Rock classes (CLASSES), from each polygon's GENERALIZED_LITH and MAJOR1 and its unit's ranked rocks (the Lithology
table: LITH_RANK Major / Minor / Incidental, LITH1 > LITH2 > LITH3):
  carb  limestone, dolomite or marble: GENERALIZED_LITH sedimentary or metamorphic carbonate, or MAJOR1 a carbonate rock
  mix   limestone or marble as a second major rock (Waits River phyllite and limestone, Stony Point shale...)
  sed   the other sedimentary rocks: sandstone, shale, siltstone, conglomerate (and their slightly metamorphosed forms)
  xtl   granite, gneiss, schist and the other intrusive and metamorphic rocks
  vol   volcanic rocks
  unc   unconsolidated: valley fill, glacial deposits, the coastal plain's sand and clay
  wat   water (not drawn)
A unit with limestone only as a minor or incidental rock is drawn as its main rock: counted as limestone, the minor
marble lenses in LA's gneiss and Eocene marine rocks would have called 2,887 mi of LA's creeks limestone (measured
2026-11-30).

The watershed's share (carbonate_share): the area on carbonate (carb in full, mix as half) above a point, over its whole
drainage, on the boxes' D8 grids (flowdir.tif, routed together by 03b_stitch.py). The boxes' grids are read one by one:
each box's own accumulation, then the water each hands the next across their shared edge (the cell a direction points out
of the box to), followed down the next box's grid, box after box until nothing changes.
Water that comes in from outside the map or from above a dam (inflows.json, crossbox.py) brings the rock of the
watershed it comes from (outside_rock): the USGS watershed units above the point it comes in at (WBDHU12, in the NHD
files every map has), on the same geologic maps. Until 2026-12-29 it counted as watershed without limestone: 5,254 mi of
the 14 maps' creeks saw less than 80 % of their watersheds, 4,644 of them shown without limestone. Held to 444 reaches
there with measured alkalinity (creeks left out in turn), the filled share misses it by 15 % less on the maps with
limestone (0.519 -> 0.442 on the log scale; 293 reaches, 95 creeks), and it is the whole walk's own share within 0.02
on average where both can be read. Where less than SEEN_MIN of a watershed's rock is known the share is unknown (NaN),
never 0, unless the part that is known alone reaches DRAINS_MIN: then that part, a floor ("at least").
"""
import collections, json, os, zipfile
import surveyfiles
import numpy as np, pandas as pd, geopandas as gpd, rasterio, rasterio.features, rasterio.transform, pyogrio, shapely
from numba import njit

from config import NATIONAL, REGIONS, CRS, RES, SHARED_DERIVED, derived_dir

DIR = f"{NATIONAL}/sgmc"
GDB = f"{DIR}/USGS_StateGeologicMapCompilation_ver1.1.gdb"
URL = ("https://www.sciencebase.gov/catalog/file/get/5888bf4fe4b05ccb964bab9d?f=__disk__24%2Ff6%2Fe1%2F"
       "24f6e139c181fd9fe43df2aaf7f50b1c5b3b6297")                    # USGS_SGMC_Geodatabase.zip, 436 MB
ALBERS = "ESRI:102039"                                                # the geodatabase's own CRS
# class key -> (label for the layer's key, colour, weight in the carbonate share)
CLASSES = {"carb": ("Limestone, dolomite, marble", "#20c997", 1.0),
           "mix": ("Mixed, with limestone", "#96f2d7", 0.5),
           "sed": ("Sandstone, shale", "#e2b866", 0.0),
           "xtl": ("Granite, gneiss, schist", "#f08c8c", 0.0),
           "vol": ("Volcanic", "#b197fc", 0.0),
           "unc": ("Sand, gravel, clay", "#ffe8a1", 0.0),
           "wat": ("Water", None, 0.0)}
CARB_WORDS = ("Limestone", "Dolostone", "Carbonate", "Marble", "Metacarbonate", "Marlstone")
COLS = ["UNIT_LINK", "UNIT_NAME", "MAJOR1", "MAJOR2", "MAJOR3", "GENERALIZED_LITH"]


def user_zip():
    """USGS_SGMC_Geodatabase.zip as the user saved it, else None."""
    return surveyfiles.user_file("usgs_sgmc", ".zip")


def ensure():
    """The geodatabase, unpacked once from the user's copy of the zip (www.sciencebase.gov refuses Claude's agents:
    never fetched). FileNotFoundError when neither is there."""
    if os.path.isdir(GDB):
        return GDB
    z = user_zip()
    if not z:
        raise FileNotFoundError(f"{GDB}: a file for the user to download into {surveyfiles.INBOX}/us/usgs_sgmc/: {URL}")
    os.makedirs(DIR, exist_ok=True)
    with zipfile.ZipFile(z) as zf:
        names = [n for n in zf.namelist() if ".gdb/" in n]
        for n in names:                     # the zip holds USGS_SGMC_Geodatabase/<name>.gdb/...
            rel = n[n.index(os.path.basename(GDB)):]
            if n.endswith("/"):
                continue
            os.makedirs(os.path.dirname(f"{DIR}/{rel}"), exist_ok=True)
            with zf.open(n) as src, open(f"{DIR}/{rel}.part", "wb") as dst:
                dst.write(src.read())
            os.replace(f"{DIR}/{rel}.part", f"{DIR}/{rel}")
    return GDB


_lith = None


def _units():
    """(units with a carbonate major rock, with one as a minor rock, with an unconsolidated major rock)"""
    global _lith
    if _lith is None:
        t = pyogrio.read_dataframe(ensure(), layer="Lithology", read_geometry=False)
        carb = (t.LITH2 == "Carbonate") | (t.LITH3 == "Metacarbonate")
        major = t.LITH_RANK.fillna("").str.startswith(("Major", "Indeterminate"))
        _lith = (set(t.UNIT_LINK[carb & major]), set(t.UNIT_LINK[carb & ~major]),
                 set(t.UNIT_LINK[major & (t.LITH1 == "Unconsolidated")]))
    return _lith


def rock_class(r):
    """A polygon's class key (module docstring)."""
    carb_major, _, uncons = _units()
    g, m1 = r.GENERALIZED_LITH or "", r.MAJOR1 or ""
    if g in ("Water", "Ice", "Dam"):
        return "wat"
    if g.startswith("Unconsolidated") or (r.UNIT_LINK in uncons and m1 not in CARB_WORDS):
        return "unc"
    if g in ("Sedimentary, carbonate", "Metamorphic, carbonate") or m1 in CARB_WORDS:
        return "carb"
    if r.UNIT_LINK in carb_major:
        return "mix"
    if g.startswith("Igneous, volcanic") or g == "Metamorphic, volcanic":
        return "vol"
    if g.startswith("Sedimentary") or g in ("Metamorphic, sedimentary clastic", "Metamorphic, sedimentary"):
        return "sed"
    return "xtl"


def rocks_text(r):
    """'limestone, dolostone': the unit's major rocks as SGMC names them, in its order."""
    seen = []
    for m in (r.MAJOR1, r.MAJOR2, r.MAJOR3):
        if isinstance(m, str) and m and m.lower() not in seen and m not in ("Clastic", "Sedimentary", "Unconsolidated"):
            seen.append(m.lower().replace("-", " "))
    return ", ".join(seen)


def polygons(bounds, crs=CRS):
    """The SGMC polygons over `bounds` (in crs), in crs, with cls (class key) and rocks."""
    # the whole outline, densified: two corners alone miss a corner of the box where the projections turn (LA's south-east)
    bb = gpd.GeoSeries([shapely.box(*bounds).segmentize(2000)], crs=crs).to_crs(ALBERS).total_bounds
    g = pyogrio.read_dataframe(ensure(), layer="SGMC_Geology", bbox=tuple(bb), columns=COLS)
    g["cls"] = [rock_class(r) for r in g.itertuples()]
    g["rocks"] = [rocks_text(r) for r in g.itertuples()]
    g["geometry"] = g.geometry.make_valid()
    g = g.to_crs(crs)
    import geomaps                      # the states' own finer maps, laid over SGMC where the area is in their state
    from config import WORKED_OUT
    return geomaps.apply(g, bounds, crs, tuple(WORKED_OUT.get("states", ())) + tuple(WORKED_OUT.get("edge_states", ())))


def young_lava(bounds, crs=CRS):
    """polygons() for carbonate_share(rock=...), counting young lava in place of limestone: SGMC's volcanic rocks no older than
    the Pliocene and as young as the Quaternary (the High Cascades, Lassen, Yellowstone). Snow and rain sink into it and come
    out of a few big springs at the ground's temperature, all summer (watertemp.py, with SUMMERS on)."""
    bb = gpd.GeoSeries([shapely.box(*bounds).segmentize(2000)], crs=crs).to_crs(ALBERS).total_bounds
    g = pyogrio.read_dataframe(ensure(), layer="SGMC_Geology", bbox=tuple(bb), columns=["AGE_MIN", "AGE_MAX", "GENERALIZED_LITH"])
    young = g.GENERALIZED_LITH.fillna("").str.startswith("Igneous, volcanic") & g.AGE_MIN.fillna("").str.contains("Quaternary") \
        & g.AGE_MAX.fillna("").str.contains("Quaternary|Pliocene")
    g["cls"], g["rocks"] = np.where(young, "carb", "xtl"), ""
    g["geometry"] = g.geometry.make_valid()
    return g.to_crs(crs)


# ---- the carbonate share of a watershed ----
CODES = (64, 128, 1, 2, 4, 8, 16, 32)                  # flowdir.tif's D8 codes (03b_stitch.py: N NE E SE S SW W NW)
_DR, _DC = np.zeros(256, np.int64), np.zeros(256, np.int64)
for _c, (_r, _q) in zip(CODES, ((-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1))):
    _DR[_c], _DC[_c] = _r, _q


@njit(cache=True)
def _accumulate(fd, wt, one, DR, DC):
    """Cells draining through each cell (itself included; `one`: 1 a cell, more where water from outside comes in) and
    their summed weight (03b_stitch.accumulate's walk)."""
    H, W = fd.shape
    indeg = np.zeros((H, W), np.uint8)
    for r in range(H):
        for c in range(W):
            k = fd[r, c]
            if k and (DR[k] or DC[k]):
                r2, c2 = r + DR[k], c + DC[k]
                if 0 <= r2 < H and 0 <= c2 < W and fd[r2, c2]:
                    indeg[r2, c2] += 1
    acc = np.zeros((H, W), np.float32)
    accw = np.zeros((H, W), np.float32)
    for r in range(H):
        for c in range(W):
            if fd[r, c]:
                acc[r, c] = one[r, c]
                accw[r, c] = wt[r, c]
    for r0 in range(H):
        for c0 in range(W):
            if fd[r0, c0] == 0 or indeg[r0, c0] != 0:
                continue
            r, c = r0, c0
            while True:
                indeg[r, c] = 255
                k = fd[r, c]
                if not (DR[k] or DC[k]):
                    break
                r2, c2 = r + DR[k], c + DC[k]
                if not (0 <= r2 < H and 0 <= c2 < W) or fd[r2, c2] == 0:
                    break
                acc[r2, c2] += acc[r, c]
                accw[r2, c2] += accw[r, c]
                indeg[r2, c2] -= 1
                if indeg[r2, c2] != 0:
                    break
                r, c = r2, c2
    return acc, accw


@njit(cache=True)
def _exits(fd, DR, DC):
    """Flat cells whose D8 direction points out of the box (crossbox.py follows them into the next box)."""
    H, W = fd.shape
    out = []
    for r in range(H):
        step = 1 if r == 0 or r == H - 1 else max(W - 1, 1)
        for c in range(0, W, step):
            k = fd[r, c]
            if k and (DR[k] or DC[k]):
                r2, c2 = r + DR[k], c + DC[k]
                if not (0 <= r2 < H and 0 <= c2 < W):
                    out.append(r * W + c)
    return np.array(out, np.int64)


@njit(cache=True)
def _hits(fd, starts, label, DR, DC):
    """For each start cell, the labels (>= 0) of the cells on its D8 path down the box: (start index, label) pairs."""
    H, W = fd.shape
    si, lb = [], []
    for i in range(len(starts)):
        cell = starts[i]
        r, c = cell // W, cell % W
        n = 0
        while 0 <= r < H and 0 <= c < W and fd[r, c] and n < 8 * (H + W):
            q = r * W + c
            if label[q] >= 0:
                si.append(i)
                lb.append(label[q])
            k = fd[r, c]
            if not (DR[k] or DC[k]):
                break
            r, c = r + DR[k], c + DC[k]
            n += 1
    return np.array(si, np.int64), np.array(lb, np.int64)


def _place(region, xy, km2):
    """Row and column of each point's channel: the nearest cell within SITE_CELLS whose own drainage (area_km2.tif) is
    the site's within SITE_TIMES, else None. A thermometer's coordinates stand 100 m and more off its channel (rounded
    ones do), and the channel within a few cells of it is then often a hillside's or a side creek's: its watershed was read
    as 0 % limestone at 108 of central Pennsylvania's 744 sites (2026-12-29)."""
    p, out = f"{derived_dir(region)}/area_km2.tif", [None] * len(xy)
    if km2 is None or not os.path.exists(p):
        return out
    n = SITE_CELLS
    with rasterio.open(p) as src:
        for i, ((x, y), a) in enumerate(zip(xy, km2)):
            if not (np.isfinite(a) and a > 0):
                continue
            c, r = ~src.transform * (x, y)
            r, c = int(np.floor(r)), int(np.floor(c))
            r0, c0, r1, c1 = max(r - n, 0), max(c - n, 0), min(r + n + 1, src.height), min(c + n + 1, src.width)
            if r0 >= r1 or c0 >= c1:
                continue
            w = src.read(1, window=((r0, r1), (c0, c1))).astype(float)
            ok = (w >= a / SITE_TIMES) & (w <= a * SITE_TIMES)
            if ok.any():
                rr, cc = np.ogrid[r0:r1, c0:c1]
                far = np.hypot(rr - r, cc - c) + SITE_CELLS * np.abs(np.log(np.where(ok, w, a) / a))
                k, j = np.unravel_index(int(np.argmin(np.where(ok, far, np.inf))), w.shape)
                out[i] = (r0 + k, c0 + j)
    return out


def _snap(acc, r, c, rad):
    """The cell of most flow within rad cells of (r, c) (a site's point beside its channel)."""
    H, W = acc.shape
    a0, a1, b0, b1 = max(r - rad, 0), min(r + rad + 1, H), max(c - rad, 0), min(c + rad + 1, W)
    if a0 >= a1 or b0 >= b1:
        return None
    win = acc[a0:a1, b0:b1]
    i, j = np.unravel_index(int(np.argmax(win)), win.shape)
    return (a0 + i) * W + (b0 + j)


SEEN_MIN = 0.80         # a watershed's limestone share is known where the rock of this much of it is
SITE_CELLS = 20         # a site's channel is looked for this many cells (200 m) around it, by its drainage ...
SITE_TIMES = 1.3        # ... which the cell's own must be within this many times of
UNIT_CELL = 200.0       # m: the grid the outside watersheds' rock is counted on (their units are some 35 sq mi)
UNIT_TIMES = 1.5        # the units above a point stand for the water that comes in there when their area is within this
                        # many times of it; a smaller water is its own unit's rock (up to 1.25 x the unit)
EXIT_MIN_CELLS = 100    # a box's water handed to the next box from this many cells (0.01 km2), or any on carbonate


def _units_above(units, tohuc):
    """{unit: the units that drain through it, itself included}, for `units`."""
    kids, out = {}, {}
    for a, b in tohuc.items():
        kids.setdefault(b, []).append(a)
    for u in units:
        seen, todo = {u}, [u]
        while todo:
            for k in kids.get(todo.pop(), ()):
                if k not in seen:
                    seen.add(k)
                    todo.append(k)
        out[u] = seen
    return out


def unit_share(unit, km2, above, areas):
    """The carbonate share of the km2 of water that comes in at a point in `unit`, or None (unknown). areas: a list of
    ({unit: km2}, {unit: km2 on carbonate}), the first that fits is taken: the units' parts outside the map, then the
    whole units (a river that leaves the map and comes back brings the map's own water)."""
    for whole in (True, False):
        for area, carb in areas:
            us = above[unit] if whole else (unit,)
            a = sum(area.get(u, 0.0) for u in us)
            if a > 0 and (a / UNIT_TIMES <= km2 <= a * UNIT_TIMES if whole else km2 <= 1.25 * a):
                return sum(carb.get(u, 0.0) for u in us) / a
    return None


def outside_rock(rock=None):
    """{region: [(row, col, km2, share)]}: the water that comes in from outside the map or over a dam (crossbox.py's
    inflows.json: the cell and the km2) whose rock is known, and the share of it on carbonate: the watershed units
    (WBDHU12) above the cell, on the geologic maps bedrock.polygons() reads. A water whose units don't add up to it
    (unit_share), or that comes from beyond the NHD files the map has, stays out: not seen."""
    p = f"{SHARED_DERIVED}/inflows.json"
    if not os.path.exists(p):
        return {}
    with open(p) as f:
        full = json.load(f)["full"]
    rows = [(r, int(e[0]), int(e[1]), float(e[2]), e[4]) for r, v in full.items() if r in REGIONS for e in v
            if e[4] != "edge" and e[2] > 0]
    files = [f for f in (f"{NATIONAL}/NHD_H_{h}_HU4_GPKG.gpkg" for h in sorted({h for v in REGIONS.values() for h in v["hu4"]}))
             if os.path.exists(f)]
    if not rows or not files:
        return {}
    hu = pd.concat([pyogrio.read_dataframe(f, layer="WBDHU12", columns=["huc12", "tohuc"]) for f in files], ignore_index=True)
    hu = hu.drop_duplicates("huc12").reset_index(drop=True)
    T = {}
    for r in {q[0] for q in rows}:
        with rasterio.open(f"{derived_dir(r)}/flowdir.tif") as src:
            T[r] = src.transform
    at = gpd.GeoSeries(gpd.points_from_xy(*zip(*[T[r] * (c + 0.5, i + 0.5) for r, i, c, *_ in rows])), crs=CRS).to_crs(hu.crs)
    i, k = shapely.STRtree(hu.geometry.values).query(at.values, predicate="intersects")
    unit = pd.Series(hu.huc12.to_numpy()[k], index=i).groupby(level=0).first()
    if unit.empty:
        return {}
    above = _units_above(set(unit), dict(zip(hu.huc12, hu.tohuc)))
    hu = hu[hu.huc12.isin(set().union(*above.values()))].to_crs(CRS).reset_index(drop=True)
    w, s, e, n = hu.total_bounds
    t = rasterio.transform.from_origin(w, n, UNIT_CELL, UNIT_CELL)
    shape = int((n - s) / UNIT_CELL) + 2, int((e - w) / UNIT_CELL) + 2
    ids = rasterio.features.rasterize(((g, j) for j, g in enumerate(hu.geometry, 1)), out_shape=shape, transform=t, dtype="int32")
    wt = _weights((rock or polygons)((w, s, e, n)), shape, t)
    inside = rasterio.features.rasterize([(shapely.box(*v["bbox"]), 1) for v in REGIONS.values()], out_shape=shape,
                                         transform=t, dtype="uint8") == 1
    c2 = UNIT_CELL ** 2 / 1e6
    tab = lambda m: tuple(dict(zip(hu.huc12, np.bincount(ids[m], weights=x, minlength=len(hu) + 1)[1:] * c2))
                          for x in (None, wt[m]))
    whole, out_ = tab(ids > 0), tab((ids > 0) & ~inside)
    got = {}
    for j, (r, row, col, km2, kind) in enumerate(rows):
        u = unit.get(j)
        v = None if u is None else unit_share(u, km2, above, [out_, whole] if kind == "outside" else [whole])
        if v is not None:
            got.setdefault(r, []).append((row, col, km2, min(v, 1.0)))
    print(f"rock of the water from outside the map: known for {sum(x[2] for v in got.values() for x in v):,.0f} of "
          f"{sum(q[3] for q in rows):,.0f} km2 ({sum(len(v) for v in got.values())} of {len(rows)} places it comes in at)")
    return got


def _weights(geo, shape, transform):
    """Each cell's weight in the carbonate share (CLASSES), from the polygons' classes."""
    wt = np.zeros(shape, np.float32)
    for k in ("mix", "carb"):            # carb last: it wins where the two touch
        g = geo[geo.cls == k]
        g = g[~(g.geometry.is_empty | g.geometry.isna())]
        if len(g):
            m = rasterio.features.rasterize(((s_, 1) for s_ in g.geometry), out_shape=shape, transform=transform,
                                            fill=0, dtype="uint8")
            wt[m == 1] = CLASSES[k][2]
    return wt


Share = collections.namedtuple("Share", "share carb_km2 km2 known inside")


def carbonate_share(points, snap=None, km2_full=None, rock=None):
    """points: {region: array (n, 2) of x, y in the area's CRS}. Returns {region: Share} per point. share: the share of the
    point's whole drainage on carbonate (module docstring), NaN where less than SEEN_MIN of its rock is known and the
    known part alone doesn't reach DRAINS_MIN; carb_km2, km2: the area on carbonate and the drainage; known: the share of
    it whose rock is known; inside: the share on carbonate that lies on the map's own ground (the water temperature's
    credit reads it: watertemp.py). The drainage is what the boxes' grids gather there, the water one box hands the next
    across their shared edge included (03b_stitch.py routes the boxes together, so area_km2.tif counts it) and the water
    from outside the map whose rock is known (outside_rock), or km2_full ({region: array}: 05c_drainages.py's
    area_full_km2, a site's NHDPlus drainage) where that is larger. snap: a site's point stands beside its channel: the cell of its own drainage near it
    (_place), else the one of most flow within this many cells (None: the point's own cell, as 05c_drainages.py reads a
    reach's own point). rock: another rock's polygons to count (young_lava) in place of the limestone's."""
    regions = list(REGIONS)
    geo = (rock or polygons)(_area_bounds())
    geo = geo[geo.cls.map(lambda k: CLASSES[k][2] > 0)]
    info, outside = {}, outside_rock(rock)
    # 1. each box alone: its own accumulation at its points and at the cells its water leaves it by
    for region in regions:
        with rasterio.open(f"{derived_dir(region)}/flowdir.tif") as src:
            fd, T = src.read(1), src.transform
        fd[~np.isin(fd, CODES)] = 0
        H, W = fd.shape
        wt, one = _weights(geo, fd.shape, T), np.ones(fd.shape, np.float32)
        c2 = RES * RES / 1e6
        own = wt.copy() if any(x[3] > 0 for x in outside.get(region, ())) else None       # the map's own ground alone
        for r, c, km2, v in outside.get(region, ()):          # the water from outside, put in where it comes in
            if fd[r, c]:
                one[r, c] += km2 / c2
                wt[r, c] += km2 * v / c2
        acc, accw = _accumulate(fd, wt, one, _DR, _DC)
        acci = accw if own is None else _accumulate(fd, own, one, _DR, _DC)[1]
        del wt, one, own
        inv = ~T
        pts = np.asarray(points.get(region, np.empty((0, 2))), float).reshape(-1, 2)
        pc = []
        near = _place(region, pts, None if km2_full is None else km2_full.get(region)) if snap else [None] * len(pts)
        for (x, y), rc in zip(pts, near):
            if rc is not None:
                pc.append(rc[0] * W + rc[1])
                continue
            c, r = inv * (x, y)
            r, c = int(np.floor(r)), int(np.floor(c))
            pc.append(_snap(acc, r, c, snap) if snap else (r * W + c if 0 <= r < H and 0 <= c < W else None))
        ex = _exits(fd, _DR, _DC)
        ex = ex[(acc.flat[ex] >= EXIT_MIN_CELLS) | (accw.flat[ex] > 0)]
        er, ec = np.divmod(ex, W)
        k = fd.flat[ex]
        tx, ty = T * (ec + 0.5 + _DC[k], er + 0.5 + _DR[k])      # the centre of the cell it flows into, next door
        info[region] = dict(T=T, H=H, W=W, pc=pc,
                            p_own=[np.array([acc.flat[q], accw.flat[q], acci.flat[q]], float) * c2 if q is not None else None for q in pc],
                            ex=ex, tx=np.asarray(tx), ty=np.asarray(ty),
                            e_own=np.column_stack([acc.flat[ex], accw.flat[ex], acci.flat[ex]]).astype(float) * c2)
        del fd, acc, accw, acci
    # 2. where each box's handed-on water goes in next door, and which points and exits its path there passes
    for region in regions:
        I = info[region]
        with rasterio.open(f"{derived_dir(region)}/flowdir.tif") as src:
            fd = src.read(1)
        fd[~np.isin(fd, CODES)] = 0
        H, W = I["H"], I["W"]
        label = np.full(H * W, -1, np.int64)
        keys = []
        for i, q in enumerate(I["pc"]):
            if q is not None and label[q] < 0:
                label[q] = len(keys); keys.append([("pt", i)])
            elif q is not None:
                keys[label[q]].append(("pt", i))
        for j, q in enumerate(I["ex"]):
            if label[q] < 0:
                label[q] = len(keys); keys.append([("ex", j)])
            else:
                keys[label[q]].append(("ex", j))
        starts, src_of = [], []
        inv = ~I["T"]
        for other in regions:
            if other == region:
                continue
            O = info[other]
            c, r = inv * (O["tx"], O["ty"])
            r, c = np.floor(r).astype(np.int64), np.floor(c).astype(np.int64)
            ok = (r >= 0) & (r < H) & (c >= 0) & (c < W)
            for j in np.flatnonzero(ok):
                starts.append(r[j] * W + c[j]); src_of.append((other, int(j)))
        I["into"] = {}
        if starts:
            si, lb = _hits(fd, np.array(starts, np.int64), label, _DR, _DC)
            for s_, l_ in zip(si, lb):
                for key in keys[l_]:
                    I["into"].setdefault(key, []).append(src_of[s_])
        del fd, label
    # 3. the handed-on water, box after box until nothing changes
    carried = {r: np.zeros((len(info[r]["ex"]), 3)) for r in regions}     # per exit: (km2, carbonate km2, the map's own) come in
    for _ in range(4 * len(regions) + 4):
        new = {}
        for region in regions:
            I = info[region]
            add = np.zeros((len(I["ex"]), 3))
            for j in range(len(I["ex"])):
                for other, jj in I["into"].get(("ex", j), ()):
                    add[j] += info[other]["e_own"][jj] + carried[other][jj]
            new[region] = add
        if all(np.allclose(new[r], carried[r]) for r in regions):
            break
        carried = new
    out = {}
    for region, pts in points.items():
        I = info[region]
        n = len(np.asarray(pts).reshape(-1, 2))
        o_ = Share(*(np.full(n, np.nan) for _ in Share._fields))
        full = None if km2_full is None else np.asarray(km2_full.get(region), float)
        for i in range(n):
            o = I["p_own"][i]
            if o is None:
                continue
            seen, w, own = o + sum((info[other]["e_own"][jj] + carried[other][jj] for other, jj in I["into"].get(("pt", i), ())),
                                   np.zeros(3))
            a = seen
            if full is not None and np.isfinite(full[i]):
                a = max(a, float(full[i]))
            o_.km2[i], o_.carb_km2[i] = a, w
            if a > 0:
                o_.known[i], o_.inside[i] = seen / a, min(own / a, 1.0)
                o_.share[i] = known_share(w / a, seen / a)
        out[region] = o_
    return out


def known_share(floor, known):
    """A watershed's limestone share from the part on limestone of all of it (floor) and the part whose rock is known: the
    floor where SEEN_MIN is known or the floor alone reaches DRAINS_MIN (16 of 17 such reaches with measured alkalinity
    hold 48 mg/L and more), else unknown (NaN)."""
    return min(floor, 1.0) if known >= SEEN_MIN or floor >= DRAINS_MIN else np.nan


def _area_bounds():
    b = np.array([v["bbox"] for v in REGIONS.values()], float)
    return b[:, 0].min() - 2000, b[:, 1].min() - 2000, b[:, 2].max() + 2000, b[:, 3].max() + 2000


# ---- the reaches' values, as 06_map.py reads them ----
FILE = "bedrock_streams.csv"
# A reach's watershed share on limestone or dolomite counts from here: the stream popup's "Drains" line (06_map.py) and
# the water-temperature estimate's limestone credit (watertemp.estimate) both start at it, so a creek the credit cools
# always says why in its popup (the credit reads the part on the map's own ground, never more than the share shown: the
# rock of the water from outside gains nothing at the thermometers, 11f_bedrock.py). The user, 2026-12-01: "Start at 10 %" (a credit under it moved White Clay Creek, 6 %
# limestone, and Pennypack Creek, 1 %, over the 74 F warm gate on a tenth of a degree).
DRAINS_MIN = 0.10


def attach(s, dirs):
    """s (06_map.py's reaches) with each range's bedrock_streams.csv (11f_bedrock.py): rock (class key), rock_text
    (the popup's "Bedrock" line), carb_ws (the watershed's carbonate share, empty where unknown) and carb_in (its part on
    the map's own ground, which the water temperature's credit reads). A range whose file is missing or lists
    other reaches (05_score.py ran again after it) gets none, with a note: the step is one the maps go without."""
    frames = []
    for d in dirs:
        p = f"{d}/{FILE}"
        if not os.path.exists(p):
            continue
        t = pd.read_csv(p)
        mine = s.sid[s.sid.str.startswith(os.path.basename(d) + ":")]
        if set(t.sid) != set(mine):
            print(f"NOTE: {p} lists other reaches than the map's ({len(t)} against {len(mine)}): no bedrock for "
                  f"{os.path.basename(d)} (run 11f_bedrock.py again)")
            continue
        frames.append(t)
    cols = ["rock", "rock_text", "carb_ws", "carb_in"]
    s = s.drop(columns=[c for c in cols if c in s])
    if not frames:
        for c in cols:
            s[c] = np.nan if c.startswith("carb_") else None
        return s
    t = pd.concat(frames, ignore_index=True)
    if "carb_in" not in t:                 # files of before 2026-12-29: their one share was the map's own ground's
        t["carb_in"] = t.carb_ws
    return s.merge(t[["sid"] + cols], on="sid", how="left")
