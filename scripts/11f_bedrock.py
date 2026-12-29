"""Bedrock (the user, 2026-11-30: "Overlay + popup line", with "Drains: N%"): from the USGS State Geologic Map
Compilation (bedrock.py: the source, its terms and the rock classes), for each map
  output/<area>/bedrock.gpkg                 the "Bedrock (USGS)" layer: the map's geologic units, cut to its boxes (and
                                             its state line), each with its class, name and major rocks, simplified by
                                             SIMPLIFY_M; 06_map.py draws it, off when the map opens
  output/<area>/<range>/bedrock_streams.csv  per reach: rock (the class under most of its line), rock_text (the
                                             popup's "Bedrock" line: the unit's major rocks and its name) and carb_ws
                                             (the share of its whole watershed on limestone or dolomite, bedrock.py's
                                             carbonate_share at its own point, the cell 05c_drainages.py reads its
                                             drainage at, over its area_full_km2: the "Drains" line; empty where the
                                             rock of too little of it is known) and carb_in (the part of it on the
                                             map's own ground: watertemp.py's credit)
Runs after 11_context.py (05c_drainages.py's area_streams.csv and 03b_stitch.py's flowdir.tif are read) and before
watertemp.py and 06_map.py. The old files go first, so a run that fails leaves the map without the layer and the
lines, never with old ones (build_stamp.py: a step the drivers go on without).

What the measured maps show (2026-11-30, baseline pub_e648f7b): drawn miles on limestone, dolomite or marble: la 120,
jackson 615, n_georgia 680, central_vt 1,520, ne_ct 0, lexington_va 963, se_pa 246, smokies 407. The rock is a
picture, not a trout sign by itself: held to like creeks (summer water and size), trout records are 2-3 times as common
on limestone watersheds in SE PA and the Smokies (spring creeks such as Valley Creek), but 0.4 and 0.03 times in the
farmed limestone valleys of Lexington and central Vermont (the side-session note bedrock-geology.md).

carb_ws and carb_in part ways where water comes in from outside the map (2026-12-29). With the rock out there read, the
share fits measured alkalinity better (bedrock.py), but not the thermometers: at 1,470 sites on the four maps with a
credit, creeks hidden in turn, the miss with it is 4.115 F and without it 4.110, and SE Pennsylvania's grows (2.678 ->
2.719: the Schuylkill, a sixth of whose watershed is limestone far upstream, runs as warm as any river its size). So the
card shows the whole share and the credit keeps to the map's own ground.
"""
import os
import numpy as np, pandas as pd, geopandas as gpd, shapely
from shapely.geometry import box
from config import AREA, REGIONS, CRS, MAP_OUT, out_dir
import areaclip, bedrock, userfiles

SIMPLIFY_M = 20         # the layer's outlines, simplified by this much (the state maps are 1:50,000 to 1:1,000,000)
NAME_MAX = 60           # characters of a unit's name in the popup line (SGMC's longest list a dozen formations)

LAYER = f"{MAP_OUT}/bedrock.gpkg"
if not os.path.isdir(bedrock.GDB) and not bedrock.user_zip():     # nothing is fetched; what is on disk stays
    print(f"NOTE: bedrock left as it is: no geodatabase at {bedrock.GDB} and no copy saved by the user "
          f"(download {bedrock.URL} into {userfiles.ROOT}/us/usgs_sgmc/)")
    raise SystemExit(0)
for p in [LAYER] + [f"{out_dir(r)}/{bedrock.FILE}" for r in REGIONS]:
    if os.path.exists(p):
        os.remove(p)

bedrock.ensure()
boxes = shapely.union_all([box(*v["bbox"]) for v in REGIONS.values()])
geo = bedrock.polygons(bedrock._area_bounds())
geo = geo[geo.intersects(boxes)].copy()
geo["geometry"] = shapely.make_valid(shapely.intersection(geo.geometry.values, boxes))
geo = geo[~geo.geometry.is_empty & geo.geometry.geom_type.isin(["Polygon", "MultiPolygon", "GeometryCollection"])]


