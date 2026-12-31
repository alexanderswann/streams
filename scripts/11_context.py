"""Context layers for all study areas, plus per-reach / per-drop attributes:
  - Fire perimeters since FIRE_SINCE (burn scars degrade trout habitat for years), one list out of several agencies'
    (firelist.py: each fire once, its acres measured on its outline): CAL FIRE's historic perimeters
    (published once a year) and this year's interagency perimeters (WFIGS) in California; elsewhere the interagency
    history (NIFC) and WFIGS's all-years wildfires; then on every map the fires those lack, from the Forest Service's
    final perimeters, MTBS's outlines and the outlines of the BAER soil burn severity maps
  - Burn severity of a reach's latest fire: BAER's soil burn severity (the live layer, and the raster archive since
    2017), else LANDFIRE's annual disturbance severity
    (burn_sev_src says which), and the USGS post-fire debris-flow hazard below recent burns
  - The fire the card names (fire_*: firelist.py): the one that burned most of the land above the reach, whether or not
    it reaches the creek, else of the stretch, with its share and its severity (MTBS's for the fires from before
    LANDFIRE's first year here). Words only: the fish score reads the latest fire at the reach (burn_*), as before
  - USFS tree canopy cover (NLCD TCC, latest year, so it reflects recent fires) along each reach: riparian shade
  - USGS real-time streamflow gauges vs. the daily percentiles for today's date (USGS Water Data APIs), plus CDEC's
    two Piru Creek gauges (above Pyramid Lake, and the dam's release to lower Piru Creek)
  - Trout evidence: CDFW Heritage & Wild Trout Program surveys (trout found or not), CDFW trout stocking in the last
    12 months, and iNaturalist research-grade rainbow / brown / brook trout and cutthroat sightings with an exact location
  - Springs and seeps (NHD, and USGS's: usgssprings.py)
  - August mean air temperature along each reach (PRISM 1991-2020 normal, 800 m) for the desert heat gate in
    scoring.py, and at each trout record (the gate starts above the hottest one)
  - Land status: USFS wilderness (no bikes), non-Forest-Service land inside the forests (private inholdings),
    CPAD (California Protected Areas Database) holdings with restricted or no public access; PAD-US's elsewhere,
    where restricted land open on foot (federal forests and parks, wilderness, the states' parks, forests, wildlife
    management areas and public lakes: publicland.py) isn't flagged, each named only where landnames.py lets a map
    print the name (never a private individual's)
  - Critical habitat for stream species (USFWS) and southern steelhead (NMFS), clipped to the study areas.
    Designated habitat, not closure boundaries: Forest Service closures are usually smaller
  - CDFW Heritage and Wild Trout Waters (special regulations, strong sign of wild trout)
  - Wild brook trout water (outside California, troutdata.py's wild_brook): brook_water, the designation by which the reach
    is wild brook trout water (brookpatches.brook_lists: a list of brook trout, not one that names them among others),
    brook_among, else the one that names them all the same (the card's words), and brook_found, the latest year a
    survey found wild brook trout on the creek. scoring.py sizes that water for brook trout. A designation given
    as an area (a brook trout patch, a state's catchment) is read by a stream of 10 sq mi or more only where it drains it:
    half of its drainage inside the polygon (patch_own, patchshare.py), so a river passing through keeps none of it;
    smaller creeks keep it
    The brook trout patches come in two editions (brookpatches.py): trout_water, brook_water and trout_water_own read the
    one before 2024, the same names with _2024 the 2024 one in its place (scoring.BROOK_PATCHES: which the score reads);
    brook_list, the state's own list of wild brook trout water there, if any
  - Trout species, for the maps' species filter (troutspecies.py; nothing here changes a score): spp_found, the species
    the reach's trout records name with the latest year of each ("brook 2018, brown 2024"), and spp_water, the species
    its own designated waters name ("brook, cutthroat"), each followed by the kinds the words name (troutspecies.KINDS:
    a subspecies, a run: "cutthroat, snc"); salmon, steelhead, char, golden trout and whitefish the same way (the user, 2026-12-02:
    "add salmon to all of the other locations too if they have them"), from their own records and waters (troutdata.py's
    salmon(): StreamNet's distribution in the western states, CT DEEP's samples; GBIF's records by their scientific
    names; the trout records' and waters' own words), which no other column reads: no score changes
Writes output/context/*.gpkg and output/<region>/context_streams.csv, context_drops.csv.
A download that fails (no network, a server that doesn't answer) is read from its last good copy (netfetch.py), with a
dated NOTE in the log and "(as of <date>)" in the source wording the map shows: the fire perimeters' source, the trout
records' labels, the trout waters' designation, critical habitat's unit, the land layers' unit or owner, the debris-flow
hazard. The gauges' readings carry their own times. Only a source with no copy at all stops the step.
"""
import functools, os, re, glob, time, difflib, urllib.request, datetime as dt, requests, shapely, rasterio, numpy as np, pandas as pd, geopandas as gpd
from rasterio.transform import from_origin
from rasterio.windows import from_bounds
from scipy.ndimage import uniform_filter
from shapely.geometry import box
from config import AREA_STATES, REGIONS, CRS, EPSG, MAP_OUT, SHARED, NATIONAL, ROOT, raw_dir, derived_dir, has
from scoring import BROOK_RIVER_KM2, HEAT_START
from geomatch import wilderness_path, valid_polygons
import troutdata
import fishhistory      # the stockings kept for the cards' fish history (save_stock)
import stocked, stockcheck          # the stocked-trout score (stock_attrs below); the build's two checks of stocked water
from troutcal import CHARS as troutcal_chars
import troutspecies   # the trout species a record or a designated water names, for the maps' species filter (2026-11-25)
import publicland     # which PAD-US "restricted" holdings are open on foot (2026-11-24)
import statestreams  # the names a state's lines alone give (2026-12-29)
import landnames    # which land holdings' names the maps print: never a private individual's (2026-11-24)
import netfetch     # every download: timeouts, a breaker, and the last good copy when one fails (2026-11-22)
from waternames import long_name, same_water, short_name, side_stream   # when two names are one stream's; a tributary that has none
import nhdline      # records that name an NHDPlus line and no point (2026-12-29)
import derive       # the states' outlines (state_of)
import usgssprings  # USGS's field-found springs and sinking creeks, beside NHD's (2026-12-29)
import finds        # how far a find speaks along its creek (2026-12-29)
import firelist     # one list of the map's fires, and what each burned of the land above a creek (2026-12-30)
import patchshare   # how much of a reach's drainage lies inside a patch or catchment polygon (2026-12-02)
import classscope   # which reaches a class speaks for: its own creek, not one that meets it (2026-12-29)
import brookpatches # the brook trout patches' two editions, and what the cards say of them (2026-12-29)
import troutkinds   # what the records say of each kind of trout, for the map's scores by kind (2026-12-30)

FIRE_SINCE = 2016
# USFWS critical habitat kept as "stream species": any fish, mussel or stream amphibian, on every map. (Until 2026-12-02
# California's maps kept LA's five species by name, so the Sierra's frogs, toads and trout went missing; the test is the
# same everywhere now, and LA keeps its five: tidewater goby is in it)
AQUATIC_RE = (r"(?i)\b(trout|salmon|sturgeon|darter|shiner|chub|dace|sucker|madtom|logperch|minnow|sculpin|goby|"
              r"mussel|pearlymussel|pigtoe|mucket|elktoe|kidneyshell|rabbitsfoot|combshell|riffleshell|bean|"
              r"hellbender|waterdog|crayfish|frog|toad)\b")
CTX = f"{MAP_OUT}/context"
os.makedirs(CTX, exist_ok=True)
UA = {"User-Agent": "stream-map-research/0.1 (automated reader; academic)"}

area = gpd.GeoSeries([box(*v["bbox"]).buffer(3000) for v in REGIONS.values()], crs=CRS)
area_u = area.union_all()
W, S, E, N = area.to_crs(4326).total_bounds

ESRI_BUDGET = 20 * 60      # s for one layer, all its pages and tries: then its last good copy


