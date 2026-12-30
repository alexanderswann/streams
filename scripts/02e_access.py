"""Access roads, parking and trailheads for the maps, for all study areas. No REGION needed; run after 02d_trails.py.

Roads: OSM highway = primary ... unclassified and track, cycleways OSM names as roads (paved roads closed to cars, like
Old Pass Road or Mount Hollywood Drive, are often mapped as cycleways; every other cycleway is a trail, 02d_trails.py),
plus residential / service ways tagged unpaved. Paved roads only in mountain terrain (at least MIN_RELIEF_M of relief
within 1 km) or on USFS roads: elsewhere the basemap draws them. Dirt roads and tracks anywhere, except on flat ground
an unnamed one that doesn't run along a creek or lake the map draws (trailrules.py). Each goes in one class by what it
takes to get up it, from OSM tags and the USFS road layers (maintenance level; open to the public or admin only):
  paved            any car
  graded           graded dirt or gravel; a car is fine when dry (OSM tracktype grade1-2 or gravel / compacted
                   surface; USFS maintenance level 3+)
  high_clearance   rough dirt (OSM tracktype grade3-4, smoothness bad or very bad; USFS level 2)
  closed           closed by a current fire closure (LA County's Eaton Fire layer and closure areas)
  4wd              very rough, 4WD only (OSM 4wd_only=yes, tracktype grade5, smoothness horrible or worse)
  bike             closed to cars but open to bikes (and on foot): OSM motor_vehicle / motorcar = no, access = no
                   with bicycles allowed, or USFS roads closed to the public. Not in wilderness (no bikes there).
  dirt             dirt road with no condition data
Left out: private roads (unless bicycles are allowed), roads closed to bikes (bicycle = no, or closed roads in
wilderness), driveways, parking aisles and other service minutiae.
Forest Service roads OSM lacks (the user, 2026-11-25: "Draw and ride them"): the pieces of the USFS road lines no way
the maps have covers, less the offset copies of an OSM way (trailrules.usfs_only), are roads too (source "USFS records
only", no osm_id), classed like the others by their USFS layer, level and MVUM designation; 08_hike.py rides them
like a fire road, flagged.

Parking: OSM amenity=parking that is public, in mountain terrain or within 300 m of a trail.
Trailheads: OSM highway=trailhead, USFS recreation sites of type trailhead, USFS recreation opportunities marked
"Trailhead" (with the forest's page link), and the other agencies' trailheads and parking areas of accesstable.py
(their parking by the same rules as an OSM lot); points within 150 m of each other are merged, official names first.
Official fishing access sites and boat ramps (the user, 2026-11-25; accesspoints.py: the states' fish and wildlife
agencies, USFS, NPS, TVA), kind "access" with their type (atype) and water: inside the map's boxes and within 1 km of
the water the map draws; an OSM lot within 150 m of one is its parking (one point, not two).

Where a road is on the USFS Motor Vehicle Use Map, its official designation decides the class (open to passenger
vehicles: paved or graded; high-clearance only: high_clearance) and its open dates are kept.

Writes data/raw/_shared/access_roads.gpkg and data/raw/_shared/parking_trailheads.gpkg (EPSG:4326).
Map attribution: (c) OpenStreetMap contributors (ODbL), USFS.
"""
import os, re, html, json, time, numpy as np, pandas as pd, geopandas as gpd, shapely
from config import REGIONS, CRS, ROOT, SHARED, SHARED_DERIVED, has
from areaterrain import min_relief_m
MIN_RELIEF_M = min_relief_m()     # worked out from the map's own creeks' relief (areaterrain.py)
from geomatch import overpass, esri, relief_at, follow, wilderness_path
import netfetch
import trailrules, accesspoints, accesstable

EDW = "https://apps.fs.usda.gov/arcx/rest/services/EDW"
TAGS = ["name", "ref", "highway", "service", "surface", "tracktype", "smoothness", "4wd_only", "access",
        "motor_vehicle", "motorcar", "bicycle", "foot", "seasonal", "access:conditional"]
