"""Built channels found on their own evidence, beside scoring.channel_factor's names (the user's choice, "Mark down
concrete", 2026-12-02). scoring.py scores a built channel x0.2, as it does one named a canal or flood-control channel,
and never where trout are recorded or the water is designated trout water.

A drawn reach is a built channel (`built`) when either holds:
  - "nhd": AREA_SHARE or more of it lies inside NHD HR's CanalDitch areas (NHDArea, ftype 336), the polygons NHD maps
    a wide built channel with, and NLCD 2021 impervious cover along it averages CONCRETE_IMP_MIN % or more: a paved
    channel. NHD keeps natural-bottom river stretches as StreamRiver areas, so the Los Angeles River's concrete
    reaches count (57 % impervious along them) and its soft-bottom Glendale Narrows and Sepulveda Basin don't; the
    impervious cover keeps a natural creek NHD files inside a canal's polygon as it is (SE PA's Mill Creek by the
    Delaware Canal, 8 %), and the lined aqueducts read as water (0-4 %; their names mark them down). On 2026-12-02's maps they are all in LA: its concrete flood channels (the Los
    Angeles River, Tujunga and Verdugo washes, the Arroyo Seco's lower channel, the Burbank and Pacoima channels, San
    Bernardino's Cable, East Twin, Warm and Sand creeks, Bautista Creek's lined channel) and the California Aqueduct
    (already x0.2 by its name). NHD's CanalDitch lines alone aren't used: flumes and ditches run beside natural creeks.
    Along the concrete flood channels impervious cover reads 27-66 % (Tujunga Wash 66, the Burbank Western Channel 62,
    Verdugo Wash 40, the Arroyo Seco's and Cable Creek's channels 34).
  - "buried": BURIED_SHARE or more of it runs along an OpenStreetMap waterway tagged as a tunnel, culvert, covered or
    underground (within NEAR_M), no open OSM waterway lies within NEAR_M of more than OPEN_MAX_SHARE of it, and NLCD
    2021 impervious cover along it averages IMP_MIN % or more (buried.py's test of a city): a named creek a city has
    put under its streets (Brentwood's Kenter and Mandeville creeks). The impervious cover keeps the flumes and
    pipelines that run beside mountain creeks out (the upper Santa Ana River's), and the open-water test the creeks
    that run beside a culverted side drain.
Both read what the range already has: the HU4 GeoPackages 02_download_vectors.py fetched (data/raw/_national), and
buried.py's two downloads (OSM waterways with their tags, NLCD impervious cover). A range without them gets none.
Written per range to output/<range>/channel_streams.csv (sid, built) the first time 06_map.py needs it, and again
whenever 05_score.py has run since or the reaches differ.
"""
import os, numpy as np, pandas as pd, geopandas as gpd, shapely, pyogrio, rasterio
from pyproj import Transformer
from config import REGIONS, CRS, NATIONAL, raw_dir

AREA_SHARE = 0.5          # half the reach or more inside NHD's CanalDitch areas
CONCRETE_IMP_MIN = 20.0   # and % impervious along it: a paved channel
BURIED_SHARE = 0.5        # half the reach or more along a closed OSM waterway
OPEN_MAX_SHARE = 0.2      # and an open one near under a fifth of it (buried.OSM_MAX_SHARE)
NEAR_M = 30.0
IMP_MIN = 40.0            # % impervious along the reach (buried.IMP_MIN)
STEP_M = 20.0
CANAL_AREA = 336          # NHD HR NHDArea CanalDitch
FILE = "channel_streams.csv"


def _canal_areas(region, bounds):
    """The range's NHD CanalDitch areas, as one (multi)polygon in CRS."""
    ll = gpd.GeoSeries([shapely.box(*bounds).buffer(500)], crs=CRS).to_crs(4326).total_bounds
    parts = []
    for hu in REGIONS[region]["hu4"]:
        g = f"{NATIONAL}/NHD_H_{hu}_HU4_GPKG.gpkg"
        if not os.path.exists(g):
            continue
        lyr = next((l for l in pyogrio.list_layers(g)[:, 0] if l.lower() == "nhdarea"), None)
        if lyr is None:
            continue
        a = gpd.read_file(g, layer=lyr, bbox=tuple(ll))
        a.columns = [c.lower() if c != "geometry" else c for c in a.columns]
        parts.append(a[a.ftype == CANAL_AREA].to_crs(CRS).geometry)
    geoms = pd.concat(parts, ignore_index=True).values if parts else []
    return shapely.union_all(shapely.make_valid(shapely.force_2d(geoms))) if len(geoms) else shapely.Polygon()