def esri(url, where="1=1", fields="*", page=1000, what=None):
    """Every feature of an ArcGIS layer in the study area. A server that can't answer a full page (the Forest
    Service ownership layer over the Chattahoochee: a thousand detailed parcels at once) is asked for smaller ones,
    and for bigger ones again after each page it answers: after a network drop on 2026-11-22 LA's CPAD went on one
    feature at a time. A layer that can't be read (12 tries of a page, ESRI_BUDGET s, or the host out: netfetch.py)
    is its last good copy, `what` in the log and in netfetch.asof()."""
    what = what or re.sub(r".*/services/|/(?:Feature|Map)Server", "", url)
    def fetch():
        feats, off, size, t0, short = [], 0, page, time.time(), False
        while True:
            js, served = None, 0                    # failures in a row where the server was reached
            for attempt in range(12):
                try:
                    r = netfetch.get(f"{url}/query", headers=UA, timeout=300, params=dict(
                        where=where, geometry=f"{W},{S},{E},{N}", geometryType="esriGeometryEnvelope", inSR=4326,
                        spatialRel="esriSpatialRelIntersects", outFields=fields, outSR=EPSG, f="geojson",
                        resultOffset=off, resultRecordCount=size))
                    if r.ok and "features" in r.json():
                        js = r.json()
                        break
                    served += 1
                except requests.ConnectionError:    # no connection (a drop): says nothing about the page's size
                    served = 0
                except (requests.RequestException, ValueError):
                    served += 1
                if time.time() - t0 > ESRI_BUDGET:
                    break
                if served >= 2 and size > 1:        # two failures at this size: a quarter of the page, down to one
                    size = max(1, size // 4)        # feature (ten whole-forest parcel maps are too much for one answer)
                netfetch.wait(5 * min(attempt + 1, 4), url)
            if js is None:
                raise netfetch.FetchError(f"no usable answer from {url}")      # a network failure (netretry.sh)
            batch = js["features"]
            feats += batch
            if not netfetch.more(js, len(batch), size):
                break
            short = short or len(batch) < size
            off += len(batch)
            size = min(page, size * 4)
        return netfetch.once(feats) if short else feats
    feats = netfetch.last_good(f"esri-{netfetch.key(url, where, fields, W, S, E, N, EPSG)}", fetch, what)
    g = gpd.GeoDataFrame.from_features(feats, crs=CRS) if feats else gpd.GeoDataFrame(geometry=[], crs=CRS)
    g = valid_polygons(g)     # every layer's invalid polygons repaired as it is read (geomatch.valid_polygons)
    return g[g.intersects(area_u)] if len(g) else g

# ---- fires ----
NIFC = "https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/"
EDW = "https://apps.fs.usda.gov/arcx/rest/services/EDW/"
if has("cal_fire"):
    HIST = "CAL FIRE"
    g_ = esri("https://services1.arcgis.com/jUJYIo9tSA7EHvfZ/arcgis/rest/services/California_Historic_Fire_Perimeters/"
              "FeatureServer/0", where=f"YEAR_ >= {FIRE_SINCE}", fields="YEAR_,FIRE_NAME,IRWINID", what="CAL FIRE perimeters")
    fires = firelist.layer(g_, ["FIRE_NAME"], "YEAR_", HIST + netfetch.asof("CAL FIRE perimeters"), ["IRWINID"])
else:   # outside California: the interagency fire perimeter history (NIFC), every agency's perimeters in one layer
    HIST = "NIFC"
    g_ = esri(NIFC + "InterAgencyFirePerimeterHistory_All_Years_View/FeatureServer/0", where=f"FIRE_YEAR_INT >= {FIRE_SINCE}",
              fields="FIRE_YEAR_INT,INCIDENT,IRWINID,UNQE_FIRE_ID,FEATURE_CA", what="NIFC perimeters")
    if len(g_):     # it holds prescribed burns too, which no other source here gives
        g_ = g_[~g_.FEATURE_CA.fillna("").str.contains("Prescribed", case=False)]
    fires = firelist.layer(g_, ["INCIDENT"], "FIRE_YEAR_INT", HIST + netfetch.asof("NIFC perimeters"), ["IRWINID", "UNQE_FIRE_ID"])
# the history layer gives a perimeter of unknown year as 9999: no age, so no burn term (until 2026-12-10 such fires
# counted as this year's, x0.4 on 64 reaches of the Oregon Cascades' map, most of them "Unknown" or "Lightly Burned")
late_ = (fires.year > dt.date.today().year).to_numpy(bool)
print("fires of no known year left out:", sorted({n_ for v_ in fires.names[late_] for n_ in v_}))
fires = firelist.whole(fires[~late_].reset_index(drop=True))
print(f"{HIST} fires", len(fires))


def more_fires(g, names, year, src, id_cols=(), size_cols=()):
    """The list of fires with those of one more layer that it lacks."""
    global fires
    rec = firelist.layer(g, names, year, src, id_cols, size_cols)
    fires, n_, grew = firelist.join(fires, rec)
    print(f"{src}: {len(rec)} perimeters, {n_} fires added, {grew} outlines from a fire's first days replaced by its larger one")


# CAL FIRE publishes once a year: this year's fires come from the interagency year-to-date perimeters (WFIGS). Outside
# California the history layer is thin after 2019 (counted 2026-12-10: 2,555-3,533 perimeters a year for 2016-19, then 151
# for 2020 and 31-60 a year for 2021-24), so there the wildfires come from WFIGS's all-years layer (1,380 of 10+ acres in
# 2020 alone: Oregon's Labor Day fires). Neither holds the whole of 2016-19 either: of the 65 fires of 500 acres and more
# since 2016 on the four southern Appalachian maps 26 were in neither (an outside audit, 2026-12-30: Rough Ridge, Rock
# Mountain, Tellico, Party Rock). So on every map the Forest Service's own final perimeters and MTBS's outlines (every
# fire of 500+ acres in the East, 1,000+ in the West, on any land) add the fires the list lacks (firelist.py)
SEV = {"Very Low or Unburned": 0.15, "Low": 0.4, "Moderate": 0.75, "High": 1.0}   # share of the full burn penalty
WF_WHAT = "WFIGS perimeters" if has("cal_fire") else "WFIGS perimeters (all years)"
wf = esri(NIFC + ("WFIGS_Interagency_Perimeters_YearToDate" if has("cal_fire") else "WFIGS_Interagency_Perimeters") + "/FeatureServer/0",
          where="attr_IncidentTypeCategory = 'WF'"
                + ("" if has("cal_fire") else f" AND attr_FireDiscoveryDateTime >= DATE '{FIRE_SINCE}-01-01'"),
          fields="poly_IncidentName,attr_IncidentName,attr_FireDiscoveryDateTime,poly_IRWINID,attr_IrwinID,attr_UniqueFireIdentifier,"
                 "poly_GISAcres,attr_IncidentSize",
          what=WF_WHAT)
if len(wf):
    more_fires(wf.assign(year=pd.to_datetime(wf.attr_FireDiscoveryDateTime, unit="ms").dt.year), ["poly_IncidentName", "attr_IncidentName"],
               "year", "WFIGS" + netfetch.asof(WF_WHAT), ["poly_IRWINID", "attr_IrwinID", "attr_UniqueFireIdentifier"],
               ["poly_GISAcres", "attr_IncidentSize"])
fs_ = esri(EDW + "EDW_FireOccurrenceAndPerimeter_01/MapServer/10", where=f"fireyear >= {FIRE_SINCE}", fields="firename,fireyear,uniqfireid,totalacres",
           what="Forest Service fire perimeters")
if len(fs_):
    more_fires(fs_, ["firename"], "fireyear", "USFS" + netfetch.asof("Forest Service fire perimeters"), ["uniqfireid"], ["totalacres"])
mtbs = esri(EDW + "EDW_MTBS_01/MapServer/63", where=f"year >= {FIRE_SINCE} AND fire_type IN ('Wildfire','Wildland Fire Use','Complex')",
            fields="fire_id,fire_name,year,irwinid", what="MTBS fire outlines")
if len(mtbs):       # (a prescribed burn typed a wildfire there says so in its name: "SINGECAT FY2023 RX")
    mtbs = mtbs[~mtbs.fire_name.fillna("").str.contains(r"\bRX\b", case=False)].reset_index(drop=True)
    more_fires(mtbs, ["fire_name"], "year", "MTBS" + netfetch.asof("MTBS fire outlines"), ["irwinid"])
baer = esri(EDW + "EDW_BurnedAreaEmergencyResponse_01/MapServer/1",
            fields="baer_name,soil_burn_severity,est_containment_date,created_date", what="BAER burn severity")
if len(baer):
    nm = baer.baer_name.fillna("")
    when = pd.to_datetime(baer.est_containment_date.fillna(baer.created_date), unit="ms", errors="coerce")
    baer["year"] = pd.to_numeric(nm.str.extract(r"((?:19|20)\d\d)")[0], errors="coerce").fillna(when.dt.year)
    baer = baer[baer.year.notna()].assign(year=lambda d: d.year.astype(int))
    baer["fire"] = (baer.baer_name.str.replace(r"\b(?:BAER|Fire|(?:19|20)\d\d)\b", " ", regex=True)
                    .str.split().str.join(" ").str.title())
    baer["sev"] = baer.soil_burn_severity.map(SEV)
    baer["geometry"] = baer.geometry.buffer(0)
    more_fires(baer.dissolve(by=["fire", "year"], as_index=False), ["fire"], "year", "BAER" + netfetch.asof("BAER burn severity"))
    baer = baer[baer.sev.notna()][["fire", "year", "sev", "geometry"]]
# The live BAER layer above keeps a rolling window (fires of 2024-2026 when read 2026-12-10); its raster archive holds
# every BAER map since 2017 (811 rasters: 79 of 2021, 58 of 2022, 86 of 2023 ...; la 28, or_cascades 33, s_sierra 14).
# Added 2026-12-10: without it a 2021-2023 fire within the burn term's years (Dixie, Caldor, Bull Complex, Middle
# Fork) had LANDFIRE's vegetation severity though BAER mapped its soil. A map already in the live layer (same year,
# half its burned cells or more under the live polygons) is left out. Classes 1-4: unburned/very low, low, moderate,
# high (the service's legend); 15 is no data. Each raster is kept in NATIONAL at 30 m in EPSG:5070, so the maps share it.
# The archive also holds a sheet of the whole country for each year (BAER_SBS_2021 ...), the same fires once more: over
# six maps and ten years a sheet had 0.0-0.8 sq mi of burned ground its fires' own maps lack (their edges, 2026-12-25).
# Those of 2021 and 2023-25 are larger than the service exports, so every build noted four maps not downloaded; left out.
BAER_SBS = "https://imagery.geoplatform.gov/iipp/rest/services/Fire_Aviation/USFS_EDW_BAER_SoilBurnSeverityClassification/ImageServer"
BAER_PX = {1: SEV["Very Low or Unburned"], 2: SEV["Low"], 3: SEV["Moderate"], 4: SEV["High"]}


baer_missing = []        # what of it this build could not read (context/missing_sources.json: the publish gate asks)


def baer_archive():
    """BAER soil burn severity maps from the raster archive over the study area since FIRE_SINCE: (fire, year, sev)."""
    import json as _json, rasterio.features
    from rasterio.warp import transform_bounds
    empty = gpd.GeoDataFrame({"fire": pd.Series(dtype=str), "year": pd.Series(dtype=int), "sev": pd.Series(dtype=float)},
                             geometry=[], crs=CRS)
    d_ = f"{NATIONAL}/baer_sbs"
    SHEET = re.compile(r"BAER_SBS_(19|20)\d\d")
    try:
        cat = netfetch.fetch("GET", f"{BAER_SBS}/query", headers=UA, timeout=120, params=dict(
            where=f"category = 1 AND beginyear >= {FIRE_SINCE}", geometry=f"{W},{S},{E},{N}",
            geometryType="esriGeometryEnvelope", inSR=4326, spatialRel="esriSpatialRelIntersects",
            outFields="objectid,name,beginyear", returnGeometry="true", outSR=5070, f="json")).json()["features"]
        cat = [f for f in cat if not SHEET.match(f["attributes"]["name"] or "")]
    except Exception as e:      # no catalog: the rasters already kept are still read
        netfetch.note(f"BAER raster archive catalog not read ({type(e).__name__}): the rasters kept are used")
        # not a small thing: feather_yuba was built without it on Dec 17, 3,700 reaches burned in the Camp, North Complex,
        # Dixie, Caldor and Mosquito fires, and nothing said so but a line in the log
        baer_missing.append(dict(state="", source="BAER burn severity archive", reason=f"its list of maps not read ({type(e).__name__})"))
        cat = [{"attributes": {"objectid": int(f[:-4]), "name": None, "beginyear": None}, "geometry": None}
               for f in (sorted(os.listdir(d_)) if os.path.isdir(d_) else []) if f.endswith(".tif")]
    os.makedirs(d_, exist_ok=True)
    parts = []
    for f in cat:
        a_, oid = f["attributes"], f["attributes"]["objectid"]
        p_ = f"{d_}/{oid}.tif"
        if not os.path.exists(p_):
            ring = np.array(f["geometry"]["rings"][0])
            (x0, y0), (x1, y1) = np.floor(ring.min(0) / 30) * 30, np.ceil(ring.max(0) / 30) * 30
            w_, h_ = int((x1 - x0) / 30), int((y1 - y0) / 30)
            arr = None
            for try_ in range(3):       # the service answers some requests with an error page (1 in 20, 2026-12-25)
                try:
                    rr = netfetch.get(f"{BAER_SBS}/exportImage", headers=UA, timeout=300, params=dict(
                        bbox=f"{x0},{y0},{x1},{y1}", bboxSR=5070, imageSR=5070, size=f"{w_},{h_}", format="tiff",
                        mosaicRule=_json.dumps({"mosaicMethod": "esriMosaicLockRaster", "lockRasterIds": [oid]}),
                        interpolation="RSP_NearestNeighbor", f="image"))
                    with rasterio.MemoryFile(rr.content) as mf, mf.open() as src:
                        arr = src.read(1)
                    break
                except Exception as e:
                    why = type(e).__name__
                    if isinstance(e, (netfetch.NetworkDown, netfetch.Refused)):
                        break
                    time.sleep(5 * (try_ + 1))
            if arr is None:
                netfetch.note(f"BAER raster {oid} ({a_['name']}) not downloaded ({why})")
                baer_missing.append(dict(state="", source="BAER burn severity archive", reason=f"{a_['name']} not downloaded ({why})"))
                continue
            with rasterio.open(p_ + ".tmp", "w", driver="GTiff", height=arr.shape[0], width=arr.shape[1], count=1,
                               dtype="uint8", crs="EPSG:5070", transform=from_origin(x0, y1, 30, 30), nodata=15,
                               compress="deflate") as dst:
                dst.write(arr.astype(np.uint8), 1)
                dst.update_tags(name=a_["name"] or "", year=a_["beginyear"] or 0)
            os.replace(p_ + ".tmp", p_)
        with rasterio.open(p_) as src:
            tg = src.tags()
            if SHEET.match(tg.get("name") or ""):       # one kept from before
                continue
            b = transform_bounds(CRS, src.crs, *area_u.bounds)
            win = from_bounds(*b, src.transform).round_offsets().round_lengths()
            arr = src.read(1, window=win, boundless=True, fill_value=15)
            tr, lcrs = src.window_transform(win), src.crs
        arr = np.where(np.isin(arr, list(BAER_PX)), arr, 0).astype(np.uint8)
        if not arr.any():
            continue
        shp = [(shapely.geometry.shape(g), int(v)) for g, v in rasterio.features.shapes(arr, mask=arr > 0, transform=tr)]
        q = gpd.GeoDataFrame({"sev": [BAER_PX[v] for _, v in shp]}, geometry=[g for g, _ in shp], crs=lcrs).to_crs(CRS)
        nm = re.sub(r"(?i)_?(sbs\w*|final\w*|soil_burn_severity|ca\d{10,}\w*)$", "", tg.get("name") or str(oid))
        parts.append(q.assign(fire=re.sub(r"[_\s]+", " ", nm).strip().title(), year=int(tg.get("year") or 0), oid=oid))
    if not parts:
        return empty
    q = pd.concat(parts, ignore_index=True)
    q = q[(q.year >= FIRE_SINCE).values & q.intersects(area_u).values]
    if len(baer) and len(q):    # a map the live layer already has: same year, half its burned cells under it
        live = {y: g.union_all() for y, g in baer.groupby("year").geometry}
        burnt = q[q.sev > SEV["Very Low or Unburned"]]
        share = {o: (g.intersection(live[y]).area / max(g.area, 1)) if y in live else 0.0
                 for (o, y), g in ((k, gg.union_all()) for k, gg in burnt.groupby(["oid", "year"]).geometry)}
        q = q[[share.get((o, y), 0.0) < 0.5 for o, y in zip(q.oid, q.year)]]
        have = set(zip(baer.fire.str.lower(), baer.year))      # or one the live layer names the same, in the same year
        q = q[[(f.lower(), y) not in have for f, y in zip(q.fire, q.year)]]
    return gpd.GeoDataFrame(q.dissolve(by=["fire", "year", "sev"], as_index=False)[["fire", "year", "sev", "geometry"]]
                            .explode(index_parts=False, ignore_index=True), crs=CRS)


baer_arc = baer_archive()
print("BAER raster archive polygons", len(baer_arc), sorted(set(baer_arc.fire + " " + baer_arc.year.astype(str))))
if len(baer_arc):
    baer = gpd.GeoDataFrame(pd.concat([baer, baer_arc], ignore_index=True), crs=CRS) if len(baer) else baer_arc
fires = firelist.finish(fires)
fires.to_crs(4326).to_file(f"{CTX}/fires.gpkg")
print("fires", len(fires), fires.src.value_counts().to_dict(), "| big:",
      sorted(fires[fires.acres > 5000].apply(lambda r: f"{r.fire} {r.year}", axis=1)) if len(fires) else [],
      f"| added to {HIST}'s:", sorted(f"{r.fire} {r.year} ({r.acres:.0f} ac)" for r in fires[~fires.src.str.startswith(HIST)].itertuples()
                                   if r.acres >= 100))
print("BAER burn severity polygons", len(baer), sorted(set(baer.fire + " " + baer.year.astype(str))) if len(baer) else [])
# USGS post-fire debris-flow hazard (combined likelihood and volume class) for channels below burns of the last 4
# years; the hazard fades as the slopes revegetate
dfh = esri("https://services.arcgis.com/v01gqwM5QqNysAAi/arcgis/rest/services/USGS_Post_Fire_Hazard_Assessment_Data/"
           "FeatureServer/5", fields="SCH_Legend,fire_id", what="USGS debris-flow hazard")
if len(dfh):
    dfh["hz"] = dfh.SCH_Legend.map({"Low": 1, "Moderate": 2, "High": 3})
    dfh["year"] = pd.to_numeric(dfh.fire_id.str.extract(r"((?:19|20)\d\d)")[0], errors="coerce")
    dfh = dfh[dfh.hz.notna() & (dfh.year >= dt.date.today().year - 4)][["hz", "year", "geometry"]]
print("debris-flow hazard segments", len(dfh))

# Burn severity where BAER didn't map a fire: LANDFIRE's final annual disturbance (30 m, every wildfire LANDFIRE mapped
# that fiscal year, October to September: Dist24 holds fires of late 2023 and of 2024), its severity from MTBS, RAVG, BARC,
# the Park Service or LANDFIRE's own dNBR. BAER keeps the first claim (it maps the soil, which is what feeds the floods
# that harm trout; LANDFIRE's severity is the vegetation's), and a fire neither maps still marks nothing down (scoring.py).
# Added 2026-12-10 (gap #5 of the data inventory: of the fires outside California since 2020 only BAER's few had a
# severity). The CONUS zips (about 100 MB a year) are kept in NATIONAL and read in place, a box at a time.
# Fires of 2020 count for nothing in the score from 2026 (scoring.BURN_YEARS) and get a severity for the popups only.
LF_DIST = {2020: "LF2020_Dist20", 2021: "LF2022_Dist21", 2022: "LF2022_Dist22", 2023: "LF2023_Dist23",
           2024: "LF2024_Dist24", 2025: "LF2025_Dist25"}     # fiscal year -> LANDFIRE's product (the version that holds it)
# as BAER's (SEV); "Increased Green" and "No Severity" carry none, and no prescribed fire counts. Products before LF 2022
# have an older legend: DIST_YEAR and SOURCE1 for CALENDAR_YR and PRIMARY_SOURCE, "Medium" for "Moderate", and mixed
# classes ("Low-Medium", "High-Medium" ...), each counted midway between its two
LF_SEV = {"Unburned/Low": 0.15, "Low": 0.4, "Moderate": 0.75, "High": 1.0}
LF_SEV_OLD = {"Medium": 0.75, "Low-Medium": 0.575, "Medium-Low": 0.575, "Medium-High": 0.875, "High-Medium": 0.875}
LF_FIRE = {"Fire", "Wildfire", "Wildland Fire Use", "Wildland Fire"}
LF_DIR = f"{NATIONAL}/landfire_dist"
LF_RANK = {v: i + 1 for i, v in enumerate(sorted(set(LF_SEV.values()) | set(LF_SEV_OLD.values())))}   # severity -> 1..9


def lf_zip(name):
    """LANDFIRE's CONUS zip for one product, downloaded once (a part file renamed when whole), or None with a NOTE."""
    z = f"{LF_DIR}/{name}_CONUS.zip"
    if os.path.exists(z):
        return z
    os.makedirs(LF_DIR, exist_ok=True)
    try:
        with netfetch.get(f"https://landfire.gov/data-downloads/CONUS_Disturbance/{name}_CONUS.zip", headers=UA,
                          stream=True, timeout=600) as r:
            r.raise_for_status()
            with open(z + ".part", "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
        os.replace(z + ".part", z)
        return z
    except Exception as e:      # no copy: that year's fires keep BAER's severity only
        netfetch.note(f"LANDFIRE {name} not downloaded ({type(e).__name__}): its fires have BAER's burn severity only")
        return None


def lf_severity():
    """The wildfire severity LANDFIRE mapped in the study area since 2020: polygons of (year, sev), in CRS."""
    import zipfile, rasterio.features
    from rasterio.warp import transform_bounds
    parts = []
    for fy, name in LF_DIST.items():
        z = lf_zip(name)
        if z is None:
            continue
        with zipfile.ZipFile(z) as zf:
            csv = next(n for n in zf.namelist() if n.lower().endswith(".csv") and "/csv_data/" in n.lower())
            leg = pd.read_csv(zf.open(csv), encoding="utf-8-sig", dtype=str)
            tif = next(n for n in zf.namelist() if n.lower().endswith(".tif"))
        leg = leg.rename(columns={"DIST_YEAR": "CALENDAR_YR", "SOURCE1": "PRIMARY_SOURCE"})
        sev_ = {**LF_SEV, **LF_SEV_OLD}
        leg = leg[leg.DIST_TYPE.isin(LF_FIRE) & leg.SEVERITY.isin(sev_)
                  & ~leg.PRIMARY_SOURCE.fillna("").str.contains("Prescribed", case=False)]
        # one code per (calendar year, severity) for the polygons: year * 10 + the severity's rank
        code = {int(v): int(y) * 10 + LF_RANK[sev_[s]] for v, y, s in zip(leg.VALUE, leg.CALENDAR_YR, leg.SEVERITY)}
        with rasterio.open(f"/vsizip/{z}/{tif}") as src:
            b = transform_bounds(CRS, src.crs, *area_u.bounds)
            win = from_bounds(*b, src.transform).round_offsets().round_lengths()
            a = src.read(1, window=win, boundless=True, fill_value=0)
            tr, lcrs = src.window_transform(win), src.crs
        lut = np.zeros(1 << 16, np.int32)
        for v, c in code.items():
            lut[v & 0xFFFF] = c
        c_ = lut[a.astype(np.int64) & 0xFFFF]
        if not c_.any():
            continue
        shp = [(shapely.geometry.shape(g), int(v)) for g, v in rasterio.features.shapes(c_, mask=c_ > 0, transform=tr)]
        p_ = gpd.GeoDataFrame({"code": [v for _, v in shp]}, geometry=[g for g, _ in shp], crs=lcrs).to_crs(CRS)
        parts.append(p_)
        print(f"LANDFIRE {name}: {len(p_)} wildfire severity polygons, {int((c_ > 0).sum()) * 0.2224:,.0f} acres")
    if not parts:
        return gpd.GeoDataFrame({"year": pd.Series(dtype=int), "sev": pd.Series(dtype=float)}, geometry=[], crs=CRS)
    p_ = pd.concat(parts, ignore_index=True)
    p_ = p_.assign(year=p_.code // 10, sev=(p_.code % 10).map({r: v for v, r in LF_RANK.items()}))
    p_ = p_[p_.intersects(area_u)]
    return gpd.GeoDataFrame(p_.dissolve(by=["year", "sev"], as_index=False)[["year", "sev", "geometry"]]
                            .explode(index_parts=False, ignore_index=True), crs=CRS)


lfsev = lf_severity()
print("LANDFIRE burn severity polygons", len(lfsev), lfsev.year.value_counts().sort_index().to_dict() if len(lfsev) else {})

# Severity of the fires from before LANDFIRE's first year here (2016-19): MTBS's thematic burn severity, 30 m, one raster of
# the country a year, asked for one fire's box at a time and kept in NATIONAL like BAER's. For the cards alone (firelist.py):
# a fire that old lowers no score (scoring.BURN_YEARS)
MTBS_SEV = "https://imagery.geoplatform.gov/iipp/rest/services/Fire_Aviation/USFS_EDW_MTBS_CONUS/ImageServer"
MTBS_PX = {1: SEV["Very Low or Unburned"], 2: SEV["Low"], 3: SEV["Moderate"], 4: SEV["High"]}    # 5 greener than before, 6 not mapped


def mtbs_severity(outlines, folder=None):
    """MTBS's burn severity of its outlines: polygons of (year, sev), in CRS. A fire whose raster can't be read has none:
    its card says that the severity isn't known, and the publish gate is told."""
    import json as _json, rasterio.features
    d_ = folder or f"{NATIONAL}/mtbs_sev"
    empty = gpd.GeoDataFrame({"year": pd.Series(dtype=int), "sev": pd.Series(dtype=float)}, geometry=[], crs=CRS)
    if not len(outlines):
        return empty
    os.makedirs(d_, exist_ok=True)
    year_oid, parts, o5 = {}, [], outlines.to_crs(5070)
    for fid_, y_, g_ in zip(outlines.fire_id, outlines.year.astype(int), o5.geometry):
        p_ = f"{d_}/{re.sub(r'[^A-Za-z0-9]', '', fid_)}.tif"
        if not os.path.exists(p_):
            x0, y0, x1, y1 = (np.array(g_.bounds) / 30 + [-1, -1, 1, 1]).round() * 30
            w_, h_, arr, why = int((x1 - x0) / 30), int((y1 - y0) / 30), None, "no raster of its year"
            for try_ in range(3):
                try:
                    if y_ not in year_oid:
                        f_ = netfetch.fetch("GET", f"{MTBS_SEV}/query", headers=UA, timeout=120, params=dict(
                            where=f"year = {y_} AND category = 1", outFields="objectid", returnGeometry="false", f="json")).json()["features"]
                        year_oid[y_] = f_[0]["attributes"]["objectid"] if f_ else None
                    if year_oid[y_] is None:
                        break
                    rr = netfetch.get(f"{MTBS_SEV}/exportImage", headers=UA, timeout=300, params=dict(
                        bbox=f"{x0},{y0},{x1},{y1}", bboxSR=5070, imageSR=5070, size=f"{w_},{h_}", format="tiff",
                        mosaicRule=_json.dumps({"mosaicMethod": "esriMosaicLockRaster", "lockRasterIds": [year_oid[y_]]}),
                        interpolation="RSP_NearestNeighbor", f="image"))
                    with rasterio.MemoryFile(rr.content) as mf, mf.open() as src:
                        arr = src.read(1)
                    break
                except Exception as e:
                    why = type(e).__name__
                    if isinstance(e, (netfetch.NetworkDown, netfetch.Refused)):
                        break
                    time.sleep(5 * (try_ + 1))
            if arr is None:
                netfetch.note(f"MTBS burn severity of {fid_} not downloaded ({why})")
                baer_missing.append(dict(state="", source="MTBS burn severity", reason=f"{fid_} not downloaded ({why})"))
                continue
            with rasterio.open(p_ + ".tmp", "w", driver="GTiff", height=arr.shape[0], width=arr.shape[1], count=1, dtype="uint8",
                               crs="EPSG:5070", transform=from_origin(x0, y1, 30, 30), nodata=0, compress="deflate") as dst:
                dst.write(np.where(arr <= 6, arr, 0).astype(np.uint8), 1)
            os.replace(p_ + ".tmp", p_)
        with rasterio.open(p_) as src:
            arr, tr = src.read(1), src.transform
        m_ = np.isin(arr, list(MTBS_PX)) & rasterio.features.geometry_mask([g_], arr.shape, tr, invert=True)
        shp = [(shapely.geometry.shape(g), MTBS_PX[int(v)]) for g, v in rasterio.features.shapes(arr, mask=m_, transform=tr)]
        if shp:
            parts.append(gpd.GeoDataFrame({"year": y_, "sev": [v for _, v in shp]}, geometry=[g for g, _ in shp], crs=5070).to_crs(CRS))
    q = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=CRS) if parts else empty
    return q[q.intersects(area_u)].reset_index(drop=True)


mtsev = mtbs_severity(mtbs[mtbs.year < min(LF_DIST)] if len(mtbs) else mtbs)
print("MTBS burn severity polygons", len(mtsev), mtsev.year.value_counts().sort_index().to_dict() if len(mtsev) else {})

# ---- the fires along a reach or at a drop ----
def cut_lines(s):
    """The line each reach is part of. 05_score.py cuts a creek 200 m below a lake for its water temperature alone (a
    first piece's cut_sid names the rest of its line), so the two pieces are one creek for what this step reads off
    other layers along it: trout records, trout water, fires and critical habitat are the whole line's for each, as
    the uncut line had them. Measured on its own, a first piece below a pond often missed a designated trout water or
    brook trout patch that starts lower down, and a record goes to the nearest reach: one piece. A reach that isn't
    cut is its own line. (Land and wilderness, read at a reach's middle, canopy and air stay each piece's own.)"""
    line = pd.Series(s.sid.values, index=s.index)
    if "cut_sid" not in s:
        return line
    nxt = dict(zip(s.sid, s.cut_sid.where(s.cut_sid.notna(), None)))     # a line cut twice: A -> B -> C is C's
    def end(x):
        for _ in range(len(nxt)):
            if not isinstance(nxt.get(x), str):
                return x
            x = nxt[x]
        return x
    return pd.Series([end(x) for x in s.sid], index=s.index)



def buffers(gdf, key, buf):
    """The reaches or drops with buf m of ground around each."""
    g = gdf[[key, "geometry"]].copy()
    g["geometry"] = g.buffer(buf)
    if key == "sid":    # the two pieces of a line cut below a lake: each the whole line's buffer (cut_lines)
        line = cut_lines(gdf)
        two = line.duplicated(keep=False).to_numpy()
        if two.any():
            whole = g[two].assign(_line=line[two].values).dissolve("_line").geometry
            g.loc[two, "geometry"] = whole.reindex(line[two].values).values
    return g


def burn_attrs(out, g, key):
    """burn_year, burn_fire, burn_fid, burn_count: the latest fire within a reach's or drop's buffer (g), which the fish score
    reads (scoring.py's burn term)."""
    # the latest fire; between fires of one year, the one covering more of the reach's buffer, then by name, not by row
    # order (its name gives the burn severity read below: 9 LA reaches changed fire when rows moved, 2026-11-25)
    fs_ = fires[["fid", "fire", "year", "geometry"]].reset_index(drop=True)
    j = gpd.sjoin(g, fs_, predicate="intersects")
    j["_cov"] = shapely.area(shapely.intersection(j.geometry.values, fs_.geometry.values[j.index_right.to_numpy()]))
    j = j.sort_values(["year", "_cov", "fire"], ascending=[False, False, True], kind="mergesort")
    first = j.groupby(key).first()
    out["burn_year"] = out[key].map(first.year)
    out["burn_fire"] = out[key].map(first.fire)
    out["burn_fid"] = out[key].map(first.fid)
    out["burn_count"] = out[key].map(j.groupby(key).size()).fillna(0).astype(int)


def severity_attrs(out, g, key):
    """burn_sev, burn_sev_src, debris_flow: the severity of that fire there, and the debris-flow hazard (the score's too)."""
    if len(baer):   # area-weighted soil burn severity of the reach's latest fire, where BAER mapped it (>= 30 % cover):
        # BAER's maps of that year on the reach, whatever their name. Until 2026-12-10 the name had to match the
        # perimeter's, and a complex BAER mapped as one (Virginia's North Zone Complex, 2024) lost its severity on the
        # reaches whose latest perimeter is one of its fires (Capon, Waterfall Mountain: WFIGS's all-years layer)
        x = gpd.overlay(g, baer, how="intersection", keep_geom_type=True)
        if len(x):
            x["a"] = x.area
            x["w"] = x.sev * x.a
            agg = x.groupby([key, "year"])[["w", "a"]].sum()
            agg = agg[agg.a.values / g.set_index(key).area.reindex(agg.index.get_level_values(0)).values >= 0.3]
            lk = {(k_, int(y)): round(w / a, 2) for (k_, y), w, a in zip(agg.index, agg.w, agg.a)}
            out["burn_sev"] = [lk.get((k_, int(y)), np.nan) if pd.notna(y) else np.nan
                               for k_, y in zip(out[key], out.burn_year)]
    if "burn_sev" not in out:
        out["burn_sev"] = np.nan
    out["burn_sev_src"] = np.where(out.burn_sev.notna(), "BAER", None)
    # where BAER has none: LANDFIRE's severity of the same year inside the reach's latest fire's perimeter, area-weighted
    # over the reach's buffer, where it covers >= 30 % of it (as BAER's)
    need = out.burn_sev.isna().to_numpy() & out.burn_year.notna().to_numpy() & out.burn_year.isin(lfsev.year).to_numpy()
    if len(lfsev) and need.any():
        gn = g[need].merge(out.loc[need, [key, "burn_fid", "burn_year"]], on=key)
        gn["geometry"] = shapely.intersection(gn.geometry.values, fires.set_index("fid").geometry.reindex(gn.burn_fid.astype(int)).values)
        gn = gn[~gn.geometry.is_empty & gn.geometry.notna()]
        x = gpd.overlay(gn, lfsev, how="intersection", keep_geom_type=True)
        x = x[x.year.astype(int).values == x.burn_year.astype(int).values]
        if len(x):
            x["a"] = x.area
            x["w"] = x.sev * x.a
            agg = x.groupby(key)[["w", "a"]].sum()
            agg = agg[agg.a.values / g.set_index(key).area.reindex(agg.index).values >= 0.3]
            lf = (agg.w / agg.a).round(2)
            fill = out[key].map(lf).to_numpy(float)
            take = np.isnan(out.burn_sev.to_numpy(float)) & ~np.isnan(fill)
            out.loc[take, "burn_sev"] = fill[take]
            out.loc[take, "burn_sev_src"] = "LANDFIRE"
    if len(dfh):    # highest post-fire debris-flow hazard on the channel
        dj = gpd.sjoin(g, dfh, predicate="intersects")
        if len(dj):
            top = dj.sort_values(["hz", "year"]).groupby(key).last()
            w_ = netfetch.when("USGS debris-flow hazard")    # (scoring.py reads the class and the year from it)
            out["debris_flow"] = out[key].map(top.hz.map({1: "low", 2: "moderate", 3: "high"})
                                              + " (" + top.year.astype(int).astype(str) + " fire"
                                              + (f"; hazard map as of {w_}" if w_ else "") + ")")


def card_fires():
    """{sid: the fire its card names} for every reach of the map, as a table of firelist.CARD: what each fire burned of the land
    above it, down the boxes' D8 directions and across their edges, and of its own stretch."""
    pts, full, sids, here, side = {}, {}, {}, [], {}
    for r in REGIONS:
        s = gpd.read_file(f"{MAP_OUT}/{r}/streams_scored.gpkg").to_crs(CRS)
        own = s[["own_x", "own_y"]].to_numpy(float).copy()
        bad_ = ~np.isfinite(own).all(1)             # a piece with no own point: the second-to-last vertex, as 05c reads it
        if bad_.any():
            own[bad_] = [g_.coords[-2] if len(g_.coords) >= 2 else g_.coords[0] for g_ in s.geometry.values[bad_]]
        pts[r], sids[r] = own, s.sid.to_numpy()
        a_ = f"{MAP_OUT}/{r}/area_streams.csv"
        full[r] = (pd.read_csv(a_).set_index("sid").area_full_km2.reindex(s.sid).to_numpy(float) if os.path.exists(a_)
                   else s.area_km2.to_numpy(float))
        if "side_sid" in s:
            side |= dict(s.loc[s.side_sid.notna(), ["sid", "side_sid"]].itertuples(index=False))
        j = gpd.sjoin(buffers(s, "sid", 30), fires[["fid", "geometry"]], predicate="intersects")
        if len(j):
            ln, fg = s.set_index("sid").geometry.reindex(j.sid).values, fires.set_index("fid").geometry.reindex(j.fid).values
            here.append(pd.DataFrame(dict(sid=j.sid.to_numpy(), fid=j.fid.to_numpy(),
                                          here=shapely.length(shapely.intersection(ln, fg)) / np.maximum(shapely.length(ln), 1e-9))))

    def grid(r):
        with rasterio.open(f"{derived_dir(r)}/flowdir.tif") as src:
            return src.read(1), src.transform
    ab, seen = firelist.above(pts, fires, [("BAER", baer), ("LANDFIRE", lfsev), ("MTBS", mtsev)], REGIONS, grid, full)
    ab["sid"] = [sids[r][i] for r, i in zip(ab.region, ab.i)] if len(ab) else pd.Series(dtype=object)
    if side and len(ab):        # a side channel's water is its river's: the land above it is the river's too
        river = ab[ab.sid.isin(set(side.values()))].rename(columns={"sid": "_of"})
        ab = pd.concat([ab[~ab.sid.isin(side)], pd.DataFrame(side.items(), columns=["sid", "_of"]).merge(river, on="_of")], ignore_index=True)
    ok = [np.nanmedian(seen[r] / np.maximum(full[r], 1e-9)) for r in REGIONS if len(full[r])]
    print("land above the reaches, gathered on the boxes' grids: of the reach's whole drainage, the boxes' median "
          f"{min(ok):.2f}-{max(ok):.2f}" if ok else "no reaches")
    here = pd.concat(here, ignore_index=True) if here else pd.DataFrame({"sid": pd.Series(dtype=object), "fid": pd.Series(dtype=int), "here": pd.Series(dtype=float)})
    got = firelist.pick(ab, here, fires)
    print(f"cards that name a fire: {len(got):,} reaches, {int((~got.sid.isin(here.sid)).sum()):,} of them by one that burned the land above "
          f"and doesn't reach the creek; severity known on {int(got.fire_sev.notna().sum()):,}")
    return got


def add_card(t, key, card, sid=None):
    """t with the fire its card names (card: card_fires()): a reach's own; a drop's is its reach's (sid: the reach of each)."""
    c = card.set_index("sid").reindex(t[key].to_numpy() if sid is None else np.asarray(sid, object))
    for k_ in firelist.CARD:
        t[k_] = c[k_].to_numpy()
    return t


def reach_of(d, s):
    """The reach of each drop (its sid, None where none passes within 60 m)."""
    return d.did.map(gpd.sjoin_nearest(d[["did", "geometry"]], s[["sid", "geometry"]], max_distance=60).drop_duplicates("did")
                     .set_index("did").sid)


card = card_fires()
if os.environ.get("FIRES_ONLY"):
    # `FIRES_ONLY=1 AREA=<map> python 11_context.py` (2026-12-30): the fires of the map and the fire columns of its tables alone,
    # every other value in them kept to the letter; 06_map.py (and 12_profiles.py, 06p_pages.py) then draw it
    import json
    for r in REGIONS:
        s = gpd.read_file(f"{MAP_OUT}/{r}/streams_scored.gpkg").to_crs(CRS)
        d = gpd.read_file(f"{MAP_OUT}/{r}/waterfall_candidates.gpkg").to_crs(CRS)
        for q_, key_, buf_, p_ in ((s, "sid", 30, "context_streams.csv"), (d, "did", 60, "context_drops.csv")):
            t_ = pd.read_csv(f"{MAP_OUT}/{r}/{p_}", dtype=str, keep_default_na=False)
            if list(t_[key_]) != list(q_[key_]):
                raise SystemExit(f"{r}/{p_} doesn't list the reaches or drops the map has now: run the whole step")
            o_ = pd.DataFrame({key_: q_[key_]})
            g_ = buffers(q_, key_, buf_)
            burn_attrs(o_, g_, key_)
            severity_attrs(o_, g_, key_)
            add_card(o_, key_, card, None if key_ == "sid" else reach_of(d, s))
            t_ = t_.drop(columns=[c_ for c_ in ("debris_flow", *firelist.CARD) if c_ in t_])
            for c_ in o_.columns[1:]:
                t_[c_] = o_[c_].to_numpy()
            t_.to_csv(f"{MAP_OUT}/{r}/{p_}", index=False)
    p_ = f"{CTX}/missing_sources.json"
    kept_ = json.load(open(p_)) if os.path.exists(p_) else []
    with open(p_, "w") as f_:
        json.dump([m_ for m_ in kept_ if m_["source"] not in ("BAER burn severity archive", "MTBS burn severity")] + baer_missing, f_, indent=1)
    print("FIRES_ONLY: the fires and the fire columns of the tables are written, nothing else")
    raise SystemExit(0)

# ---- springs and seeps (NHD points, FType 458) from every range's NHD download, and USGS's (usgssprings.py) ----
sp_ = [gpd.read_file(p_).to_crs(CRS) for p_ in (f"{raw_dir(r)}/nhd_points.gpkg" for r in REGIONS) if os.path.exists(p_)]
springs = gpd.GeoDataFrame(pd.concat([q[q.ftype == 458][["gnis_name", "geometry"]] for q in sp_], ignore_index=True), crs=CRS)
springs = springs[~springs.geometry.to_wkb().duplicated()]
springs = usgssprings.add(springs, CRS, area_u)      # USGS's field-found springs and the sinks of karst creeks
springs.to_crs(4326).to_file(f"{CTX}/springs.gpkg")
print("springs and seeps", len(springs))

# ---- land status ----
wild = gpd.read_file(wilderness_path())
wild = wild.rename(columns={c: "wilderness" for c in wild.columns if c.lower() == "wildernessname"})
if "wilderness" not in wild:   # no wilderness in the area
    wild["wilderness"] = pd.Series(dtype=str)
wild.to_crs(4326).to_file(f"{CTX}/wilderness.gpkg")
own = esri("https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_BasicOwnership_02/MapServer/0",
           fields="ownerclassification,forestname", what="Forest Service ownership")
if not len(own):   # no national forest in the area (northeastern Connecticut)
    own = gpd.GeoDataFrame({"ownerclassification": pd.Series(dtype=str), "forestname": pd.Series(dtype=str)}, geometry=[], crs=CRS)
nonfs = own[~own.ownerclassification.str.contains("USDA FOREST SERVICE", case=False, na=False)]
nonfs = nonfs[nonfs.area > 2000]  # skip slivers
nonfs = netfetch.tag(nonfs, "ownerclassification", "Forest Service ownership")
nonfs.to_crs(4326).to_file(f"{CTX}/non_fs_land.gpkg")
# California Protected Areas Database (CPAD 2026a): parks and open space with their public access. Only restricted
# and no-public-access holdings are kept; land outside CPAD and outside the national forests is private.
public_fee = gpd.GeoDataFrame(geometry=[], crs=CRS)    # land a public body owns and keeps open on foot (PAD-US, below)
if has("cpad"):
    cpad = esri("https://gis.cnra.ca.gov/arcgis/rest/services/Boundaries/CPAD_AccessType/MapServer/0",
                where="ACCESS_TYP <> 'Open Access'", fields="ACCESS_TYP,UNIT_NAME,MNG_AGNCY", what="CPAD")
else:   # outside California: PAD-US (USGS), holdings recorded as restricted (RA) or closed (XA) to the public.
    #     Most eastern holdings are "unknown" (UK) there: those aren't flagged
    cpad = esri("https://services.arcgis.com/v01gqwM5QqNysAAi/arcgis/rest/services/PADUS_Public_Access/FeatureServer/0",
                where="Pub_Access IN ('RA','XA')", fields="Pub_Access,Unit_Nm,MngNm_Desc,MngTp_Desc,FeatClass,DesTp_Desc",
                what="PAD-US")
    if len(cpad):
        # PAD-US records much public land that is open on foot as "restricted", for its rules on use (a licence, a
        # pass, seasons, zones): federal forests, parks and BLM land, wilderness, and the states' parks, forests,
        # wildlife management areas and public lakes. Those aren't flagged; which they are comes from PAD-US's own
        # manager and designation type (publicland.py; by unit names until 2026-11-24). Such land a public body owns
        # outright (PAD-US's fee holdings, not a designation drawn over other land) isn't a private inholding of a
        # national forest either (attrs: non_fs_land)
        open_ = publicland.open_on_foot(cpad)
        public_fee = cpad[open_ & cpad.FeatClass.eq("Fee")][["geometry"]].assign(geometry=lambda g_: g_.geometry.buffer(0))
        public_fee = public_fee[public_fee.area > 2000]      # slivers, as below
        cpad = cpad[~open_]
    if len(cpad):
        # PAD-US names private land after its owners ("Last, First" on an easement): a holding's name is kept only
        # where landnames.py allows it (public, tribal or non-profit land with a place's name); otherwise the
        # flag and the layer give the status alone
        names = [landnames.holding_name(n, k, t, d) or "" for n, k, t, d in
                 zip(cpad.Unit_Nm, cpad.FeatClass, cpad.MngTp_Desc, cpad.DesTp_Desc)]
        cpad = cpad.assign(ACCESS_TYP=cpad.Pub_Access.map({"RA": "Restricted Access", "XA": "No Public Access"}),
                           UNIT_NAME=names, MNG_AGNCY=cpad.MngNm_Desc, geometry=cpad.geometry.buffer(0))
        cpad = cpad[["ACCESS_TYP", "UNIT_NAME", "MNG_AGNCY", "geometry"]]
cpad = cpad[cpad.area > 2000] if len(cpad) else cpad
cpad = netfetch.tag(cpad, "UNIT_NAME", "CPAD", "PAD-US")
cpad.to_crs(4326).to_file(f"{CTX}/cpad_restricted.gpkg")
print("restricted / no public access holdings (CPAD in California, PAD-US elsewhere):", len(cpad), cpad.ACCESS_TYP.value_counts().to_dict() if len(cpad) else {})
print("wilderness", list(wild.wilderness), "| non-FS parcels in forests", len(nonfs),
      nonfs.ownerclassification.value_counts().to_dict())

# ---- public streambeds: the states' own lists of navigable waters ----
# Where a state lists a stream as navigable, its bed is the public's or the state's, whoever owns the banks: a wading
# angler may fish there across private frontage, by the state's rules (the user's "everything" rule, 2026-12-10;
# inventory gap #13). Each source's own words are what the popup says; nothing here is a legal finding:
#   PA  DCNR's Nav_waters: the streams on DEP's Submerged Lands License Program list (2003), where "the Commonwealth
#       presumes it owns the beds ... between the ordinary low-water marks"; not a final list (the service's text)
#   ID  the Department of Lands' Navigable Waters: public trust parcels of the rivers and lakes it holds navigable
#   OR  the Department of State Lands' Oregon-owned waterways: declared title-navigable or tidal, state-owned beds
#       (its "ownership is pending" layer is left out)
#   GA  Georgia DNR's upper limits of navigability: a river is navigable below its point (12 points statewide)
# California's State Lands Commission layers are left out: a 1975 inventory of significant values that says it does
# not establish ownership.
NAV_M = 60      # a reach's midpoint this near a listed line (a routed channel lies up to 60 m off NHD's; NAME_NEAR_M)
import accesspoints as _ap
_states = set(_ap.area_states())
nav = []
if "PA" in _states:
    g_ = esri("https://www.gis.dcnr.pa.gov/agsprod/rest/services/BOF/Nav_waters/MapServer/1", fields="LAST_GNIS_",
              what="PA DCNR navigable waters")
    if len(g_):
        nav.append(g_.assign(nav_name=g_.LAST_GNIS_, nav_text="Public streambed: on Pennsylvania's list of navigable "
                             "waters, where the Commonwealth presumes it owns the bed between the low-water marks (DCNR)"
                             + netfetch.asof("PA DCNR navigable waters"))[["nav_name", "nav_text", "geometry"]])
if "ID" in _states:
    g_ = esri("https://gis1.idl.idaho.gov/arcgis/rest/services/Portal/Navigable_Waters/FeatureServer/1",
              where="Navigable LIKE '%Navigable%' AND Navigable NOT LIKE '%Non%'", fields="Name,Navigable",
              what="Idaho navigable waters")
    if len(g_):
        nav.append(g_.assign(nav_name=g_.Name, nav_text="Navigable water: public trust land of the Idaho Department "
                             "of Lands" + netfetch.asof("Idaho navigable waters"))[["nav_name", "nav_text", "geometry"]])
if "OR" in _states:
    g_ = esri("https://maps.dsl.state.or.us/arcgis/rest/services/Bend/Publicly_Owned_Waterways/FeatureServer/2",
              fields="WaterFeatureName,Tidal", what="Oregon-owned waterways")
    if len(g_):
        nav.append(g_.assign(nav_name=g_.WaterFeatureName, nav_text="State-owned waterway: Oregon owns the bed "
                             "(title-navigable or tidal; Department of State Lands)"
                             + netfetch.asof("Oregon-owned waterways"))[["nav_name", "nav_text", "geometry"]])
nav_limits = gpd.GeoDataFrame(geometry=[], crs=CRS)
if "GA" in _states:
    nav_limits = esri("https://services6.arcgis.com/9QlSLDqa0P1cHLhu/arcgis/rest/services/Upper_Limits_of_Navigability/"
                      "FeatureServer/0", fields="River,RiverMiles", what="Georgia upper limits of navigability")
nav = (gpd.GeoDataFrame(pd.concat(nav, ignore_index=True), crs=CRS) if nav
       else gpd.GeoDataFrame({"nav_name": [], "nav_text": []}, geometry=[], crs=CRS))
print("public streambeds: navigable lines and parcels", len(nav), "| upper limits of navigability", len(nav_limits))
# fishing closed to the public or restricted on a stream (closuretable.WATERS, 2026-12-10): the Cherokee waters open to
# enrolled members only, Pennsylvania's children-only and disabled-only waters, Rhode Island's pre-season closure of its
# trout waters, California's emergency regulation notices. Matched as the streambeds: within NAV_M and of that stream
# (or unnamed), or inside the notice's area
import closuretable as _ct
wr = []
for s_ in _ct.take(_ct.WATERS, _states):
    g_ = esri(s_["url"], where=s_["where"], fields=s_["fields"], what=s_["source"])
    if not len(g_):
        continue
    x_ = [s_["fn"](r_) for r_ in g_.drop(columns="geometry").to_dict("records")]
    k_ = [i for i, v in enumerate(x_) if v]
    if k_:
        wr.append(gpd.GeoDataFrame(dict(wr_name=[x_[i][0] for i in k_],
                                        wr_text=[x_[i][1] + netfetch.asof(s_["source"]) for i in k_]),
                                   geometry=g_.geometry.values[k_], crs=CRS))
wrules = (gpd.GeoDataFrame(pd.concat(wr, ignore_index=True), crs=CRS) if wr
          else gpd.GeoDataFrame({"wr_name": [], "wr_text": []}, geometry=[], crs=CRS))
print("fishing closures and restrictions on streams:", len(wrules))

# ---- critical habitat ----
fws = esri("https://services.arcgis.com/QVENGdaPbd4LUkLV/arcgis/rest/services/USFWS_Critical_Habitat/FeatureServer/0",
           fields="comname,unitname,effectdate", what="USFWS critical habitat")
CA = has("cdfw_trout")
if len(fws):
    fws = fws[fws.comname.fillna("").str.contains(AQUATIC_RE)]
fws = fws.rename(columns={"comname": "species", "unitname": "unit"}) if len(fws) else fws.assign(species=None, unit=None)
fws = netfetch.tag(fws, "unit", "USFWS critical habitat")
# NOAA's critical habitat of the river fish it lists (salmon, steelhead, sturgeon, eulachon), on every map, each piece
# named for its own listed unit: "Steelhead [California Central Valley DPS]" -> "California Central Valley steelhead",
# "Salmon, Chinook [Upper Willamette River ESU]" -> "Upper Willamette River Chinook salmon". (Until 2026-12-02 only
# California's maps read it, every piece named "Southern California steelhead", LA's: Shasta's Central Valley fish too)
nmfs = esri("https://services2.arcgis.com/C8EMgrsFcRFL6LrL/arcgis/rest/services/NMFS_ESA_Critical_Habitat_gdb/FeatureServer/0",
            where="COMNAME LIKE '%teelhead%' OR COMNAME LIKE 'Salmon%' OR COMNAME LIKE 'Sturgeon%' OR COMNAME LIKE 'Eulachon%'",
            fields="COMNAME,LISTENTITY", what="NMFS critical habitat")


def nmfs_name(com, unit):
    """A NOAA listed unit as words: its population before the species ("DPS" / "ESU" dropped), a sturgeon's after."""
    parts = [w.strip() for w in str(com or "").split(",") if w.strip()]
    sp = " ".join(reversed(parts)).lower().replace("chinook", "Chinook")     # "Salmon, coho" -> "coho salmon"
    m = re.search(r"\[(.*?)\]", str(unit or ""))
    pop = re.sub(r"\s*\b(?:DPS|ESU)\b", "", m.group(1)).strip() if m else ""
    if "sturgeon" in sp:
        return sp[:1].upper() + sp[1:] + (f" ({pop})" if pop else "")
    return f"{pop} {sp}" if pop else sp[:1].upper() + sp[1:]


nmfs = netfetch.tag(nmfs.assign(species=[nmfs_name(c, u) for c, u in zip(nmfs.get("COMNAME", []), nmfs.get("LISTENTITY", []))]
                                if len(nmfs) else None, unit=nmfs.get("LISTENTITY")), "unit", "NMFS critical habitat")
habitat = pd.concat([fws[["species", "unit", "geometry"]],
                     nmfs[["species", "unit", "geometry"]].assign(geometry=nmfs.buffer(30))], ignore_index=True)
habitat = gpd.GeoDataFrame(habitat, crs=CRS)
habitat["species"] = habitat.species.replace({"Arroyo (=arroyo southwestern) toad": "Arroyo toad"})
# The service returns each species' whole range-wide multipolygon; keep only the part inside the study areas
# (otherwise the arroyo toad's ~400 km² across SoCal, and the red-legged frog's ~6,700 km², get drawn)
habitat["geometry"] = shapely.make_valid(habitat.geometry.values)
habitat["geometry"] = habitat.geometry.intersection(area_u)
habitat = habitat[~habitat.is_empty & (habitat.area > 1000)]
habitat.to_crs(4326).to_file(f"{CTX}/critical_habitat.gpkg")
print("critical habitat", habitat.species.value_counts().to_dict())

# ---- dams (National Inventory of Dams, USACE): the deep reservoirs whose rivers are cold tailwaters (tailwaters.py,
# read by scoring.py). Dams of 25 ft or more; the rule takes those of tailwaters.DAM_MIN_FT
nid = esri("https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/NID_v1/FeatureServer/0",
           where="NID_HEIGHT >= 25", fields="NIDID,NAME,OTHER_NAMES,RIVER_OR_STREAM,NID_HEIGHT,NORMAL_STORAGE,PURPOSES,NUMBER_OF_LOCKS",
           what="National Inventory of Dams")
nid = nid[nid.geometry.notna()] if len(nid) else nid
(nid if len(nid) else gpd.GeoDataFrame({"NAME": pd.Series(dtype=str), "NID_HEIGHT": pd.Series(dtype=float)},
                                       geometry=[], crs=CRS)).to_crs(4326).to_file(f"{CTX}/nid_dams.gpkg")
print("dams (NID, 25 ft+):", len(nid))

# ---- wild trout waters ----
trout = netfetch.tag(esri("https://services2.arcgis.com/Uq9r85Potqm3MfRV/arcgis/rest/services/biosds1356_fpu/FeatureServer/0",
                          fields="Name,Designation,Designation_Boundary", what="CDFW Wild Trout Waters"),
                     "Designation", "CDFW Wild Trout Waters") if CA else []
if not len(trout):   # outside California: each state's trout waters and the brook trout patches (troutdata.py)
    trout = troutdata.waters(editions=True)
if "edition" not in trout:      # (brookpatches.py: the brook trout patches come in two editions, "before" and "2024")
    trout["edition"] = ""
if "broad" not in trout:
    trout["broad"] = False
if "wild_brook" not in trout:   # CDFW's waters are for rainbow and golden trout: no brook trout in the LA ranges
    trout["wild_brook"] = False
trout[trout.edition.ne("before")].drop(columns="edition").to_crs(4326).to_file(f"{CTX}/wild_trout_waters.gpkg")     # (drawn: the 2024 patches)
print("wild trout waters", list(trout.Name))
# the trout species each designated water names (troutspecies.py; a water a source lists for wild brook trout names
# brook trout), by its row: attrs reads them as spp_water
trout_spp = {j_: troutspecies.named(d_) | ({"brook"} if b_ else set())
             for j_, d_, b_ in zip(trout.index, trout.Designation, trout.wild_brook.fillna(False).astype(bool))}
# ---- salmon, steelhead and char waters (troutdata.salmon(): StreamNet's distribution lines), for the species filter
# only: attrs reads them beside the trout waters (fishw, _sal) for spp_water and nothing else, so no trout water, label
# or score changes. Written to salmon_waters.gpkg (maplakes.py reads its sockeye lines: a lake on one has sockeye)
salmon_rec, salmon_w = troutdata.salmon()
salmon_w = salmon_w[salmon_w.intersects(area_u)] if len(salmon_w) else salmon_w
if len(salmon_w):
    salmon_w.to_crs(4326).to_file(f"{CTX}/salmon_waters.gpkg")
elif os.path.exists(f"{CTX}/salmon_waters.gpkg"):
    os.remove(f"{CTX}/salmon_waters.gpkg")
print("salmon waters", salmon_w.Designation.str.replace(r":.*| \(.*", "", regex=True).value_counts().to_dict()
      if len(salmon_w) else {})
fishw = gpd.GeoDataFrame(pd.concat([trout.assign(_sal=False), salmon_w.assign(_sal=True)], ignore_index=True), crs=CRS) \
    if len(salmon_w) else trout.assign(_sal=False)
fishw["edition"] = fishw.edition.fillna("")
fishw["broad"] = fishw.broad.fillna(False).astype(bool)
# the state water classes that are no trout designation (troutdata.water_classes, 2026-12-10): the popup's "Water class"
wclass = troutdata.water_classes().to_crs(CRS)
unsaid_ = classscope.unsaid([*fishw.Designation[~fishw.broad & ~fishw._sal].unique(), *wclass.label[~wclass.note.astype(bool)].unique()])
if unsaid_:
    print("NOTE: data/class_scope.csv has no row for", "; ".join(unsaid_), "(read as speaking for no side creek)")
listed = troutdata.listed_otherwise()       # the creeks a schedule gives another class (classscope.otherwise)
fishw["wild_brook"] = fishw.wild_brook.fillna(False).astype(bool)
trout_spp = {j_: troutspecies.named(d_, with_kinds=True) | ({"brook"} if b_ and not s_ else set())
             for j_, d_, b_, s_ in zip(fishw.index, fishw.Designation, fishw.wild_brook, fishw._sal)}
# the water a source lists for sockeye (sea-run Oncorhynchus nerka): a record of the species near it is a sockeye's,
# elsewhere a kokanee's (troutspecies.named's nerka)
_sockeye_w = fishw[[("sockeye" in v) for v in trout_spp.values()]]

# ---- August mean air temperature (PRISM 1991-2020 normal, 800 m) ----
from watertemp import air_tif     # the PRISM normal clipped to this area (downloaded when missing)

def air_at(pts):
    """August mean air temperature (C) at each point of a GeoSeries."""
    with rasterio.open(air_tif()) as src:
        ll = pts.to_crs(src.crs)
        v = np.array([x[0] for x in src.sample(zip(ll.x, ll.y))], float)
        nd = src.nodata
    return np.where((v == nd) | (v < -100), np.nan, v) if nd is not None else v

def air_along(gdf):
    """Mean August air temperature along each reach, sampled every 200 m."""
    pts, owner = [], []
    for i, ln in enumerate(gdf.geometry.values):
        n = max(2, int(ln.length // 200) + 1)
        pts.append(shapely.line_interpolate_point(ln, np.linspace(0, ln.length, n)))
        owner.append(np.full(n, i))
    v = air_at(gpd.GeoSeries(np.concatenate(pts), crs=CRS))
    return pd.Series(v).groupby(np.concatenate(owner)).mean().reindex(range(len(gdf))).round(1).values

# ---- trout evidence ----
BIOS = "https://services2.arcgis.com/Uq9r85Potqm3MfRV/arcgis/rest/services"
LAKE = r"(?i)\b(?:lakes?|ponds?|reservoir)\b"
ev = []
hwt = esri(f"{BIOS}/HWT_Project_Map_WFL1/FeatureServer/14", fields="ProjectYear,WaterName,SpeciesPresent",
           what="CDFW surveys") if CA else []
hwt = troutdata.told(hwt, "SpeciesPresent") if len(hwt) else hwt
if len(hwt):   # CDFW Heritage & Wild Trout Program: electrofishing / snorkel surveys and what they found
    spp = hwt.SpeciesPresent.fillna("").str.strip()
    found = spp.str.contains("trout", case=False)
    yr_ = pd.to_numeric(hwt.ProjectYear, errors="coerce")
    ev.append(hwt.assign(kind="CDFW survey", water=hwt.WaterName.str.strip(), year=yr_, trout=found, lake=False, url=None,
                         label=[f"CDFW survey {y:.0f}: " + (sp if t else "no trout found"
                                                            + (f" (found {sp})" if sp and sp.lower() != "none" else ""))
                                + netfetch.asof("CDFW surveys") for y, sp, t in zip(yr_, spp, found)]))
plant = esri(f"{BIOS}/biosds2897_fmu/FeatureServer/0", fields="WaterName,WeekOfPlantStart,FishType",
             what="CDFW stocking") if CA else []
if len(plant):   # CDFW trout stocking (planting) locations
    troutdata.STOCK_SITES["CA"] = [(n_, g_) for n_, g_, f_ in zip(plant.WaterName, plant.geometry, plant.FishType)
                                   if isinstance(n_, str) and g_ is not None and "trout" in str(f_).lower()]      # (the stocking plan's creeks: which of two)
    plant["when"] = pd.to_datetime(plant.WeekOfPlantStart, errors="coerce")
    plant = plant[plant.FishType.str.contains("trout", case=False, na=False).values
                  & (plant.when >= pd.Timestamp(dt.date.today()) - pd.Timedelta(days=365)).values]
    if len(plant):
        # (one name can be two creeks: each group of sites that lie together is its own, 2026-12-29)
        plant["WaterName"] = plant.WaterName.str.strip()
        plant["site"] = stocked.together(plant.WaterName, plant.geometry)
        pg = plant.groupby(["WaterName", "site"]).agg(n=("when", "size"), last=("when", "max"), geometry=("geometry", "first"))
        pg = gpd.GeoDataFrame(pg.reset_index(), geometry="geometry", crs=CRS)
        ev.append(pg.assign(kind="CDFW stocking", water=pg.WaterName, year=pg["last"].dt.year, trout=True,
                            lake=pg.WaterName.str.contains(LAKE), url=None,
                            label=[f"stocked with trout {n}x in the last 12 months, last the week of {d:%b %-d, %Y}"
                                   + netfetch.asof("CDFW stocking") for n, d in zip(pg.n, pg["last"])]))
ev += troutdata.evidence()     # the other states' surveys and stocking (none in California)
# ---- stocked water, for the stocked-trout score (stocked.py; stock_attrs below): the other states' stocked lines and
# sites (troutdata.stocked_waters), and in California CDFW's plants of the last 12 months, each water at its first
# site, with the half-months it was planted (troutcal.CHARS letters): the season stocked.py reads off its own records
stock_w = troutdata.stocked_waters()
if CA and len(plant):
    _pw = plant[~plant.WaterName.fillna("").str.contains(LAKE)].copy()
    if len(_pw):
        _pw["h"] = 2 * (_pw.when.dt.month - 1) + (_pw.when.dt.day >= 16).astype(int)
        _pg = _pw.groupby(["WaterName", "site"]).agg(n=("when", "size"), last=("when", "max"), geometry=("geometry", "first"),
                                                         hs=("h", lambda v: "".join(troutcal_chars[h] for h in sorted(set(v)))))
        _pg = gpd.GeoDataFrame(_pg.reset_index(), geometry="geometry", crs=CRS)
        stock_w = pd.concat([stock_w, gpd.GeoDataFrame(dict(
            Name=_pg.WaterName, prog="CA", dh=False, dh_text=None, point=True, last=_pg["last"].dt.strftime("%Y-%m-%d"),
            note=[f"CDFW planted trout here {n}x in the last 12 months, last the week of {d:%b %-d, %Y}"
                  + netfetch.asof("CDFW stocking") for n, d in zip(_pg.n, _pg["last"])], hs=_pg.hs),
            geometry=_pg.geometry.values, crs=CRS)], ignore_index=True)
stock_w = gpd.GeoDataFrame(stock_w, crs=CRS)
if len(stock_w):
    stock_w.to_crs(4326).to_file(f"{CTX}/stocked_waters.gpkg")
# each state's full stocking list, for audit/scripts/stocking_recall.py (troutdata.stock_lists; California's, CDFW's
# plants of the last 12 months, read here)
_sl = troutdata.stock_lists()
if CA and len(stock_w) and (stock_w.prog == "CA").any():
    _ca = stock_w[stock_w.prog == "CA"]
    _sl = gpd.GeoDataFrame(pd.concat([_sl, gpd.GeoDataFrame(dict(
        state="CA", source="CDFW fish plants (last 12 months)", year=dt.date.today().year, water=_ca.Name.values,
        where=_ca.note.values, species="trout"), geometry=_ca.geometry.values, crs=CRS)], ignore_index=True), crs=CRS)
_sl.to_crs(4326).to_file(f"{CTX}/stock_list.gpkg")
# every stocking the agencies' per-water reports give, every species (troutdata.stock_events; the user, 2026-12-03:
# "still collect data on all fish"): kept for later, read by no map step
troutdata.stock_events().to_csv(f"{CTX}/stock_events.csv", index=False)
# ... and each with the water it was put in, all the years the reports keep: the cards' fish history (12b_facts.py)
fishhistory.save_stock(troutdata.stock_history(), CTX)
# ... and the agencies' stocking plans and program lists, and their stocking notices (troutdata.stock_plans,
# stock_notices; gap #11's follow-up, 2026-12-10): kept, read by no map step
troutdata.stock_plans().to_csv(f"{CTX}/stock_plans.csv", index=False)
troutdata.stock_notices().to_csv(f"{CTX}/stock_notices.csv", index=False)
# ---- every fish species the surveys and the data releases record (troutdata.fish(): one row per sample, every species
# it found), and GBIF's records of every freshwater fish (gbiffish.py: the agencies' surveys GBIF serves, Fishes of
# Vermont, the museums, iNaturalist), all stored in fish_evidence.gpkg (the user, 2026-12-03: "i only want these and char
# in my map but still collect data on all fish if we want to change in the future"). 06_map.py shows the species
# troutspecies.SHOWN names (the salmonids) in the trout tiers; no score reads them. (The species session's readers,
# scratchpad rb8, 2026-12-02)
import gbiffish, spread
fish_ev = troutdata.fish()
_gb = gbiffish.records((W, S, E, N), area_u)
# the sources this build could not read and had no earlier copy of, for stocking_recall.py and the publish gate
# (build_stamp.py gate); [] when every source answered
import json
with open(f"{CTX}/missing_sources.json", "w") as _f:
    json.dump(troutdata.missing_sources().to_dict("records") + gbiffish.missing + baer_missing, _f, indent=1)
if len(_gb):
    _gb, _f = troutdata.gbif_surveys(_gb)        # (Vermont's own fish records reach us by GBIF alone: finds, as any agency's)
    ev = troutdata.told_once([*ev, *_f])
    fish_ev = gpd.GeoDataFrame(pd.concat([fish_ev, _gb], ignore_index=True), crs=CRS)
    print(f"GBIF fish records: {len(_gb):,} places and years ({int(_gb.kind.eq('GBIF record (coarse)').sum()):,} coarse, "
          f"{int(_gb.kind.eq(spread.SQUARE).sum()):,} cut off to a square)")
fish_ev["somewhere"] = finds.somewhere(fish_ev)
fish_kinds, fish_hits = troutkinds.fish_samples(fish_ev), []
if len(fish_ev):
    import fishspecies
    _all = {x for s_ in fish_ev.species for x in str(s_ or "").split(", ") if x}
    print(f"fish records (fish_evidence): {len(fish_ev):,}, {len(_all)} species stored, "
          f"{sum(fishspecies.shown(x) for x in _all)} shown;", fish_ev.kind.value_counts().to_dict())
    fish_ev.to_crs(4326).to_file(f"{CTX}/fish_evidence.gpkg")
elif os.path.exists(f"{CTX}/fish_evidence.gpkg"):
    os.remove(f"{CTX}/fish_evidence.gpkg")
print("stocked water", stock_w.groupby(["prog", "dh", "point"]).size().to_dict() if len(stock_w) else {})
def inat(taxon):
    """Research-grade iNaturalist sightings of a taxon in the study box with an exact (not obscured) location: the
    fields used below. When iNaturalist can't be read, its last good copy (netfetch.py)."""
    def fetch():
        rows, above = [], 0
        for _ in range(50):
            res = None
            for attempt in range(3):
                try:
                    r = netfetch.get("https://api.inaturalist.org/v1/observations", headers=UA, timeout=120, params=dict(
                        taxon_name=taxon, quality_grade="research", swlat=S, swlng=W, nelat=N, nelng=E, per_page=200,
                        order_by="id", order="asc", id_above=above))
                    res = r.json()["results"]
                    break
                except (requests.RequestException, ValueError, KeyError):
                    if attempt < 2:
                        netfetch.wait(10 * (attempt + 1), "https://api.inaturalist.org")
            if res is None:
                raise RuntimeError("iNaturalist failed")
            rows += [{k: o.get(k) for k in ("observed_on", "uri", "location")} | {"taxon": {
                         k: (o.get("taxon") or {}).get(k) for k in ("preferred_common_name", "name")}}
                     for o in res if o.get("location") and not o.get("obscured")
                     and (o.get("positional_accuracy") or 0) <= 500]
            if len(res) < 200:
                return rows
            above = res[-1]["id"]
            time.sleep(1.1)   # iNaturalist asks API users for about one request a second
        return rows
    return netfetch.last_good(f"inat-{netfetch.key(taxon, W, S, E, N)}", fetch, "iNaturalist")
# rainbow, brown, brook trout and cutthroat on every map, California's too (the user, 2026-12-02: "Yes, count them";
# brook trout live in the Sierra and the Cascades). A box with none of a species asks for it and gets nothing.
obs = (inat("Oncorhynchus mykiss") + inat("Salmo trutta") + inat("Salvelinus fontinalis")
       + inat("Oncorhynchus clarkii"))
if obs:
    tx = [o.get("taxon") or {} for o in obs]
    nat = gpd.GeoDataFrame(dict(
        kind="iNaturalist", water=None, trout=True, url=[o.get("uri") for o in obs],
        year=[int(o["observed_on"][:4]) if o.get("observed_on") else np.nan for o in obs],
        lake=False,
        label=[f"iNaturalist {o.get('observed_on') or ''}: {(t.get('preferred_common_name') or t.get('name') or 'trout').lower()}"
               + netfetch.asof("iNaturalist") for o, t in zip(obs, tx)]),
        geometry=gpd.points_from_xy([float(o["location"].split(",")[1]) for o in obs],
                                    [float(o["location"].split(",")[0]) for o in obs]), crs=4326).to_crs(CRS)
    ev.append(nat[nat.intersects(area_u)])
trout_ev = gpd.GeoDataFrame(pd.concat(ev, ignore_index=True), crs=CRS) if ev else None
if trout_ev is not None:
    trout_ev = troutdata.lake_surveys(trout_ev)     # a survey of a lake is the lake's, neither trout nor none on the creek
    # trout at a lake or reservoir are stocked fish: sightings within 100 m of an NHD lake / reservoir of 2 ha or more,
    # or within 400 m of a stocked lake, don't count for the creeks
    wb = [gpd.read_file(p_, layer="NHDWaterbody", bbox=(W, S, E, N)) for p_ in sorted([f"{NATIONAL}/NHD_H_{h}_HU4_GPKG.gpkg" for h in sorted({h for v in REGIONS.values() for h in v["hu4"]})])]
    wb = [w_[w_.ftype.isin([390, 436]) & (w_.areasqkm >= 0.02)].to_crs(CRS) for w_ in wb if len(w_)]
    lakes_ = pd.concat([w_.geometry for w_ in wb] + [trout_ev[trout_ev.kind.str.endswith("stocking") & trout_ev.lake]
                                                      .geometry.buffer(300)], ignore_index=True)
    if len(lakes_):
        trout_ev.loc[(trout_ev.kind == "iNaturalist") & (trout_ev.distance(lakes_.union_all()) < 100), "lake"] = True
    trout_ev["air_aug"] = air_at(trout_ev.geometry).round(1)
    # wild brook trout found (troutdata.py's surveys). Not CDFW's (no brook trout in the LA ranges), and not a sighting:
    # iNaturalist can't tell a wild brook trout from a stocked one
    trout_ev["wild_brook"] = (trout_ev["wild_brook"] if "wild_brook" in trout_ev else pd.Series(False, index=trout_ev.index)
                              ).fillna(False).astype(bool)
    trout_ev = troutdata.same_survey_brook(trout_ev)
    if "comid" not in trout_ev:        # the NHDPlus line a record stands for, where that is all its source says (nhdline.py)
        trout_ev["comid"] = np.nan
    for c_, v_ in (("extent", None), ("somewhere", False)):       # (a stocking record's own line: troutdata._ev)
        trout_ev[c_] = trout_ev[c_] if c_ in trout_ev else v_
    trout_ev["somewhere"] = trout_ev.somewhere.fillna(False).astype(bool)
    trout_ev = trout_ev[["kind", "water", "year", "trout", "lake", "label", "url", "air_aug", "wild_brook", "comid", "somewhere", "extent", "geometry"]]
    trout_ev.drop(columns="extent").to_crs(4326).to_file(f"{CTX}/trout_evidence.gpkg")
    print("trout evidence", trout_ev.groupby(["kind", "trout", "lake"]).size().to_dict())
    creek = trout_ev[trout_ev.trout & ~trout_ev.lake]
    hot = creek.loc[creek.air_aug.idxmax()] if creek.air_aug.notna().any() else None
    if hot is not None:
        print(f"hottest creek with a trout record: August air {hot.air_aug:.1f} C ({hot.label}); heat gate starts at "
              f"{HEAT_START} C" + (" -- WARNING: trout recorded above the gate's start, revisit HEAT_START in scoring.py"
                                    if hot.air_aug > HEAT_START else ""))

# ---- salmon, steelhead and char records, for the species filter only (spp_found; no score reads them): the sources'
# own (troutdata.salmon(): CT DEEP's samples that found Atlantic salmon), the trout records whose words name one of them
# (a CDFW survey that found Chinook beside the trout, a sample that found salmon and no trout), and GBIF's records of
# the species (05d_lakes.py's download of the family, the same records the lakes read) with a place to 500 m, not
# withheld, not a record of absence: matched as an iNaturalist sighting is (its reach within 150 m and the same creek
# within 1.5 km), a museum's or an agency's too (no water name read: the nearest reach within 300 m and the same creek
# within 1.5 km), dated troutspecies.RECORDS_SINCE or later (a specimen from before the dams says nothing of today's
# river: the McCloud's Chinook and bull trout of the 1870s), seen or collected: not a tissue or DNA sample, a fossil, a
# citation or a captive fish (the barcode project's "Apache trout" of the Kings River's golden trout water named a
# sequence, not a fish anyone saw). A record at a lake (within 100 m of an NHD lake or reservoir of 2 ha or more) is the lake's.
# Oncorhynchus nerka by its scientific name: sockeye within 1.5 km of a sockeye water, kokanee elsewhere
GBIF_SALMON = {k_ for k_, v_ in troutspecies._SCI.items() if v_ in troutspecies.ADDED or v_ == "nerka"}
def salmon_records():
    parts = [e_ for e_ in salmon_rec if len(e_)]
    if trout_ev is not None:
        named_ = trout_ev[[bool(troutspecies.named(l_) & set(troutspecies.ADDED)) for l_ in trout_ev.label]]
        if len(named_):
            parts.append(named_.assign(trout=True))
    p_ = f"{SHARED}/cache/gbif_salmonidae.csv"
    if os.path.exists(p_):
        gb = pd.read_csv(p_)
        gb = gb[gb.species.fillna("").str.lower().isin(GBIF_SALMON)
                & ~gb.status.fillna("PRESENT").isin(["ABSENT", "NOT_DETECTED"])
                & (gb.uncert.isna() | (gb.uncert <= 500))
                & (pd.to_numeric(gb.year, errors="coerce") >= troutspecies.RECORDS_SINCE)
                & ~gb.basis.fillna("").isin(["MATERIAL_SAMPLE", "MATERIAL_CITATION", "FOSSIL_SPECIMEN", "LIVING_SPECIMEN"])
                & ~gb.withheld.fillna("").str.contains("obscured|withheld|uncertainty increased", case=False)
                & gb.lat.notna() & gb.lon.notna()]
        if len(gb):
            # (a dataset that cuts its places off at 0.01 degree speaks for a square: spread.py puts it on its creek)
            la_, lo_, how_ = gbiffish.placed(gb.lat, gb.lon, gb.dataset)
            gb = gpd.GeoDataFrame(gb.assign(square=how_ == "square"), geometry=gpd.points_from_xy(lo_, la_), crs=4326).to_crs(CRS)
            gb = gb[gb.intersects(area_u)]
        if len(gb):
            near_ = (gb.distance(_sockeye_w.union_all()) <= 1500).to_numpy() if len(_sockeye_w) else np.zeros(len(gb), bool)
            sci_ = gb.species.str.lower()
            word_ = [troutspecies.NAMES[next(iter(troutspecies.named(x_, nerka="sockeye" if n_ else "kokanee")))]
                     for x_, n_ in zip(sci_, near_)]
            inat_ = gb.dataset.fillna("").str.startswith("iNaturalist")
            parts.append(gpd.GeoDataFrame(dict(
                kind=np.where(gb.square, spread.SQUARE, np.where(inat_, "iNaturalist", "GBIF record")), water="", trout=True, lake=False, url=None,
                year=pd.to_numeric(gb.year, errors="coerce").values, wild_brook=False,
                label=[f"{'iNaturalist' if i_ else d_} {int(y_) if pd.notna(y_) else ''}: {w_} ({x_})".replace(" :", ":")
                       + netfetch.asof("GBIF trout records") for i_, d_, y_, w_, x_ in zip(inat_, gb.dataset, gb.year, word_, gb.species)]),
                geometry=gb.geometry.values, crs=CRS))
    else:
        print("NOTE: no GBIF salmon records (05d_lakes.py's gbif_salmonidae.csv isn't there); salmon records from the "
              "agencies' data only")
    if not parts:
        return None
    se_ = gpd.GeoDataFrame(pd.concat([p__.assign(somewhere=finds.somewhere(p__))[["kind", "water", "year", "trout", "lake", "label", "somewhere", "geometry"]] for p__ in parts],
                                     ignore_index=True), crs=CRS)
    se_["wild_brook"] = False
    se_ = troutdata.lake_surveys(se_)
    if trout_ev is not None and len(lakes_):
        se_.loc[se_.kind.isin(["iNaturalist", "GBIF record"]) & (se_.distance(lakes_.union_all()) < 100), "lake"] = True
    se_["lake"] = se_.lake.fillna(False).astype(bool)
    return se_
salmon_ev = salmon_records()
if salmon_ev is not None:
    salmon_ev.to_crs(4326).to_file(f"{CTX}/salmon_evidence.gpkg")
    print("salmon records", salmon_ev.groupby(["kind", "lake"]).size().to_dict())

# ---- DNA tests, and surveys for a single species, that did not find it (troutdata.dna_none): for the card alone. No trout record:
# kept out of trout_evidence and salmon_evidence, so no score, filter, map point or survey count reads one
DNA_NONE = "DNA test, not found"
NOT_EXACT = "angler catch, place not exact"      # (troutdata.NOT_EXACT)
DOC_NONE = " survey, none found"    # (troutdata.DOC_NONE)
SEEN = "fish seen (document)"        # (troutdata.DOC_SEEN: a sighting, no survey of the creek)
dna_ev = troutdata.dna_none()
if len(dna_ev):
    dna_ev = dna_ev.assign(kind=DNA_NONE, trout=False, lake=False, label=list(zip(dna_ev.species, dna_ev.how)), wild_brook=False)
    dna_ev[["species", "year", "water", "agency", "how", "geometry"]].to_crs(4326).to_file(f"{CTX}/dna_not_found.gpkg")
    print("DNA tests that did not find their species (the card's words only)", dna_ev.species.value_counts().to_dict())
elif os.path.exists(f"{CTX}/dna_not_found.gpkg"):
    os.remove(f"{CTX}/dna_not_found.gpkg")

GENERIC = {"creek", "canyon", "wash", "river", "ck", "cyn"}
def norm(n):
    return " ".join(sorted(long_name(n).replace("secco", "seco").split()))

CREEK_SHARE = 0.25      # of a link's creek a designation must cover to be read on every creek piece of the link
NAME_NEAR_M = 90.0      # a designation naming the reach's own creek is read this far: 05_score.py's name vote (60 m) + 30 m
OWN_SHARE = 0.5         # of a reach's own line designated waters must lie along to be its own (attrs: trout_water_own)
PATCH_SHARE = 0.5       # of a reach's drainage a patch or catchment must hold for the reach to read its designation
PATCH_RIVER_KM2 = 25.9  # ... asked only of streams this big (10 sq mi) or bigger; a smaller creek touching a patch keeps
                        # it, the benefit of the doubt (the user, 2026-12-02: "Rivers only; keep small creeks"). Four in
                        # five of the 327 survey sites that found wild brook trout (CT DEEP, TWRA, NCWRC, GA DNR) lie on
                        # streams of 10 sq mi or less (80th percentile 8.3, 85th 14.0); every "brook trout only" river of
                        # 50 sq mi or more is far above it
def patch_own(t, gdf, key, region):
    """t (attrs' designated waters per reach) without the patch and catchment designations (broad: an area, not a
    mapped stream line) a reach only passes through. A patch's designation speaks for its own streams: a reach reads it
    where PATCH_SHARE of its drainage lies inside the polygon, on the box's D8 paths (patchshare.py). Otter Creek near
    Leicester drains 1,233 km2 (476 sq mi) where it crosses a 286 km2 EBTJV patch of "brook trout only", and read it:
    the popup, the score's brook trout sizing and the calendar called a warm valley river with browns, bass and pike a
    brook-trout-only stream (the user, 2026-12-02). A reach also keeps it where the water reaching it from outside the
    polygon is no more than the polygon holds: patch and catchment edges follow 1:100,000 catchments, not the 10 m
    divides, and a patch's own creek whose head lies a little outside them kept it so (measured on five maps: of the
    small creeks it gave up for a share alone, half on the central VT, NE CT, western NC and Smokies maps, while every
    "brook trout only" river of 50 sq mi or more lost it there as before). Where the reach has no cell inside the
    polygon (it touches it within the 30 m it reads), or the polygon runs past the box (the count there is a floor),
    its drainage must be no bigger than the polygon."""
    b = t["broad"].fillna(False).astype(bool).to_numpy()
    if not b.any():
        return t
    j_all = np.unique(t["index_right"].to_numpy()[b])
    ins = patchshare.inside_km2(region, fishw.loc[j_all, ["geometry"]], gdf[[key, "geometry"]], key)
    inside = {(k_, j_): (x_, p_) for k_, j_, x_, p_ in zip(ins[key], ins.poly, ins.inside_km2, ins.past_box)}
    full = gdf.set_index(key)["area_km2"].astype(float)       # the box's own; the whole drainage where 03b wrote it
    if os.path.exists(f"{MAP_OUT}/{region}/area_streams.csv"):
        full = pd.read_csv(f"{MAP_OUT}/{region}/area_streams.csv").set_index("sid").area_full_km2.reindex(full.index).fillna(full)
    pk = fishw.geometry.area / 1e6
    keep = np.ones(len(t), bool)
    for i_, (k_, j_) in enumerate(zip(t[key], t["index_right"])):
        if not b[i_]:
            continue
        af = full.get(k_, np.nan)
        if not af >= PATCH_RIVER_KM2:          # a creek (or no size known): keeps it
            continue
        fits = af <= pk[j_] * (1 + 1e-6)
        x_ = inside.get((k_, j_))
        keep[i_] = fits if x_ is None else (x_[0] >= PATCH_SHARE * af or af - x_[0] <= pk[j_] or (bool(x_[1]) and fits))
    return t[keep]
def creek_lines(s):
    """The creek each reach is part of for the designated trout waters it reads (attrs). 05_score.py cuts a link where
    it crosses the shore of a lake the map draws, at the outlet of a lake that passes its water on, and 200 m below a
    lake, and every creek piece of one link (link_id) reads the designated trout waters and brook trout patches on the
    whole link, as the uncut link did: measured on its own, a creek's piece between two drawn ponds fell outside the 30
    m a designation is read within (Piru Creek between two ponds below Pyramid Dam). A piece lying in a lake keeps its
    own, and a link never takes another's: a creek's last piece at a lake's mouth is a link of its own, and reads its
    own creek's designation across the lake by name (attrs, NAME_NEAR_M: Big Elk Creek's last 48 m above Palisades
    Reservoir, Canada Creek's 51 m). A designation read on the whole link counts only where it covers CREEK_SHARE of the
    link's creek (attrs):
    the last 11 m of an unnamed tributary in the Hoback box, past a pond, touch Bailey Creek's line, and on that touch
    its whole 2.6 km read as Bailey Creek's trout water. Records keep cut_lines (they go by the creek's name, so a named
    creek's pieces on both sides of a pond share them already), and so do fires and critical habitat."""
    line = cut_lines(s)
    if "link_id" not in s or "in_lake" not in s:
        return line
    lid = s.link_id.where(~s.in_lake.fillna(False).astype(bool))
    many = lid.notna() & lid.duplicated(keep=False)
    return line.where(~many, lid)

def whole_area(s):
    """The reaches' whole drainage, km2 (03b_stitch.py's area_streams.csv, the box's own where a reach isn't in it)."""
    p_ = f"{MAP_OUT}/{s.sid.iat[0].split(':')[0]}/area_streams.csv" if len(s) else ""
    a_ = s.area_km2.astype(float)
    return a_ if not os.path.exists(p_) else s.sid.map(pd.read_csv(p_).set_index("sid").area_full_km2).fillna(a_)

ARM_NEAR_M, ARM_RATIO, ARM_ALONG = 1000.0, 10.0, 0.5       # (as 05_score.py's SIDE_LOW_NEAR_M, SIDE_RATIO and SIDE_ALONG)
def stream_size(s):
    """The drainage of the stream each reach is a piece of, km2: its own (whole_area), and for a river's arm the river's: a side channel's
    (05_score.py's river_km2), or that of a reach of its name that drains ARM_RATIO times as much and lies within ARM_NEAR_M along ARM_ALONG
    of it. What a list says of the Snake River it says of 2,700 sq mi of water, on its smallest braid too."""
    a_ = whole_area(s).to_numpy(float)
    if "river_km2" in s:
        a_ = np.fmax(a_, pd.to_numeric(s.river_km2, errors="coerce").to_numpy(float))
    own_, nm_, g_ = a_.copy(), s["name"].to_numpy(object), s.geometry.values
    big_ = np.flatnonzero(pd.notna(nm_) & (own_ >= PATCH_RIVER_KM2))
    if len(big_):
        i_, j_ = shapely.STRtree(g_[big_]).query(g_, predicate="dwithin", distance=ARM_NEAR_M)
        j_ = big_[j_]
        ok_ = (nm_[i_] == nm_[j_]) & (own_[j_] >= ARM_RATIO * own_[i_])
        for k_, js_ in pd.Series(j_[ok_]).groupby(i_[ok_]):
            if g_[k_].intersection(shapely.union_all(shapely.buffer(g_[js_.to_numpy()], ARM_NEAR_M))).length >= ARM_ALONG * g_[k_].length:
                a_[k_] = own_[js_.to_numpy()].max()
    return pd.Series(a_, index=s.index)

@functools.lru_cache(maxsize=None)
def alike(n, want):
    """Whether a reach's name is a record's water: nearly the same words, or the reach's name inside the record's."""
    return difflib.SequenceMatcher(None, n, want).ratio() >= 0.85 or (
        len(c := set(n.split()) - GENERIC) >= 2 and c <= set(want.split()) - GENERIC)


def record_hits(s, ev_):
    """Which reaches each record of ev_ counts for (trout_attrs' rules), one row a reach and record: sid, kind, year,
    trout, label, brook, and e, the record's index in ev_. None where there is none."""
    s = s.reset_index(drop=True)
    named = s["name"].fillna("").map(norm)
    # a name from a state's lines alone: first as if the reach had none, then statestreams.lands()
    given, called = statestreams.given(s), named
    named = named.where(~given, "")
    def states_too(e, d, sel):
        if not given.any() or e.kind in ("iNaturalist", SEEN) or side_stream(e.water) is not None:
            return sel
        want, near = norm(e.water), given & (d <= (5000 if e.trout or (CA and e.kind != DNA_NONE) else 1500)).to_numpy()
        its = {n for n in set(called[near]) if n and statestreams.one_creek(n, want)}
        its = {want} if want in its else its
        mapped = None if sel is None else sel & named.map(lambda n: n != "" and (n == want or alike(n, want))).to_numpy()
        return statestreams.lands(s.geometry.values, d, near & called.isin(its).to_numpy(), mapped, sel)
    area = pd.to_numeric(s["area_km2"], errors="coerce") if "area_km2" in s else pd.Series(np.nan, index=s.index)
    # The lines 03b_stitch.py laid lower along NHD's named and year-round lines (05_score.py's low_channel) take records
    # as any reach does, but a record goes to the 0.25 km2 network's reaches as without them: a sighting nearer a new
    # line at the top of a creek stays with the creek's reach it went to before
    low = (pd.to_numeric(s["low_channel"], errors="coerce").fillna(0).to_numpy() > 0) if "low_channel" in s \
        else np.zeros(len(s), bool)
    def pick(e, d):
        """The reaches a record counts for, by the distances d (inf: left out); None for none."""
        if not len(d) or d.min() > 5000:
            return None
        j = d.idxmin()
        into = side_stream(e.water) if e.kind not in ("iNaturalist", SEEN) else None
        if into is not None:
            # a stream known only as another's tributary says nothing of that creek ("Unnamed Tributary 1 of Little Rock
            # Creek" had spoken for 3 miles of Little Rock Creek; 2026-12-29): the unnamed reach it lies by, or the one
            # it lies on where our map has a name for it and it drains less than the creek it flows into
            into = norm(into)
            own = set(into.split()) - GENERIC
            main = named.isin([n for n in set(named[d <= 5000]) if n and own and (alike(n, into) or own <= set(n.split()))])
            here = (d <= 300) & (named == "")
            if main.any():
                here |= (d <= 50) & (named != "") & ~main & (area < area[d[main].idxmin()])
            return (d.index == d.where(here).idxmin()) if here.any() else None
        if e.kind in ("iNaturalist", SEEN):
            if d[j] > 150:
                return None
            sel = (d <= 1500) & (named == named[j]) if named[j] else (d.index == j)
        else:   # same name, or the reach's name inside the survey's (NHD calls the East Fork "San Gabriel River")
            # A no-trout sample outside California speaks for the creek within 1.5 km of its site only: the states
            # there sample warm lower reaches of creeks whose headwaters hold trout (CDFW's surveys keep 5 km)
            # So does a DNA test that did not find its species, everywhere
            reach_m = 5000 if e.trout or (CA and e.kind != DNA_NONE) else 1500
            want, close = norm(e.water), (d <= reach_m) & (named != "")
            ok = {n: alike(n, want) for n in set(named[close])}
            if ok.get(want):
                # the creek itself is drawn here: no other creek with a name like it, but one the site lies on, away from the
                # creek of its own name (the park's "Middle Prong Little Pigeon River" site on what NHD calls the Little
                # Pigeon River; a sample of "Vinegar Run" on the map's Vineager Run)
                on = named[j] if d[j] <= 50 and d[named == want].min() > 100 and ok.get(named[j]) else want
                ok = {want: True, on: True}
            elif isinstance(e.water, str) and (near_ := {named[i] for i in d.index[(d <= 300) & (named != "")] if short_name(s["name"][i], e.water)}):
                # a creek our map names by the start of its long name, where the record lies on it: that creek's alone ("Soda Fork South
                # Santiam River" is Soda Fork, not the South Santiam River)
                ok = {max(near_, key=len): True}
            sel = close & named.map(lambda n: ok.get(n, False))
            # else the nearest reach and the same creek within 1.5 km (a place taken from the creek's own line, somewhere: the reach on that
            # line; the South Fork Horseshoe's trout, a creek past the map's edge, stood on an unnamed one 900 ft off, 2026-12-31)
            if not sel.any() and d[j] <= (finds.SITE_M if getattr(e, "somewhere", False) == 1 else 300):
                sel = (d <= 1500) & (named == named[j]) if named[j] else (d.index == j)
        return np.asarray(sel, bool)
    hits = []
    ev_ = ev_[~ev_.lake & ev_.geometry.notna()]
    # a record that names its NHDPlus line and no point: the reaches on that line, no further (nhdline.py)
    on_ = {}
    if "comid" in ev_ and ev_.comid.notna().any():
        q_ = ev_[ev_.comid.notna()]
        on_ = nhdline.reaches_on(s, whole_area(s), q_.comid, q_.water)
    for e in ev_.itertuples():
        if pd.notna(getattr(e, "comid", np.nan)):
            sel = on_[(int(e.comid), e.water if isinstance(e.water, str) else "")]
            hits += [(sid, e.Index, e.kind, e.year, e.trout, e.label, e.wild_brook) for sid in s.sid[sel]]
            continue
        # (the reaches within 5 km alone are measured: no record counts for one further off)
        at_ = s.sindex.query(e.geometry, predicate="dwithin", distance=5001) if not e.geometry.is_empty else []
        if not len(at_):
            continue
        d = pd.Series(np.inf, index=s.index)
        d.iloc[at_] = s.geometry.iloc[at_].distance(e.geometry).to_numpy()
        sel = pick(e, d.where(~low, np.inf)) if low.any() else pick(e, d)
        if low.any():
            sl = pick(e, d)
            if sl is not None:
                sel = (sl & low) if sel is None else (sel | (sl & low))
        sel = states_too(e, d, sel)
        if sel is None:
            continue
        hits += [(sid, e.Index, e.kind, e.year, e.trout, e.label, e.wild_brook) for sid in s.sid[sel]]
    if not hits:
        return None
    h = pd.DataFrame(hits, columns=["sid", "e", "kind", "year", "trout", "label", "brook"])
    line = pd.DataFrame({"sid": s.sid.values, "line": cut_lines(s).values})   # a cut line's pieces: the whole line's
    h = h.merge(line, on="sid")
    # ... but on a line cut where a named NHD line ends (05_score.py's name_cut), whose pieces can carry two creeks'
    # names, a record found for a named piece goes on only to the pieces of its name, or unnamed: the river's stocking
    # list that the lower piece of Webb Creek (Smokies) reads by the river's name stayed off Webb Creek's own piece
    # above (fish 70 -> 84 had it spread; 2026-11-26). One found for unnamed pieces alone (the nearest reach, a
    # sighting) goes on to every piece, as on the uncut reach: an iNaturalist sighting by Double Gourd Branch's
    # unnamed lower piece is Double Gourd Branch's.
    nm_ = pd.Series(s["name"].to_numpy(object), index=s.sid.values)
    by_ = h.assign(n_=h.sid.map(nm_)).groupby(["line", "e"]).n_.agg(lambda v: {x for x in v if isinstance(x, str)})
    h = h.drop(columns="sid").drop_duplicates(["line", "e"]).merge(line, on="line")
    if "name_cut" in s and s["name_cut"].fillna(False).astype(bool).any():
        nc_ = pd.Series(s["name_cut"].fillna(False).astype(bool).to_numpy(), index=s.sid.values)
        tn_ = h.sid.map(nm_)
        ok_ = (~h.sid.map(nc_).fillna(False).astype(bool).to_numpy() | tn_.isna().to_numpy()
               | np.array([not by_.get((l_, e_)) or t_ in by_[(l_, e_)] for t_, l_, e_ in zip(tn_, h.line, h.e)], dtype=bool))
        h = h[ok_]
    return h.drop(columns=["line"])

def kept_finds(s):
    """The samples and records stored for the species line (fish_ev) that name a trout, wild or stocked, within a record's reach of the
    pieces s, as record_hits reads them: a creek with one has a record of trout, though its card names none (finds.alone). Not those
    that say their place to half a mile only (GBIF's coarse points and squares, a catch by town)."""
    f = fish_ev
    if f is None or not len(f) or not len(s):
        return gpd.GeoDataFrame(dict(kind=[]), geometry=[], crs=CRS)
    f = f[f.geometry.notna() & ~f.geometry.is_empty & ~f.kind.isin([NOT_EXACT, spread.SQUARE, "GBIF record (coarse)"])]
    f = f.iloc[np.unique(s.sindex.query(f.geometry, predicate="dwithin", distance=5000)[0])]
    f = f[np.array([troutdata.names_trout(x) and not troutdata.lake_name(w) for x, w in zip(f.species, f.water)], bool)]
    return gpd.GeoDataFrame(dict(kind=[SEEN if str(k).startswith("iNaturalist") else k for k in f.kind], water=f.water.values, year=f.year.values, trout=True, lake=False,
                                 label=f.kind.values, wild_brook=False, comid=np.nan, somewhere=finds.somewhere(f)), geometry=f.geometry.values, crs=f.crs)


def state_of(s):
    """{sid: the state (two letters) its middle lies in}."""
    if not len(s):
        return {}
    g = gpd.GeoDataFrame(dict(sid=s.sid.values), geometry=s.geometry.interpolate(0.5, normalized=True).values, crs=s.crs)
    j = gpd.sjoin_nearest(g.to_crs(derive.EQUAL_AREA), derive._state_outlines())
    return dict(zip(j.sid, j.STUSPS))


STOCKED_KIND = r"(?i)stocking"
def stock_hits(s, ev_):
    """Which reaches the stocking records mark (stocked.marked, the stocked score's own test: a record with a line marks the
    reaches on it, one with a site or a creek's name alone is somewhere on that creek), one row a reach and record as
    record_hits', with where and share. Until 2026-12-29 each went to every reach of its creek's name within 5 km."""
    q = ev_[ev_.kind.str.contains(STOCKED_KIND) & ~ev_.lake & ev_.geometry.notna()]
    if not len(q):
        return None
    ext = list(q["extent"]) if "extent" in q else [None] * len(q)
    has = [g_ is not None and not isinstance(g_, float) and not g_.is_empty for g_ in ext]
    rec = gpd.GeoDataFrame(dict(Name=q.water.fillna("").astype(str), year=q.year, e=q.index,
                                somewhere=q["somewhere"].fillna(False).astype(bool) if "somewhere" in q else False,
                                on=[f"line {id(g_)}" if h_ else i_ for g_, h_, i_ in zip(ext, has, q.index)], label=q.label),
                           geometry=[(g_ if "Polygon" in g_.geom_type else g_.buffer(25)) if h_ else p_ for g_, h_, p_ in zip(ext, has, q.geometry)], crs=CRS)
    rec = rec.drop_duplicates(["on", "label", "year"])       # (a line's record stands at several points along it)
    m = stocked.marked(s, rec, same_water, norm, CRS)
    if not len(m):
        return None
    r = ev_.loc[rec.e.reindex(m.k).to_numpy()]
    return pd.DataFrame(dict(sid=s.sid.to_numpy()[m.i.to_numpy()], e=r.index, kind=r.kind.to_numpy(), year=r.year.to_numpy(), trout=r.trout.to_numpy(bool),
                             label=r.label.to_numpy(), brook=r.wild_brook.to_numpy(bool), where=m["where"].to_numpy(), share=m.share.to_numpy()))

def trout_attrs(s, ev_=None):
    """Per reach: latest year trout were found (a survey or an iNaturalist sighting; trout_stocked, the latest year a
    stocking list names the creek, apart: 2026-12-02), latest CDFW survey year that
    found none, latest year a survey found wild brook trout (brook_found), latest year a survey found trout
    (trout_survey), and a summary. Surveys and stocking count
    for the creek of the same name within 5 km of the point
    (else the nearest reach within 300 m and the same creek within 1.5 km); a sighting for its reach (within 150 m)
    and the same creek within 1.5 km.
    Lakes are left out: their trout are stocked. Stocking records mark the reaches stock_hits says; stocked_where: whether the
    latest one lies along the reach ("here"), along part of it ("part") or is only somewhere on its creek ("creek")."""
    out = pd.DataFrame({"sid": s.sid.values})
    ev_ = trout_ev if ev_ is None else ev_       # salmon_ev: the salmon records, read the same way (species only)
    if ev_ is None:
        return out
    st_ = ev_.kind.str.contains(STOCKED_KIND) if len(ev_) else pd.Series(False, index=ev_.index)
    h = [x for x in (record_hits(s, ev_[~st_]), stock_hits(s, ev_[st_])) if x is not None]
    if not h:
        return out
    h = pd.concat(h, ignore_index=True)
    if "where" not in h:
        h["where"], h["share"] = None, np.nan
    if ev_ is trout_ev:
        trout_attrs.hits = [*getattr(trout_attrs, "hits", []), h[["sid", "e"]]]      # (for finds.left_out, below)
    all_ = h
    # a find carried along the creek does not speak past a survey of the same year or later that found none (finds.py)
    none = ~h.trout & h.kind.str.endswith(("survey", DOC_NONE))
    past = finds.answered(s, h, ev_, none, h.trout & ~h.kind.str.contains("stocking") & ~h.kind.isin([NOT_EXACT, troutdata.ON_CREEK]))
    dna = h.trout & h.kind.isin(troutdata.DNA_KINDS)
    since = h[none].groupby("sid").year.max()
    if ev_ is trout_ev and dna.any() and len(dna_ev):       # (the counts by eye that saw no trout are kept with the DNA tests)
        eye = record_hits(s, dna_ev[dna_ev.species.eq("trout") & dna_ev.how.ne("DNA test")])
        since = since if eye is None else pd.concat([since, eye.groupby("sid").year.max()]).groupby(level=0).max()
    doubt = dna & (past | (h.sid.map(since) >= h.year))
    if ev_ is trout_ev and dna.any():
        doubt |= finds.adrift(s, h, ev_, dna, dict(zip(s.sid, whole_area(s))))
    h = h[~past | dna]
    pos, neg = h[h.trout], h[none[h.index]]
    # the wild score's trout found: wild evidence only (a survey, a sighting), not a stocking list (the user,
    # 2026-12-02: "Stocked score only": stocking counts for the stocked score and the species list, not the wild
    # score, which takes stocked water for trout water no more). Stocking stays in trout_ev, spp_found and stock_*
    # Nor a catch known by its water and town alone (NOT_EXACT) or a survey known by its creek alone (ON_CREEK), nor DNA where a survey that catches or counts fish found
    # none on the same water that year or later: both stand on the card (2026-12-29; Piru Creek 2018: rainbow trout DNA in
    # the water, no fish in the same study's nets: fish 11 -> 87), nor DNA in a stream over
    # 20 sq mi (finds.adrift)
    wild_ = pos[~pos.kind.str.contains("stocking", case=False) & ~pos.kind.isin([NOT_EXACT, troutdata.ON_CREEK]) & ~doubt[pos.index]]
    out["trout_found"] = out.sid.map(wild_.groupby("sid").year.max())
    fed_ = pos[pos.kind.str.contains(STOCKED_KIND)]
    out["trout_stocked"] = out.sid.map(fed_.groupby("sid").year.max())
    if len(fed_):
        w_ = fed_.assign(r_=fed_["where"].map(stocked.WHERE_RANK)).sort_values(["year", "r_"], ascending=[False, True]).drop_duplicates("sid")
        out["stocked_where"] = out.sid.map(w_.set_index("sid")["where"])
        # (the latest year of a list or a report: a stocked fish caught in a survey says nothing of when stocking ended)
        out["stocked_listed"] = out.sid.map(fed_[~fed_.kind.str.startswith("stocking (fish")].groupby("sid").year.max())
    # (a document's survey with no trout is told on the card and counts only where no trout are on record at all, none_alone below:
    # troutdata.DOC_NONE; trout_none: the latest year of any survey with none)
    out["trout_absent"] = out.sid.map(neg[~neg.kind.str.endswith(DOC_NONE)].groupby("sid").year.max())
    out["trout_none"] = out.sid.map(neg.groupby("sid").year.max())
    if ev_ is trout_ev:
        # (the latest year a survey that took every fish found none, on a creek with no record of trout at all, and the state it is in:
        # what scoring.none_factor marks down; the user, 2026-12-29)
        ny = finds.alone(s, h, none[h.index], [(all_, ev_)])
        if ny:
            # (a creek stocked on another stretch has trout on record: by its name, as a find, wherever its line marks it)
            near, fed_ = kept_finds(s[s.sid.isin(ny)]), record_hits(s, ev_[st_])
            ny = finds.alone(s, h, none[h.index], [(all_, ev_), *([(record_hits(s, near), near)] if len(near) else [])], () if fed_ is None else fed_.sid)
        out["none_alone"] = out.sid.map(ny)
        out["none_state"] = out.sid.map(state_of(s[s.sid.isin(ny)]))
    # (on a river, only where the survey counted the trout, or found no other: "brook trout, brown trout, cutthroat trout" is what lives in
    # the Snake River, not half of it; nor USGS's compilation, a table of brook trout alone: it had 31 of the Jackson River, 812 sq mi, where
    # every survey of all the trout, 2008 to 2025, names rainbow and brown)
    if h.brook.any():
        river_ = h.sid.map(pd.Series(stream_size(s).to_numpy(), index=s.sid.to_numpy())).ge(BROOK_RIVER_KM2)
        no_share_ = h.kind.eq(troutdata.BKT_KIND) | h.label.map(lambda x_: troutdata.brook_share(x_) is None and brookpatches.names_trout(x_)[2]).astype(bool)
        h.loc[h.brook & river_ & no_share_, "brook"] = False
    out["brook_found"] = out.sid.map(h[h.brook].groupby("sid").year.max())
    # the latest year a survey (an agency's sampling, not a stocking list or an iNaturalist sighting) found trout: what
    # scoring.py's warm-water gate takes as proof of trout in water its temperature estimate reads warm (2026-11-25)
    out["trout_survey"] = out.sid.map(pos[pos.kind.str.endswith("survey")].groupby("sid").year.max())
    def summary(g):
        recs = g[g.kind != "iNaturalist"].sort_values("year", ascending=False, kind="stable")
        say = [stocked.where_words(w_, sh_) if isinstance(w_, str) else "" for w_, sh_ in zip(recs["where"], recs.share)]
        recs = recs.assign(label=[l_ + (f"; {x_}" if x_ and "somewhere on" not in str(l_) else "") for l_, x_ in zip(recs.label, say)])
        parts = finds.told(recs, recs.kind.eq(troutdata.ON_CREEK))
        # the find the score takes, where newer lines hide it (the White River's 2018 survey behind two stocking lists and a
        # catch: raised, and no record named; 2026-12-29)
        own_ = recs[recs.index.isin(wild_.index)]
        if len(own_) and own_.year.max() == wild_.year.reindex(g.index).max() and not own_[own_.year.eq(own_.year.max())].label.isin(parts).any():
            parts.append(own_.label.iat[0])
        if recs.brook.any() and recs[recs.brook].label.iat[0] not in parts:   # the brook trout find scoring.py sizes on
            parts.append(recs[recs.brook].label.iat[0])
        nat_ = g[g.kind == "iNaturalist"]
        if len(nat_):
            parts.append(f"iNaturalist: {len(nat_)} trout sighting{'s' if len(nat_) > 1 else ''} on this creek nearby, "
                         f"latest {nat_.year.max():.0f}")
        return " · ".join(parts)
    out["trout_ev"] = out.sid.map({k: summary(g) for k, g in h.groupby("sid")})
    # the species the records that found trout name (troutspecies.py; a survey's wild brook trout find names brook
    # trout), each with the latest year a record named it: "brook 2018, brown 2024" (06_map.py: the pages' "sp")
    sp_ = pos.assign(sp=[sorted(troutspecies.named(l_, with_kinds=True) | ({"brook"} if b_ else set()))
                         for l_, b_ in zip(pos.label, pos.brook)])
    sp_ = sp_.explode("sp").dropna(subset=["sp"])
    found = {}
    for (k_, x_), y_ in sp_.groupby(["sid", "sp"]).year.max().items():
        found.setdefault(k_, {})[x_] = y_
    out["spp_found"] = out.sid.map({k_: ", ".join(x_ + (f" {int(v[x_])}" if pd.notna(v[x_]) else "")
                                                  for x_ in troutspecies.ordered(v)) for k_, v in found.items()})
    return out

def merge_spp(a, b):
    """Two spp_found values ("brook 2018, chinook") as one, each species with the later of its years."""
    d = {}
    for v in (a, b):
        for m in re.finditer(r"([a-z]+)(?: (\d{4}))?", v if isinstance(v, str) else ""):
            x, y = m.group(1), (int(m.group(2)) if m.group(2) else None)
            d[x] = (max(d[x] or 0, y or 0) or None) if x in d else y
    return ", ".join(x + (f" {d[x]}" if d[x] else "") for x in troutspecies.ordered(d)) or None

def salmon_attrs(s):
    """Per reach: the salmon, steelhead and char its salmon records name (spp_salmon, as spp_found), read as the trout
    records are (trout_attrs on salmon_ev); merged into spp_found below, nothing else."""
    if salmon_ev is None:
        return pd.DataFrame({"sid": s.sid.values, "spp_salmon": None})
    a = trout_attrs(s, salmon_ev[salmon_ev.kind.ne(spread.SQUARE)])
    if "spp_found" not in a:
        return pd.DataFrame({"sid": s.sid.values, "spp_salmon": None})
    keep = set(troutspecies.ADDED) | set(troutspecies.KINDS)
    return pd.DataFrame({"sid": a.sid.values, "spp_salmon": [merge_spp(None, ", ".join(
        x for x in v.split(", ") if x.split(" ")[0] in keep)) if isinstance(v, str) else None for v in a.spp_found]})

def dna_attrs(s, spp_found):
    """Per reach: the card's words for the DNA tests on its creek that did not find their species (dna_none;
    troutdata.dna_words), read by the creek's name within 1.5 km of the sample, else at the nearest reach, as a survey
    that found no trout is outside California. No score reads it. spp_found: the reaches' species (s' order)."""
    h = record_hits(s, dna_ev) if len(dna_ev) else None
    if h is None:
        return pd.Series(None, index=s.sid.values, dtype=object)
    spp = dict(zip(s.sid, spp_found))
    return pd.Series({k: troutdata.dna_words([(l_[0], y_, l_[1]) for l_, y_ in zip(g.label, g.year)], spp.get(k)) for k, g in h.groupby("sid")}
                     ).reindex(s.sid.values)

def stock_attrs(s):
    """Per reach: the stocking it has, for the stocked-trout score (stocked.attrs; not the fish score's)."""
    return stocked.attrs(s, stock_w, same_water, norm, CRS)

# ---- USFS tree canopy cover (NLCD TCC), latest year, 30 m ----
TCC = "https://imagery.geoplatform.gov/iipp/rest/services/Vegetation/USFS_EDW_NLCD_TCC_CONUS/ImageServer"
def canopy_tif(r, tile=1500):
    """The region's canopy cover raster (% , 255 = no data), downloaded in tiles and cached for 90 days."""
    p_ = f"{raw_dir(r)}/canopy_tcc.tif"
    if os.path.exists(p_) and time.time() - os.path.getmtime(p_) < 90 * 86400:
        return p_
    def fetch():     # (an older raster stays when the download fails: netfetch.keep_old)
        t1 = netfetch.fetch("GET", TCC, params={"f": "json"}, headers=UA, timeout=120).json()["timeInfo"]["timeExtent"][1]
        x0, y0, x1, y1 = REGIONS[r]["bbox"]
        w_, h_ = int(np.ceil((x1 - x0) / 30)), int(np.ceil((y1 - y0) / 30))
        arr = np.full((h_, w_), 255, np.uint8)
        for ty in range(0, h_, tile):
            for tx in range(0, w_, tile):
                w, h = min(tile, w_ - tx), min(tile, h_ - ty)
                bb = (x0 + tx * 30, y1 - (ty + h) * 30, x0 + (tx + w) * 30, y1 - ty * 30)
                for attempt in range(4):
                    try:
                        rr = netfetch.get(f"{TCC}/exportImage", headers=UA, timeout=300, params=dict(
                            bbox=",".join(map(str, bb)), bboxSR=EPSG, imageSR=EPSG, size=f"{w},{h}", format="tiff",
                            pixelType="U8", interpolation="RSP_NearestNeighbor", time=t1, f="image"))
                        with rasterio.MemoryFile(rr.content) as mf, mf.open() as src:
                            a = src.read(1)
                        break
                    except Exception:
                        if attempt < 3:
                            netfetch.wait(15 * (attempt + 1), TCC)
                else:
                    raise netfetch.FetchError("canopy cover download failed")
                arr[ty:ty + min(h, a.shape[0]), tx:tx + min(w, a.shape[1])] = a[:h, :w]
        with rasterio.open(p_ + ".tmp", "w", driver="GTiff", height=h_, width=w_, count=1, dtype="uint8", crs=CRS,
                           transform=from_origin(x0, y1, 30, 30), nodata=255, compress="deflate") as dst:
            dst.write(arr, 1)
        os.replace(p_ + ".tmp", p_)
    netfetch.keep_old(p_, fetch, f"tree canopy cover ({r})")
    return p_

def canopy_pct(gdf, r):
    """Mean canopy cover within ~45 m of the channel: 3 x 3 cell means at points every 30 m along each reach."""
    with rasterio.open(canopy_tif(r)) as src:
        a, T = src.read(1).astype("float32"), src.transform
    ok = a <= 100
    a[~ok] = 0
    num, den = uniform_filter(a, 3), uniform_filter(ok.astype("float32"), 3)
    m = np.where(den > 0.3, num / np.maximum(den, 1e-6), np.nan)
    pts, owner = [], []
    for i, ln in enumerate(gdf.geometry.values):
        n = max(2, int(ln.length // 30) + 1)
        pts.append(shapely.line_interpolate_point(ln, np.linspace(0, ln.length, n)))
        owner.append(np.full(n, i))
    pts, owner = np.concatenate(pts), np.concatenate(owner)
    cols, rows = ~T * (shapely.get_x(pts), shapely.get_y(pts))
    rows, cols = np.floor(rows).astype(int), np.floor(cols).astype(int)
    inside = (rows >= 0) & (rows < m.shape[0]) & (cols >= 0) & (cols < m.shape[1])
    v = np.full(len(pts), np.nan)
    v[inside] = m[rows[inside], cols[inside]]
    return pd.Series(v).groupby(owner).mean().reindex(range(len(gdf))).round(0).values

# ---- USGS gauges: latest discharge vs daily percentiles for today ----
# From the USGS Water Data APIs (api.waterdata.usgs.gov), which replace WaterServices (shut down on 2027-02-22): the
# latest discharge from the OGC API, the percentiles for today's date from the Statistics API (beta). It allows a set
# number of requests an hour (1,000 without a key, shared with the connection); a free key from
# https://api.waterdata.usgs.gov/signup/ (USGS_API_KEY, or the private file ~/.config/usgs/api_key) gets 1,000 an hour
# of its own, and netfetch.usgs_key sends it only to this API.
WDAPI = "https://api.waterdata.usgs.gov"
def get(url, tries=4, **params):
    """GET with retries: the USGS and CDEC servers drop connections now and then. A server over its request limit
    (HTTP 429) is waited out as long as it asks, twice at most. None when the server answers with errors only;
    netfetch.NetworkDown when it doesn't answer at all (then the gauges are their last good snapshot)."""
    hdr, waits = {**UA, **netfetch.usgs_key(url)}, 0
    for attempt in range(tries):
        try:
            r = netfetch.get(url, headers=hdr, timeout=300, params=params)
            if r.ok:
                return r
            if r.status_code == 429 and waits < 2:
                s = r.headers.get("Retry-After", "")
                s = int(s) if s.isdigit() else 600
                netfetch.rate_wait(s + 5, url)     # (or the last good copy, when the wait is long)
                waits += 1
                continue
        except requests.RequestException:
            pass
        netfetch.wait(10 * (attempt + 1) if attempt < tries - 1 else 0, url)
    return None
def chunks(xs, n):
    """Site ids go in the URL, and long URLs are refused (83 ids in one statistics request got a 403)."""
    return [xs[i:i + n] for i in range(0, len(xs), n)]
def answer(r, what):
    if r is None:
        raise netfetch.FetchError(f"no answer from USGS for {what}")
    return r.json()
# Latest discharge of each gauge in the box that reported in the last 183 days: the API also keeps long-retired gauges
# with their last reading (WaterServices' siteStatus=active left those out). Times come in UTC and are kept so
# ("2026-11-25T07:00:00Z"); the map step shows them on the area's own clock (06_map.py). Until 2026-11-26 they were
# written as Pacific clock time on every map, with no zone.
def latest(lc):
    rows = []
    for ft in lc["features"]:
        pr, (lon, lat) = ft["properties"], ft["geometry"]["coordinates"][:2]
        rows.append(dict(site=pr["monitoring_location_id"].removeprefix("USGS-"), name="",
                         cfs=pd.to_numeric(pr["value"], errors="coerce"),
                         time=pd.Timestamp(pr["time"]).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
                         lon=lon, lat=lat))
    g = gpd.GeoDataFrame(rows, geometry=gpd.points_from_xy([r["lon"] for r in rows], [r["lat"] for r in rows]), crs=4326)
    g = g[g.to_crs(CRS).intersects(area_u)].sort_values("site").drop_duplicates("site")
    # a reading with no value is a gauge iced over or between seasons (USGS answers with the time and a blank value):
    # it stays on the map as "no reading now", its popup reads it live (Dec 17: 8 of jackson's 18 gauges in winter)
    return g[(g.cfs >= 0) | g.cfs.isna()]
def named(g, names):    # (the latest values don't carry the station name)
    g = g.assign(name=g.site.map(names).fillna("").str.title())
    # diversions, flumes, spillways and tunnels measure plumbing, not the creek
    return g[~g.name.str.contains(r"\b(?:Div|Diversion|Spill|Spillway|Forebay|Flume|Tunnel|Supp)\b", case=False)]
today = dt.date.today()
missed = []      # statistics requests the server refused (their gauges show "no history")
def day_stats(sites):
    """Percentiles of the daily mean flow on today's month/day over each gauge's approved record, 20 gauges a request.
    Where the flow on this date was 0 in every year the API gives "nan" percentiles, so the maximum comes too: a
    maximum of 0 makes them all 0."""
    st, md = {}, f"{today:%m-%d}"
    for ids in chunks(["USGS-" + s for s in sites], 20):
        tok = None
        while True:
            r = get(f"{WDAPI}/statistics/v0/observationNormals", tries=3, monitoring_location_id=ids,
                    parameter_code="00060", normal_type="DOY", start_date=md, end_date=md,
                    computation_type=["percentile", "maximum"], page_size=1000, next_token=tok)
            if r is None:
                print("USGS statistics request failed for", ", ".join(ids))
                missed.extend(ids)
                break
            js = r.json()
            for ft in js.get("features", []):
                site = ft["properties"]["monitoring_location_id"].removeprefix("USGS-")
                for d_ in ft["properties"].get("data", []):
                    v = {x.get("computation"): x for x in d_.get("values", []) if x.get("time_of_year") == md}
                    if "percentile" not in v:
                        continue
                    s_ = dict(zip(("p" + q for q in v["percentile"]["percentiles"]),
                                  pd.to_numeric(v["percentile"]["values"], errors="coerce")))
                    if pd.to_numeric(v.get("maximum", {}).get("value"), errors="coerce") == 0:
                        s_ = dict.fromkeys(s_, 0.0)
                    s_["years"] = v["percentile"].get("sample_count") or 0
                    if s_["years"] > st.get(site, {}).get("years", -1):   # several discharge records: the longest
                        st[site] = s_
            tok = js.get("next")
            if not tok:
                break
    return st
def snapshot():
    """The latest discharge, the station names and today's percentiles: one snapshot, kept as the last good copy
    unless a statistics request was refused (used then, but not kept)."""
    lc = answer(get(f"{WDAPI}/ogcapi/v1/collections/latest-continuous/items", f="json",
                    bbox=f"{W:.4f},{S:.4f},{E:.4f},{N:.4f}", parameter_code="00060", time="P183D",
                    properties="monitoring_location_id,time,value", limit=10000), "the latest discharge")
    g, names = latest(lc), {}
    for ids in chunks(list("USGS-" + g.site), 40):
        ml = answer(get(f"{WDAPI}/ogcapi/v1/collections/monitoring-locations/items", f="json", id=",".join(ids),
                        properties="monitoring_location_name", skipGeometry="true", limit=1000), "station names")
        names.update({ft["id"].removeprefix("USGS-"): ft["properties"]["monitoring_location_name"] for ft in ml["features"]})
    snap = dict(lc=lc, names=names, st=day_stats(list(named(g, names).site)))
    return netfetch.Partial(snap, f"no percentiles for {len(missed)} gauges") if missed else snap
snap = netfetch.last_good(f"usgs-gauges-{netfetch.key(W, S, E, N)}", snapshot, "USGS gauges")
gauges, st = named(latest(snap["lc"]), snap["names"]), snap["st"]
for p in ("p10", "p25", "p50", "p75", "p90"):
    gauges[p] = [st.get(x, {}).get(p, np.nan) for x in gauges.site]
gauges["years"] = [st.get(x, {}).get("years") for x in gauges.site]
def rel(r):
    """Today's flow against the daily percentiles for this date (missing high percentiles are skipped)."""
    if pd.isna(r.cfs):
        return "no reading now"
    if pd.isna(r.get("p50")):
        return "no history"
    if r.cfs <= 0:
        return "dry" if r.p50 > 0 else "dry (normal for date)"
    if r.p50 == 0:
        return "flowing (usually dry on this date)"
    for p, lab in (("p10", "much below normal"), ("p25", "below normal"), ("p75", "normal"), ("p90", "above normal")):
        if pd.notna(r.get(p)) and r.cfs < r[p]:
            return lab
    return "much above normal" if pd.notna(r.get("p90")) else "above normal"
gauges["status"] = gauges.apply(rel, axis=1)
gauges["pct_of_median"] = np.where(gauges.get("p50", 0) > 0, (100 * gauges.cfs / gauges.get("p50", np.nan)).round(0), np.nan)
gauges["url"] = "https://waterdata.usgs.gov/monitoring-location/" + gauges.site
# Other operators' stations (opgauges.py, 2026-12-10): CDEC's (California), the Corps' dam releases (CWMS) and the
# Weather Service's river gauges that aren't USGS gauges (NWPS), with their newest readings. They replace the hand list
# of CDEC's two Piru Creek stations (above Pyramid Lake, and Pyramid Dam's release, which CDEC reports as outflow).
# None has the USGS percentile history: "no history".
import opgauges
try:
    og = opgauges.latest(area_u, list(gauges.to_crs(4326).geometry))
except Exception as e_:                 # noqa: BLE001 (a source none of whose copies serve leaves its rows out)
    print("other operators' gauges: none (", str(e_)[:160], ")")
    og = None
if og is not None and len(og):
    gauges = gpd.GeoDataFrame(pd.concat([gauges, og.to_crs(gauges.crs)], ignore_index=True), crs=gauges.crs)
    print("other operators' gauges:", og.site.str.split().str[0].value_counts().to_dict())
# " (as of Nov 23)" where the snapshot is a saved copy (netfetch.py), "" where it is live: the map's gauge layer says
# so instead of "live" (06_map.py, 2026-11-24)
_ASOF = {"CDEC": ("CDEC gauges",), "USACE": ("USACE CWMS readings",), "NWS": ("NWS river gauges",)}
gauges["asof"] = [netfetch.asof(*_ASOF.get(str(s_).split()[0], ("USGS gauges",))) for s_ in gauges.site]
gauges.to_file(f"{CTX}/gauges.gpkg")
print("gauges", len(gauges), gauges.status.value_counts().to_dict())

# ---- per-reach / per-drop attributes ----
def public_beds(gdf, mid):
    """{sid: the popup's line} for the reaches on a state's list of navigable waters (nav and nav_limits above): the
    reach's midpoint within NAV_M of a listed line or parcel, and the reach of that stream (same_water) or unnamed
    (a side channel); below a Georgia upper limit, the reaches of that river whose drainage is at least the one at
    the limit's nearest reach of it."""
    res = {}
    names = gdf.set_index("sid")["name"] if "name" in gdf else pd.Series(dtype=object)
    given = set(gdf.sid[statestreams.given(gdf)])       # (a state's name for a reach takes no rule off it)
    if len(nav):
        j = gpd.sjoin(mid, nav.assign(geometry=nav.buffer(NAV_M))[["nav_name", "nav_text", "geometry"]])
        for sid_, nm, tx in zip(j.sid, j.nav_name, j.nav_text):
            own = names.get(sid_)
            if sid_ not in res and (not isinstance(own, str) or sid_ in given or not isinstance(nm, str) or same_water(own, nm)):
                res[sid_] = tx
    if len(nav_limits) and len(names):
        area_ = gdf.set_index("sid")["area_km2"].astype(float)
        for river, rm, pt in zip(nav_limits.River, nav_limits.RiverMiles, nav_limits.geometry):
            same = [s_ for s_, n_ in names.items() if same_water(n_, river)]
            if not same:
                continue
            m_ = mid.set_index("sid").geometry.reindex(same)
            near = m_.distance(pt)
            if near.min() > 1000:       # the river's reaches pass the point within 1 km, or the point is off the map
                continue
            floor = area_[near.idxmin()]
            for s_ in same:
                if area_[s_] >= 0.98 * floor and s_ not in res:
                    res[s_] = (f"Navigable river: below Georgia's upper limit of navigability on the {river} (river mile "
                               f"{rm}, Georgia DNR)" + netfetch.asof("Georgia upper limits of navigability"))
    return res


def water_rules(gdf, mid):
    """{sid: the popup's line} for the reaches under a fishing closure or restriction (wrules above): a line's within
    NAV_M of the reach's midpoint and of the same stream (or either unnamed); an area's around it."""
    res = {}
    if not len(wrules):
        return res
    names = gdf.set_index("sid")["name"] if "name" in gdf else pd.Series(dtype=object)
    given = set(gdf.sid[statestreams.given(gdf)])       # (a state's name for a reach takes no rule off it)
    poly = wrules.geom_type.isin(["Polygon", "MultiPolygon"]).values
    w_ = wrules.assign(geometry=np.where(poly, wrules.geometry.values, wrules.buffer(NAV_M).values))
    j = gpd.sjoin(mid, w_[["wr_name", "wr_text", "geometry"]])
    for sid_, nm, tx in zip(j.sid, j.wr_name, j.wr_text):
        own = names.get(sid_)
        if not isinstance(own, str) or sid_ in given or not isinstance(nm, str) or same_water(own, nm):
            res[sid_] = tx if sid_ not in res or tx in res[sid_] else res[sid_] + " · " + tx
    return res


def attrs(gdf, key, buf, region=None):
    g = buffers(gdf, key, buf)
    out = pd.DataFrame({key: gdf[key]})
    burn_attrs(out, g, key)
    mid = gdf[[key]].assign(geometry=gdf.geometry.representative_point())
    mid = gpd.GeoDataFrame(mid, crs=CRS)
    out["wilderness"] = out[key].map(gpd.sjoin(mid, wild[["wilderness", "geometry"]]).groupby(key).wilderness.first())
    out["non_fs_land"] = out[key].map(gpd.sjoin(mid, nonfs[["ownerclassification", "geometry"]])
                                      .groupby(key).ownerclassification.first())
    if len(public_fee):     # a state's wildlife management area, the Parkway's land: public, not an inholding
        out.loc[out[key].isin(gpd.sjoin(mid, public_fee)[key]), "non_fs_land"] = None
    if len(cpad):
        cj = gpd.sjoin(mid, cpad[["ACCESS_TYP", "UNIT_NAME", "geometry"]]).groupby(key).first()
        # "No Public Access: <unit>"; the status alone where the map prints no name (landnames.py), with a saved
        # copy's "(as of ...)" after it
        unit = cj.UNIT_NAME.fillna("").astype(str)
        text = cj.ACCESS_TYP + unit.map(lambda u: " " + u if u.startswith("(as of") else ": " + u if u else "")
        out["cpad_access"] = out[key].map(text)
    if key == "sid":
        out["public_bed"] = out[key].map(public_beds(gdf, mid))
        out["fishing_rule"] = out[key].map(water_rules(gdf, mid))    # (not water_rule: scoring.py's, see attach())
    h = gpd.sjoin(g, habitat[["species", "geometry"]], predicate="intersects")
    out["crit_habitat"] = out[key].map(h.groupby(key).species.agg(lambda s: ", ".join(sorted(set(s)))))
    gt = g              # the designated trout waters: every creek piece of a link reads them on the whole link (creek_lines)
    if key == "sid":
        cl = creek_lines(gdf)
        many = cl.duplicated(keep=False).to_numpy()
        if many.any():
            gt = g.copy()
            whole = g[many].assign(_line=cl[many].values).dissolve("_line").geometry
            gt.loc[many, "geometry"] = whole.reindex(cl[many].values).values
    # (fishw: the trout waters and the salmon waters (_sal), which only spp_water below reads)
    t = gpd.sjoin(gt, fishw[["Name", "Designation", "broad", "wild_brook", "_sal", "edition", "geometry"]], predicate="intersects")
    t["label"] = (t.Designation + ": " + t.Name).str.replace(r": $", "", regex=True)
    # one label per reach: a mapped stream's designation before a catchment-wide one, then the reach's own stream's by
    # name (same_water), then the one that covers most of the reach. Only which label shows, here and in brook_water
    # below: a reach keeps every water its buffer touches, so the score is the same. At a confluence the neighbouring
    # stream's line clips the reach too, and a river's own line can come in short segments that each cover less of it
    # than a tributary's or a misnamed one's (the Little River in the Smokies showed Brier Branch): 881 popups on the
    # 12 maps named another stream (2026-11-22)
    t["cover"] = shapely.area(shapely.intersection(t.geometry.values, fishw.geometry.reindex(t.index_right).values))
    if gt is not g:     # read on the whole link: only a designation covering CREEK_SHARE of it, or one the piece touches
        own_ = gpd.sjoin(g, fishw[["geometry"]], predicate="intersects")
        own_ = set(zip(own_[key], own_.index_right))
        t = t[(t.cover >= CREEK_SHARE * shapely.area(t.geometry.values))
              | np.array([(k_, j_) in own_ for k_, j_ in zip(t[key], t.index_right)], dtype=bool)]
    names = gdf["name"] if key == "sid" and "name" in gdf else pd.Series(None, index=gdf.index, dtype=object)
    # ... and a creek reach reads a designation that names its own creek (same_water) within NAME_NEAR_M, where its line
    # strays from the designated one: a braided river's routed channel lies up to 60 m off NHD's line and still carries
    # its name (05_score.py's name vote), and the designation is read 30 m from it. A reach got its creek's designation
    # only where its 30 m reached the designated line, so where the routing cut a creek again, the piece lying off the
    # line lost it: Buffalo Fork's 348 m and Pacific Creek's 549 m in Jackson, 86 m from their Wyoming trout-stream lines,
    # with pond routing v2 (2026-11-24). A tributary (another name, or none) reads only what its own 30 m touches.
    if key == "sid" and names.notna().any():
        cr_ = names.notna().to_numpy() & ~(gdf["in_lake"].fillna(False).astype(bool).to_numpy() if "in_lake" in gdf
                                           else np.zeros(len(gdf), bool))
        nb_ = gpd.sjoin(gdf.loc[cr_, [key, "geometry"]].assign(geometry=gdf.geometry[cr_].buffer(NAME_NEAR_M)),
                        fishw[["Name", "Designation", "broad", "wild_brook", "_sal", "edition", "geometry"]], predicate="intersects")
        nb_ = nb_[np.array([same_water(a, b) for a, b in zip(names.reindex(nb_.index), nb_.Name)], dtype=bool)]
        have_ = set(zip(t[key], t.index_right))
        nb_ = nb_[np.array([(k_, j_) not in have_ for k_, j_ in zip(nb_[key], nb_.index_right)], dtype=bool)]
        if len(nb_):
            nb_ = nb_.assign(geometry=g.geometry.reindex(nb_.index).values, cover=0.0,
                             label=(nb_.Designation + ": " + nb_.Name).str.replace(r": $", "", regex=True))
            t = pd.concat([t, nb_])
        # ... and on a line cut where a named NHD line ends (05_score.py's name_cut), an unnamed piece reads the
        # designations naming the creek its line's named pieces carry, read along them or by name, as the uncut reach
        # did under the creek's name (Upper Double Branch's tail in the Smokies kept its GRSM trout stream). Not its own
        # (own below): a label only
        if len(t) and "name_cut" in gdf and "cut_sid" in gdf:
            ln_ = cut_lines(gdf)
            un_ = np.flatnonzero(gdf["name_cut"].fillna(False).astype(bool).to_numpy() & names.isna().to_numpy())
            if len(un_):
                src_ = t[np.array([same_water(a_, b_) for a_, b_ in zip(names.reindex(t.index), t.Name)], dtype=bool)]
                src_ = src_.assign(_line=ln_.reindex(src_.index).to_numpy())
                add_ = []
                for i_ in gdf.index[un_]:
                    m_ = src_[src_["_line"].to_numpy() == ln_[i_]].drop(columns="_line")
                    if len(m_):
                        add_.append(m_.assign(**{key: gdf.at[i_, key], "_line_own": True}).set_axis(pd.Index([i_] * len(m_))))
                if add_:
                    t = pd.concat([t] + add_)
    # ... and of all these, the classes of the reach's own creek alone: not the river's that a side creek meets at its mouth
    # (classscope.py). A reach left with none keeps the name of what was read there before (class_beside: for the gate, no card
    # and no score reads it)
    left_ = None
    if key == "sid" and len(t):
        speaks_ = classscope.speaks(t, gdf, key, buf, fishw, creek_lines(gdf), listed)
        left_ = t[~speaks_ & ~t["_sal"].fillna(False).astype(bool).to_numpy()].sort_values("cover", ascending=False)
        # ... and those of its pieces between two that have the class, where the list's line lies off ours (30 m reach no braided river)
        t = classscope.fill(t[speaks_], gdf, key, buf, fishw, creek_lines(gdf))
    # a patch's or catchment's designation, only on the streams that are its own (patch_own)
    if key == "sid" and region is not None and len(t):
        t = patch_own(t, gdf, key, region)
    t["own"] = [classscope.names_it(a, b) for a, b in zip(names.reindex(t.index), t.Name)]
    # the label shown: the reach's own creek's first, its line's creek's on an unnamed piece of a cut line (above)
    t["_lbl"] = t["own"].astype(bool) | (t["_line_own"].fillna(False).astype(bool) if "_line_own" in t else False)
    if "_between" in t:     # (a class filled in is the reach's own creek's, but another that lies on the reach is shown first)
        t["own"] = t["own"].astype(bool) | t["_between"].fillna(False).astype(bool)
    # ... and of the designations that cover it alike, the one that says most of its trout (troutdata.label_rank)
    t["_share"] = (t.cover / shapely.area(t.geometry.values)).round(2)
    t["_rank"] = t.Designation.map(troutdata.label_rank)
    t = t.sort_values(["broad", "_lbl", "_share", "_rank", "cover", "index_right"], ascending=[True, False, False, True, False, True])
    t_all = t[t.edition.ne("before")]                           # (the species a water names: as the cards say it, with the 2024 patches)
    t = t[~t["_sal"].fillna(False).astype(bool)]                # the salmon waters: for spp_water only
    # each read twice (brookpatches.py): with the brook trout patches of the edition before 2024, and with 2024's in their place
    # (_2024). scoring.BROOK_PATCHES says which the score reads
    each_ = brookpatches.editions(t)
    size_ = stream_size(gdf) if key == "sid" else np.nan
    shared_ = brookpatches.SHARED_KM2
    if key == "sid" and brookpatches.SOUTH & set(AREA_STATES):
        shared_ = np.where(gdf.sid.map(state_of(gdf)).isin(brookpatches.SOUTH), brookpatches.SHARED_SOUTH_KM2, shared_)
    if key == "sid":
        out["class_beside"] = None if left_ is None else out[key].map(left_[~left_[key].isin(t[key])].groupby(key).label.first())
    for ed_, t_ in each_:
        out["trout_water" + ed_] = out[key].map(t_.groupby(key).label.first())
        # wild brook trout water, by the designations that say which trout live there (brookpatches.brook_lists), whichever is the
        # label above; brook_among: the one that names brook trout where they do not make it that (the card's words alone)
        out["brook_water" + ed_], out["brook_among" + ed_] = brookpatches.brook_lists(t_, out[key], size_, shared_)
    # the state's class of trout water that is the reach's own (classscope.own_class: a key of troutdata.CLASSES), and the drainage of the stream it
    # is a piece of (stream_size): read by scoring.RIVER_SCORE
    if key == "sid":
        out["trout_class"] = out[key].map(classscope.own_class(t, gdf, key, buf, NAME_NEAR_M, fishw, creek_lines(gdf), size_.to_numpy(float),
                                                              troutdata.trout_class, lambda c_: troutdata.CLASSES[c_][0]))
        out["stream_km2"] = size_.round(2).to_numpy()
    # ... and the state's own list of wild brook trout water under or beside a patch, where there is one
    out["brook_list"] = out[key].map(t[t.wild_brook.astype(bool) & ~t.label.map(brookpatches.is_patch).astype(bool)].groupby(key).label.first())
    # the state water class covering most of the reach (no score reads it)
    if key == "sid" and len(wclass):
        drawn_ = wclass[~wclass.note]
        u_ = gpd.sjoin(g, drawn_[["Name", "label", "geometry"]], predicate="intersects")
        if len(u_):     # (the reach's own creek's, as the designations above: not the class of the river it joins)
            u_ = u_[classscope.speaks(u_.rename(columns={"label": "Designation"}), gdf, key, buf, wclass, creek_lines(gdf))]
        if len(u_):
            u_["cover"] = shapely.area(shapely.intersection(u_.geometry.values, wclass.geometry.reindex(u_.index_right).values))
            u_ = u_.assign(_share=(u_.cover / shapely.area(u_.geometry.values)).round(2), _rank=u_.label.map(troutdata.label_rank))
            u_ = u_.sort_values(["_share", "_rank", "cover", "index_right"], ascending=[False, True, False, True])
            out["state_class"] = out[key].map(u_.groupby(key).label.first())
            # the state's word that its own creek holds no trout: a class read there through another water (a list's side creeks, an
            # area) says nothing against it, one of its own creek does
            none_ = out[key].isin(classscope.says_none(u_, t, key))
            for c_ in [x_ for x_ in out if x_.startswith(("trout_water", "brook_water", "brook_among", "brook_list"))]:
                out[c_] = out[c_].where(~none_, None)
        # ... and, after it, what a source says of the creek it names or of its NHDPlus line (troutdata._class_waters' note)
        note_, say_ = wclass[wclass.note], {}
        on_ = note_[note_.comid.notna()]
        if len(on_):
            hit_ = nhdline.reaches_on(gdf, whole_area(gdf), on_.comid, on_.Name)
            for c_, n_, l_ in zip(on_.comid, on_.Name, on_.label):
                for sid_ in gdf.sid[hit_[(int(c_), n_)]]:
                    say_.setdefault(sid_, []).append(l_)
        by_ = gpd.sjoin(g.assign(_n=gdf["name"]), note_.loc[note_.comid.isna(), ["Name", "label", "geometry"]], predicate="intersects")
        for sid_, n_, w_, l_ in zip(by_.sid, by_._n, by_.Name, by_.label):
            if same_water(n_, w_):
                say_.setdefault(sid_, []).append(l_)
        more_ = out[key].map({k_: "; ".join(dict.fromkeys(v_)) for k_, v_ in say_.items()})
        had_ = out["state_class"] if "state_class" in out else pd.Series(index=out.index, dtype=object)
        out["state_class"] = (had_ + "; " + more_).where(had_.notna() & more_.notna(), had_.fillna(more_))
    # the reach's own trout water, which scoring.py's water (5) takes for water every summer: designated waters along
    # OWN_SHARE of the reach's own line (within buf of them, together: a river's line can come in short segments, a
    # patch is an area), or one naming its own creek. A tributary's 30 m touches the river's line at its mouth and
    # reads the river's designation, which says nothing of the tributary's water: unnamed creeks in Teton Valley read
    # Bitch Creek's or the Teton River's along a third of their length or less, and as trout water would have gone
    # from mostly dry to year-round (teton_valley:s244, 1 %: fish 6 -> 54; 2026-11-24)
    if key == "sid":
        zone_, line_ = fishw.geometry.buffer(buf), gdf.set_index(key).geometry
        # (the waters cut to the reach's box before they are joined: ODFW's rivers come whole, 80,000 points each)
        near_ = lambda w_, l_: shapely.make_valid(shapely.clip_by_rect(w_, *(np.array(l_.bounds) + [-1, -1, 1, 1])))
        for ed_, t_ in each_:
            own_ = pd.Series(False, index=out.index)
            if len(t_):
                along_ = {k_: (line_[k_].intersection(shapely.union_all(near_(zone_.loc[j_.unique()].values, line_[k_]))).length
                               / max(line_[k_].length, 1e-9)) for k_, j_ in t_.groupby(key).index_right}
                own_ = (out[key].map(pd.Series(along_, dtype=float)).ge(OWN_SHARE - 1e-9)
                        | out[key].map(t_.groupby(key).own.any()).eq(True))
            out["trout_water_own" + ed_] = own_.to_numpy(bool)
        # the species the reach's own designated waters name (trout_spp), read as its own trout water is, species by
        # species: the waters naming one along OWN_SHARE of the reach's own line, or one of them naming its own creek.
        # A tributary whose 30 m touches a river's designated line at its mouth reads none of the river's species
        water = {}
        if len(t_all):
            ts_ = t_all[[key, "index_right", "own"]].assign(sp=[sorted(trout_spp[j_]) for j_ in t_all.index_right])
            for (k_, x_), g_ in ts_.explode("sp").dropna(subset=["sp"]).groupby([key, "sp"]):
                if g_.own.any() or (line_[k_].intersection(shapely.union_all(near_(zone_.loc[g_.index_right.unique()].values, line_[k_])))
                                    .length / max(line_[k_].length, 1e-9)) >= OWN_SHARE - 1e-9:
                    water.setdefault(k_, set()).add(x_)
        out["spp_water"] = out[key].map({k_: ", ".join(troutspecies.ordered(v)) for k_, v in water.items()})
    severity_attrs(out, g, key)
    return out

drawn, cards = [], {}
_stocked_reaches = []
for r in REGIONS:
    s = gpd.read_file(f"{MAP_OUT}/{r}/streams_scored.gpkg").to_crs(CRS)
    d = gpd.read_file(f"{MAP_OUT}/{r}/waterfall_candidates.gpkg").to_crs(CRS)
    cs, cd = attrs(s, "sid", 30, r), attrs(d, "did", 60)
    # a drop's designated waters are its reach's: read by its own 60 m, it took the class of a creek beside it
    at_ = reach_of(d, s)
    cs, cd = add_card(cs, "sid", card), add_card(cd, "did", card, at_)
    for c_ in [x_ for x_ in ("trout_water", "brook_water", "brook_among", "trout_water_2024", "brook_water_2024", "brook_among_2024", "brook_list") if x_ in cs]:
        cd[c_] = at_.map(cs.set_index("sid")[c_]).to_numpy()
    cs["canopy_pct"] = canopy_pct(s, r)
    cs["air_aug"] = air_along(s)
    cs = cs.merge(trout_attrs(s), on="sid", how="left")
    fish_hits.append(troutkinds.speaks(record_hits, s, fish_kinds))                    # (for troutkinds.save, below)
    drawn.append(s[["sid", "name", "geometry"]])
    cards |= dict(zip(cs.sid, cs["trout_ev"])) if "trout_ev" in cs else {}
    sal_ = salmon_attrs(s).set_index("sid").spp_salmon      # the salmon records' species join the trout records'
    cs["spp_found"] = [merge_spp(f_, sal_.get(k_)) for f_, k_ in
                       zip(cs.get("spp_found", pd.Series(None, index=cs.index, dtype=object)), cs.sid)]
    cs["dna_none"] = cs.sid.map(dna_attrs(s, s.sid.map(cs.set_index("sid").spp_found)))
    cs = stocked.now_or_until(cs.merge(stock_attrs(s), on="sid", how="left"))       # the stocked-trout score's (stocked.py); not the fish score's
    cs.to_csv(f"{MAP_OUT}/{r}/context_streams.csv", index=False)
    _stocked_reaches.append(s[[c_ for c_ in ("sid", "name", "in_lake", "geometry") if c_ in s]].merge(
        cs[["sid", "stock_prog", "stock_where", "stock_until"]], on="sid", how="left"))
    cd.to_csv(f"{MAP_OUT}/{r}/context_drops.csv", index=False)
    print(f"{REGIONS[r]['label']}: reaches with each trout species, recorded / designated: " + ", ".join(
        f"{x_} {cs.get('spp_found', pd.Series(dtype=object)).fillna('').str.contains(x_).sum()}"
        f"/{cs.get('spp_water', pd.Series(dtype=object)).fillna('').str.contains(x_).sum()}" for x_ in troutspecies.SPECIES))
    print(f"{REGIONS[r]['label']}: reaches burned since {FIRE_SINCE}: {cs.burn_year.notna().mean():.0%} | wilderness "
          f"{cs.wilderness.notna().mean():.0%} | non-FS land {cs.non_fs_land.notna().mean():.0%} | crit. habitat "
          f"{cs.crit_habitat.notna().mean():.0%} | wild trout {cs.trout_water.notna().sum()} (brook trout "
          f"{cs.brook_water.notna().sum()}, found {cs.get('brook_found', pd.Series(dtype=float)).notna().sum()}) | trout found "
          f"{cs.get('trout_found', pd.Series(dtype=float)).notna().sum()}, none found "
          f"{cs.get('trout_absent', pd.Series(dtype=float)).notna().sum()} | burn severity "
          f"{cs.get('burn_sev', pd.Series(dtype=float)).notna().sum()} | debris-flow "
          f"{cs.get('debris_flow', pd.Series(dtype=object)).notna().sum()} | canopy median {np.nanmedian(cs.canopy_pct):.0f}% | "
          f"August air {np.nanmin(cs.air_aug):.1f}-{np.nanmax(cs.air_aug):.1f} C, above the heat gate "
          f"{int((cs.air_aug > HEAT_START).sum())}")

# ---- what the records say of each kind of trout, for 06_map.py (troutkinds.py) ----
if trout_ev is not None:
    troutkinds.save(CTX, trout_ev, getattr(trout_attrs, "hits", []), fish_kinds, [x for x in fish_hits if x is not None])

# ---- every stored find of trout on a creek the map draws is on its card, or listed here with the reason (finds.left_out) ----
if trout_ev is not None:
    left = finds.left_out(pd.concat(drawn, ignore_index=True), trout_ev, pd.concat(getattr(trout_attrs, "hits", []) or [pd.DataFrame(columns=["sid", "e"])]),
                          cards, fish_ev, troutdata.names_trout, troutdata.why_no_find, side_stream, troutdata.lake_name)
    ll_ = gpd.GeoSeries(left.geometry.values, crs=CRS).to_crs(4326)
    left.assign(lat=ll_.y.round(5).values, lon=ll_.x.round(5).values).drop(columns="geometry").to_csv(f"{CTX}/trout_finds_left.csv", index=False)
    print(f"stored finds of trout on drawn creeks that no card names (trout_finds_left.csv): {len(left):,}", left.why.value_counts().to_dict())
    n_ = left[left.why.eq(finds.NO_REASON)]
    if len(n_):
        print(f"WARNING: {len(n_)} stored finds of trout are on no card and nothing says why:", n_.kind.value_counts().to_dict())

# ---- stocked water, counted by state: listed waters against marked ones, the lines' miles against the marked miles (stockcheck.py;
# out of range: the publish gate refuses the map) ----
_chk = stockcheck.check(gpd.GeoDataFrame(pd.concat(_stocked_reaches, ignore_index=True), crs=CRS), stock_w, _sl, same_water)
_chk.to_csv(f"{CTX}/stock_check.csv", index=False)
print("stocked water by state:\n" + _chk.drop(columns=["missed", "why"]).to_string(index=False))
for _c in _chk[~_chk.ok.astype(bool)].itertuples():
    print(f"STOCKED WATER OUT OF RANGE, {_c.state}: {_c.why}")
