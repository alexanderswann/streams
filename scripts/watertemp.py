"""Estimated typical summer water temperature of each reach, for the thermal term of the fish score (scoring.py).

Target, the same in every area: the July-August daytime water temperature at a site, as the median of the readings in
the Water Quality Portal (USGS, state agencies, tribes, the Forest Service; single readings 07:00-18:00 and the
providers' daily means, each on its own day: wqprows.py; since 1995 or the cache's start), and since 2026-12-01 the
July-August median of the daily means of continuous loggers (tempsites.py: USGS gauges, the Forest Service's NorWeST,
EcoSHEDS, Shenandoah's park loggers), which matches the daytime median within
0.3 C (tempsites.py). A logger's summer replaces the Portal's readings at its spot (_with_loggers). A trout's limits
are water temperatures, so the score's cutoffs (scoring.WATER_FULL / WATER_ZERO) carry from one area to the next; an
elevation band or an air-temperature cutoff doesn't, because how far a creek runs below its air depends on the climate
and the geology.

Estimate, per area: a least-squares fit of the measured sites on the best of a few predictor sets (SETS), chosen by
leave-one-out error among the sets whose coefficients have the physical sign:
  air       PRISM August mean air temperature (1991-2020 normal, 800 m; in Alaska CHELSA's 1981-2010 normal, 1 km)
  elev_km   elevation
  log_area  drainage area (NHDPlus V2): in the East a small brook stays near groundwater temperature and a river
            warms in the sun and the mill ponds, whatever the air does
  lake      the share of the creek's drainage that reaches it through a lake (05c_drainages.py: the water carried
            past dams and ponds over the reach's full drainage), where the lake lies within LAKE_NEAR_M up the
            channel (lake_term(); a measured site takes the reach it sits on, lake_at()), counted in full on creeks
            up to LAKE_FULL_KM2 and fading to nothing at LAKE_NONE_KM2 (lake_share()). A lake's outlet runs at the
            temperature of its surface: in the Adirondacks, where most creeks leave a pond, the creek just below
            one runs about 7 C warmer than one with none, and without this term three of the four Adirondack maps
            had no fit with skill (2026-11-21).
            Why only just below the lake (2026-11-22): the warmth is measured at the outlets and fades fast. The
            mostly-lake-water sites of the three maps that use the term read 74.9 F within 650 ft of the lake (19
            sites, 16 of them 73 F or more, none 68 F or less), 68.4 F from there to 0.6 mi (8 sites), 65.5 F from
            0.6 to 1.9 mi (7), 66.3 F further down (11), against 63.0 F at the 231 sites with under half lake
            water. The first version (the plain share, however far down) read every lake-fed reach as warm as an
            outlet: 3.0 F too cool at the outlets, 1.4 to 5.0 F too warm below, and it took 10+ points from 444
            reaches (173 mi), 401 of them recorded trout water, on evidence that holds for the outlets only (the
            audit's test of the published maps). Past LAKE_NEAR_M a reach now reads as a creek with no lake: 3 to
            6 F too cool at those 26 sites, on the side that costs no creek its credit (the score marks water down
            only where it is near-certain). A reach takes the term for the part of its length within LAKE_NEAR_M.
            How far below a lake a reach lies comes from the reaches themselves (below_lake()): up the reaches that
            bring the lake water to the reach lying in the lake, or to where the lake's water is put in beside its
            outline.
            Why it fades on rivers: a pond spills warm surface water, but a big dam may release cold water from the
            depths (a tailwater), and on a big river nearly all the water has been through some lake far upstream,
            so the share says less. The measured sites on lake-fed rivers of 200+ km2 are mixed. With the plain
            share the Adirondack ones read 0.7 C below the fit on average (11 sites: the Sacandaga below Great
            Sacandaga Lake's dam 2.9 C below, the Black River below Kayuta Lake 1.0 and 2.7 C below, Lake George's
            outlet 0.9 C above), Jackson's 1.4 C below (11 sites, the Snake below its dams among them). A river
            below a dam isn't marked down for warmth on that (the score marks water down only where it is
            near-certain; a cold tailwater is the standing example). The cost: with the fade those 12 sites read 2.2 C above the
            estimate on average, and warm lake-outlet rivers keep the credit they had (leave-one-out error 3.13 C
            against 3.04 C with the plain share).
            The term enters a fit only where LAKE_MIN_SITES measured sites have a term of 0.5 or more (mostly lake
            water, just below the lake): the High Peaks map has 6, the south-west map 15, the four Adirondack maps
            together 28. Jackson has 9 and no fit there is better for the term (its dams release cold water); the
            other areas have none or one. So every other area's fit stays as it was
In the LA ranges air + elevation wins (the mountains span 2,000 m); in northeastern Connecticut, where the air only
spans 2 C, it is drainage area.
Sites are weighted by how well their median is known (since 2026-11-20): a site's median of n readings misses its
typical temperature by about sigma_w^2 / n (sigma_w: the spread of single readings around their site's median, robust,
over sites with 3+ readings, 1.3-3.9 C by area), and the predictors miss even a well-measured site by tau^2 (the first,
unweighted fit's residual variance less the mean of those sampling variances). Weight 1 / (tau^2 + sigma_w^2 / n): a
single grab sample counts for less than a logger's summer of readings. The skill test and the area mean are weighted the
same way. It gave Jackson's fit its skill (leave-one-out 0.887 of the spread, 0.906 unweighted). A fit that can't beat "every creek is the average" by 10 % is not used
for single reaches (SKILL); every creek then takes that average, the measured sites' mean (area_mean(), used by
scoring.py), so a cold area stays cold rather than unknown. (Jackson since its 2026-11-19 expansion: 145 sites, mean
13.4 C, the fit 3.37 C off against a 3.72 C spread.)
An area whose own sites give no fit with skill may take its region's: config.py's water_temp_group names areas that are
one region cut into several maps (the four Adirondack maps). Each map's run writes its measured sites to
<area>/_shared/water_temp_sites.csv; a map with no fit of its own fits the sites of all the group's maps and uses
that fit if it misses the map's own sites by no more than SKILL x their own spread (_group_fit). Each map's own fit
comes first: one fit for all four Adirondack maps missed the south-east map's sites by 3.10 C, more than their own
spread (2.99 C) and than that map's own fit (2.50 C). On 2026-11-21 three of the four have a fit of their own, and
the north-west map (no skill on its 63 sites) takes the region's.
Limestone spring water (the user's choice, 2026-11-30: "Cooling credit", made a test every map takes rather than a
list of maps): a creek whose watershed lies on limestone or dolomite is fed by springs that hold it cooler than its air,
elevation and size say. After the fit, its measured sites are fitted again with one more term, the share of each site's
watershed on limestone or dolomite (bedrock.py's carbonate_share: carb, with the drainage NHDPlus gives the site); where
that refit misses the sites by CARB_GAIN less, leave-one-out, its coefficient is below zero (cooler) and at least
CARB_MIN_SITES sites drain watersheds half or more limestone, the map's estimate takes the coefficient as a credit: each reach is
estimated cooler by coefficient x its own watershed's share, from a share of bedrock.DRAINS_MIN (10 %: the user,
2026-12-01, as the popup's "Drains" line) up (carb_credit in the fit record; scoring.py). The fit itself
stays as it was, so a reach off limestone reads as before: the credit only cools, never warms a creek (a full refit with
the term moved other creeks too: 491 mi of the Smokies 2-5 points lower, 36 of them trout reaches; measured
2026-11-30). On pub_e648f7b's sites the test gives the credit to SE PA (-5.0 C at a whole limestone watershed, 7 sites
half or more limestone, leave-one-out 1.58 -> 1.49 C; Valley Creek's 9 sites read 3-5 C under the fit), the Smokies
(-2.8 C, 8 sites, 1.55 -> 1.51 C: the coves' spring branches) and Jackson (-4.7 C, 7 sites, 3.30 -> 3.20 C, where the
water is cold enough already that hardly a score moves); not to Lexington (-0.8 C, but leave-one-out only 1.775 ->
1.765 C, under CARB_GAIN: its limestone valleys hold both spring runs and warm farm creeks), central Vermont (+4.0 C:
its farm valleys run warmer), north Georgia (+0.3 C), LA or NE Connecticut (no limestone sites).
Left out of a fit: sites with a median above GEOTHERMAL_C (hot-spring creeks: Warm Creek in San Bernardino reads
32-37 C), and sites far off the first fit (OUTLIER_MADS; e.g. two Connecticut logger records reading 9-10 C in
midsummer on lowland rivers).

  ../.venv/bin/python watertemp.py        fit this AREA, print the check, write <area>/_shared/water_temp_fit.json
  watertemp.estimate(air, elev, area)     the fitted estimate (NaN where an input is missing or the fit has no skill)
The Water Quality Portal downloads are cached for 30 days in <area>/_shared/cache (the same files
data/validate_heat.py uses).
"""
import os, json, time, datetime as dt, requests, rasterio, numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import box
from config import REGIONS, CRS, SHARED, NATIONAL, AREA, AREAS, A, RAW_ROOT, raw_dir, out_dir, AREA_STATES