PAVED = {"paved", "asphalt", "concrete", "concrete:plates", "chipseal", "paving_stones", "sett", "metal", "wood"}
UNPAVED = {"unpaved", "gravel", "fine_gravel", "compacted", "dirt", "earth", "ground", "grass", "sand", "rock",
           "pebblestone", "mud", "woodchips"}
SERVICE_SKIP = {"driveway", "parking_aisle", "drive-through", "alley", "emergency_access"}
NO = {"no", "private", "agricultural", "forestry", "delivery"}
OK = {"yes", "permissive", "designated"}

boxes = {k: gpd.GeoSeries([shapely.box(*r["bbox"])], crs=CRS).to_crs(4326).total_bounds for k, r in REGIONS.items()}

# ---- OSM ----
roads, pts = {}, {}
for key, (W, S, E, N) in boxes.items():
    cache_p = f"{SHARED}/cache/access_osm_{key}.json"   # a week-long cache (REFRESH=1 to force a new download)
    if os.path.exists(cache_p) and time.time() - os.path.getmtime(cache_p) < 7 * 86400 and os.environ.get("REFRESH") != "1":
        els = json.load(open(cache_p))
    else:   # written only after a download: re-saving a cached copy made it look new, so it never turned a week old
        def dl(S=S, W=W, N=N, E=E):
            els = overpass(f"""[out:json][timeout:600];
(way["highway"~"^(primary|secondary|tertiary|unclassified|track)$"]({S},{W},{N},{E});
 way["highway"~"^(residential|service)$"]["surface"~"^(unpaved|gravel|fine_gravel|compacted|dirt|earth|ground|sand|rock)$"]({S},{W},{N},{E});
 way["highway"~"^(residential|service)$"]["tracktype"]({S},{W},{N},{E}););
out geom;
(nwr["amenity"="parking"]({S},{W},{N},{E}); node["highway"="trailhead"]({S},{W},{N},{E}););
out center tags;""")
            os.makedirs(f"{SHARED}/cache", exist_ok=True)
            json.dump(els, open(cache_p + ".tmp", "w"))
            os.replace(cache_p + ".tmp", cache_p)
            return els
        # (when Overpass can't be reached the older download stays, with a dated NOTE: netfetch.keep_old)
        els = netfetch.keep_old(cache_p, dl, f"OSM roads and parking ({key})")
        els = json.load(open(cache_p)) if els is None else els
    # cycleways: a separate query (and cache) so the big one above stays cached; 02d_trails.py reads the same copy
    els = els + trailrules.cycleway_elements(key, (W, S, E, N))
    for e in els:
        t = e.get("tags", {})
        if e["type"] == "way" and "geometry" in e and t.get("highway") in (
                "primary", "secondary", "tertiary", "unclassified", "residential", "service", "track", "cycleway"):
            if len(e["geometry"]) >= 2:
                roads[e["id"]] = dict(osm_id=e["id"], **{k: t.get(k) for k in TAGS},
                                      geometry=shapely.LineString([(p["lon"], p["lat"]) for p in e["geometry"]]))
        else:
            c = e.get("center") or ({"lon": e["lon"], "lat": e["lat"]} if "lon" in e else None)
            if c:
                kind = "trailhead" if t.get("highway") == "trailhead" else "parking"
                pts[(e["type"], e["id"])] = dict(kind=kind, name=t.get("name"), access=t.get("access"),
                                                 fee=t.get("fee"), capacity=t.get("capacity"), url=None, note=None,
                                                 source="OSM", geometry=shapely.Point(c["lon"], c["lat"]))
    print(f"{REGIONS[key]['label']}: {len(roads)} road ways, {len(pts)} parking / trailhead points so far")

rd = gpd.GeoDataFrame(list(roads.values()), crs=4326).to_crs(CRS).reset_index(drop=True)
osm_here = rd.geometry.values          # every way downloaded here, for the USFS-only test below
rd = rd[~rd.service.isin(SERVICE_SKIP)].reset_index(drop=True)
rd["source"] = "OSM"

