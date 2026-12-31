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

Whose Forest Service record a road has, what it takes to get up it, whether cars may use it in mid-July and its season in words: roadrules.py
(2026-12-30). The Motor Vehicle Use Map says who may drive a road and when, not what gets through; its open dates are kept.

ROADS_ONLY=1 makes the roads again and nothing else (from the week's own OpenStreetMap copy, however old): access_roads.gpkg and road_facts.gpkg.
Also writes data/raw/_shared/road_facts.gpkg (the map's CRS): what the drives and the ways in ask of a road (drivenet.py), of streets that aren't drawn too.

Writes data/raw/_shared/access_roads.gpkg and data/raw/_shared/parking_trailheads.gpkg (EPSG:4326).
Map attribution: (c) OpenStreetMap contributors (ODbL), USFS.
"""
import os, re, html, json, time, numpy as np, pandas as pd, geopandas as gpd, shapely
from config import REGIONS, CRS, ROOT, SHARED, SHARED_DERIVED, has, raw_dir
from areaterrain import min_relief_m
MIN_RELIEF_M = min_relief_m()     # worked out from the map's own creeks' relief (areaterrain.py)
from geomatch import overpass, esri, relief_at, follow, wilderness_path
import netfetch
import trailrules, accesspoints, accesstable, roadrules, roadlists, drivenet
from roadrules import marks

ROADS_ONLY = os.environ.get("ROADS_ONLY") == "1"
EDW = "https://apps.fs.usda.gov/arcx/rest/services/EDW"
TAGS = ["name", "ref", "highway", "service", "surface", "tracktype", "smoothness", "4wd_only", "access",
        "motor_vehicle", "motorcar", "bicycle", "foot", "seasonal", "access:conditional"]
SERVICE_SKIP = {"driveway", "parking_aisle", "drive-through", "alley", "emergency_access"}
OK = {"yes", "permissive", "designated"}

boxes = {k: gpd.GeoSeries([shapely.box(*r["bbox"])], crs=CRS).to_crs(4326).total_bounds for k, r in REGIONS.items()}

# ---- OSM ----
roads, pts = {}, {}
for key, (W, S, E, N) in boxes.items():
    cache_p = f"{SHARED}/cache/access_osm_{key}.json"   # a week-long cache (REFRESH=1 to force a new download)
    if os.path.exists(cache_p) and (time.time() - os.path.getmtime(cache_p) < 7 * 86400 or ROADS_ONLY) and os.environ.get("REFRESH") != "1":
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
fields = "objectid,id,name,oper_maint_level,surface_type,openforuseto,seg_length"
def fs_roads(layer):
    """The layer with each record's own length (seg_length: roadrules.marks finds the lines drawn on other roads too by it); offline, where only a copy
    from before 2026-12-30 is kept, that one, without it."""
    try:
        return stack([esri(f"{EDW}/EDW_RoadBasic_01/MapServer/{layer}", bb, fields) for bb in boxes.values()], "objectid")
    except (netfetch.FetchError, netfetch.NetworkDown):
        return stack([esri(f"{EDW}/EDW_RoadBasic_01/MapServer/{layer}", bb, fields.replace(",seg_length", "")) for bb in boxes.values()], "objectid")
fs_open, fs_closed = fs_roads(0), fs_roads(1)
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
# what the states and their agencies say of their roads (roadlists.py), and the ones OpenStreetMap lacks of the lists that say which roads their own land has
lists = roadlists.read(accesspoints.area_states(), list(boxes.values()), CRS, esri, netfetch.note)
if lists is not None:
    print("roads the states' lists speak of:", lists.groupby(["list", lists.car.fillna("-"), lists.whose.fillna("-")]).size().to_dict())
    own = lists[lists.draw.astype(bool)].reset_index(drop=True)
    if len(own):
        U = trailrules.usfs_only(shapely.intersection(own.geometry.values, shapely.union_all([shapely.box(*r["bbox"]) for r in REGIONS.values()])), trailrules.map_ways(osm_here))
        U = U[~U.offset_copy.astype(bool).values]
        got = own.iloc[U.line.values]
        more = gpd.GeoDataFrame({"name": got["name"].values, "surface": got.surface.astype(object).map(lambda v: str(v).lower() if v in ("Paved", "Asphalt", "Concrete", "Gravel", "Dirt", "Grass") else None).values,
                                 "source": (got.who + " records only").values}, geometry=list(U.geometry.values), crs=CRS)
        more["name"] = more["name"].map(lambda v: re.sub(r"\bRd\b\.?$", "Road", v) if isinstance(v, str) else None)
        print(f"roads of these lists OSM lacks: {len(more)} pieces, {more.length.sum() / 1609.344:.0f} mi")
        rd = pd.concat([rd, more], ignore_index=True)
# the streets and service roads the basemap draws, that this step's own download leaves out, where a Forest Service road runs along them: its number, its
# closure and its season are the drives' business though the road isn't drawn (North Fork Fall Creek Road; 2026-12-30)
rd["drawn"] = True
told = lists[lists.car.eq("no") | lists.whose.eq("private") | lists.cls.notna() | lists.dates.notna()] if lists is not None else []       # (of a public road nothing is news)
near_fs = [g for d in (fs_open, fs_closed, mvum, told) if len(d) for g in d.geometry.values]
if near_fs:
    tree_ = shapely.STRtree(np.asarray(near_fs, dtype=object))
    more_ = []
    for r in REGIONS:
        p_ = f"{raw_dir(r)}/osm_roads.gpkg"
        if os.path.exists(p_):
            o_ = gpd.read_file(p_).to_crs(CRS)
            o_ = o_[~o_.highway.isin(["track"]) & o_.geom_type.eq("LineString")]
            more_.append(o_.iloc[np.unique(tree_.query(o_.geometry.values, predicate="dwithin", distance=roadrules.MATCH_M)[0])])
    more_ = pd.concat(more_, ignore_index=True) if more_ else gpd.GeoDataFrame(geometry=[], crs=CRS)
    if len(more_):
        more_ = more_[~more_.geometry.to_wkb().duplicated().values]
        more_ = more_[drivenet.attach(more_.geometry.values, osm_here) < 0]
        rd = pd.concat([rd, more_[["highway", "name", "access", "motor_vehicle", "geometry"]].assign(source="OSM", drawn=False)], ignore_index=True)
        print(f"streets and service roads by a Forest Service road: {len(more_)} looked at too, not drawn")
# whose record each road has (roadrules.py: by where it lies, its name and its number)
(m_open, s_open), (m_closed, s_closed), (m_mv, _) = marks(rd, fs_open), marks(rd, fs_closed, closing=True), marks(rd, mvum)
pick = lambda df, m, c: [df[c].iat[i] if i >= 0 else None for i in m]
rd["fs_id"] = [a or b for a, b in zip(pick(fs_open, m_open, "id"), pick(fs_closed, m_closed, "id"))]
if len(fs_open):          # the level that is what it takes to get up it: the lowest that holds on a quarter of the road
    lv_ = roadrules.along(rd, m_open, fs_open, "oper_maint_level")
    lv_["v"] = pd.to_numeric(lv_.v.astype(str).str[:1], errors="coerce")
    rd["fs_level"] = pd.Series(range(len(rd)), index=rd.index).map(lv_[lv_.v.notna() & (lv_.share >= roadrules.SHARE_LOW)].groupby("w").v.min())
else:
    rd["fs_level"] = np.nan
rd["fs_surface"] = pick(fs_open, m_open, "surface_type")
rd["fs_closed"] = (m_closed >= 0) & (s_closed >= s_open) | pd.Series(pick(fs_open, m_open, "openforuseto")).eq("ADMIN").values
mvcol = lambda c: pd.Series(pick(mvum, m_mv, c) if c in mvum else [None] * len(rd), index=rd.index)
rd["mv_car"], rd["mv_hc"] = mvcol("passengervehicle").eq("open"), mvcol("highclearancevehicle").eq("open")
rd["mv_surface"] = mvcol("surfacetype")
rd["mvum"] = mvcol("mvum_symbol_name")
dates = lambda v: v if isinstance(v, str) and v.strip() else None
rd["open_dates"] = [("cars " + a) if dates(a) else ("high-clearance " + b) if dates(b) else None
                    for a, b in zip(mvcol("passengervehicle_datesopen"), mvcol("highclearancevehicle_datesopen"))]
rd["fs_id"] = rd.fs_id.fillna(mvcol("id"))

said = roadlists.on_open_land(roadlists.join(rd, lists, marks), rd.geometry.values, drivenet.public_land(f"{SHARED}/netcache", open_only=True))
for c in ("car", "whose", "cls", "why", "bike", "list", "who"):
    rd[f"li_{c}"] = said[c]
rd["open_dates"] = rd.open_dates.where(rd.open_dates.notna() | rd.fs_id.notna(), said.dates)

# ---- classify (roadrules.classes: the order of the evidence and why) ----
bikes_barred = rd.bicycle.isin({"no", "private", "dismount"})
private = rd.access.eq("private") & ~rd.bicycle.isin(OK) & rd.fs_id.isna()
wild = gpd.read_file(wilderness_path()).to_crs(CRS).union_all()   # downloaded here if 08_hike.py hasn't yet
in_wild = rd.geometry.interpolate(0.5, normalized=True).within(wild)
# current fire closures (LA County's Eaton Fire layer: roads closed, or closed to vehicles only; closure areas written
# by 02d_trails.py): closed roads go in their own class, roads closed to vehicles only are bike roads
LAC_ = "https://services.arcgis.com/RmCCgQtiZLDCtblq/arcgis/rest/services/Eaton_Fire_Impacted_Trails_and_Roads_WFL1/FeatureServer"
eaton = (stack([esri(f"{LAC_}/14", bb, "OBJECTID,Name,Status,Line_Type", may_empty=True) for bb in boxes.values()], "OBJECTID")
         if has("la_trail_layers") else [])
e_status = pd.Series(pick(eaton, follow(rd, eaton), "Status") if len(eaton) else [None] * len(rd), index=rd.index).fillna("")
areas_p = f"{SHARED}/closure_areas.gpkg"
areas = gpd.read_file(areas_p).to_crs(CRS).union_all() if __import__("os").path.exists(areas_p) else shapely.Polygon()
in_area = rd.geometry.interpolate(0.5, normalized=True).within(areas)
rd["fire_closed"], rd["fire_cars"] = e_status.eq("Closed") | in_area, e_status.eq("Closed Vehicles")
rd["closed_why"] = np.where(e_status.eq("Closed"), "Eaton Fire closure (LA County / USFS)",
                            np.where(in_area, "inside the Eaton Fire closure area",
                                     np.where(e_status.eq("Closed Vehicles"), "Eaton Fire: closed to vehicles", None)))
rd["cls"], rd["car"] = roadrules.classes(rd)
rd["fs_paved"] = roadrules.fs_paved(rd)
# OpenStreetMap's mappers close it and the Forest Service's vehicle map opens it: a map is printed once a year, a mapper writes down a washed-out or burned
# road the week he meets the barrier (Clackamas River Road: "no" since October 2026). It isn't driven, and its card says both
both_ = rd.car.eq("no") & (rd.mv_car | rd.mv_hc) & rd.closed_why.isna() & rd.cls.ne("closed") & pd.Series([roadrules.open_on(d) is not False for d in rd.open_dates], index=rd.index)
rd.loc[both_, "closed_why"] = "OpenStreetMap has it closed to cars, the Forest Service's vehicle map open: ask before you drive it"
drop = private | (rd.cls.eq("bike") & (bikes_barred | in_wild)) | \
    (rd.cls.eq("paved") & rd.highway.isin({"residential", "service"}))   # town streets: the basemap has them
# a bike path is a road closed to cars only where OSM names it a road or it is a USFS road; the trail layer (02d) has
# the others it keeps, so they aren't drawn twice
trail_cyc = rd.highway.eq("cycleway") & ~rd["name"].fillna("").str.contains(trailrules.ROAD_NAME, case=False) & rd.fs_id.isna()
# what the ways in and the drives need to know of a road beyond its OpenStreetMap class (drivenet.py), of the undrawn ones too: whether cars may use it in
# mid-July and why not, how it is kept, its season
named_ = rd["name"].fillna(rd.fs_id.map(lambda v: f"USFS road {v}" if isinstance(v, str) else None))
rd["say"] = [roadrules.season(n if isinstance(n, str) else "An unnamed road on the way", d, q, z) for n, d, q, z in zip(named_, rd.open_dates, rd["access:conditional"], rd.seasonal)]
july = [roadrules.open_on(d, q) is False for d, q in zip(rd.open_dates, rd["access:conditional"])]
rd["why"] = np.where(rd.car.ne("no"), None, np.where(rd.fire_closed | rd.fire_cars, "fire closure", np.where(rd.fs_closed & ~rd.mv_car & ~rd.mv_hc, "closed to the public by the Forest Service",
                     np.where(july, "not open to cars in mid-July", np.where(rd.li_car.eq("no"), rd.li_why, "closed to cars in OpenStreetMap")))))
rd["whose"], rd["list"] = rd.li_whose, rd.li_list
rd["bike_no"] = rd.li_who.where(rd.li_bike.eq(False) & rd.car.eq("no"), None)          # who says no bikes on a road closed to cars (one open to cars is open to a bike)
# ... said on the road's card where a list closes it, calls it private or calls it rough
rd["list_note"] = rd.li_why.where(rd.li_why.notna() & (rd.li_car.eq("no") & rd.car.eq("no") | rd.li_whose.isin(["private", "open land"]) | rd.li_cls.notna() | rd.open_dates.eq(said.dates)), None)
rd["contested"] = None
def the_facts():
    q = rd[rd.fs_id.notna() | rd.car.eq("no") | rd.say.notna() | rd.whose.notna() | rd.cls.isin(["high_clearance", "4wd", "closed"])].assign(
        name=named_, drawn=(rd.drawn & ~drop & ~trail_cyc)).rename(columns={"access:conditional": "access_conditional"})
    return q[q.geom_type.eq("LineString")][drivenet.FACTS + ["geometry"]]
f_ = the_facts()
# a road that a state's list closes, by which alone a car gets to a road another agency opens to cars: driven, on that road's dates, and said so (drivenet.hung)
if rd.li_car.eq("no").any():
    cls0, car0 = roadrules.classes(rd.drop(columns="li_car"))           # ... what it is without the list
    alone = rd.car.eq("no") & car0.eq("yes")
    FS_, ours = "the Forest Service", rd.fs_id.notna()
    runs = rd.car.eq("yes") & np.where(ours, rd.fs_level.ge(3) | rd.open_dates.fillna("").astype(str).str.startswith("cars"), rd.li_car.eq("yes"))
    keeper = pd.Series(np.where(ours, FS_, rd.li_who), index=rd.index)
    streets = pd.concat([gpd.read_file(p_).to_crs(CRS) for r in REGIONS if os.path.exists(p_ := f"{raw_dir(r)}/osm_roads.gpkg")], ignore_index=True)
    streets = streets[~streets.geometry.to_wkb().duplicated().values]
    k_ = f_.index
    for i, j in drivenet.hung(streets, f_.reset_index(drop=True), alone[k_].values, rd.li_who[k_].values, runs[k_].values, keeper[k_].values, SHARED, CRS,
                              shapely.union_all([shapely.box(*r["bbox"]) for r in REGIONS.values()])):
        i, j = k_[i], k_[j]
        rd.loc[i, "car"], rd.loc[i, "contested"], rd.loc[i, "why"], rd.loc[i, "bike_no"] = "yes", keeper[j], None, None
        # (paved is what OpenStreetMap's untagged streets are taken for; a road its list doesn't have as one is that only where somebody says so)
        rd.loc[i, "cls"] = cls0[i] if cls0[i] != "paved" or rd.surface[i] in roadrules.PAVED else "dirt"
        rd.loc[i, "open_dates"] = rd.open_dates[i] if isinstance(rd.open_dates[i], str) else rd.open_dates[j]
        n_ = named_[i] if isinstance(named_[i], str) else "An unnamed road on the way"
        rd.loc[i, "say"] = roadrules.season(n_, rd.open_dates[i], rd["access:conditional"][i], rd.seasonal[i])
        rd.loc[i, "list_note"] = f"driven here because {keeper[j]} opens the road beyond it to cars. {rd.li_who[i][0].upper() + rd.li_who[i][1:]} has this part as {rd.li_why[i]}. Check before you drive it"
        print(f"driven though a list closes it: {n_}, {rd.geometry[i].length / 1609.344:.2f} mi ({rd.li_why[i]}); {keeper[j]} opens {named_[j]} beyond it")
    f_ = the_facts()
f_.to_file(f"{SHARED}/road_facts.tmp.gpkg")
os.replace(f"{SHARED}/road_facts.tmp.gpkg", f"{SHARED}/road_facts.gpkg")
m_ = f_.length / 1609.344
print("road facts:", len(f_), "ways | mi closed to cars in mid-July, by why:", m_[f_.car.eq("no")].groupby(f_.why[f_.car.eq("no")]).sum().round().to_dict(),
      "| kept up for cars (level 3-5):", round(m_[f_.fs_level.ge(3) & f_.car.eq("yes")].sum()), "| with a season:", round(m_[f_.say.notna()].sum()))
drop |= ~rd.drawn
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
        "access_conditional", "mvum", "open_dates", "closed_why", "source", "car", "fs_paved", "list_note", "whose", "bike_no", "geometry"]
rd[[c for c in cols if c in rd]].to_crs(4326).to_file(f"{SHARED}/access_roads.tmp.gpkg")
os.replace(f"{SHARED}/access_roads.tmp.gpkg", f"{SHARED}/access_roads.gpkg")    # 08_hike.py may be reading it
km = rd.length / 1000
print("access roads:", len(rd), "ways,", round(km.sum()), "km | km by class:",
      km.groupby(rd.cls.values).sum().round().to_dict(), "| USFS records only, km by class:",
      km[rd.source.ne("OSM").values].groupby(rd.cls.values[rd.source.ne("OSM").values]).sum().round().to_dict())

if ROADS_ONLY:     # the roads made again and nothing else: parking_trailheads.gpkg stays as it is (offline, a dozen of its sources have no copy)
    raise SystemExit(0)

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
# lot (in mountain terrain, near a trail, or named for a trail or the water), or a state agency's lot within LOT_WATER_M of the
# water the map draws (a wildlife area's in flat country: Dead Creek's, Featherfin's; 2026-12-30); a trailhead anywhere
LOT_WATER_M = 304.8          # 1,000 ft
LOT_ROAD_M = 200             # a lot of a list that marks some parks in their middle, farther than this from any road cars may take, is no lot (accesstable.rough())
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
        wet_ = ot.source[lot_].isin(accesstable.state_sources()).values & accesspoints.near_water(ot.geometry.values[lot_], LOT_WATER_M)
        ok_[lot_] = (rel_ >= MIN_RELIEF_M) | nt_ | named_ | wet_
        if (far_ := lot_ & ot.source.isin(accesstable.rough()).values).any():
            ways_ = [gpd.read_file(f"{raw_dir(r)}/osm_roads.gpkg", columns=["highway"]).to_crs(CRS) for r in REGIONS if os.path.exists(f"{raw_dir(r)}/osm_roads.gpkg")]
            if ways_:                # (a road cars may take: Silver Lake's campground lies on a forest road closed to them, 0.6 mi up)
                far_[np.unique(shapely.STRtree(np.concatenate([*(w.geometry.values[w.highway.ne("track").values] for w in ways_), rd.geometry.values[rd.cls.ne("bike").values]])).query(ot.geometry.values, predicate="dwithin", distance=LOT_ROAD_M)[0])] = False
                ok_ &= ~far_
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
        accesspoints.take_status(hit, getattr(r, "status", None), r.source)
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