FIT = f"{SHARED}/water_temp_fit.json"
SITES = f"{SHARED}/water_temp_sites.csv"     # this area's measured sites, for the fits of the maps it shares one with
GROUP = [a for a in AREAS if A.get("water_temp_group") and AREAS[a].get("water_temp_group") == A["water_temp_group"]] or [AREA]
CACHE = f"{SHARED}/cache"
GEOTHERMAL_C = 30.0     # site medians above this are hot springs, not climate
CARB_MIN_SITES = 5      # the limestone credit needs this many measured sites draining watersheds half or more limestone
CARB_GAIN = 0.01        # ... and its refit to miss the sites by this share less, leave-one-out (1 %: more than one site's
                        # noise; Lexington's 0.6 % is the gain of a term that sorts its spring runs from its warm creeks no
                        # better than chance)
CARB_SNAP = 4           # cells around a measured site's point where its channel is looked for (bedrock.carbonate_share)
MIN_SITES = 25          # fewer measured sites than this: no fit (the score falls back to the air temperature alone)


def _cached(name, fetch):
    """A download kept 30 days; when it can't be refreshed, the earlier one stays (netfetch.py: a dated NOTE)."""
    import netfetch
    os.makedirs(CACHE, exist_ok=True)
    p = f"{CACHE}/{name}"
    if not (os.path.exists(p) and time.time() - os.path.getmtime(p) < 30 * 86400):
        def refresh():
            fetch(p + ".tmp")
            os.replace(p + ".tmp", p)
        netfetch.keep_old(p, refresh, f"Water Quality Portal ({name})")
    return p


def _wqp(kind, bounds):
    W, S, E, N = bounds
    def fetch(p):
        import netfetch
        r = netfetch.fetch("GET", f"https://www.waterqualitydata.us/data/{kind}/search", tries=2, timeout=900, params=dict(
            bBox=f"{W:.3f},{S:.3f},{E:.3f},{N:.3f}", characteristicName="Temperature, water", siteType="Stream",
            startDateLo="01-01-1995", mimeType="csv", **({"dataProfile": "narrowResult"} if kind == "Result" else {})),
            headers={"User-Agent": "stream-analysis/0.1 (personal GIS project)"})
        open(p, "wb").write(r.content)
    return pd.read_csv(_cached(f"wqp_{kind.lower()}_temp.csv", fetch), low_memory=False)


PRISM = "ftp://prism.oregonstate.edu/normals/us/800m/tmean/monthly/prism_tmean_us_30s_202008_avg_30y"
def air_tif():
    """The PRISM August mean air temperature normal (1991-2020, 800 m) clipped to this area's ranges, in
    <area>/_shared. The national file (~58 MB, kept in _national for the other areas) is downloaded when missing;
    the clip is redone when ranges are added."""
    import urllib.request
    from rasterio.windows import from_bounds
    W, S, E, N = gpd.GeoSeries([box(*v["bbox"]).buffer(3000) for v in REGIONS.values()], crs=CRS).to_crs(4326).total_bounds
    p_ = f"{SHARED}/prism_tmean_aug.tif"
    if "AK" in AREA_STATES:
        return _air_tif_alaska(p_, (W, S, E, N))
    if os.path.exists(p_):
        with rasterio.open(p_) as src:
            b = src.bounds
        if b.left <= W and b.bottom <= S and b.right >= E and b.top >= N:
            return p_
    z = f"{NATIONAL}/prism_tmean_aug_us.zip"       # GDAL's /vsizip/ wants the .zip extension
    if not os.path.exists(z):
        import netfetch
        netfetch.urlretrieve(PRISM + ".zip", z + ".part")
        os.replace(z + ".part", z)
    with rasterio.open(f"/vsizip/{z}/{os.path.basename(PRISM)}.tif") as src:
        win = from_bounds(W - 0.05, S - 0.05, E + 0.05, N + 0.05, src.transform).round_offsets().round_lengths()
        a = src.read(1, window=win)
        prof = dict(driver="GTiff", height=a.shape[0], width=a.shape[1], count=1, dtype=a.dtype, crs=src.crs,
                    transform=src.window_transform(win), nodata=src.nodata, compress="deflate")
    with rasterio.open(p_ + ".tmp", "w", **prof) as dst:
        dst.write(a, 1)
    os.replace(p_ + ".tmp", p_)
    return p_


CHELSA = ("https://os.zhdk.cloud.switch.ch/chelsav2/GLOBAL/climatologies/1981-2010/tas/"
          "CHELSA_tas_08_1981-2010_V.2.1.tif")


def _air_tif_alaska(p_, bounds_ll):
    """Alaska's August mean air normal: CHELSA V2.1, 1981-2010, 30 arc-seconds (about 1 km; Karger et al. 2017, CC0),
    read over the area's box from the global file by range requests (GDAL /vsicurl/), in deg C. The lower 48's PRISM
    grid stops at the border, and PRISM's Alaska grid (SNAP, 771 m) is a 1971-2000 normal, before most of the measured
    summers the fit is made on (2026-12-16). The file stores
    kelvin x 10 as unsigned integers with no nodata mark; 0 is none. Clipped like the national PRISM file and kept in
    <area>/_shared; a box that can't be read keeps the earlier clip (netfetch.keep_old)."""
    import netfetch
    from rasterio.windows import from_bounds
    W, S, E, N = bounds_ll
    if os.path.exists(p_):
        with rasterio.open(p_) as old:
            o, crs = old.bounds, old.crs
        if crs and crs.to_epsg() == 4326 and o.left <= W and o.bottom <= S and o.right >= E and o.top >= N:
            return p_

    def fetch():
        if netfetch._forced(CHELSA):
            raise OSError("NET_FAIL: os.zhdk.cloud.switch.ch not tried")
        with rasterio.Env(GDAL_HTTP_USERAGENT="stream-analysis/0.1 (personal GIS project)", GDAL_HTTP_TIMEOUT="120",
                          GDAL_HTTP_MAX_RETRY="3", GDAL_HTTP_RETRY_DELAY="10"):
            with rasterio.open(f"/vsicurl/{CHELSA}") as src:
                win = from_bounds(W - 0.05, S - 0.05, E + 0.05, N + 0.05, src.transform).round_offsets().round_lengths()
                a = src.read(1, window=win).astype("float32")
                a = np.where(a > 0, a * 0.1 - 273.15, -9999.0).astype("float32")
                prof = dict(driver="GTiff", height=a.shape[0], width=a.shape[1], count=1, dtype="float32", crs="EPSG:4326",
                            transform=src.window_transform(win), nodata=-9999.0, compress="deflate")
        with rasterio.open(p_ + ".tmp", "w", **prof) as dst:
            dst.write(a, 1)
        os.replace(p_ + ".tmp", p_)
    netfetch.keep_old(p_, fetch, "CHELSA August air temperature")
    return p_