# ---- USFS roads: open to the public (layer 0) and closed to the public (layer 1) ----
def stack(parts, key):
    parts = [p for p in parts if len(p)]
    if not parts:
        return gpd.GeoDataFrame(geometry=[], crs=CRS)
    return gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=4326).pipe(lambda d: d.drop_duplicates(key) if key in d else d[~d.geometry.to_wkb().duplicated()]).to_crs(CRS) \
        .reset_index(drop=True)
fields = "objectid,id,name,oper_maint_level,surface_type,openforuseto"
fs_open = stack([esri(f"{EDW}/EDW_RoadBasic_01/MapServer/0", bb, fields) for bb in boxes.values()], "objectid")
fs_closed = stack([esri(f"{EDW}/EDW_RoadBasic_01/MapServer/1", bb, fields) for bb in boxes.values()], "objectid")
print(f"USFS roads: {len(fs_open)} open, {len(fs_closed)} closed to the public")
# Forest Service roads OSM lacks (the user, 2026-11-25: "Draw and ride them"; trailrules.usfs_only): the pieces no way
# the maps have covers, inside the map's boxes and not an offset copy of an OSM way, join the roads as ways of their
# own, so the USFS and MVUM matching and the classes below treat them as the roads they are
fs_both = pd.concat([fs_open, fs_closed], ignore_index=True)
if len(fs_both):
    union = shapely.union_all([shapely.box(*r["bbox"]) for r in REGIONS.values()])
    U = trailrules.usfs_only(shapely.intersection(fs_both.geometry.values, union), trailrules.map_ways(osm_here))
    cp = U.offset_copy.astype(bool).values
    copies, U = U[cp], U[~cp]
    # a USFS record under a lake (a road the reservoir drowned) is no way across the water: 08_hike.py's open water is
    # impassable, and a road's line through it would be a causeway (the Smokies: two pieces, 264 m in lakes)
    if os.path.exists(f"{SHARED_DERIVED}/lakes.gpkg") and len(U):
        wet = shapely.union_all(gpd.read_file(f"{SHARED_DERIVED}/lakes.gpkg").to_crs(CRS).geometry.values)
        U = U.assign(geometry=[[p for p in shapely.get_parts(shapely.difference(g, wet)) if p.length >= 50]
                               for g in U.geometry.values]).explode("geometry").dropna(subset=["geometry"])
    fs_name = lambda v: re.sub(r"\b[A-Z][A-Z']*\b", lambda m: m.group(0).capitalize(), v.strip()) \
        if isinstance(v, str) and v.strip() else None                 # "UPPER WINESPRINGS CR." -> "Upper Winesprings Cr."
    us = gpd.GeoDataFrame({"name": [fs_name(v) for v in fs_both["name"].values[U.line.values]],
                           "source": "USFS records only"}, geometry=list(U.geometry.values), crs=CRS)
    print(f"USFS roads OSM lacks: {len(us)} pieces, {U.len_m.sum() / 1609.344:.0f} mi "
          f"({copies.len_m.sum() / 1609.344:.0f} mi more were offset copies of OSM ways)")
    rd = pd.concat([rd, us], ignore_index=True)
# USFS Motor Vehicle Use Map: the official designation of which vehicles may use each forest road, and when
mv_fields = ("objectid,id,name,mvum_symbol_name,surfacetype,seasonal,passengervehicle,passengervehicle_datesopen,"
             "highclearancevehicle,highclearancevehicle_datesopen")
mvum = stack([esri(f"{EDW}/EDW_MVUM_02/MapServer/1", bb, mv_fields) for bb in boxes.values()], "objectid")
print(f"MVUM roads: {len(mvum)}")
m_open, m_closed = follow(rd, fs_open), follow(rd, fs_closed)
pick = lambda df, m, c: [df[c].iat[i] if i >= 0 else None for i in m]
rd["fs_id"] = [a or b for a, b in zip(pick(fs_open, m_open, "id"), pick(fs_closed, m_closed, "id"))]
rd["fs_level"] = pd.to_numeric(pd.Series(pick(fs_open, m_open, "oper_maint_level")).str[:1], errors="coerce").values
rd["fs_surface"] = pick(fs_open, m_open, "surface_type")
rd["fs_closed"] = (m_closed >= 0) | pd.Series(pick(fs_open, m_open, "openforuseto")).eq("ADMIN").values
m_mv = follow(rd, mvum)
mvcol = lambda c: pd.Series(pick(mvum, m_mv, c) if c in mvum else [None] * len(rd), index=rd.index)
mv_car, mv_hc = mvcol("passengervehicle").eq("open"), mvcol("highclearancevehicle").eq("open")
rd["mvum"] = mvcol("mvum_symbol_name")
dates = lambda v: v if isinstance(v, str) and v.strip() else None
rd["open_dates"] = [("cars " + a) if dates(a) else ("high-clearance " + b) if dates(b) else None
                    for a, b in zip(mvcol("passengervehicle_datesopen"), mvcol("highclearancevehicle_datesopen"))]