def compute(region, geoms):
    """`built` for each reach geometry (CRS) of a range: "nhd", "buried" or ""."""
    geoms = shapely.force_2d(np.asarray(geoms, object))
    out = np.full(len(geoms), "", object)
    if not len(geoms):
        return out
    raw = raw_dir(region)
    canal = _canal_areas(region, shapely.total_bounds(geoms))
    shapely.prepare(canal)
    ow = gpd.read_file(f"{raw}/osm_waterways_tags.gpkg").to_crs(CRS) if os.path.exists(f"{raw}/osm_waterways_tags.gpkg") else None
    otree = shapely.STRtree(ow.geometry.values) if ow is not None and len(ow) else None
    is_open = ow["open"].fillna(True).astype(bool).to_numpy() if otree is not None else None
    imp = src = tf = None
    if os.path.exists(f"{raw}/nlcd_impervious.tif"):
        src = rasterio.open(f"{raw}/nlcd_impervious.tif")
        imp = src.read(1).astype(float)
        imp[imp > 100] = np.nan
        tf = Transformer.from_crs(CRS, src.crs, always_xy=True)
    def impervious(xy):
        if imp is None:
            return np.nan
        X, Y = tf.transform(xy[:, 0], xy[:, 1])
        rr, cc = (np.asarray(v) for v in rasterio.transform.rowcol(src.transform, X, Y))
        ok = (rr >= 1) & (cc >= 1) & (rr < imp.shape[0] - 1) & (cc < imp.shape[1] - 1)
        vals = [np.nanmean(imp[r_ - 1:r_ + 2, c_ - 1:c_ + 2]) for r_, c_ in zip(rr[ok], cc[ok])]
        return float(np.nanmean(vals)) if vals else np.nan
    for k, g in enumerate(geoms):
        if g is None or g.is_empty:
            continue
        n = max(2, int(g.length // STEP_M) + 1)
        pts = shapely.line_interpolate_point(g, np.linspace(0, g.length, n))
        xy = shapely.get_coordinates(pts)
        if not canal.is_empty and shapely.contains_xy(canal, xy[:, 0], xy[:, 1]).mean() >= AREA_SHARE:
            if impervious(xy) >= CONCRETE_IMP_MIN:
                out[k] = "nhd"
            continue
        if otree is None or imp is None:
            continue
        i, j = otree.query_nearest(pts, max_distance=NEAR_M, all_matches=False)
        closed = np.zeros(n, bool)
        closed[i] = ~is_open[j]
        if closed.mean() < BURIED_SHARE:
            continue
        a, b = otree.query(shapely.buffer(pts, NEAR_M), predicate="intersects")
        near_open = np.zeros(n, bool)
        near_open[np.unique(a[is_open[b]])] = True
        if near_open.mean() < OPEN_MAX_SHARE and impervious(xy) >= IMP_MIN:
            out[k] = "buried"
    return out


def attach(s, dirs):
    """s (06_map.py's reaches, any CRS) with `built` from each range's channel_streams.csv, made or made again here
    when missing, older than the range's streams_scored.gpkg, or listing other reaches."""
    frames = []
    for d in dirs:
        region, p, src = os.path.basename(d), f"{d}/{FILE}", f"{d}/streams_scored.gpkg"
        mine = s[s.sid.str.startswith(region + ":")]
        t = pd.read_csv(p, keep_default_na=False) if os.path.exists(p) else None
        if (t is None or set(t.sid) != set(mine.sid)
                or (os.path.exists(src) and os.path.getmtime(p) < os.path.getmtime(src))):
            t = pd.DataFrame({"sid": mine.sid.values, "built": compute(region, mine.to_crs(CRS).geometry.values)})
            t.to_csv(p, index=False)
            print(f"{region}: built channels on their own evidence (channels.py): "
                  f"{int((t.built == 'nhd').sum())} in NHD's canal areas, {int((t.built == 'buried').sum())} buried")
        frames.append(t[["sid", "built"]])
    s = s.drop(columns=[c for c in ["built"] if c in s])
    if not frames:
        s["built"] = ""
        return s
    s = s.merge(pd.concat(frames, ignore_index=True), on="sid", how="left")
    s["built"] = s["built"].fillna("")
    return s