def air_normal():
    """The air normal's name for the popups: the one air_tif() reads for this area."""
    return "CHELSA 1981–2010 normal" if "AK" in AREA_STATES else "PRISM 1991–2020 normal"


def air_at(pts):
    """PRISM August mean air temperature at points (any CRS)."""
    with rasterio.open(air_tif()) as src:
        ll = pts.to_crs(src.crs)
        v = np.array([x[0] for x in src.sample(zip(ll.geometry.x, ll.geometry.y))], float)
    return np.where(v < -100, np.nan, v)


def elev_at(pts):
    """10 m DEM elevation at points in the area's CRS, from whichever range's DEM covers each."""
    z = np.full(len(pts), np.nan)
    x, y = pts.geometry.x.values, pts.geometry.y.values
    for r in REGIONS:
        p = f"{raw_dir(r)}/dem_10m.tif"
        if not os.path.exists(p):
            continue
        with rasterio.open(p) as src:
            b = src.bounds
            m = np.isnan(z) & (x >= b.left) & (x < b.right) & (y > b.bottom) & (y <= b.top)
            if m.any():
                v = np.array([s[0] for s in src.sample(zip(x[m], y[m]))], float)
                z[m] = np.where(v < -100, np.nan, v)
    return z


def measured_sites():
    """Stream sites in the area with July-August daytime water temperature readings: median `w`, count `n`, PRISM
    August air `air`, DEM elevation `elev`. Co-located station ids (same 3-decimal lat/lon) are one site."""
    area = gpd.GeoSeries([box(*v["bbox"]).buffer(3000) for v in REGIONS.values()], crs=CRS)
    bounds = area.to_crs(4326).total_bounds
    res, st = _wqp("Result", bounds), _wqp("Station", bounds).set_index("MonitoringLocationIdentifier")
    # single readings in the daytime and the providers' daily means, each on the day it was measured (wqprows.py)
    import wqprows
    res = wqprows.readings(res, fahrenheit=True, daytime=True, lo=0, hi=40)
    res = res.join(st[["MonitoringLocationName", "LatitudeMeasure", "LongitudeMeasure"]], on="MonitoringLocationIdentifier")
    res["src"] = "wqp"
    res["key"] = res.LatitudeMeasure.round(3).astype(str) + "," + res.LongitudeMeasure.round(3).astype(str)
    # other sources' single field readings (tempsites.READINGS: California's CEDEN), less those the Portal also has
    # (the same spot and day)
    import tempsites
    more = tempsites.readings(bounds)
    if len(more):
        more["key"] = more.LatitudeMeasure.round(3).astype(str) + "," + more.LongitudeMeasure.round(3).astype(str)
        seen = set(zip(res.key, res.date.dt.date))
        more = more[[k not in seen for k in zip(more.key, more.date.dt.date)]]
        res = pd.concat([res, more], ignore_index=True)
    summer = res[res.date.dt.month.isin([7, 8])]
    site = summer.groupby("key").agg(w=("v", "median"), n=("v", "size"), name=("MonitoringLocationName", "first"),
                                     lat=("LatitudeMeasure", "first"), lon=("LongitudeMeasure", "first"),
                                     ids=("MonitoringLocationIdentifier", lambda s_: set(s_)),
                                     source=("src", "first"))
    site = _with_loggers(site, bounds)
    pts = gpd.GeoDataFrame(site, geometry=gpd.points_from_xy(site.lon, site.lat), crs=4326).to_crs(CRS)
    pts = pts[pts.intersects(area.union_all())].copy()
    # an area that stops at a state line (config clip_state) is fitted on its own ground: the sites past the line are
    # no part of the map. New Jersey's coastal-plain streams inside southeastern Pennsylvania's boxes (282 of 661 sites)
    # read warmer than its Piedmont creeks and moved its fit to +1.86 per degree of air, from 1.49 on its own sites;
    # central Vermont's 11 New York sites move its fit by a few hundredths of a degree
    import areaclip
    pts = pts[areaclip.inside(pts.geometry.values)].copy()
    pts["air"], pts["elev"] = air_at(pts), elev_at(pts)
    # the spread of single readings around their site's median (robust, sites with 3+ readings): fit()'s weights
    global SIGMA_W2
    dev = summer.v - summer.groupby("key").v.transform("median")
    many = summer.groupby("key").v.transform("size") >= 3
    SIGMA_W2 = float((1.4826 * np.median(np.abs(dev[many]))) ** 2) if many.any() else float("nan")
    return pts


SIGMA_W2 = float("nan")
LOGGER_SAME_M = 100     # a Water Quality Portal site this near a logger site is the same spot


def _with_loggers(site, bounds):
    """The Water Quality Portal's sites (site: by key) with the continuous loggers' sites (tempsites.py) added: a
    logger's summer of daily means stands for its spot, so the Portal's readings there (under the logger's own id, or
    within LOGGER_SAME_M) give way to it. Two loggers at one spot: the one with more days."""
    import tempsites
    lg = tempsites.logger_sites(bounds)
    if not len(lg):
        return site.drop(columns="ids")
    lg = lg.assign(key=lg.lat.round(4).astype(str) + "," + lg.lon.round(4).astype(str) + ":" + lg.source)
    lg = lg.sort_values("n", ascending=False).drop_duplicates("key").set_index("key")
    pl = gpd.GeoSeries(gpd.points_from_xy(lg.lon, lg.lat), crs=4326).to_crs(CRS)
    pw = gpd.GeoSeries(gpd.points_from_xy(site.lon, site.lat), crs=4326).to_crs(CRS)
    near = np.asarray(pw.distance(pl.union_all()) <= LOGGER_SAME_M) if len(pl) else np.zeros(len(site), bool)
    same = site.ids.map(lambda s_: bool(s_ & set(lg["id"])))
    # loggers at one spot (within LOGGER_SAME_M): the one with the most days
    keep = np.ones(len(lg), bool)
    xy = np.c_[pl.x, pl.y]
    for i in range(len(lg)):              # lg is sorted by days, most first
        if keep[i]:
            d_ = np.hypot(*(xy[i + 1:] - xy[i]).T)
            keep[i + 1:] &= d_ > LOGGER_SAME_M
    lg = lg[keep]
    return pd.concat([site[~(near | same.to_numpy())].drop(columns="ids"),
                      lg[["w", "n", "name", "lat", "lon", "source"]]])


# predictors a fit may use, with the sign physics allows: warmer air -> warmer water, higher -> cooler,
# a bigger stream -> warmer (small brooks stay near groundwater temperature; rivers take the sun and the ponds)
# and one fed through a lake -> warmer (a lake's outlet runs at its surface temperature)
TERMS = {"air": +1, "elev_km": -1, "log_area": +1, "lake": +1}
LAKE_FULL_KM2, LAKE_NONE_KM2 = 50.0, 500.0   # the lake term: a creek up to this size takes its lake share in full, a
                                             # river from this size on none of it (between: by log drainage)
LAKE_MIN_SITES = 5      # the lake term needs this many measured sites with a lake term of 0.5 or more (10 until the
                        # term counted only just below a lake: sites at lake outlets are fewer than lake-fed sites)
# how far below a lake the term counts (LAKE_NEAR_M, 200 m: 650 ft), and how that distance is found (below_lake()):
# in flowlib.py, since 05_score.py cuts each creek there too, so the first stretch below a lake is a reach of its own
from flowlib import below_lake, lake_water_km2, LAKE_NEAR_M, LAKE_JOIN_M, LAKE_AT_M
_BASE = [("air", "elev_km"), ("air",), ("elev_km",), ("log_area",), ("air", "log_area"), ("elev_km", "log_area"),
         ("air", "elev_km", "log_area")]
SETS = _BASE + [("lake",)] + [s + ("lake",) for s in _BASE]
SKILL = 0.9             # a fit must beat "every creek is the average" by 10 % (leave-one-out RMSE <= 0.9 x the spread)
OUTLIER_MADS = 3.0      # sites this far off the first fit (in robust standard deviations) are left out of the second


