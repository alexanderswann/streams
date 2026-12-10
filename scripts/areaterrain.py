"""Two settings worked out from a map's own NHD lines and terrain, never typed per map (2026-12-03; until then
config.py gave LA artificial_path="other" and northeastern Connecticut and southeastern Pennsylvania min_relief=30).

  min_relief_m()     the relief within 1 km that counts as mountain terrain for the trail, road and parking filters
                     (02d_trails.py, 02e_access.py, 07_road_closures.py): MIN_RELIEF_HILLS (30 m, 100 ft) where the
                     map's year-round creeks lie in hills, their median relief within 1 km under HILLS_BELOW_M (60 m,
                     200 ft); else MIN_RELIEF_MOUNTAINS (100 m, 330 ft). Measured 2026-12-03 on 4,000 NHD perennial
                     creek points a map: southeastern Pennsylvania 23 m, northeastern Connecticut 53 m (both 30 by hand
                     before), Lexington 65, north Georgia 86, central Vermont 97, LA 292 (all 100). The margin between
                     Connecticut and Lexington is thin; a map near it may want a look.
  artificial_path()  the flow class of NHD's artificial paths (river and lake centrelines) in 05_score.py: "other"
                     where NHD maps under DRY_SHARE of the map's stream length as perennial (dry washes: LA 4 %), else
                     "perennial" (the rivers themselves; the next driest maps, the southern Sierra, Shasta and
                     Feather/Yuba, 15 %).
Both are worked out once from the boxes' NHD lines (02_download_vectors.py) and 10 m DEM (01_download_dem.py) and kept
in data/derived/<area>/_shared/terrain.json with the boxes they were worked out for.
"""
import json, os
import numpy as np, pandas as pd, geopandas as gpd, shapely
from config import REGIONS, CRS, ROOT, SHARED_DERIVED, raw_dir

MIN_RELIEF_MOUNTAINS, MIN_RELIEF_HILLS, HILLS_BELOW_M = 100, 30, 60.0
DRY_SHARE = 0.10
SAMPLE = 4000
PATH = f"{SHARED_DERIVED}/terrain.json"


def _flowlines():
    parts = [gpd.read_file(p, columns=["fcode"]) for p in (f"{raw_dir(r)}/nhd_flowlines.gpkg" for r in REGIONS)
             if os.path.exists(p)]
    if not parts:
        raise SystemExit(f"areaterrain: no NHD lines for {', '.join(REGIONS)} yet (02_download_vectors.py first)")
    g = pd.concat(parts, ignore_index=True)
    return gpd.GeoDataFrame(g, crs=parts[0].crs).to_crs(CRS)


def _work_out():
    from geomatch import relief_at
    g = _flowlines()
    fc, ln = g.fcode.astype(str), g.length
    streams, per = fc.str.startswith("460"), fc.str.startswith("46006")
    share = float(ln[per].sum() / max(ln[streams].sum(), 1.0))
    mids = g[per].geometry.interpolate(0.5, normalized=True)
    mids = mids.sample(min(SAMPLE, len(mids)), random_state=1) if len(mids) else mids
    rel = relief_at(gpd.GeoSeries(mids.values, crs=CRS), REGIONS, ROOT) if len(mids) else np.array([])
    med = float(np.nanmedian(rel)) if np.isfinite(rel).any() else None
    return dict(boxes={k: list(r["bbox"]) for k, r in REGIONS.items()}, perennial_share=round(share, 3),
                creek_relief_median_m=None if med is None else round(med, 1))


def _get():
    want = {k: list(r["bbox"]) for k, r in REGIONS.items()}
    if os.path.exists(PATH):
        t = json.load(open(PATH))
        if t.get("boxes") == want:
            return t
    t = _work_out()
    os.makedirs(SHARED_DERIVED, exist_ok=True)
    with open(PATH + ".tmp", "w") as f:
        json.dump(t, f, indent=1)
    os.replace(PATH + ".tmp", PATH)
    return t


def min_relief_m():
    med = _get()["creek_relief_median_m"]
    return MIN_RELIEF_HILLS if med is not None and med < HILLS_BELOW_M else MIN_RELIEF_MOUNTAINS


def artificial_path():
    return "other" if _get()["perennial_share"] < DRY_SHARE else "perennial"