rd["fs_id"] = rd.fs_id.fillna(mvcol("id"))

# ---- classify ----
surf = rd.surface.fillna("")
fs_paved = rd.fs_surface.fillna("").str.match(r"^(AC|BST|PCC|P)\b")
unpaved = surf.isin(UNPAVED) | (rd.highway == "track") & ~surf.isin(PAVED) | rd.tracktype.notna() & ~surf.isin(PAVED) \
    | rd.fs_surface.fillna("").str.match(r"^(NAT|AGG|IMP)\b")
osm = rd.source.eq("OSM")             # OSM's untagged roads are paved; a USFS road is paved only where USFS says so
paved = ~unpaved & (surf.isin(PAVED) | fs_paved | (rd.highway != "track") & (surf == "") & osm)
closed_cars = rd.motor_vehicle.isin(NO) | rd.motorcar.isin(NO) | \
    (rd.access.isin({"no", "private"}) & ~rd.motor_vehicle.isin(OK)) | rd.fs_closed | \
    rd.highway.eq("cycleway") & ~rd.motor_vehicle.isin(OK)              # cycleways are closed to cars by default
bikes_barred = rd.bicycle.isin({"no", "private", "dismount"})
private = rd.access.eq("private") & ~rd.bicycle.isin(OK) & rd.fs_id.isna()
wild = gpd.read_file(wilderness_path()).to_crs(CRS).union_all()   # downloaded here if 08_hike.py hasn't yet
in_wild = rd.geometry.interpolate(0.5, normalized=True).within(wild)
smooth = rd.smoothness.fillna("")
four = rd["4wd_only"].eq("yes") | rd.tracktype.eq("grade5") | smooth.isin({"horrible", "very_horrible", "impassable"})
high = rd.tracktype.isin({"grade3", "grade4"}) | smooth.isin({"bad", "very_bad"}) | rd.fs_level.eq(2)
graded = rd.tracktype.isin({"grade1", "grade2"}) | surf.isin({"gravel", "fine_gravel", "compacted"}) | rd.fs_level.ge(3)
# the Motor Vehicle Use Map designation wins on forest roads it covers; OSM tags and USFS levels decide elsewhere
mv_paved = mvcol("surfacetype").fillna("").str.match(r"^(AC|BST|PCC|P)\b")
# current fire closures (LA County's Eaton Fire layer: roads closed, or closed to vehicles only; closure areas written
# by 02d_trails.py): closed roads go in their own class, roads closed to vehicles only are bike roads
LAC_ = "https://services.arcgis.com/RmCCgQtiZLDCtblq/arcgis/rest/services/Eaton_Fire_Impacted_Trails_and_Roads_WFL1/FeatureServer"
eaton = (stack([esri(f"{LAC_}/14", bb, "OBJECTID,Name,Status,Line_Type", may_empty=True) for bb in boxes.values()], "OBJECTID")
         if has("la_trail_layers") else [])
e_status = pd.Series(pick(eaton, follow(rd, eaton), "Status") if len(eaton) else [None] * len(rd), index=rd.index).fillna("")
areas_p = f"{SHARED}/closure_areas.gpkg"
areas = gpd.read_file(areas_p).to_crs(CRS).union_all() if __import__("os").path.exists(areas_p) else shapely.Polygon()
in_area = rd.geometry.interpolate(0.5, normalized=True).within(areas)
fire_closed = e_status.eq("Closed") | in_area
rd["closed_why"] = np.where(e_status.eq("Closed"), "Eaton Fire closure (LA County / USFS)",
                            np.where(in_area, "inside the Eaton Fire closure area",
                                     np.where(e_status.eq("Closed Vehicles"), "Eaton Fire: closed to vehicles", None)))