def area_at(pts, comid=False):
    """Drainage area (km2) of the NHDPlus V2 flowline within 200 m of each point (02b_download_flow.py's network);
    with comid=True, (drainage, the flowline's comid)."""
    path = f"{SHARED}/flow/nhdplus_v2.gpkg"
    if not os.path.exists(path):
        return (np.full(len(pts), np.nan),) * 2 if comid else np.full(len(pts), np.nan)
    v2 = gpd.read_file(path)
    v2 = v2[v2.ftype.isin(["StreamRiver", "ArtificialPath"])]
    j = gpd.sjoin_nearest(pts[["geometry"]], v2[["totdasqkm", "comid", "geometry"]], max_distance=200, how="left") \
        .groupby(level=0).first().reindex(pts.index)
    return (j.totdasqkm.values, j.comid.values) if comid else j.totdasqkm.values


def lake_share(area_edge, area_full):
    """The share of a reach's drainage that reaches it through a lake upstream (what crossbox.py carries past dams and
    ponds, area_full_km2 less area_edge_km2 of 05c_drainages.py, over the full drainage), in full where the reach
    drains LAKE_FULL_KM2 or less, fading with the log of its drainage to nothing at LAKE_NONE_KM2."""
    full = np.asarray(area_full, float)
    with np.errstate(invalid="ignore", divide="ignore"):
        share = np.clip(1 - np.asarray(area_edge, float) / full, 0, 1)
        fade = np.clip((np.log10(LAKE_NONE_KM2) - np.log10(np.clip(full, 1e-3, None)))
                       / (np.log10(LAKE_NONE_KM2) - np.log10(LAKE_FULL_KM2)), 0, 1)
    return share * fade


_lakes = None


def _lake_outlines():
    """The area's lake outlines (flowlib.lake_water: what 05_score.py cuts the reaches at), read once."""
    global _lakes
    if _lakes is None:
        import flowlib
        _lakes = flowlib.lake_water(None)
    return _lakes


def _lake_frame(s):
    """(lines in the area's CRS, lake_share, lies in a lake, metres below the lake at the start) of the reaches s."""
    g = s.geometry if s.crs is None or s.crs == CRS else s.geometry.to_crs(CRS)
    geom = np.array(g.values, dtype=object)
    full = pd.to_numeric(s["area_full_km2"], errors="coerce").to_numpy(float)
    edge = pd.to_numeric(s["area_edge_km2"], errors="coerce").to_numpy(float)
    in_lake = s["below_dam"].fillna("").astype(str).str.startswith("in:").to_numpy() if "below_dam" in s else np.zeros(len(s), bool)
    # 03b's lines laid lower along NHD's lines (low_channel) are no donors of others, for the lake water and the distance
    low = s["low_channel"].fillna(0).astype(bool).to_numpy() if "low_channel" in s else None
    lake = np.minimum(lake_water_km2(geom, full - edge, edge, in_lake, low=low), np.nan_to_num(full, nan=0.0))
    share = np.nan_to_num(lake_share(full - lake, full), nan=0.0)
    fade = np.nan_to_num(lake_share(np.zeros(len(s)), full), nan=0.0)       # all of a lake reach's water is lake water
    share = np.where(in_lake, fade, share)
    d0 = below_lake(geom, lake, in_lake, _lake_outlines(), low=low)
    # a lake's second outlet (05_score.py's side_lake) runs out of the lake with the water of the creek the lake's
    # outlet starts (side_sid), which it is scored on: it takes that creek's lake share, and its own distance below the
    # lake (_side_below). Its own few km2 carry no lake water, so below_lake finds no lake above it
    if {"side_lake", "side_sid", "sid"} <= set(s.columns):
        sec = np.flatnonzero(s["side_lake"].notna().to_numpy() & s["side_sid"].notna().to_numpy() & ~in_lake)
        j = s["side_sid"].iloc[sec].map(pd.Series(np.arange(len(s)), index=s["sid"].values)).to_numpy(float)
        sec, j = sec[~np.isnan(j)], j[~np.isnan(j)].astype(int)
        share[sec] = share[j]
        d0[sec] = _side_below(geom[sec], s["side_sid"].to_numpy()[sec], geom[in_lake & ~low] if low is not None
                              else geom[in_lake])     # the reaches lying in a lake, as without the new lines
    return geom, share, in_lake, d0


def _side_below(geom, side_of, lake_reaches, limit=LAKE_NEAR_M):
    """Metres below its lake at the start of each piece of lakes' second outlets (geom, upstream end first; side_of:
    the creek each is a second outlet beside, which keeps two lakes' apart), as below_lake carries it down a main
    outlet: 0 at a first piece starting within LAKE_AT_M of a lake's outline or a reach lying in one (else its distance
    to the nearest), then down the pieces of its own line; inf past `limit`."""
    import shapely
    n = len(geom)
    if not n:
        return np.zeros(0)
    length = shapely.length(geom)
    start, end = shapely.get_point(geom, 0), shapely.get_point(geom, -1)
    up = np.full(n, -1)
    for i, k in zip(*(a_.tolist() for a_ in shapely.STRtree(end).query(start, predicate="dwithin", distance=LAKE_JOIN_M))):
        if i != k and side_of[i] == side_of[k]:
            up[i] = k
    water = [w for w in (_lake_outlines(), lake_reaches) if w is not None and len(w)]
    near = np.full(n, np.inf)
    for w in water:
        t = shapely.STRtree(w)
        near = np.fmin(near, shapely.distance(start, w[t.nearest(start)]))
    d0 = np.full(n, np.inf)
    for i in range(n):
        d, j, seen = 0.0, i, set()
        while up[j] >= 0 and up[j] not in seen:     # up to the piece at the lake
            seen.add(j)
            j = up[j]
            d += length[j]
        d += 0.0 if near[j] <= LAKE_AT_M else near[j]
        d0[i] = d if d <= limit else np.inf
    return d0


def lake_parts(s):
    """(the lake term, the term at the reach's upper end, metres of the reach within LAKE_NEAR_M below a lake) of each
    reach of s (a GeoDataFrame of an area's reaches with area_edge_km2, area_full_km2 and below_dam, as
    scoring.attach gives them). Zeros where the columns aren't there (a box scored before its drainages are made).
    The term is lake_share x the part of the reach's length that lies within LAKE_NEAR_M below a lake; a reach lying
    in a lake takes its lake_share in full. Why only just below the lake: the module's header.
    A reach's term is the mean over its length, as a site's is the value at its spot: a reach that starts at a pond
    and runs on for half a mile is mostly past the warmth, and reads cool as a whole. Its first stretch still runs at
    the term of its upper end (the reach's lake_share): the maps say so beside the reach's own estimate
    (scoring.py's water_outlet). At the 19 measured sites within LAKE_NEAR_M of a lake the reach is a median 764 m
    long and reads 4.4 C (7.9 F) below the site; the value at the site's spot reads 0.6 C below."""
    import shapely
    n = len(s)
    if not n or "area_edge_km2" not in s or "area_full_km2" not in s or "geometry" not in s:
        return np.zeros(n), np.zeros(n), np.zeros(n)
    geom, share, in_lake, d0 = _lake_frame(s)
    length = np.maximum(shapely.length(geom), 1e-6)
    with np.errstate(invalid="ignore"):
        near = np.clip((LAKE_NEAR_M - d0) / length, 0, 1)
    near = np.where(in_lake, 1.0, np.where(np.isfinite(d0), near, 0.0))
    return share * near, share * (near > 0), near * length


def lake_term(s):
    """The lake term of each reach of s: lake_parts()'s first value."""
    return lake_parts(s)[0]