def unit_name(n):
    n = str(n or "").split(", including")[0].strip().rstrip(".")
    return n if len(n) <= NAME_MAX else n[:NAME_MAX].rsplit(" ", 1)[0] + "…"


def line(r):
    """The popup's "Bedrock" line: 'Limestone, dolostone (carbonate) · Elbrook Formation'."""
    rocks = r.rocks or bedrock.CLASSES[r.cls][0].lower()
    tag = {"carb": " (carbonate)", "mix": " (partly limestone)"}.get(r.cls, "")
    nm = unit_name(r.UNIT_NAME)
    return (rocks[:1].upper() + rocks[1:] + tag + (f" · {nm}" if nm else "")) if r.cls != "wat" else None


# ---- the layer
lay = geo[geo.cls != "wat"].dissolve(["UNIT_LINK", "cls"], as_index=False, aggfunc="first")
lay["geometry"] = lay.geometry.simplify(SIMPLIFY_M, preserve_topology=True)
lay = gpd.GeoDataFrame({"cls": lay.cls, "unit": [unit_name(n) for n in lay.UNIT_NAME], "rocks": lay.rocks},
                       geometry=lay.geometry.values, crs=CRS).to_crs(4326)
lay = areaclip.cut(lay)
lay = lay[~lay.geometry.is_empty]
lay.to_file(LAYER + ".tmp.gpkg", driver="GPKG")
os.replace(LAYER + ".tmp.gpkg", LAYER)
print(f"bedrock layer: {len(lay):,} units' outlines, " + ", ".join(
    f"{k} {v:.0f} km2" for k, v in geo.assign(a=geo.area / 1e6).groupby("cls").a.sum().items()))

# ---- the reaches
pts, full, rows = {}, {}, {}
for r in REGIONS:
    d = out_dir(r)
    s = gpd.read_file(f"{d}/streams_scored.gpkg", columns=["sid", "own_x", "own_y"]).to_crs(CRS)
    a = pd.read_csv(f"{d}/area_streams.csv").set_index("sid").area_full_km2
    own = s[["own_x", "own_y"]].to_numpy(float).copy()
    nown = ~np.isfinite(own).all(1)                 # a piece with no own point: the second-to-last vertex, as 05c reads it
    if nown.any():
        own[nown] = [g.coords[-2] if len(g.coords) >= 2 else g.coords[0] for g in s.geometry.values[nown]]
    pts[r], full[r] = own, a.reindex(s.sid).to_numpy(float)
    # the rock under the line: the class under most of it, and that class's longest unit
    pieces = gpd.overlay(s[["sid", "geometry"]], geo[["cls", "UNIT_NAME", "rocks", "geometry"]], how="intersection",
                         keep_geom_type=True)
    pieces["m"] = pieces.length
    by = pieces.groupby(["sid", "cls"]).m.sum().reset_index()
    by = by[by.cls.ne("wat") | ~by.sid.duplicated(keep=False)]            # water only where nothing else is under it
    top = by.sort_values("m").groupby("sid").tail(1)
    best = pieces.merge(top[["sid", "cls"]], on=["sid", "cls"]).sort_values("m").groupby("sid").tail(1).set_index("sid")
    rows[r] = pd.DataFrame({"sid": s.sid.values,
                            "rock": best.cls.reindex(s.sid).values,
                            "rock_text": [line(x) if isinstance(x.cls, str) else None
                                          for x in best.reindex(s.sid).itertuples()]})
share = bedrock.carbonate_share(pts, snap=None, km2_full=full)
for r in REGIONS:
    t = rows[r]
    t["carb_ws"], t["carb_in"] = np.round(share[r].share, 3), np.round(share[r].inside, 3)
    t.to_csv(f"{out_dir(r)}/{bedrock.FILE}", index=False)
    print(f"{r}: {len(t):,} reaches, rock under the line " + ", ".join(f"{k} {v}" for k, v in t.rock.value_counts().items())
          + f"; watershed half or more limestone or dolomite: {(t.carb_ws >= 0.5).sum():,}, unknown: {t.carb_ws.isna().sum():,}")