closed_cars = closed_cars | e_status.eq("Closed Vehicles")
rd["cls"] = np.select([fire_closed, mv_car & mv_paved, mv_car, mv_hc, closed_cars, paved, four, high, graded],
                      ["closed", "paved", "graded", "high_clearance", "bike", "paved", "4wd", "high_clearance", "graded"],
                      "dirt")
drop = private | (rd.cls.eq("bike") & (bikes_barred | in_wild)) | \
    (rd.cls.eq("paved") & rd.highway.isin({"residential", "service"}))   # town streets: the basemap has them
# a bike path is a road closed to cars only where OSM names it a road or it is a USFS road; the trail layer (02d) has
# the others it keeps, so they aren't drawn twice
trail_cyc = rd.highway.eq("cycleway") & ~rd["name"].fillna("").str.contains(trailrules.ROAD_NAME, case=False) & rd.fs_id.isna()
rd = rd[~drop & ~trail_cyc].copy()
rel = relief_at(rd.geometry.interpolate(0.5, normalized=True), REGIONS, ROOT)
# Paved roads only in mountain terrain or on USFS roads: the basemap draws the others. Dirt roads and tracks on flat
# ground too, named or along the water the map draws (trailrules.py)
flat_dirt = (rel < MIN_RELIEF_M) & rd.fs_id.isna() & rd.cls.ne("paved")
wet = np.zeros(len(rd), bool)
cand = (flat_dirt & rd["name"].isna()).values
wet[cand] = trailrules.along_water(rd.geometry.values[cand])
keep = (rel >= MIN_RELIEF_M) | rd.fs_id.notna() | (flat_dirt & (rd["name"].notna() | wet))
km_ = rd.length / 1000
print(f"dirt roads on flat ground: kept {round(km_[keep & flat_dirt].sum())} km (along the water "
      f"{round(km_[wet].sum())} km), dropped {round(km_[flat_dirt & ~keep].sum())} km")
rd = rd[keep].copy()
rd["name"] = rd["name"].fillna(rd.fs_id.map(lambda v: f"USFS road {v}" if isinstance(v, str) else None))
rd = rd.rename(columns={"access:conditional": "access_conditional"})
cols = ["osm_id", "name", "ref", "highway", "cls", "surface", "tracktype", "smoothness", "fs_id", "fs_level", "seasonal",
        "access_conditional", "mvum", "open_dates", "closed_why", "source", "geometry"]
rd[[c for c in cols if c in rd]].to_crs(4326).to_file(f"{SHARED}/access_roads.tmp.gpkg")
os.replace(f"{SHARED}/access_roads.tmp.gpkg", f"{SHARED}/access_roads.gpkg")    # 08_hike.py may be reading it
km = rd.length / 1000
print("access roads:", len(rd), "ways,", round(km.sum()), "km | km by class:",
      km.groupby(rd.cls.values).sum().round().to_dict(), "| USFS records only, km by class:",
      km[rd.source.ne("OSM").values].groupby(rd.cls.values[rd.source.ne("OSM").values]).sum().round().to_dict())

# ---- parking and trailheads ----
p = gpd.GeoDataFrame(list(pts.values()), crs=4326).to_crs(CRS)
trails_p = f"{SHARED}/trails.gpkg"
trail_lines = gpd.read_file(trails_p).to_crs(CRS) if __import__("os").path.exists(trails_p) else gpd.GeoDataFrame(geometry=[], crs=CRS)
if "old_rule" in trail_lines:   # the trails added on flat ground since 2026-11-25 (02d_trails.py) make no town lot a trail's
    trail_lines = trail_lines[trail_lines.old_rule.fillna(True).astype(bool)]