def lake_at(pts):
    """The lake term at measured sites (the area's CRS): the lake_share of the reach each sits on (within 150 m; among
    several, the one nearest the site's NHDPlus drainage, da_km2, then the nearest; the first 200 m below a lake that
    05_score.py cuts off its line counts with the line's drainage, so that NHDPlus's figure, a flowline's at its lower
    end, doesn't send a site at the outlet to the rest of the line: the Limekiln Lake outlet's, 17.2 km2 on NHDPlus,
    went 59 m off to the reach with 15.5 km2, past the outlet's own 70 m with 13.7 km2, 5 m off) where the site lies within
    LAKE_NEAR_M below a lake along that reach, else 0. A site on a reach lying in a lake reads lake water, except at
    the reach's upper end where no lake reach runs in: there it reads the creek coming in (Archer Creek above Arbutus
    Pond, 63.9 F, against 73.5 F at the pond's outlet), and takes that creek's term. NaN where no reach is within
    150 m, or the area's reaches aren't built yet."""
    import shapely
    parts = []
    for r in REGIONS:
        d = out_dir(r)
        if all(os.path.exists(f"{d}/{f_}") for f_ in ("streams_scored.gpkg", "area_streams.csv", "flow_streams.csv")):
            s = gpd.read_file(f"{d}/streams_scored.gpkg")
            if "low_channel" in s:          # a site takes a reach of the 0.25 km2 network (not a line 03b laid
                s = s[s.low_channel.fillna(0).astype(int) == 0]     # lower along NHD's lines), as without them
            s = s[["sid", "geometry"] + [c_ for c_ in ("cut_sid",) if c_ in s]].to_crs(CRS)
            s = s.merge(pd.read_csv(f"{d}/area_streams.csv"), on="sid")
            parts.append(s.merge(pd.read_csv(f"{d}/flow_streams.csv", low_memory=False)[["sid", "below_dam"]], on="sid", how="left"))
    out = np.full(len(pts), np.nan)
    if not parts:
        return out
    s = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=CRS)
    geom, share, in_lake, d0 = _lake_frame(s)
    full, length = s.area_full_km2.to_numpy(float), shapely.length(geom)
    line_km2 = full.copy()                   # a first stretch below a lake: its line's drainage (the rest of the line's)
    if "cut_sid" in s:
        rest = s.cut_sid.map(pd.Series(np.arange(len(s)), index=s.sid.values)).fillna(-1).astype(int).to_numpy()
        line_km2 = np.where(rest >= 0, full[np.maximum(rest, 0)], full)
    tree, ends = shapely.STRtree(geom), shapely.STRtree(shapely.get_point(geom, -1))
    da = pts.da_km2.to_numpy(float) if "da_km2" in pts else np.full(len(pts), np.nan)

    def term(j, along):            # the lake term at `along` metres down reach j
        return share[j] if in_lake[j] or d0[j] + along <= LAKE_NEAR_M else 0.0

    for i, p in enumerate(pts.geometry.values):
        k = tree.query(p, predicate="dwithin", distance=150)
        if len(k):
            dist = shapely.distance(geom[k], p)
            rank = dist if not np.isfinite(da[i]) else \
                np.round(np.abs(np.log(np.clip(line_km2[k], 0.1, None) / max(da[i], 0.1))), 1) * 1000 + dist
            j = k[int(np.argmin(rank))]
            along = float(shapely.line_locate_point(geom[j], p))
            if in_lake[j] and along <= LAKE_JOIN_M:
                up = [q for q in ends.query(shapely.get_point(geom[j], 0), predicate="dwithin", distance=LAKE_JOIN_M) if q != j]
                if not any(in_lake[q] for q in up):       # the site is where a creek comes into the lake
                    q = max(up, key=lambda q_: full[q_], default=None)
                    out[i] = 0.0 if q is None else term(q, length[q])
                    continue
            out[i] = term(j, along)
    return out


def _cols(air, elev, area, lake=None):
    return {"air": np.asarray(air, float), "elev_km": np.asarray(elev, float) / 1000,
            "log_area": np.log10(np.clip(np.asarray(area, float), 0.5, None)),
            "lake": np.full(len(np.asarray(air)), np.nan) if lake is None else np.asarray(lake, float)}


def wls(X, y, w):
    """Weighted least squares."""
    s_ = np.sqrt(w)
    return np.linalg.lstsq(X * s_[:, None], y * s_, rcond=None)[0]


def loo_rmse(X, y, w=None):
    w = np.ones(len(y)) if w is None else w
    err = np.array([y[i] - X[i] @ wls(np.delete(X, i, 0), np.delete(y, i), np.delete(w, i)) for i in range(len(y))])
    return float(np.sqrt(np.sum(w * err * err) / np.sum(w)))


def _best(d):
    """The predictor set with the lowest leave-one-out RMSE among those whose coefficients have the physical sign
    (a simpler set within 0.05 C of the best wins). -> (terms, coef, rmse) or None."""
    # sets are compared on the sites that have every input (a few sites sit on no NHDPlus flowline, some on no
    # reach); the winner is fitted again on all the sites that have the inputs it uses
    full = d
    for c_ in ("da_km2", "lake"):
        if full[c_].notna().mean() >= 0.8:
            full = full[full[c_].notna()]
    got = _pick(full)
    if got is not None and len(full) < len(d):
        need = [c_ for c_, t_ in (("da_km2", "log_area"), ("lake", "lake")) if t_ in got[0]]
        got = _pick(d.dropna(subset=need), sets=[got[0]]) or got
    return got


def _pick(d, sets=None):
    c = _cols(d.air, d.elev, d.da_km2, d.lake)
    y, out = d.w.values, []
    w = d.wt.values if "wt" in d else np.ones(len(d))
    for terms in sets or SETS:
        if any(np.isnan(c[t]).any() for t in terms):
            continue
        if "lake" in terms and int((c["lake"] >= 0.5).sum()) < LAKE_MIN_SITES:
            continue                   # too few lake-fed creeks measured to fit the lake term on
        X = np.c_[np.ones(len(d))] if not terms else np.c_[np.ones(len(d)), np.column_stack([c[t] for t in terms])]
        coef = wls(X, y, w)
        if all(np.sign(coef[i + 1]) == TERMS[t] for i, t in enumerate(terms)):
            out.append((terms, coef, loo_rmse(X, y, w)))
    if not out:
        return None
    low = min(o[2] for o in out)
    return min((o for o in out if o[2] <= low + 0.05), key=lambda o: (len(o[0]), o[2]))


def _resid(dd, terms, coef):
    c = _cols(dd.air, dd.elev, dd.da_km2, dd.lake)
    return dd.w.values - (coef[0] + sum(coef[i + 1] * c[t] for i, t in enumerate(terms)))


def _fit_sites(d):
    """The fit on one table of measured sites: weights, one pass of outlier removal, the best of SETS.
    -> (record, sites used with their weights, sites left out)."""
    sig2 = d.sigma_w2.to_numpy(float)
    hot = d[d.w > GEOTHERMAL_C]
    d = d[d.w <= GEOTHERMAL_C]

    def having(dd, terms):         # the sites with the inputs a set uses
        need = [c_ for c_, t_ in (("da_km2", "log_area"), ("lake", "lake")) if t_ in terms]
        return dd.dropna(subset=need) if need else dd

    # weights: tau^2 from the unweighted first fit, then each site 1 / (tau^2 + sigma_w^2 / n)
    d = d.assign(wt=1.0)
    first, tau2 = _best(d), 0.1
    if first is not None and np.isfinite(d.sigma_w2).all():
        terms, coef, _ = first
        dd = having(d, terms)
        tau2 = max(float(np.var(_resid(dd, terms, coef))) - float(np.mean(dd.sigma_w2.values / dd.n.values)), 0.1)
        d["wt"] = 1 / (tau2 + d.sigma_w2.values / d.n.values.astype(float))
    first = _best(d)
    out = d.iloc[:0]
    if first is not None:          # one pass of outlier removal: a site far off the first fit is a bad record
        terms, coef, _ = first     # (a logger left in a spring, a mislabelled unit), not a creek to learn from
        dd = having(d, terms)      # (judged on the sites that have this fit's inputs; the others stay in)
        res = _resid(dd, terms, coef)
        sig = 1.4826 * np.median(np.abs(res - np.median(res)))
        far = dd.index[np.abs(res - np.median(res)) > OUTLIER_MADS * sig]
        out, d = d.loc[far], d.drop(index=far)
    best = _best(d)
    if best is not None:
        d = having(d, best[0])
    w = d.wt.values
    mu = float(np.sum(w * d.w.values) / np.sum(w))
    sd = float(np.sqrt(np.sum(w * (d.w.values - mu) ** 2) / np.sum(w) * len(d) / (len(d) - 1)))
    sw = float(np.nanmedian(sig2)) if len(sig2) else float("nan")
    rec = dict(area=AREA, sites=int(len(d)), sd_sites=round(sd, 2), mean_sites=round(mu, 2),
               left_out_over_30c=int(len(hot)),
               left_out_outliers=int(len(out)), fitted=dt.date.today().isoformat(), ok=False,
               weights=dict(sigma_w=round(sw ** 0.5, 2) if np.isfinite(sw) else None, tau=round(tau2 ** 0.5, 2)))
    if best is not None:
        terms, coef, rmse = best
        c = _cols(d.air, d.elev, d.da_km2, d.lake)
        rec.update(terms=list(terms), intercept=round(float(coef[0]), 3),
                   coef={t: round(float(coef[i + 1]), 3) for i, t in enumerate(terms)}, rmse_loo=round(rmse, 2),
                   ranges={t: [round(float(np.nanmin(c[t])), 3), round(float(np.nanmax(c[t])), 3)] for t in terms},
                   ok=bool(rmse <= SKILL * sd))
    return rec, d, pd.concat([hot, out])


def _group_fit(d, own):
    """For an area whose own sites give no fit with skill (`own`, its record): the fit on the sites of every map of its
    group (config.py's water_temp_group: one region cut into several maps), as their last runs wrote them, if that fit
    has skill and misses this area's own sites by no more than SKILL x their own spread. -> (record, sites, left out)
    or None. The record's rmse_loo is the error on this area's own sites; rmse_group the fit's own."""
    path = lambda a: f"{os.path.dirname(RAW_ROOT)}/{a}/_shared/{os.path.basename(SITES)}"
    others = [a for a in GROUP if a != AREA and os.path.exists(path(a))]
    if not others:
        return None
    # one site in two maps' margins counts once: the copy with the most readings
    g = pd.concat([d] + [pd.read_csv(path(a), index_col=0).reindex(columns=list(d.columns)) for a in others])
    g = g.sort_values("n", ascending=False)
    g = g[~g.index.duplicated()]
    rec, used, left = _fit_sites(g)
    mine = used[used["area"] == AREA]
    if not rec["ok"] or len(mine) < MIN_SITES:
        return None
    res, w = _resid(mine, rec["terms"], [rec["intercept"]] + [rec["coef"][t] for t in rec["terms"]]), mine.wt.values
    rmse_own = float(np.sqrt(np.sum(w * res * res) / np.sum(w)))
    if rmse_own > SKILL * own["sd_sites"]:
        return None
    rec.update(group=A["water_temp_group"], sites_by_area={a: int(n) for a, n in used["area"].value_counts().items()},
               rmse_group=rec["rmse_loo"], sd_group=rec["sd_sites"], rmse_loo=round(rmse_own, 2), sd_sites=own["sd_sites"],
               mean_sites=own["mean_sites"], own_sites=int(len(mine)))
    return rec, used, left


def fit(write=True):
    """Fit the area's measured sites on the best of SETS; returns (record, sites used, sites left out). The record's
    `ok` is False when no set has skill (SKILL): then nothing is estimated and every reach takes the sites' mean.
    Before that fallback, an area in a group (config.py's water_temp_group) tries the fit on the whole group's sites
    (_group_fit). Its own sites are written to SITES for the other maps of the group."""
    pts = measured_sites()
    pts["da_km2"], pts["comid"] = area_at(pts, comid=True)
    pts["lake"] = lake_at(pts)
    pts["carb"] = carb_at(pts)
    pts["sigma_w2"] = SIGMA_W2
    pts["area"] = AREA
    d = pts.dropna(subset=["w", "air", "elev"])
    d = d[["w", "n", "name", "lat", "lon", "air", "elev", "da_km2", "lake", "carb", "sigma_w2", "area", "source", "comid"]]
    if write and len(GROUP) > 1:
        d.to_csv(SITES + ".tmp")
        os.replace(SITES + ".tmp", SITES)
    if int((d.w <= GEOTHERMAL_C).sum()) < MIN_SITES:
        raise SystemExit(f"{AREA}: only {int((d.w <= GEOTHERMAL_C).sum())} measured sites (need {MIN_SITES}); no water-temperature fit written")
    rec, used, left = _fit_sites(d)
    if not rec["ok"] and len(GROUP) > 1:
        rec, used, left = _group_fit(d, rec) or (rec, used, left)
    rec.update(_carb_credit(rec, used))
    rec.update(_near_test(rec, used, write))
    if write:
        with open(FIT, "w") as f:
            json.dump(rec, f, indent=1)
    return rec, used, left


def carb_at(pts):
    """The share of each site's watershed on limestone or dolomite (bedrock.carbonate_share: the site's channel within
    CARB_SNAP cells, its drainage at least NHDPlus's, da_km2); NaN for a site in none of the map's boxes or without the
    bedrock data."""
    out = pd.Series(np.nan, index=pts.index)
    try:
        import bedrock
        xy = np.column_stack([pts.geometry.x, pts.geometry.y])
        by = {r: np.flatnonzero((xy[:, 0] >= b[0]) & (xy[:, 0] < b[2]) & (xy[:, 1] >= b[1]) & (xy[:, 1] < b[3]))
              for r, b in ((r, v["bbox"]) for r, v in REGIONS.items())}
        by = {r: i for r, i in by.items() if len(i)}
        sh = bedrock.carbonate_share({r: xy[i] for r, i in by.items()}, snap=CARB_SNAP,
                                     km2_full={r: pts.da_km2.to_numpy(float)[i] for r, i in by.items()})
        for r, i in by.items():
            out.iloc[i] = sh[r][0]
    except Exception as e:                  # noqa: BLE001  (no bedrock data: no credit, the fit as before)
        print(f"NOTE: no limestone share at the measured sites ({e}); no limestone credit")
    return out


def _carb_credit(rec, used):
    """The limestone credit (module docstring): {"carb_credit": coefficient, its test's numbers} where the test is
    passed, else the test's numbers alone."""
    if not rec.get("ok") or "terms" not in rec or "carb" not in used:
        return {}
    d = used[(used["area"] == AREA) & used["carb"].notna()]
    terms = rec["terms"]
    c = _cols(d.air, d.elev, d.da_km2, d.lake)
    X0 = np.column_stack([np.ones(len(d))] + [np.asarray(c[t], float) for t in terms])
    ok = np.isfinite(X0).all(1)
    d, X0 = d[ok], X0[ok]
    n_carb = int((d.carb >= 0.5).sum())
    out = dict(carb_sites=n_carb)
    if n_carb < CARB_MIN_SITES:
        return out
    y, w = d.w.to_numpy(float), d.wt.to_numpy(float)
    X1 = np.column_stack([X0, d.carb.to_numpy(float)])
    r0, r1, k = loo_rmse(X0, y, w), loo_rmse(X1, y, w), float(wls(X1, y, w)[-1])
    out.update(carb_rmse_loo=[round(r0, 3), round(r1, 3)], carb_coef=round(k, 2))
    if r1 <= (1 - CARB_GAIN) * r0 and k < 0:
        out["carb_credit"] = round(k, 2)
    return out


def carb_credit():
    """The area's limestone credit (C at a whole limestone watershed, below zero), or 0."""
    rec = fit_record()
    return float(rec.get("carb_credit", 0.0)) if rec and rec.get("ok") else 0.0


def area_mean():
    """The measured sites' mean July-August water temperature (C) where the area's fit has no skill, else NaN: no
    better than "every creek is the average", so that average stands for every creek."""
    rec = fit_record()
    if rec is None or rec.get("ok") or "mean_sites" not in rec:
        return float("nan")
    return float(rec["mean_sites"])


_fit = None
def fit_record():
    """The area's stored fit, or None if there is none yet."""
    global _fit
    if _fit is None and os.path.exists(FIT):
        with open(FIT) as f:
            _fit = json.load(f)
    return _fit