near_trail = np.zeros(len(p), bool)
if len(trail_lines):
    tt = shapely.STRtree(trail_lines.geometry.values)
    near_trail[np.unique(tt.query(p.geometry.values, predicate="dwithin", distance=300)[0])] = True
prel = relief_at(p.geometry, REGIONS, ROOT)
# a lot OSM names after a trail is a trail's parking wherever it is ("Schuylkill River Trail Parker Ford Trailhead",
# "Power Line Trail Parking": the trails are bike paths, which the near-trail test doesn't count), and so is one named
# for a way onto the water ("Boat Ramp", a fishing or canoe access)
trail_lot = p["name"].fillna("").str.contains(r"\b(?:trails?|trailhead|greenway|boat|launch|fishing|canoe|kayak|angler\w*)\b"
                                              r"|\b(?:river|lake|creek|water|pond)\s+access\b", case=False).values
p = p[((prel >= MIN_RELIEF_M) | near_trail | trail_lot | (p.kind == "trailhead")) & ~p.access.isin({"private", "no", "customers"})]

strip = lambda s: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(s)))).strip()[:300] if s else None
th_parts = []
for bb in boxes.values():
    a = esri(f"{EDW}/EDW_RecreationOpportunities_01/MapServer/0", bb,
             "recareaname,recareaurl,markeractivity,recareadescription,forestname,openstatus,restrictions",
             where="markeractivity='Trailhead'")
    if len(a):
        th_parts.append(gpd.GeoDataFrame(dict(kind="trailhead", name=a.recareaname, url=a.recareaurl,
                                              note=a.recareadescription.map(strip), source="USFS", rank_=0,
                                              status=a.get("openstatus"), restrict=a.get("restrictions")),
                                         geometry=a.geometry, crs=4326))
    b = esri(f"{EDW}/EDW_InfraRecreationSites_01/MapServer/0", bb, "site_name,site_subtype,development_status",
             where="site_subtype='TRAILHEAD' AND development_status='EXISTING'")
    if len(b):
        th_parts.append(gpd.GeoDataFrame(dict(kind="trailhead", name=b.site_name.str.title(), url=None, note=None,
                                              source="USFS", rank_=1), geometry=b.geometry, crs=4326))
# the agencies' other trailheads and parking areas (accesstable.py: the states' parks, trails and wildlife agencies,
# NPS, BLM, FHWA's federal lands inventory; 2026-12-10): inside the boxes; a parking area by the same rules as an OSM
# lot (in mountain terrain, near a trail, or named for a trail or the water), a trailhead anywhere
ot = accesstable.read(accesspoints.area_states(), accesspoints.area_bounds(), kinds=("trailhead", "parking")).to_crs(CRS)
if len(ot):
    ot = ot[ot.within(shapely.union_all([shapely.box(*r["bbox"]) for r in REGIONS.values()])).values].reset_index(drop=True)
if len(ot):
    lot_ = (ot.kind == "parking").values
    ok_ = ~lot_
    if lot_.any():
        rel_ = np.asarray(relief_at(ot.geometry[lot_], REGIONS, ROOT))
        nt_ = np.zeros(int(lot_.sum()), bool)
        if len(trail_lines):
            nt_[np.unique(tt.query(ot.geometry.values[lot_], predicate="dwithin", distance=300)[0])] = True
        named_ = ot["name"][lot_].fillna("").str.contains(r"\b(?:trails?|trailhead|greenway|boat|launch|fishing|canoe|"
                                                         r"kayak|angler\w*|access)\b", case=False).values
        ok_[lot_] = (rel_ >= MIN_RELIEF_M) | nt_ | named_
    ot = ot[ok_]
    print("agencies' trailheads and parking (accesstable.py):", ot.kind.value_counts().to_dict(),
          ot.source.value_counts().head(12).to_dict())
    th_parts.append(gpd.GeoDataFrame(dict(kind=ot.kind.values, name=ot["name"].values, url=ot.url.values,
                                          note=ot.note.values, source=ot.source.values, rank_=1,
                                          status=ot.status.values), geometry=ot.to_crs(4326).geometry.values, crs=4326))