def estimate(air_aug, elev_m, area_km2=None, lake=None, carb=None):
    """Estimated July-August daytime water temperature (C); NaN where an input the fit uses is missing, or the area
    has no fit with skill. Inputs outside the fitted sites' range are held at its edge: a straight line carried
    far past the measured sites isn't evidence. `lake`: lake_term() of each reach; `carb`: the share of each reach's
    watershed on limestone or dolomite (bedrock.py), cooling it by the area's limestone credit where it has one and the
    share is bedrock.DRAINS_MIN or more (the fit itself reads every site's share as it is)."""
    return _estimate(fit_record(), air_aug, elev_m, area_km2, lake, carb)


def _estimate(rec, air_aug, elev_m, area_km2=None, lake=None, carb=None):
    n = len(np.asarray(air_aug))
    if rec is None or not rec.get("ok"):
        return np.full(n, np.nan)
    c = _cols(air_aug, elev_m, np.full(n, np.nan) if area_km2 is None else area_km2, lake)
    est = rec["intercept"] + sum(k * np.clip(c[t], *rec["ranges"][t]) for t, k in rec["coef"].items())
    if carb is not None and rec.get("carb_credit"):
        from bedrock import DRAINS_MIN       # a share under it gets no credit, as the popup shows no "Drains" line
        cs = np.nan_to_num(np.clip(np.asarray(carb, float), 0, 1))
        est = est + rec["carb_credit"] * np.where(cs >= DRAINS_MIN, cs, 0.0)
    return est


# Measured creeks nearby on the same stream (2026-12-01). What the fit misses at a measured site, it mostly misses along
# that creek: a spring-fed run reads cold at every logger on it, a sunny farm creek warm at each. So a reach takes part
# of what the fit misses at the measured sites on its own stream, upstream or downstream of it within a few miles:
#   - flow distance along NHDPlus V2 (its main path down, every branch up), weight exp(-(d / NEAR_KM)^2);
#   - times how well the site's temperature is known (its fit weight over the best site's: a logger's summer near 1, a
#     single reading less);
#   - times how alike the two streams' sizes are, exp(-(log10 ratio of their drainages / NEAR_SIZE)^2): what the fit
#     misses on a river says little of a brook running into it (Licklog Creek, 70 F, read 74 F from a site on the
#     Cartecay River below it without this);
#   - shrunk towards none: correction = sum(k r) / (NEAR_K0 + sum(k)), so one well-measured site right on the reach
#     gives half its miss, several more.
# It cools a reach on any such evidence, but warms one only where the evidence weighs NEAR_WARM_K or more (one logger's
# summer within about 4 km on a stream of like size, or several sites): the score marks water down only where that is
# near-certain (the user's standing rule), and only on a map where, leave-one-out at its own measured sites, the warming
# gates no more creeks that measure under the warm gate than the fit alone (rec["near"]["warms"]; on 2026-12-01's sites
# it would have gated 5 cool sites of 8 in central Vermont). The link stops at a lake or reservoir (a flowline in one of the lake
# outlines): a dam's cold release says nothing of the creeks above the lake, nor a warm outlet of the ones that feed it,
# and a site or reach in a lake (lake water; some "stream" sites are lake buoys) has no links.
# Tested leave-one-out on the measured sites of 7 maps (pub_c08eb9a with the logger sources, 2026-12-01; the report
# watertemp-better.md in the overview's notes): the error falls on every map, by up to 11 % (north Georgia); one setting
# for every map (2 to 10 km and shrinkage 0.5 to 2 moved it by a few hundredths of a degree). Gate decisions at the
# measured sites: fewer cool creeks gated, more warm ones caught (the report has the counts). A map takes it only where
# its own sites' leave-one-out error falls with it (rec["near"]["used"]).
NEAR = f"{SHARED}/water_temp_near.csv"
NEAR_KM, NEAR_K0 = 5.0, 1.0
NEAR_WARM_K = 0.5
NEAR_SIZE = 1.0          # decades of drainage: a site on a stream 10 times the reach's size (or a tenth) weighs e^-1 as much
NEAR_CUT_KM = 3 * NEAR_KM               # past this the weight is under e^-9


_net = None


def _network():
    """NHDPlus V2's flowlines of the area: {comid: hydroseq}, {hydroseq: down hydroseq}, {hydroseq: km}, the hydroseqs
    of the flowlines in a lake (midpoint inside one of the lake outlines 05_score.py cuts the reaches at:
    _lake_outlines(); NHDPlus's own ArtificialPath also runs down wide rivers), {hydroseq: [up hydroseqs]}. Read once."""
    global _net
    if _net is not None:
        return _net
    import shapely
    v2 = gpd.read_file(f"{SHARED}/flow/nhdplus_v2.gpkg", columns=["comid", "hydroseq", "dnhydroseq", "lengthkm"]) \
        .drop_duplicates("comid").to_crs(CRS)
    hs = dict(zip(v2.comid.astype("int64"), v2.hydroseq))
    dn = dict(zip(v2.hydroseq, v2.dnhydroseq))
    km = dict(zip(v2.hydroseq, v2.lengthkm.fillna(0)))
    mid = shapely.line_interpolate_point(shapely.force_2d(v2.geometry.values), 0.5, normalized=True)
    lakes = _lake_outlines()
    inside = np.zeros(len(v2), bool)
    if lakes is not None and len(lakes):
        i_, _ = shapely.STRtree(lakes).query(mid, predicate="within")
        inside[i_] = True
    lake = set(v2.hydroseq.values[inside])
    up = {}
    for h, d_ in dn.items():
        up.setdefault(d_, []).append(h)
    _net = hs, dn, km, lake, up
    return _net


def _reach(h0, net, cut=NEAR_CUT_KM):
    """{hydroseq: km between midpoints} of the flowlines linked to h0 by flow within `cut`: down its main path and up
    every branch above it, never into or through a lake's path (a flowline in a lake has no links: lake water)."""
    _, dn, km, lake, up = net
    if h0 in lake:
        return {}
    out = {h0: 0.0}
    h, d_ = h0, 0.0
    while True:                         # down
        nxt = dn.get(h)
        if nxt is None or nxt not in km or nxt in out or nxt in lake:
            break
        d_ += km[h] / 2 + km[nxt] / 2
        if d_ > cut:
            break
        out[nxt] = d_
        h = nxt
    stack = [(h0, 0.0)]                 # up
    while stack:
        h, d_ = stack.pop()
        for u_ in up.get(h, ()):
            e = d_ + km.get(h, 0) / 2 + km.get(u_, 0) / 2
            if u_ in km and u_ not in lake and e <= cut and (u_ not in out or out[u_] > e):
                out[u_] = e
                stack.append((u_, e))
    return out