fs_th = gpd.GeoDataFrame(pd.concat(th_parts, ignore_index=True), crs=4326).to_crs(CRS) if th_parts else \
    gpd.GeoDataFrame(geometry=[], crs=CRS)
# official fishing access sites and boat ramps (the user, 2026-11-25; accesspoints.py): inside the map's boxes and by the
# water the map draws; an OSM lot within 150 m is theirs (below), so no site is drawn twice
acc = accesspoints.official(accesspoints.area_states(), accesspoints.area_bounds()).to_crs(CRS)
box_union = shapely.union_all([shapely.box(*r["bbox"]) for r in REGIONS.values()])
n0 = len(acc)
acc = acc[acc.within(box_union).values]
acc = acc[accesspoints.near_water(acc.geometry.values)].reset_index(drop=True)
print(f"official access points: {len(acc)} kept of {n0} ({n0 - len(acc)} outside the boxes or away from the map's water)"
      f" | {acc.atype.value_counts().to_dict()}")
acc = gpd.GeoDataFrame(dict(kind="access", name=acc["name"], url=acc.url, note=acc.note, source=acc.source,
                            status=acc.status, atype=acc.atype, water=acc.water, parking_=acc.parking, rank_=0),
                       geometry=acc.geometry, crs=CRS)
# merge: official trailheads first (recreation pages before the sites list), then OSM trailheads, then parking; a
# point within 150 m of one already kept adds its name / url / note if those are missing and is otherwise dropped
allp = pd.concat([fs_th.sort_values("rank_") if len(fs_th) else fs_th, acc,
                  p[p.kind == "trailhead"], p[p.kind == "parking"]], ignore_index=True)
kept = []
for r in allp.itertuples():
    hit = next((k for k in kept if k["geometry"].distance(r.geometry) < 150 and (k["kind"] == r.kind or r.kind == "parking")), None)
    if hit is None:
        pk_ = getattr(r, "parking_", None)
        kept.append(dict(kind=r.kind, name=r.name if isinstance(r.name, str) else None, url=r.url, note=r.note,
                         fee=getattr(r, "fee", None), capacity=getattr(r, "capacity", None), source=r.source,
                         status=getattr(r, "status", None) if isinstance(getattr(r, "status", None), str) else None,
                         parking=r.kind == "parking" or (r.kind == "access" and pk_ is True),
                         atype=getattr(r, "atype", None) if r.kind == "access" else None,
                         water=getattr(r, "water", None) if r.kind == "access" else None, geometry=r.geometry))
    else:
        hit["name"] = hit["name"] or (r.name if isinstance(r.name, str) else None)
        hit["url"] = hit["url"] or r.url
        hit["note"] = hit["note"] or r.note
        st = getattr(r, "status", None)
        hit["status"] = hit.get("status") or (st if isinstance(st, str) else None)
        if r.kind == "parking":
            hit["parking"] = True
            hit["fee"] = hit.get("fee") or getattr(r, "fee", None)
            hit["capacity"] = hit.get("capacity") or getattr(r, "capacity", None)
            for k in kept:            # an OSM lot by an official access site is that site's parking too
                if k["kind"] == "access" and k is not hit and k["geometry"].distance(r.geometry) < 150:
                    k["parking"] = True
pt = gpd.GeoDataFrame(kept, crs=CRS)
pt.to_crs(4326).to_file(f"{SHARED}/parking_trailheads.gpkg")
# what the agencies say of these sites today (closed and why, the season): 08_hike.py starts no route at a closed one. 11c_land.py asks again
# at the late steps, for the cards
try:
    import accesswords
    accesswords.save(f"{SHARED}/access_words.json", accesspoints.area_states(), accesspoints.area_bounds())
except Exception as e:
    netfetch.note(f"the agencies' words on their access sites were not read ({netfetch.reason(e)}): only the points' own status counts")
print("trailheads:", int((pt.kind == "trailhead").sum()), "(with parking", int(((pt.kind == "trailhead") & pt.parking).sum()),
      ") | parking lots:", int((pt.kind == "parking").sum()), "| official access sites:", int((pt.kind == "access").sum()),
      "(with parking", int(((pt.kind == "access") & pt.parking).sum()), ")")