def _near_test(rec, used, write=True):
    """The near-site correction's leave-one-out test on the map's own sites (module text at NEAR_KM): each site is
    corrected by the others' leave-one-out misses, the error compared with the fit's own. Writes the sites' misses
    against the full fit to NEAR for near_correction(). -> {"near": {...}}"""
    if not rec.get("ok") or "terms" not in rec or "group" in rec or "comid" not in used or not os.path.exists(f"{SHARED}/flow/nhdplus_v2.gpkg"):
        return {}
    d = used[(used["area"] == AREA) & used.comid.notna()].copy()
    terms = rec["terms"]
    c = _cols(d.air, d.elev, d.da_km2, d.lake)
    X = np.column_stack([np.ones(len(d))] + [np.asarray(c[t], float) for t in terms])
    ok = np.isfinite(X).all(1)
    d, X = d[ok], X[ok]
    y, w = d.w.to_numpy(float), d.wt.to_numpy(float)
    zero = np.zeros(len(d))
    credit = _estimate(rec, zero, zero, zero, zero, d.carb) - _estimate(rec, zero, zero, zero, zero)   # the limestone credit
    loo = np.array([X[i] @ wls(np.delete(X, i, 0), np.delete(y, i), np.delete(w, i)) for i in range(len(y))]) + credit
    r_loo = y - loo
    r_fit = y - _estimate(rec, d.air, d.elev, d.da_km2, d.lake, d.carb)
    rel = w / w.max()
    la = np.log10(np.clip(d.da_km2.to_numpy(float), 0.1, None))
    net = _network()
    h = [net[0].get(int(c_)) for c_ in d.comid]
    links = [_reach(h_, net) if h_ is not None else {} for h_ in h]
    corr, weight = np.zeros(len(d)), np.zeros(len(d))
    for i in range(len(d)):
        num_, den = 0.0, NEAR_K0
        for j in range(len(d)):
            if j != i and h[j] is not None and h[i] in links[j]:
                k = np.exp(-(links[j][h[i]] / NEAR_KM) ** 2) * rel[j] * _size_k(la[i], la[j])
                num_, den = num_ + k * r_loo[j], den + k
        corr[i], weight[i] = num_ / den, den - NEAR_K0
    # the warming half is taken where, at this map's own sites, it gates no more creeks measured under the warm gate
    # than the fit alone does (the score marks water down only where that is near-certain)
    try:
        from scoring import WARM_GATE_F
    except ImportError:
        WARM_GATE_F = 74
    gate = (WARM_GATE_F - 32) * 5 / 9
    cool = y < gate
    with_warm = _near_rule(corr, weight, True)
    gated_cool = lambda c_: int((cool & (loo + c_ >= gate)).sum())
    warm = gated_cool(with_warm) <= gated_cool(0.0)
    corr = with_warm if warm else _near_rule(corr, weight, False)
    before = float(np.sqrt(np.sum(w * r_loo ** 2) / np.sum(w)))
    after = float(np.sqrt(np.sum(w * (r_loo - corr) ** 2) / np.sum(w)))
    if write:
        pd.DataFrame(dict(comid=d.comid.astype("int64"), name=d["name"], miss=np.round(r_fit, 3), rel=np.round(rel, 4),
                          da_km2=d.da_km2.round(2))) \
            .to_csv(NEAR + ".tmp", index=False)
        os.replace(NEAR + ".tmp", NEAR)
    return {"near": dict(km=NEAR_KM, k0=NEAR_K0, warm_k=NEAR_WARM_K, size=NEAR_SIZE, sites=int(len(d)),
                         rmse_loo=[round(before, 3), round(after, 3)], used=bool(after < before), warms=bool(warm),
                         gated_cool=[gated_cool(0.0), gated_cool(with_warm)])}


def _size_k(la, lb):
    """The weight for two streams' sizes (log10 drainage km2); 1 where either isn't known."""
    return float(np.exp(-((la - lb) / NEAR_SIZE) ** 2)) if np.isfinite(la) and np.isfinite(lb) else 1.0


def _near_rule(corr, weight, warms=True):
    """A correction as used: cooling always, warming only on evidence weighing NEAR_WARM_K or more, and only on a map
    whose test takes the warming half (warms)."""
    corr = np.asarray(corr, float)
    return np.where((corr > 0) & (~np.asarray(warms, bool) | (np.asarray(weight) < NEAR_WARM_K)), 0.0, corr)


def near_correction(comids, km2=None):
    """C to add to each reach's estimate (comids: the reaches' NHDPlus V2 comids, 05b's; km2: their drainage, as the
    estimate's size term reads it): the misses of the fit at the measured sites linked to it by flow, as the module text
    at NEAR_KM says; 0 where none is, or where the map's test didn't take the correction."""
    return near_detail(comids, km2)["near_c"].to_numpy(float)


def near_detail(comids, km2=None):
    """near_correction() with what it rests on: per reach, near_c (C), weight (sum of k), and the measured site that
    weighs most in it: site, site_miss_c (what the fit misses there, C), site_km (flow distance)."""
    comids = np.asarray(pd.to_numeric(pd.Series(comids), errors="coerce"), float) if comids is not None else np.zeros(0)
    n = len(comids)
    out = pd.DataFrame(dict(near_c=np.zeros(n), weight=np.zeros(n), site=[None] * n, site_miss_c=np.nan, site_km=np.nan))
    rec = fit_record()
    if not rec or not rec.get("ok") or not rec.get("near", {}).get("used") or not os.path.exists(NEAR) or not n:
        return out
    warms = rec["near"].get("warms", True)
    sites = pd.read_csv(NEAR)
    net = _network()
    links = {}                     # hydroseq -> [(k without size, site row)]
    for j, c_ in enumerate(sites.comid):
        h0 = net[0].get(int(c_))
        if h0 is not None:
            for h_, d_ in _reach(h0, net).items():
                links.setdefault(h_, []).append((np.exp(-(d_ / NEAR_KM) ** 2) * sites.rel.iat[j], j, d_))
    ls = np.log10(np.clip(sites.da_km2.to_numpy(float), 0.1, None)) if "da_km2" in sites else np.full(len(sites), np.nan)
    lr = np.log10(np.clip(np.asarray(km2, float), 0.1, None)) if km2 is not None else np.full(n, np.nan)
    hs = net[0]
    for i, c_ in enumerate(comids):
        h_ = hs.get(int(c_)) if np.isfinite(c_) else None
        if h_ not in links:
            continue
        num_, den, top = 0.0, 0.0, (0.0,)
        for k, j, d_ in links[h_]:
            k = k * _size_k(lr[i], ls[j])
            num_, den = num_ + k * sites.miss.iat[j], den + k
            if k > top[0]:
                top = (k, sites["name"].iat[j], sites.miss.iat[j], d_)
        if den > 0:
            out.loc[i, ["near_c", "weight", "site", "site_miss_c", "site_km"]] = [
                float(_near_rule(num_ / (NEAR_K0 + den), den, warms)), den, *top[1:]]
    return out


NAMES = {"air": "August air (C)", "elev_km": "elevation (km)", "log_area": "log10 drainage area (km2)",
         "lake": "share of the drainage that comes through a lake within 200 m upstream (fading out on rivers of 50 to 500 km2)"}


if __name__ == "__main__":
    rec, d, left = fit()
    if "terms" in rec:
        print(f"{AREA}: water = {rec['intercept']:.2f} " + " ".join(f"{k:+.2f} x {NAMES[t]}" for t, k in rec["coef"].items()))
        if "group" in rec:
            print(f"  no fit with skill on this map's own sites: this is the fit on the {rec['group']} maps' {rec['sites']} sites "
                  f"({rec['sites_by_area']}; leave-one-out RMSE {rec['rmse_group']} C, spread {rec['sd_group']} C)")
            print(f"  on this map's own {rec['own_sites']} sites it is off by {rec['rmse_loo']} C (their spread {rec['sd_sites']} C)")
        else:
            print(f"  {rec['sites']} sites (spread {rec['sd_sites']} C); leave-one-out RMSE {rec['rmse_loo']} C"
                  + ("" if rec["ok"] else f" -- NO SKILL (needs <= {SKILL} x the spread): no estimate, every reach takes the sites' mean"))
        print("  fitted over " + "; ".join(f"{NAMES[t]} {a}..{b}" for t, (a, b) in rec["ranges"].items()))
    else:
        print(f"{AREA}: no predictor set with physically sensible signs; no estimate")
    if "near" in rec:
        nr = rec["near"]
        print(f"  measured creeks nearby on the same stream: leave-one-out {nr['rmse_loo'][0]} -> {nr['rmse_loo'][1]} C on "
              f"{nr['sites']} sites: " + ("used" if nr["used"] else "not used (no gain on this map)")
              + ("" if not nr["used"] else ", cooling and warming" if nr.get("warms") else ", cooling only (warming would gate "
                 f"{nr['gated_cool'][1]} sites measured under the warm gate, the fit alone {nr['gated_cool'][0]})"))
    print("  sites by source: " + ", ".join(f"{k} {v}" for k, v in d["source"].value_counts().items()))
    print("  left out (over 30 C, or far off the first fit):", ", ".join(f"{n} ({w:.1f} C)" for n, w in zip(left.name, left.w)) or "none")
    print(f"  written to {FIT}")
