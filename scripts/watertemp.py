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
  air       PRISM August mean air temperature (1991-2020 normal, 800 m)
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
Which summers the map means (2026-12-29; the switch SUMMERS, "off" until the owner decides). Off, everything is as above:
the fit stands for the summers its readings happen to come from. On, it stands for a normal summer of 1991-2020 ("normal")
or one of the last ten ("recent"), and twelve parts are tried, each used on a map only where thermometers it never saw
gain 1 % or more by it (_choose, _near_test, _own_test, _older_test: the same test on every map; all but the last three with whole
creeks left out and with 25-mile squares left out, and both must gain; near_air at sites with another one near, on_site at
sites with other summers, older_on_site at places measured in both times).
  lakes_out the fit leaves out the sites that stand in a lake the map draws (in_lake): agencies file lake buoys and boat
            ramps as streams (36 of Los Angeles' 291 sites). No test counts them, and none is a reach's own thermometer
  own_air   the fit reads each site's temperature in a normal summer (`wn`), not the readings as they are. A single
            reading is put on a normal summer's middle of the day: less AIR_DAY per C its last three days' air lay above
            the normal, less HOUR_C per hour past MID_HOUR. A logger's summers are put on the normal by how far their
            July-August air lay from it (summerair.py) times the map's slope (summer_slope)
  level     without own_air: only the fit as a whole is moved by what its readings lay above the normal on average
            (-0.4 to +0.5 F a map: `read_air`)
  dams_out  the fit leaves out the sites below a dam of 25 ft or more on their river (_dam_above): the lake above makes their
            water, not their air and size. No test counts them. A logger whose own source names the dam above it is never in
            the fit (California's licence studies: with 84 of them the Feather-Yuba fit missed its other creeks by more)
  more      readings the fit never saw: USGS thermometers without a daily mean, USGS's hand temperatures since March 2024
            (tempsites.usgs_more, usgs_hand), single readings out of reports and other services (added_readings)
  older     the places measured before 1995 only, from 1950 on, each summer moved to a normal one by its own air
            (_sites_older): none where a newer record stands on the stretch, or from before a dam above it was built
  wet       the wetness index of the site's watershed (EPA StreamCat, wetness()): flat wet ground runs warmer
  bfi       the share of its flow that comes out of the ground (the base-flow index, EPA StreamCat, baseflow()): cooler
  lava      the share of its watershed on young lava (lava_at): the spring rivers of the High Cascades run 10 F colder than
            their elevation says
  near_air  the misses at measured sites that correct the reaches near them, taken from `wn` too
  on_site   the reach a thermometer stands on takes what it measured (as well as it is known, `rel`), where a logger stood
            for a summer or readings were taken in two or more (measured_on); held to summers the guess hadn't seen
  older_on_site  a stretch with no record since 1995 takes the one from before, each summer moved by its own air; held to the
            places measured in both times (_older_test). Never for the 74 F mark (_may_mark)
"recent" adds the slope times what the last ten summers' air lay above the normal, less what the readings' own summers
already lay above it where neither own_air nor level took that off (recent_shift): one figure a map. "recent_mark_normal":
the figure on the card, the cool-water part of the score and the calendar as "recent", the 74 F mark (scoring.warm_factor)
as "normal": a creek is marked down only where it is near certain to be too warm, and the shift is smaller than what an
estimate misses by. One fit file serves all three.
Readings by hand (a day here and there, by daylight) say less than a logger: those of a few summers speak for their stretch
only where no logger stands on the same river nearby (_logger_near: LOGGER_KM, HAND_SUMMERS), and readings can bring a reach over the 74 F mark only from
MARK_SUMMERS summers, the latest MARK_SINCE or later (_may_mark; scoring.py reads the mark's water without the others').

With config.WATER_REGIONAL "on" as well, a part or all of the estimate comes from one model learned from the thermometers of all
maps together (regionaltemp.py: air, height, size, slope, shade, ground water, lakes, dams, soils and paved ground of each stretch, and
the places near by), as much as the map's own hidden rivers gain by. This step then also writes the map's places for it
(water_temp_places.csv). The order: this step on every map, `python regionaltemp.py learn` once, then the steps after it.

Left out of a fit: sites with a median above GEOTHERMAL_C (hot-spring creeks: Warm Creek in San Bernardino reads
32-37 C), and sites far off the first fit (OUTLIER_MADS; e.g. two Connecticut logger records reading 9-10 C in
midsummer on lowland rivers).

With config.WATER_MEASURED "on" (2026-12-30) and SUMMERS off, the estimate stays as published and one thing is added: the
stretch a logger stands on shows what the logger measured, put on a normal summer by the air of the summers it stood there
(LOGGERS, written by this step after the fit: loggers(), in a process of its own with SUMMERS on, which reads more sources and
puts each on its own creek), most of the way: a record of one summer, or an old one, says less (_logger_weight). Readings by
hand stay what they were, sites the fit reads. Nothing passes to a neighbour: a logger the fit has not read (tempsites.added)
changes its own stretch alone. The 74 F mark reads the same figure; where the estimate is under 74 F a logger sets the mark from
LOGGER_SPARE_F over it on.

  ../.venv/bin/python watertemp.py        fit this AREA, print the check, write <area>/_shared/water_temp_fit.json
  ../.venv/bin/python watertemp.py loggers   (SUMMERS on) the table of what loggers measured alone: LOGGERS
  watertemp.estimate(air, elev, area)     the fitted estimate (NaN where an input is missing or the fit has no skill)
The Water Quality Portal downloads are cached for 30 days in <area>/_shared/cache (the same files
data/validate_heat.py uses).
"""
import html, itertools, os, re, json, time, datetime as dt, requests, rasterio, numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import box
from config import REGIONS, CRS, SHARED, NATIONAL, AREA, AREAS, A, RAW_ROOT, raw_dir, out_dir

FIT = f"{SHARED}/water_temp_fit.json"
SITES = f"{SHARED}/water_temp_sites.csv"     # this area's measured sites, for the fits of the maps it shares one with
GROUP = [a for a in AREAS if A.get("water_temp_group") and AREAS[a].get("water_temp_group") == A["water_temp_group"]] or [AREA]
CACHE = f"{SHARED}/cache"
from config import WATER_SUMMERS as SUMMERS     # "off" (as published), "normal", "recent" or "recent_mark_normal" (docstring)
if SUMMERS not in ("off", "normal", "recent", "recent_mark_normal"):
    raise SystemExit(f"WATER_SUMMERS={SUMMERS!r}: off, normal, recent or recent_mark_normal")
ON = SUMMERS != "off"
from config import WATER_REGIONAL
if WATER_REGIONAL not in ("off", "on") or (WATER_REGIONAL == "on" and not ON):
    raise SystemExit(f"WATER_REGIONAL={WATER_REGIONAL!r}: off, or on with WATER_SUMMERS on")
REGIONAL = WATER_REGIONAL == "on"      # one model for all maps (regionaltemp.py), beside this map's own fit or instead of it
from config import WATER_MEASURED
if WATER_MEASURED not in ("off", "on"):
    raise SystemExit(f"WATER_MEASURED={WATER_MEASURED!r}: off or on")
OWN = ON or WATER_MEASURED == "on"     # does a stretch with a thermometer of its own show what that measured (measured_on)?


def todays(mark=False):
    """Does the water temperature (`mark`: the one the 74 F mark reads, scoring.warm_factor) stand for the last ten
    summers? Else for a normal one of 1991-2020."""
    return SUMMERS == "recent" or (SUMMERS == "recent_mark_normal" and not mark)


GEOTHERMAL_C = 30.0     # site medians above this are hot springs, not climate
CARB_MIN_SITES = 5      # the limestone credit needs this many measured sites draining watersheds half or more limestone
CARB_GAIN = 0.01        # ... and its refit to miss the sites by this share less, leave-one-out (1 %: more than one site's
                        # noise; Lexington's 0.6 % is the gain of a term that sorts its spring runs from its warm creeks no
                        # better than chance)
CARB_SNAP = 4           # cells around a measured site's point where its channel is looked for (bedrock.carbonate_share)
OLD_ENDS = (1969, 1976, 1981, 1986, 1990)      # the older readings are asked for a few years at a time: the spans' last years
MIN_SITES = 25          # fewer measured sites than this: no fit (the score falls back to the air temperature alone)


def _cached(name, fetch, days=30):
    """A download kept `days`; when it can't be refreshed, the earlier one stays (netfetch.py: a dated NOTE)."""
    import netfetch
    os.makedirs(CACHE, exist_ok=True)
    p = f"{CACHE}/{name}"
    if not (os.path.exists(p) and time.time() - os.path.getmtime(p) < days * 86400):
        def refresh():
            fetch(p + ".tmp")
            os.replace(p + ".tmp", p)
        netfetch.keep_old(p, refresh, f"Water Quality Portal ({name})")
    return p


def _wqp(kind, bounds, older=False):
    """The Portal's stream temperatures in the box since 1995; older: those before (read with SUMMERS on only, _sites_older)."""
    import summerair, tempsites
    W, S, E, N = bounds
    # (the older ones a few years at a time: asked for Lexington's 45 years at once the Portal sent nothing in 15 minutes)
    ends = [y for y in OLD_ENDS if y < tempsites.START_YEAR - 1] + [tempsites.START_YEAR - 1]
    spans = [dict(startDateLo=f"01-01-{a}", startDateHi=f"12-31-{b}") for a, b in zip([summerair.FIRST] + [y + 1 for y in ends], ends)] \
        if older else [dict(startDateLo="01-01-1995")]
    def fetch(p):
        import netfetch
        with open(p, "wb") as f:
            for i, span in enumerate(spans):
                got = netfetch.fetch("GET", f"https://www.waterqualitydata.us/data/{kind}/search", tries=2, timeout=900, params=dict(
                    bBox=f"{W:.3f},{S:.3f},{E:.3f},{N:.3f}", characteristicName="Temperature, water", siteType="Stream",
                    **span, mimeType="csv", **({"dataProfile": "narrowResult"} if kind == "Result" else {})),
                    headers={"User-Agent": "stream-analysis/0.1 (personal GIS project)"}).content
                got = got if i == 0 else got.partition(b"\n")[2]             # (one header)
                f.write(got + (b"" if got.endswith(b"\n") or not got else b"\n"))
    return pd.read_csv(_cached(f"wqp_{kind.lower()}_temp{'_older' if older else ''}.csv", fetch, 365 if older else 30), low_memory=False)


PRISM = "ftp://prism.oregonstate.edu/normals/us/800m/tmean/monthly/prism_tmean_us_30s_202008_avg_30y"
def air_tif():
    """The PRISM August mean air temperature normal (1991-2020, 800 m) clipped to this area's ranges, in
    <area>/_shared. The national file (~58 MB, kept in _national for the other areas) is downloaded when missing;
    the clip is redone when ranges are added."""
    import urllib.request
    from rasterio.windows import from_bounds
    W, S, E, N = gpd.GeoSeries([box(*v["bbox"]).buffer(3000) for v in REGIONS.values()], crs=CRS).to_crs(4326).total_bounds
    p_ = f"{SHARED}/prism_tmean_aug.tif"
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


def measured_sites(more_sources=ON):
    """Stream sites in the area with July-August daytime water temperature readings: median `w`, count `n`, PRISM
    August air `air`, DEM elevation `elev`. Co-located station ids (same 3-decimal lat/lon) are one site. With SUMMERS on
    also `yrs` (its summers, tempsites.summers) and `wn`, the site's temperature in a normal summer (own air);
    more_sources: with the readings only read then."""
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
    more = tempsites.readings(bounds, more=more_sources, on=ON)
    if len(more):
        more["key"] = more.LatitudeMeasure.round(3).astype(str) + "," + more.LongitudeMeasure.round(3).astype(str)
        seen = set(zip(res.key, res.date.dt.date))
        more = more[[k not in seen for k in zip(more.key, more.date.dt.date)]]
        res = pd.concat([res, more], ignore_index=True)
    if ON:                              # (two creeks' stations at one spot are two sites)
        import siteplace
        res["key"] = siteplace.split(res.key, res.MonitoringLocationIdentifier, res.MonitoringLocationName)
    summer = res[res.date.dt.month.isin([7, 8])]
    site = summer.groupby("key").agg(w=("v", "median"), n=("v", "size"), name=("MonitoringLocationName", "first"),
                                     lat=("LatitudeMeasure", "first"), lon=("LongitudeMeasure", "first"),
                                     ids=("MonitoringLocationIdentifier", lambda s_: set(s_)),
                                     source=("src", "first"))
    if ON:
        site["yrs"] = tempsites.summers(summer.key, summer.date, summer.v)
        plain = summer.v - _above_normal(summer)
        site["wn"] = plain.groupby(summer.key).median()
        # a provider's daily means of OWN_DAYS days or more in a summer are a logger's, filed in the Portal (Knowlton
        # Brook's 124 days were counted as readings by hand until 2026-12-29): those days, by summer
        day = summer[summer["stat"].fillna(False).astype(bool)] if "stat" in summer else summer.iloc[:0]
        day = day.assign(d_=day.date.dt.normalize()).drop_duplicates(["key", "d_"])
        y = tempsites.summers(day.key, day.date, day.v) if len(day) else pd.Series(dtype=object)
        site["daily"] = y[[any(n >= OWN_DAYS for _, n, _ in tempsites.parse_summers(t)) for t in y]].reindex(site.index) if len(y) else None
        site["printed"] = _printed_at(site.ids, st)
    site = _with_loggers(site, bounds, more_sources)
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
    dev = plain - plain.groupby(summer.key).transform("median") if ON else summer.v - summer.groupby("key").v.transform("median")
    many = summer.groupby("key").v.transform("size") >= 3
    if ON:
        global SIGMA_RAW2
        raw = summer.v - summer.groupby("key").v.transform("median")
        SIGMA_RAW2 = float((1.4826 * np.median(np.abs(raw[many]))) ** 2) if many.any() else float("nan")
    SIGMA_W2 = float((1.4826 * np.median(np.abs(dev[many]))) ** 2) if many.any() else float("nan")
    return pts


SIGMA_W2 = SIGMA_RAW2 = float("nan")
AIR_DAY = 0.5           # C a daytime reading runs warmer per C the last three days' air lay above the summer normal: within
                        # sites with 4+ readings, 0.50-0.58 on the five eastern maps measured (2026-12-29). With this and
                        # HOUR_C taken out, a site's readings scatter less on 12 of the 14 maps, more on LA and Shasta-Lassen
HOUR_C, MID_HOUR = 0.25, 12.5    # C it runs warmer per hour later in the day (1.4-1.9 C from 10:00 to 16:00), and the middle of
                        # the 07:00-18:00 the readings are kept in: the median of them all matches the day's mean (tempsites.py)
SUMMER_SLOPE, SUMMER_K = 0.75, 60   # C a logger's July-August runs warmer per C its summer's air lay above the normal: the 14
                        # maps' loggers together; a map's own slope counts by its number of summers against SUMMER_K


def _above_normal(r):
    """C each summer reading of r (date, hour, stat) lay above what it would have read at the middle of the day in a
    normal summer: AIR_DAY x its last three days' air, HOUR_C x the hours past MID_HOUR (single readings only). Before the
    daily air's first year the summer's own air instead."""
    import summerair
    air = summerair.days(r.date)
    late = ((r["hour"] + 0.5 - MID_HOUR).clip(7.5 - MID_HOUR, 18.5 - MID_HOUR) if "hour" in r else pd.Series(np.nan, index=r.index))
    late = late.where(~r["stat"].fillna(False).astype(bool)) if "stat" in r else late
    y = r.date.dt.year
    old = SUMMER_SLOPE * y.map(summerair.summer()).astype(float)
    return (AIR_DAY * pd.Series(np.asarray(air, float), index=r.index)).fillna(old).fillna(0.0) + (HOUR_C * late).fillna(0.0)


def summer_slope(yrs):
    """C the water of this map's loggers runs warmer in a summer whose July-August air is 1 C warmer: within thermometers
    with 3+ summers of 40+ days (yrs: tempsites.summers texts), drawn to SUMMER_SLOPE where there are few. -> (slope,
    thermometers, summers, their own slope)"""
    import summerair, tempsites
    dep = summerair.summer()
    x = pd.DataFrame([(i, dep.get(y, np.nan), w) for i, t in enumerate(yrs) for y, n, w in tempsites.parse_summers(t) if n >= 40],
                     columns=["i", "a", "w"]).dropna()
    x = x[x.groupby("i").w.transform("size") >= 3] if len(x) else x
    if not len(x):
        return SUMMER_SLOPE, 0, 0, float("nan")
    a, w = x.a - x.groupby("i").a.transform("mean"), x.w - x.groupby("i").w.transform("mean")
    own = float((a * w).sum() / max((a * a).sum(), 1e-9))
    return (len(x) * own + SUMMER_K * SUMMER_SLOPE) / (len(x) + SUMMER_K), int(x.i.nunique()), int(len(x)), own


SLOPE = None            # summer_slope() of the last measured_sites()
LOGGER_SAME_M = 100     # a Water Quality Portal site this near a logger site is the same spot


def _with_loggers(site, bounds, more_sources=ON):
    """The Water Quality Portal's sites (site: by key) with the continuous loggers' sites (tempsites.py) added: a
    logger's summer of daily means stands for its spot, so the Portal's readings there (under the logger's own id, or
    within LOGGER_SAME_M) give way to it. Two loggers at one spot: the one with more days."""
    import tempsites
    lg = tempsites.logger_sites(bounds, years=ON, more=more_sources)
    if ON:
        import summerair
        global SLOPE
        SLOPE = summer_slope(lg.yrs[lg.source != "usgs_more"]) if len(lg) else summer_slope([])
        dep = summerair.summer()
        dt_ = [[(dep.get(y, 0.0), n) for y, n, _ in tempsites.parse_summers(t)] for t in (lg.yrs if len(lg) else [])]
        lg["wn"] = lg.w - SLOPE[0] * np.array([np.average([a for a, _ in v], weights=[n for _, n in v]) if v else 0.0 for v in dt_])
    if not len(lg):
        return site if ON else site.drop(columns="ids")
    lg = lg.assign(key=lg.lat.round(4).astype(str) + "," + lg.lon.round(4).astype(str) + ":" + lg.source)
    # (usgs_more's thermometers, most of them decades old, only where no other logger stood, however many their days)
    lg = lg.assign(old=lg.source.eq("usgs_more")).sort_values(["old", "n"], ascending=[True, False]) if ON \
        else lg.sort_values("n", ascending=False)
    lg = lg.drop_duplicates("key").set_index("key")
    pl = gpd.GeoSeries(gpd.points_from_xy(lg.lon, lg.lat), crs=4326).to_crs(CRS)
    pw = gpd.GeoSeries(gpd.points_from_xy(site.lon, site.lat), crs=4326).to_crs(CRS)
    if ON:           # (those of before START_YEAR are _sites_older's)
        now_ = np.array([not o or any(y >= tempsites.START_YEAR for y, *_ in tempsites.parse_summers(t)) for o, t in zip(lg.old, lg.yrs)], bool)
        lg, pl = lg[now_], pl[now_]
    if ON and lg.old.any():
        speaks = _newest_speaks(site, pw, lg, pl)
        lg, pl = lg[speaks], pl[speaks]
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
    if ON:
        lg = lg.assign(ids=[{i} for i in lg["id"].astype(str)], daily=None,
                       printed=lg["id"].astype(str).map(_printed(pd.read_csv(f"{CACHE}/wqp_station_temp.csv", low_memory=False))))
    return pd.concat([site[~(near | same.to_numpy())] if ON else site[~(near | same.to_numpy())].drop(columns="ids"),
                      lg[["w", "n", "name", "lat", "lon", "source"] + (["yrs", "wn", "ids", "daily", "printed"]
                                                                       + (["dam"] if "dam" in lg else []) if ON else [])]])


def _newest_speaks(site, pw, lg, pl):
    """Which loggers of lg stay: not those of usgs_more (`old`: most of them decades old) that would push out a newer record at
    their spot: a Portal site under the same id or within LOGGER_SAME_M whose last summer is later than the logger's last
    with OWN_DAYS days since START_YEAR (Fishpond Creek, the James at Bent Creek; 2026-12-29)."""
    import tempsites
    out = np.zeros(len(lg), bool)
    last = np.array([max([y for y, *_ in tempsites.parse_summers(t) if y >= tempsites.START_YEAR], default=0) for t in site.yrs])
    for i in np.flatnonzero(lg.old.to_numpy()):
        own = max([y for y, n, _ in tempsites.parse_summers(lg.yrs.iat[i]) if y >= tempsites.START_YEAR and n >= OWN_DAYS], default=0)
        here = np.asarray(pw.distance(pl.iat[i]) <= LOGGER_SAME_M) | site.ids.map(lambda s_: lg["id"].iat[i] in s_).to_numpy(bool)
        out[i] = bool(here.any()) and last[here].max() > own
    return ~out


def _printed(st):
    """The drainage (km2) the agencies print for the Portal's stations st, by station id; the ones without are left out."""
    if "MonitoringLocationIdentifier" not in st:
        st = st.reset_index()
    v, u = (st.get(f"DrainageAreaMeasure/Measure{x}", pd.Series(np.nan, index=st.index)) for x in ("Value", "UnitCode"))
    u = u.astype(str).str.lower().str.strip()
    km2 = pd.to_numeric(v, errors="coerce") * np.select([u.isin(["sq mi", "mi2", "sqmi"]), u.eq("ac"), u.isin(["sq km", "km2"]), u.eq("ha")],
                                                        [2.58999, 0.00404686, 1.0, 0.01], np.nan)
    k = st.MonitoringLocationIdentifier.astype(str)
    return km2[km2 > 0].groupby(k[km2 > 0]).first()


def _printed_at(ids, st):
    """The drainage printed for the first of each site's stations (ids: a set a site) that has one."""
    p = _printed(st)
    return [next((float(p[i]) for i in sorted(map(str, x)) if i in p.index), np.nan) for x in ids]


# predictors a fit may use, with the sign physics allows: warmer air -> warmer water, higher -> cooler,
# a bigger stream -> warmer (small brooks stay near groundwater temperature; rivers take the sun and the ponds)
# and one fed through a lake -> warmer (a lake's outlet runs at its surface temperature)
# and one on flat, wet ground -> warmer (slow, open water): the wetness index, with SUMMERS on
# and one fed by springs -> cooler: the share of its flow that is groundwater (the base-flow index), its watershed's share on
# young lava; both with SUMMERS on
TERMS = {"air": +1, "elev_km": -1, "log_area": +1, "lake": +1, "wet": +1, "bfi": -1, "lava": -1}
GROUND = ("wet", "bfi", "lava")      # what a fit may read of a site's watershed beside its size, each a part the map tries
# what a card says the estimate reads (06_map.py), a line for every term
TERM_WORDS = {"air": "air temperature", "elev_km": "elevation", "log_area": "stream size", "lake": "how close a lake lies upstream",
              "wet": "how flat and wet its watershed is", "bfi": "how much of its flow is groundwater", "lava": "how much of its watershed is young lava"}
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


def _ground_of(d):
    """The GROUND columns a table of sites carries, None without one."""
    c = [k for k in GROUND if k in d]
    return d[c] if c else None


def _cols(air, elev, area, lake=None, ground=None):
    return {"air": np.asarray(air, float), "elev_km": np.asarray(elev, float) / 1000,
            "log_area": np.log10(np.clip(np.asarray(area, float), 0.5, None)),
            "lake": np.full(len(np.asarray(air)), np.nan) if lake is None else np.asarray(lake, float),
            **({} if ground is None else {k: np.asarray(ground[k], float) for k in ground})}


def _cols_of(d):
    """_cols() of a table of sites (its GROUND columns where the map's fit may use them)."""
    return _cols(d.air, d.elev, d.da_km2, d.lake, _ground_of(d))


def wls(X, y, w):
    """Weighted least squares."""
    s_ = np.sqrt(w)
    return np.linalg.lstsq(X * s_[:, None], y * s_, rcond=None)[0]


def loo_rmse(X, y, w=None):
    w = np.ones(len(y)) if w is None else w
    if ON:                             # the same figure without a fit per site (the hat matrix): _choose runs hundreds
        s_ = np.sqrt(w)
        q, _ = np.linalg.qr(X * s_[:, None])
        err = (y - X @ wls(X, y, w)) / np.clip(1 - (q ** 2).sum(1), 1e-9, None)
        return float(np.sqrt(np.sum(w * err * err) / np.sum(w)))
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
    c = _cols_of(d)
    y, out = d.w.values, []
    w = d.wt.values if "wt" in d else np.ones(len(d))
    more = [k for k in GROUND if k in c]
    more = [q for n in range(1, len(more) + 1) for q in itertools.combinations(more, n)]
    for terms in sets or (SETS + [q for m in more for q in [m] + [s + m for s in SETS]]):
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
    c = _cols_of(dd)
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
        c = _cols_of(d)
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
    if write:
        import measured                # every site as measured, with its winter and chemistry: scoring.py's tailwaters, streamtype.py
        measured.build(pts, gpd.GeoSeries([box(*v["bbox"]).buffer(3000) for v in REGIONS.values()], crs=CRS).to_crs(4326).total_bounds)
    if ON:
        return _fit_on(write)
    pts = _inputs(pts)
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


def _inputs(pts):
    """The measured sites with what the fit reads at each: drainage, lake term, limestone share, noise of a reading."""
    if ON:
        pts = _placed(pts)
    else:
        pts["da_km2"], pts["comid"] = area_at(pts, comid=True)
    pts["lake"] = lake_at(pts)
    pts["carb"] = carb_at(pts)
    pts["sigma_w2"] = SIGMA_W2
    pts["area"] = AREA
    return pts


def _drawn():
    """The map's reaches (geometry in CRS, name_, area_ km2, comid), from 05_score.py, 05c_drainages.py and 05b_flow.py;
    None where a range has none yet."""
    from config import MAP_OUT
    out = []
    for r in REGIONS:
        f = [f"{MAP_OUT}/{r}/{n}" for n in ("streams_scored.gpkg", "area_streams.csv", "flow_streams.csv")]
        if not all(os.path.exists(p) for p in f):
            print(f"NOTE: no {', '.join(os.path.basename(p) for p in f if not os.path.exists(p))} for {r}: its stations go by NHDPlus's lines alone")
            continue
        g = gpd.read_file(f[0], columns=["sid", "name"]).merge(pd.read_csv(f[1], usecols=["sid", "area_full_km2"]), on="sid") \
            .merge(pd.read_csv(f[2], usecols=["sid", "comid"]).drop_duplicates("sid"), on="sid", how="left")
        out.append(g.to_crs(CRS).rename(columns=dict(name="name_", area_full_km2="area_")))
    return pd.concat(out, ignore_index=True).drop_duplicates("sid").reset_index(drop=True) if out else None


def _placed(pts):
    """The sites on the stretch each stands on (siteplace.py: the drawn reach nearest to it that doesn't contradict its name,
    its code or its stated drainage): da_km2, comid, water (the reach's name) and drawn (is it one of the map's?).
    A site that can't be told, or whose name and place disagree, is left out: it speaks for nothing."""
    import siteplace
    v2 = gpd.read_file(f"{SHARED}/flow/nhdplus_v2.gpkg")
    v2 = v2[v2.ftype.isin(["StreamRiver", "ArtificialPath"])].drop_duplicates("comid").to_crs(CRS)[["comid", "gnis_name", "totdasqkm", "geometry"]] \
        .rename(columns=dict(gnis_name="name_", totdasqkm="area_")).reset_index(drop=True)
    g = _drawn()
    st = pd.read_csv(f"{CACHE}/wqp_station_temp.csv", low_memory=False,
                     usecols=["MonitoringLocationIdentifier", "LatitudeMeasure", "LongitudeMeasure"]).set_axis(["id", "lat", "lon"], axis=1)
    bad = siteplace.copies(st)
    copy = pts.ids.map(lambda s_: bool(s_) and set(s_) <= bad).to_numpy(bool)
    pts = pts[~copy].copy()
    at = siteplace.place(pts, v2.iloc[:0] if g is None else g, v2)
    # (a reach NHDPlus doesn't have takes the line of the river below it in 05b_flow.py: no line of its own to pass a miss along)
    line = at.comid.map(v2.set_index("comid").area_)
    with np.errstate(divide="ignore", invalid="ignore"):
        far = np.abs(np.log(np.maximum(at.area.astype(float), 0.1) / np.maximum(line.astype(float), 0.1))) > np.log(siteplace.FIT)
    pts["da_km2"], pts["comid"] = at.area.astype(float), at.comid.where(~far).astype(float)
    pts["comid"] = pts.comid.fillna(_same_line(pts.geometry, at.water, pts.da_km2, v2))
    pts["water"], pts["drawn"] = at.water, at.drawn.to_numpy(bool)
    no = at[~at.ok]
    print(f"stations on their stretch: {int(at.ok.sum()):,} ({int((at.ok & at.drawn).sum()):,} on the map's own reaches); left out {len(no) + int(copy.sum())}: "
          + "; ".join(f"{k} {v}" for k, v in [*no.why.value_counts().items(), *([("a copy standing elsewhere than its original", int(copy.sum()))] if copy.any() else [])]))
    return pts[at.ok.to_numpy(bool)].copy()


def _same_line(points, water, km2, v2):
    """The comid of NHDPlus's own line of the river each point stands on, where the reach has none that fits (05b_flow.py's
    was a line far off, or none: the Yuba below Englebright Dam): the nearest within siteplace.V2_M that drains the same
    (SAME times) and bears no other name; NaN where there is none."""
    import shapely, siteplace
    i, j = shapely.STRtree(v2.geometry.values).query(points.values, predicate="dwithin", distance=siteplace.V2_M)
    t = pd.DataFrame(dict(i=i, a=np.asarray(water, object)[i], b=v2.name_.to_numpy(object)[j], c=v2.comid.to_numpy(float)[j],
                          d=shapely.distance(points.values[i], v2.geometry.values[j]),
                          far=np.abs(np.log(np.maximum(v2.area_.to_numpy(float)[j], 0.1) / np.maximum(np.asarray(km2, float)[i], 0.1)))))
    t = t[(t.far <= np.log(siteplace.SAME)) & (t.a.isna() | t.b.isna() | (t.a == t.b))].sort_values("d").drop_duplicates("i").set_index("i").c
    return pd.Series(t.reindex(range(len(points))).to_numpy(float), index=points.index)


FOLDS = 60               # at most this many groups of creeks are left out one after the other
SQUARE_M = 40234         # ... and squares of 25 miles
PART_GAIN = 0.01         # a part is used where the hidden sites' error falls by this share or more in both tests (as CARB_GAIN)


def _creeks(d):
    """One label per site for the hidden test: its river's whole line on NHDPlus V2 (levelpathi), joined where two sites
    are one thermometer under two names (within 150 m, or within 1 km with the same summers' medians)."""
    import shapely, tempsites
    p = pd.read_csv(f"{SHARED}/flow/nhdplus_v2_paths.csv").drop_duplicates("comid").set_index("comid").levelpathi
    path = d.comid.map(p).astype(float)
    path = path.where(path.notna(), -1.0 - np.arange(len(d))).to_numpy()
    xy = gpd.GeoSeries(gpd.points_from_xy(d.lon, d.lat), crs=4326).to_crs(CRS).values
    yr = [{y: w for y, n, w in tempsites.parse_summers(t) if n >= 20} for t in d.yrs]
    up = {}

    def top(a):
        while a in up:
            a = up[a]
        return a
    for i, j in zip(*shapely.STRtree(xy).query(xy, predicate="dwithin", distance=1000)):
        if i < j and top(path[i]) != top(path[j]):
            both = yr[i].keys() & yr[j].keys()
            if xy[i].distance(xy[j]) <= 150 or (both and all(abs(yr[i][y] - yr[j][y]) <= 0.06 for y in both)):
                up[top(path[i])] = top(path[j])
    return pd.factorize(np.array([top(a) for a in path]))[0], xy


def hidden_groups(d):
    """(creek groups, square groups) of the sites d: what is left out together in the hidden test."""
    c, xy = _creeks(d)
    n = c.max() + 1
    if n > FOLDS:
        c = np.random.default_rng(0).permutation(np.arange(n) % FOLDS)[c]
    sq = pd.factorize(pd.Series([(int(p.x // SQUARE_M), int(p.y // SQUARE_M)) for p in xy]))[0]
    return c, sq


def _level(rec, used, wn):
    """C the readings of the fit's sites lie above what they would read in a normal summer, on average, taken off the fit
    (its intercept)."""
    c = float(np.average(used.w - wn.loc[used.index], weights=used.wt))
    for k in ("intercept", "mean_sites"):
        if k in rec:
            rec[k] = round(rec[k] - c, 3)
    return c


def hidden(d, group, wn, only=None, at=None):
    """The fit's guess at every site of d from the sites of other groups only (the fit alone: no neighbours' misses); wn:
    the sites' normal summers for the level part, None without it; only: just these groups; at: what is read at each site
    (_as_drawn(d): its stretch as a card's estimate reads it), None: what was read at the site itself."""
    out, q = np.full(len(d), np.nan), d if at is None else at
    for g in np.unique(group) if only is None else only:
        te = group == g
        rec, used, _ = _fit_sites(d[~te])
        if not rec["ok"]:
            out[te] = rec["mean_sites"]
            continue
        if wn is not None:
            _level(rec, used, wn)
        rec.update(_carb_credit(rec, used))
        if _ground_of(d) is not None:
            rec["summers"] = {f"{k}_mid": float(d[k].median()) for k in _ground_of(d)}
        out[te] = _estimate(rec, q.air[te], q.elev[te], q.da_km2[te], q.lake[te].fillna(0.0), q.carb[te],
                            _ground_of(q[te]))      # (no reach at the site: a creek with no lake above)
    return out


PARTS = ("lakes_out", "dams_out", "own_air", "level", "more", "older", *GROUND)
IN_LAKE_M = 10.0         # a site this far inside a drawn lake's shore stands in the lake
SITE_COLS = ["w", "n", "name", "lat", "lon", "air", "elev", "da_km2", "lake", "carb", "sigma_w2", "area", "source", "comid", "yrs"]


def _choose(few, all_, old):
    """Which parts the fit takes on this map (module docstring), one after the other: PARTS. few / all_:
    its sites without and with the readings only read now; old: _sites_older(). Every fit is held to one yardstick, what each site would read at
    the middle of the day in a normal summer (`wn`), at the same sites, those of `few` the plain fit keeps, weighed as it
    weighs them. (Held to the readings as taken, with each site's own days' air given back to the own-air fit alone, that
    part seemed to gain 4-14 % on six of seven maps: nearly all of it was the weather leaving the yardstick, not a better
    map. 2026-12-29.) -> (parts, [[part, F before in creeks, squares, F after in creeks, squares, taken], ...])"""
    rec, used, _ = _fit_sites(few[SITE_COLS])
    judge = [i for i in used.index if i in all_.index and np.isfinite(used.da_km2[i]) and not few.in_lake[i] and not few["dam"][i]]
    truth, wt = few.wn.loc[judge].to_numpy(float), used.wt.loc[judge].to_numpy(float)
    every = pd.concat([all_, old]) if len(old) else all_
    groups = hidden_groups(every)
    at = {i: k for k, i in enumerate(every.index)}

    def error(parts):
        d = _read(few, all_, old, parts)
        x = _with_parts(d, parts)
        out = []
        for g in groups:
            p = pd.Series(hidden(x, g[[at[i] for i in x.index]], d.wn if parts["level"] else None), index=x.index).loc[judge].to_numpy(float)
            out.append(float(np.sqrt(np.average((truth - p) ** 2, weights=wt))))
        return out
    parts = dict.fromkeys(PARTS, False)
    now, log = error(parts), []
    for k in PARTS:
        if (k in GROUND and (k not in all_ or not all_[k].nunique() > 1)) or (k == "lava" and (all_.lava >= 0.5).sum() < LAKE_MIN_SITES) or (k == "older" and not len(old)) or (k == "level" and parts["own_air"]):
            continue
        new = error({**parts, k: True})
        take = all(b <= a * (1 - PART_GAIN) for a, b in zip(now, new))
        log.append([k, *(round(v * 1.8, 2) for v in now), *(round(v * 1.8, 2) for v in new), bool(take)])
        if take:
            parts[k], now = True, new
    return parts, log


def _with_parts(d, parts):
    """The sites as a fit with these parts reads them. (Never a logger whose source names the dam above it: California's
    licence studies stand below dams, and with the 84 of 2026-12-29 the Feather-Yuba fit missed its other creeks by more.)"""
    d = d[~d.dam_named.to_numpy(bool)]
    if parts["dams_out"]:
        d = d[~d["dam"].to_numpy(bool)]
    if parts["lakes_out"]:
        d = d[~d.in_lake]
    if parts["own_air"]:
        d = d.assign(w=d.wn, sigma_w2=d.sigma_n2)
    return d[SITE_COLS + [k for k in GROUND if parts[k]]]


def _in_lake(pts):
    """Does each site stand in a lake the map draws, IN_LAKE_M or more from its shore?"""
    import shapely
    lk = _lake_outlines()
    if lk is None or not len(lk):
        return np.zeros(len(pts), bool)
    inner = shapely.buffer(lk, -IN_LAKE_M)
    at = gpd.GeoSeries(gpd.points_from_xy(pts.lon, pts.lat), crs=4326).to_crs(CRS).values
    out = np.zeros(len(pts), bool)
    out[shapely.STRtree(inner).query(at, predicate="within")[0]] = True
    return out


def _sites_on(more):
    """measured_sites() with the fit's inputs, `wet`, the noise of a reading on its own air (sigma_n2) and as read, and `dam`:
    does it stand below a dam (_dam_above, or its source names one: dam_named)?"""
    return _finish(_inputs(measured_sites(more_sources=more)))


def _finish(pts):
    pts["dam_named"] = pts["dam"].eq(True).to_numpy(bool) if "dam" in pts else False
    below, year = _dam_above(pts)
    pts["dam"], pts["dam_year"] = below | pts.dam_named.to_numpy(bool), year
    if "older" not in pts:
        pts["older"] = False
    pts["sigma_n2"], pts["sigma_w2"] = SIGMA_W2, SIGMA_RAW2
    pts["in_lake"] = _in_lake(pts)
    for k, what, f in (("wet", "wetness index", lambda: wetness(pts.comid)), ("bfi", "base-flow index", lambda: baseflow(pts.comid)),
                       ("lava", "share on young lava", lambda: lava_at(pts))):
        try:
            v = pd.Series(np.asarray(f(), float), index=pts.index)
            pts[k] = v.fillna(v.median())
        except Exception as e:             # noqa: BLE001 (no answer and no copy: the fit goes without the term)
            print(f"NOTE: no {what} ({e}); the fit goes without it")
    d = pts.dropna(subset=["w", "wn", "air", "elev"])
    return d[d.w <= GEOTHERMAL_C]


OLD_NEAR_M = 500         # an older record this near a newer one, on water of its size and name, is the same stretch's


def _sites_older(newer):
    """The places measured in July-August before tempsites.START_YEAR only (summerair.FIRST on), each summer moved to a
    normal one by its own air, in _sites_on()'s columns, `older` True: the Portal's readings and the loggers of
    tempsites.older. `held`: a newer record (newer: _sites_on(True)) speaks for the same stretch; such a site is read by the
    test only (_older_test). None taken before a dam above it was built, or below one whose year isn't known: that river has
    gone."""
    import areaclip, shapely, siteplace, summerair, tempsites, wqprows
    area = gpd.GeoSeries([box(*v["bbox"]).buffer(3000) for v in REGIONS.values()], crs=CRS)
    bounds, dep, last = area.to_crs(4326).total_bounds, summerair.summer(), tempsites.START_YEAR - 1
    parts = []
    try:
        res, st = _wqp("Result", bounds, True), _wqp("Station", bounds, True).drop_duplicates("MonitoringLocationIdentifier").set_index("MonitoringLocationIdentifier")
        res = wqprows.readings(res, fahrenheit=True, daytime=True, lo=0, hi=40)
        res = res[res.date.dt.month.isin([7, 8]) & res.date.dt.year.between(summerair.FIRST, last)]
        res = res.join(st[["MonitoringLocationName", "LatitudeMeasure", "LongitudeMeasure"]], on="MonitoringLocationIdentifier")
        res["key"] = res.LatitudeMeasure.round(3).astype(str) + "," + res.LongitudeMeasure.round(3).astype(str)
        res["key"] = siteplace.split(res.key, res.MonitoringLocationIdentifier, res.MonitoringLocationName)
        site = res.groupby("key").agg(w=("v", "median"), n=("v", "size"), name=("MonitoringLocationName", "first"), lat=("LatitudeMeasure", "first"),
                                      lon=("LongitudeMeasure", "first"), ids=("MonitoringLocationIdentifier", lambda s_: set(s_)))
        site["yrs"], site["wn"] = tempsites.summers(res.key, res.date, res.v), (res.v - _above_normal(res)).groupby(res.key).median()
        day = res[res["stat"].fillna(False).astype(bool)]
        day = day.assign(d_=day.date.dt.normalize()).drop_duplicates(["key", "d_"])
        y = tempsites.summers(day.key, day.date, day.v) if len(day) else pd.Series(dtype=object)
        site["daily"] = y[[any(n >= OWN_DAYS for _, n, _ in tempsites.parse_summers(t)) for t in y]].reindex(site.index) if len(y) else None
        parts.append(site.assign(source="wqp", printed=_printed_at(site.ids, st)))
    except Exception as e:             # noqa: BLE001 (no answer and no copy: the newer records alone)
        print(f"NOTE: no Water Quality Portal readings before {last + 1} ({e})")
    lg = tempsites.older(bounds)
    if len(lg):
        y = [tempsites.parse_summers(t) for t in lg.yrs]
        lg["n"] = [sum(v[1] for v in q) for q in y]
        lg["w"] = [sum(v[1] * v[2] for v in q) / sum(v[1] for v in q) for q in y]
        lg["wn"] = [sum(v[1] * (v[2] - SLOPE[0] * dep.get(v[0], 0.0)) for v in q) / sum(v[1] for v in q) for q in y]
        lg = lg.assign(key=lg.lat.round(4).astype(str) + "," + lg.lon.round(4).astype(str) + ":" + lg.source, daily=None, printed=np.nan,
                       ids=[{i} for i in lg["id"].astype(str)]).sort_values("n", ascending=False).drop_duplicates("key").set_index("key")
        pl = gpd.GeoSeries(gpd.points_from_xy(lg.lon, lg.lat), crs=4326).to_crs(CRS)
        if parts:
            pw = gpd.GeoSeries(gpd.points_from_xy(parts[0].lon, parts[0].lat), crs=4326).to_crs(CRS)
            parts[0] = parts[0][np.asarray(pw.distance(pl.union_all()) > LOGGER_SAME_M)]
        parts.append(lg.drop(columns="id"))
    if not parts or not sum(map(len, parts)):
        return newer.iloc[:0].assign(held=False)
    site = pd.concat(parts)
    site.index = site.index.astype(str) + ":older"
    pts = gpd.GeoDataFrame(site, geometry=gpd.points_from_xy(site.lon, site.lat), crs=4326).to_crs(CRS)
    pts = pts[pts.intersects(area.union_all())]
    pts = pts[areaclip.inside(pts.geometry.values)].copy()
    pts["air"], pts["elev"], pts["older"] = air_at(pts), elev_at(pts), True
    pts = _finish(_inputs(pts))
    first = pts.yrs.map(lambda t: min(y for y, *_ in tempsites.parse_summers(t)))
    gone = pts["dam"].to_numpy(bool) & ~(pts.dam_year.to_numpy(float) < first.to_numpy(float))
    near = np.zeros(len(pts), bool)
    i, j = shapely.STRtree(newer.geometry.values).query(pts.geometry.values, predicate="dwithin", distance=OLD_NEAR_M)
    a, b = pts.iloc[i], newer.iloc[j]
    with np.errstate(divide="ignore", invalid="ignore"):
        size = np.abs(np.log(a.da_km2.to_numpy(float) / b.da_km2.to_numpy(float))) < np.log(2)
    near[i[size | (a.water.notna().to_numpy() & (a.water.to_numpy() == b.water.to_numpy()))]] = True
    held = near | pts.comid.isin(newer.comid.dropna()).to_numpy()
    print(f"places measured before {last + 1} only: {int((~held & ~gone).sum()):,} (left out: {int(held.sum()):,} on a stretch with a newer "
          f"record, {int((gone & ~held).sum())} from before a dam above them)")
    return pts.assign(held=held)[~gone]


OLD_PAIRS = 10           # places measured both before and since that make the test of the older records on their own stretch


def _older_test(d, read, every, held, wn, tau2):
    """Does a record of before START_YEAR say more of today's water at its own place than the estimate? At the places
    measured in both times (held; a logger or five readings since): the newer record against the fit without its creek, and
    against that drawn to the older record by its weight (rel). -> (F off before, after, places)"""
    import shapely
    new = every[~every.older.to_numpy(bool) & every.index.isin(read.index)]
    new = new[~new.in_lake & ~new["dam"].to_numpy(bool) & (~_by_hand(new) | (new.n >= 5))]
    if not len(held) or not len(new):
        return 0.0, 0.0, 0
    guess = pd.Series(hidden(d, hidden_groups(read.loc[d.index])[0], wn), index=d.index)
    i, j = shapely.STRtree(new.geometry.values).query(held.geometry.values, predicate="dwithin", distance=OLD_NEAR_M)
    a, b = held.iloc[i], new.iloc[j]
    t = pd.DataFrame(dict(o=a.index, old=a.wn.to_numpy(float), n=a.n.to_numpy(float), noise=a.sigma_n2.to_numpy(float), new=b.wn.to_numpy(float), m=b.n.to_numpy(float),
                          guess=guess.reindex(b.index).to_numpy(float), far=np.abs(np.log(a.da_km2.to_numpy(float) / b.da_km2.to_numpy(float)))))
    t = t[(t.far < OWN_SIZE) & t.guess.notna()].sort_values("m", ascending=False).drop_duplicates("o")
    if not len(t):
        return 0.0, 0.0, 0
    x = t.guess + tau2 / (tau2 + t.noise / t.n) * (t.old - t.guess)
    return float((t.guess - t.new).abs().mean()), float((x - t.new).abs().mean()), len(t)


def _read(few, all_, old, parts):
    """The sites a fit with these parts reads."""
    d = all_ if parts["more"] else few[few.index.isin(all_.index)]
    return pd.concat([d, old]) if parts.get("older") and len(old) else d


def _fit_on(write=True):
    """fit() with SUMMERS on: the same fit, on the parts this map takes; the record's `summers` says which, and what they
    gained at hidden sites. (No group fit: only the four Adirondack maps shared one, and they are archived.)"""
    import summerair
    few, all_ = _sites_on(False), _sites_on(True)
    if len(few) < MIN_SITES:
        raise SystemExit(f"{AREA}: only {len(few)} measured sites (need {MIN_SITES}); no water-temperature fit written")
    both = _sites_older(all_)
    held = both.held.to_numpy(bool)
    old, held = both[~held], both[held]
    parts, log = _choose(few, all_, old)
    read = _read(few, all_, old, parts) if parts["more"] or parts["older"] else few
    d = _with_parts(read, parts)
    rec, used, left = _fit_sites(d)
    base = read.loc[used.index]
    above = float(np.average(base.w - base.wn, weights=used.wt))        # what the readings lay above a normal summer ...
    level = _level(rec, used, base.wn) if parts["level"] else 0.0
    offset = 0.0 if parts["own_air"] or parts["level"] else above         # ... and what the fit still does
    rec["summers"] = dict(**parts, slope=round(SLOPE[0], 3), slope_from=[SLOPE[1], SLOPE[2], round(SLOPE[3], 3) if np.isfinite(SLOPE[3]) else None],
                          recent_air=round(summerair.recent(), 3), recent_years=[summerair.recent_years()[0], summerair.recent_years()[-1]],
                          read_air=round(above, 3), offset=round(offset, 3), test_f=log,
                          **{f"{k}_mid": round(float(d[k].median()), 3) for k in GROUND if parts[k]})
    rec.update(_carb_credit(rec, used))
    # the misses at measured sites nearby: from the readings as taken, or from what each site would read in a normal
    # summer, both on the fit's own level
    raw, norm = base.w - above + offset, base.wn + offset
    # (a record that ended before START_YEAR passes nothing on along its river)
    now_ = used[~used.index.isin(old.index)]
    a, b = (_near_test(rec, now_, False, o, norm, level).get("near") for o in (raw, norm))
    if a:
        take = b["rmse_loo"][1] <= a["rmse_loo"][1] * (1 - PART_GAIN)
        log.append(["near_air", round(a["rmse_loo"][1] * 1.8, 2), round(b["rmse_loo"][1] * 1.8, 2), bool(take)])
        rec["summers"]["near_air"] = bool(take)
        rec.update(_near_test(rec, now_, write, norm if take else raw, norm, level))
    wn = read.wn if parts["level"] else None
    rec["summers"]["hidden_f"] = _hidden_error(d, read, wn)
    # (a thermometer's own reach reads it whether or not the fit does, unless the fit threw it out as a bad record)
    # (and one of before START_YEAR for the stretches without a newer one, where places measured in both times say it helps)
    a, b, n = _older_test(d, read, all_, held, wn, max(float(np.median(1 / used.wt - used.sigma_w2 / used.n)), 0.1))
    take = n >= OLD_PAIRS and b <= a * (1 - PART_GAIN)
    if n:
        log.append(["older_on_site", round(a * 1.8, 2), round(b * 1.8, 2), bool(take)])
    rec["summers"]["older_on_site"], rec["summers"]["older_pairs"] = bool(take), n
    every = pd.concat([all_, old]) if take and len(old) else all_
    own = _own_sites(every[~every.in_lake], used, rec, left.index)
    # (what the on-site test can't see, holding each site to itself: does it speak for the right creek? None may contradict it)
    import siteplace
    wrong = [siteplace.disagree(*r) for r in own[["name", "water", "da_km2", "printed"]].itertuples(index=False, name=None)]
    for r, why in zip(own.itertuples(), wrong):
        if why:
            print(f"  {r.name}: {why}; it speaks for no stretch")
    rec["summers"]["on_site_contradicted"] = sum(map(bool, wrong))
    own = own[[not w for w in wrong]]
    half, full, sites = _own_test(d, read, own, wn)
    if sites:
        take = full <= half * (1 - PART_GAIN)
        log.append(["on_site", round(half * 1.8, 2), round(full * 1.8, 2), bool(take)])
        rec["summers"]["on_site"], rec["summers"]["on_site_sites"] = bool(take), sites
    if write and REGIONAL:
        _regional_places(all_, read, d, wn)
    if write:
        own.to_csv(MEASURED + ".tmp", index=False)
        os.replace(MEASURED + ".tmp", MEASURED)
        with open(FIT, "w") as f:
            json.dump(rec, f, indent=1)
    return rec, used, left


def _regional_places(all_, read, d, wn):
    """This map's measured places with all the model for all maps reads of them (regionaltemp.py: `python regionaltemp.py learn`
    makes it from every map's table), and what the map's own fit says of each with its river, or its square, hidden."""
    import shapely, regionaltemp
    from config import MAP_OUT
    t = all_.copy()
    groups, at = hidden_groups(read.loc[d.index]), _as_drawn(d, read)
    for k, g in zip(("own_river", "own_square"), groups):
        t[k] = pd.Series(hidden(d, g, wn, at=at), index=d.index).reindex(t.index)
    xy = gpd.GeoSeries(gpd.points_from_xy(t.lon, t.lat), crs=4326).to_crs(5070)
    t["x"], t["y"], t["path"] = xy.x.to_numpy(), xy.y.to_numpy(), _paths(t.comid)
    # the reach each stands on: its slope and shade
    g = _drawn()
    if g is not None:
        regionaltemp.streamcat(g.comid)        # (the whole map's now: the steps that score its reaches then ask nothing of the network)
        t["sid"] = _stands_on(t)
        f = [x for r in REGIONS for x in [f"{MAP_OUT}/{r}/streams_scored.gpkg"] if os.path.exists(x)]
        own = pd.concat([gpd.read_file(x, columns=["sid", "gradient_pct"], ignore_geometry=True) for x in f]).drop_duplicates("sid").set_index("sid")
        t["slope_pct"] = t.sid.map(own.gradient_pct)
        f = [x for r in REGIONS for x in [f"{MAP_OUT}/{r}/context_streams.csv"] if os.path.exists(x)]
        shade = [pd.read_csv(x, usecols=lambda c: c in ("sid", "canopy_pct"), low_memory=False) for x in f]
        shade = [x for x in shade if "canopy_pct" in x]
        t["canopy"] = t.sid.map(pd.concat(shade).drop_duplicates("sid").set_index("sid").canopy_pct) if shade else np.nan
    for k in ("sid", "slope_pct", "canopy", *GROUND):
        t[k] = t[k] if k in t else np.nan
    t["hand"], t["may_mark"] = _by_hand(t), _may_mark(t)
    # (the loggers of the last test, tempsites.added, have no say in what a map takes: they stay unseen)
    t["judge"] = ~t.dam.to_numpy(bool) & ~t.in_lake.to_numpy(bool) & np.isfinite(t.da_km2.to_numpy(float)) & t.own_river.notna().to_numpy() & t.source.ne("added").to_numpy()
    # (what the model says is judged where a card would say it: at the drawn stretch, read as a card's estimate reads it)
    s = stretches(t.sid.dropna()) if g is not None else None
    drawn = np.zeros(len(t), bool) if s is None else (t.sid.isin(s.index) & t.sid.map(s.air if s is not None else {}).notna()).to_numpy()
    t["judge"] &= drawn
    # ... and of the map's highest places with all of them hidden, and their creeks: what it is worth above the highest thermometer
    creek, high = _creeks(read.loc[d.index])[0], t.elev.reindex(d.index).to_numpy(float)
    for u, k in regionaltemp.HIGH.items():
        cut = np.quantile(t.elev[t.judge], u) if t.judge.any() else np.inf
        up_ = high > cut
        t[k] = pd.Series(np.where(up_, hidden(d, np.isin(creek, creek[up_]).astype(int), wn, only=[1] if up_.any() else [], at=at), np.nan), index=d.index).reindex(t.index)
    for k in ("wet", "bfi"):          # (a site without a line of its own has the map's middle value there, for the map's own fit)
        t[k] = np.where(t.comid.isna(), np.nan, t[k])
    x = regionaltemp.inputs(t)
    keep = ["name", "lat", "lon", "x", "y", "comid", "path", "sid", "water", "source", "da_km2", "wn", "n", "sigma_n2", "hand", "may_mark", "in_lake", "judge", "own_river", "own_square", *regionaltemp.HIGH.values()]
    there = pd.DataFrame(np.nan, index=range(len(t)), columns=regionaltemp.AT)
    if drawn.any():
        q = s.loc[t.sid[drawn]].reset_index(drop=True)
        there.loc[np.flatnonzero(drawn), regionaltemp.AT] = pd.concat([regionaltemp.inputs(q), q[["x", "y"]]], axis=1).to_numpy(float)
    out, f = pd.concat([t[keep].reset_index(drop=True), x, there], axis=1), f"{SHARED}/{regionaltemp.PLACES}"
    out.to_csv(f + ".tmp", index_label="row")
    os.replace(f + ".tmp", f)
    print(f"  {len(out):,} places for the model of all maps, {int(out.judge.sum()):,} to judge it: {f}")


def _paths(comids):
    """NHDPlus's main line (levelpathi) of each flowline."""
    p = pd.read_csv(f"{SHARED}/flow/nhdplus_v2_paths.csv").drop_duplicates("comid").set_index("comid").levelpathi
    return pd.to_numeric(pd.Series(np.asarray(comids)), errors="coerce").map(p).to_numpy(float)


def _hidden_error(d, read, wn):
    """The typical error at a creek without a thermometer (F), for the cards: whole creeks left out, the fit's guess (no
    neighbours' misses, read at the drawn stretch: _as_drawn) against what the sites would read in a normal summer (read.wn), all
    of them, also those the fit leaves out as odd: [mean size of the miss, root mean square, sites]."""
    k = np.isfinite(d.da_km2.to_numpy(float)) & ~read.in_lake.loc[d.index].to_numpy(bool) & ~read["dam"].loc[d.index].to_numpy(bool)
    e = (read.wn.loc[d.index].to_numpy(float) - hidden(d, hidden_groups(read.loc[d.index])[0], wn, at=_as_drawn(d, read)))[k] * 1.8
    return [round(float(np.mean(np.abs(e))), 2), round(float(np.sqrt(np.mean(e ** 2))), 2), int(len(e))]


MEASURED = f"{SHARED}/water_temp_measured.csv"
LOGGERS = f"{SHARED}/water_temp_loggers.csv"       # ... with SUMMERS off: the loggers' alone (loggers())
RIVERS = f"{SHARED}/water_temp_rivers.csv"         # ... and every thermometer's on the rivers, those read by hand too: what tells
                                                   # whether the water below a dam is cold (tailwaters.py)
LOGGER_FEW, LOGGER_YEAR, LOGGER_YEARS = 0.03, 0.05, 10      # _logger_weight(): settings
LOGGER_SPARE_F = 1.0     # where a logger's figure is 74-75 F and the estimate less, the other summers there come to 74 F at 45 % of
                         # them (one summer read, 33 loggers), 47 % (three, 14), 34 % (eight, 4); from 75 F on at 96, 98 and 100 %,
                         # and where the estimate is 74 F or more too at 99, 98 and 100 %
OWN_M = 150.0            # a thermometer stands on a reach this near its line ...
OWN_SIZE = 0.4           # ... whose drainage is within this factor of the site's own (natural log: 1.5 times)
OWN_DAYS = 20            # days in July-August that make a logger's summer
LOGGER_KM, HAND_SUMMERS = 3.0, 5        # with a logger this near along the river (_logger_near) it speaks for a stretch read by
                         # hand in fewer summers than this. At loggers hidden with their creek, 14 maps, 2026-12-29: readings by
                         # hand within 1 km miss by 1.9 F from 2-4 summers (71 loggers), 1.2 F from 5 or more (64); another logger
                         # on the river by 1.8 F within 1 km (373), 1.9 to 3 km (318), 2.5 at 3-5 km (106)
MARK_SUMMERS, MARK_SINCE = 3, 2010      # readings by hand can bring a reach over the 74 F mark from this many summers on, the
                         # latest of them this year or later
BY = {"usgs": "USGS", "usgs_more": "USGS", "norwest": "the US Forest Service's NorWeST", "shen2017": "USGS", "ns204": "the Southeast brook trout network",
      "srbc": "Susquehanna River Basin Commission", "cdec": "California Data Exchange Center", "ceden": "California's CEDEN"}


# a word that makes a data provider's name an organization's; any other name may be a private person's and isn't printed
_ORG = re.compile(r"\b(?:dep(?:ar)?t|department|services?|univ\w*|college|school|trust|agency|associat\w*|council|survey|commission|"
                  r"conserv\w*|watersheds?|parks?|program|lab|laborator\w*|center|centre|state|national|federal|u\.?s\.?|forest|fish\w*|"
                  r"wildlife|rivers?|waters?|waterways|environment\w*|division|district|authority|county|city|town|tribes?|nation|institute|"
                  r"foundation|society|partnership|coalition|unlimited|alliance|group|network|project|station|bureau|office|geolog\w*|"
                  r"resources|protection|volunteers?|monitoring|llc|inc|friends|club|refuge|board|committee|cooperative|extension|"
                  r"stewardship|land|nature|sciences?|research|exchange)\b", re.I)


def _who(name):
    """A provider's name as a card may print it: an organization's; "a volunteer" for any other (it may be a person's)."""
    return name if not isinstance(name, str) or _ORG.search(name) or re.search(r"\b[A-Z]{3,}\b", name) else "a volunteer"


def _by(d):
    """Who measured at each site of d, as the cards say it; None where the record may not be shown (an EcoSHEDS provider
    who has granted no licence: tempsites.wtdb_providers; the 2024 USGS compilation's copy of the same loggers is CC0)."""
    import tempsites
    org, who = {}, None
    for st, end in ((f"{CACHE}/wqp_station_temp_older.csv", ":older"), (f"{CACHE}/wqp_station_temp.csv", "")):
        if (d.source == "wqp").any() and os.path.exists(st):
            a = pd.read_csv(st, low_memory=False, usecols=["OrganizationFormalName", "LatitudeMeasure", "LongitudeMeasure"])
            org.update(zip(a.LatitudeMeasure.round(3).astype(str) + "," + a.LongitudeMeasure.round(3).astype(str) + end, a.OrganizationFormalName.astype(str)))
    out = []
    for k, s, n in zip(d.index, d.source, d["name"].astype(str)):
        if s == "wqp":
            b = org.get(k, "a state or federal agency")
            b = "USGS" if b.startswith(("USGS", "U.S. Geological")) else re.sub(r"\s*\(.*?\)\s*$", "", html.unescape(b))
        elif s == "ecosheds":
            if who is None:
                try:
                    who = tempsites.wtdb_providers()
                except (OSError, ValueError) as e:
                    print(f"NOTE: EcoSHEDS providers not read ({e}); their loggers go unnamed and unshown")
                    who = pd.DataFrame(columns=["name", "cc0"])
            direct = " logger " in n             # the database's own export; else the USGS compilation's copy (CC0)
            c = n.split(" logger ")[0] if direct else n.split("-")[0]
            b = _who(who["name"].get(c)) if c in who.index and (not direct or bool(who.cc0[c])) else None if direct else "EcoSHEDS"
        elif s in ("added", "added_reading"):
            b = tempsites.added_by().get(n)          # (that table names organizations only: tempsites.added)
        else:
            b = BY.get(s, s)
        out.append(b)
    return out


def _by_hand(d):
    """Which sites of d were read by hand: single readings, not a logger's days (a logger's daily means may be filed in the
    Portal too: `daily`, measured_sites)."""
    import tempsites
    hand = d.source.isin(["wqp", *tempsites.READINGS, *tempsites.READINGS_MORE]).to_numpy()
    return hand & ~d["daily"].map(lambda t: isinstance(t, str) and bool(t)).to_numpy(bool) if "daily" in d else hand


def _summers_of(r, logger):
    """A site's summers since START_YEAR (an older site's: all) as (year, days or readings, C); a logger's of OWN_DAYS days or more."""
    import tempsites
    since = 0 if bool(getattr(r, "older", False)) else tempsites.START_YEAR
    days = getattr(r, "daily", None) if logger else None
    return [(a, n, w) for a, n, w in tempsites.parse_summers(days if isinstance(days, str) and days else r.yrs)
            if a >= since and (n >= OWN_DAYS or not logger)]


def _may_mark(d):
    """May what was measured at each site of d bring a reach over the 74 F mark? Loggers may; readings by hand from
    MARK_SUMMERS summers on, the latest MARK_SINCE or later; no record that ended before START_YEAR."""
    out = ~_by_hand(d)
    if "older" in d:
        out &= ~d.older.to_numpy(bool)
    for i in np.flatnonzero(~out):
        y = [a for a, *_ in _summers_of(d.iloc[i], False)]
        out[i] = len(y) >= MARK_SUMMERS and max(y) >= MARK_SINCE      # (an older record's latest never is)
    return out


def _logger_near(d, shown):
    """For each site of d read by hand in fewer than HAND_SUMMERS summers, the logger that speaks for its stretch: the nearest along its river that measured a
    summer, LOGGER_KM or nearer with no lake, dam or large tributary between (_along_river). shown: which sites' records
    may be shown (a stretch takes nearly the logger's own value). -> (its row in d or -1, km)."""
    hand = _by_hand(d)
    stretch, km = _along_river(d)
    logs = np.array([not h and s and not getattr(r, "older", False) and bool(_summers_of(r, True)) for h, s, r in zip(hand, shown, d.itertuples())], bool)
    row, far = np.full(len(d), -1), np.full(len(d), np.nan)
    few = np.array([len(_summers_of(r, False)) < HAND_SUMMERS for r in d.itertuples()], bool)
    for i in np.flatnonzero(hand & few):
        j = np.flatnonzero(logs & (stretch == stretch[i]))
        if len(j) and np.abs(km[j] - km[i]).min() <= LOGGER_KM:
            row[i] = j[np.argmin(np.abs(km[j] - km[i]))]
            far[i] = abs(km[row[i]] - km[i])
    return row, far


COLD_CARB = 0.25         # a site far colder than the fit is its water's own on this share of limestone in its watershed ...
WARM_LAKE = 0.25         # ... one far warmer with this share of its water from a lake just above
DAM_NAMED_M = 1000.0     # a dam's point this near the river it is named for stands on it
CONFIRM_KM = 5.0         # ... and one that another thermometer this near on the same river confirms (3 mi)


def _dam_years():
    """{NIDID: year built} of the map's dams (nid_dams.gpkg has no years), from the National Inventory once a year; {} without an
    answer or a copy: then no dam's year is known."""
    import netfetch
    from config import MAP_OUT
    ids = sorted(gpd.read_file(f"{MAP_OUT}/context/nid_dams.gpkg").NIDID.dropna().astype(str).unique())

    def get():
        out = {}
        for i in range(0, len(ids), 100):
            r = netfetch.fetch("GET", NID + "/query", tries=2, timeout=120, params=dict(
                where="NIDID IN (" + ",".join(f"'{x}'" for x in ids[i:i + 100]) + ")", outFields="NIDID,YEAR_COMPLETED", returnGeometry="false", f="json"))
            out.update({f["attributes"]["NIDID"]: f["attributes"]["YEAR_COMPLETED"] for f in r.json()["features"]})
        return out
    name = f"nid-years-{netfetch.key(ids)}"
    try:
        got = netfetch.fresh_copy(name, 365)
        return got if got is not None else netfetch.last_good(name, get, "dams' building years (NID)")
    except Exception as e:             # noqa: BLE001
        print(f"NOTE: no building years of dams ({e}): records of before {1995} below any dam are left out")
        return {}


NID = "https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/NID_v1/FeatureServer/0"


def _dam_above(d):
    """Does each site of d stand below a dam of the National Inventory (25 ft or more) on its river line, before the
    river's drainage has doubled (tailwaters.MAX_GROWTH)? A dam stands on the line within OWN_M of its point, or, the points
    lying loosely (Buford Dam's is 1,000 ft off the Chattahoochee), on the river it is named for within DAM_NAMED_M.
    -> (bool, the year the latest of them was built; NaN: not known, or none)"""
    import shapely, siteplace
    from config import MAP_OUT
    from tailwaters import MAX_GROWTH
    out, year, f = np.zeros(len(d), bool), np.full(len(d), np.nan), f"{MAP_OUT}/context/nid_dams.gpkg"
    if not len(d) or not os.path.exists(f):
        return out, year
    path = pd.read_csv(f"{SHARED}/flow/nhdplus_v2_paths.csv").drop_duplicates("comid").set_index("comid").levelpathi
    own = d.comid.map(path).to_numpy()
    v2 = gpd.read_file(f"{SHARED}/flow/nhdplus_v2.gpkg", columns=["comid", "gnis_name", "hydroseq", "totdasqkm"]).drop_duplicates("comid")
    v2 = v2.assign(path=v2.comid.map(path))
    v2 = v2[v2.path.isin(own[pd.notna(own)])].to_crs(CRS).reset_index(drop=True)
    seq = v2.set_index("comid").hydroseq
    dam = gpd.read_file(f).to_crs(CRS)
    dam = dam[dam.geometry.notna() & ~dam.geometry.is_empty]
    if not len(v2) or not len(dam):
        return out, year
    built = _dam_years()
    built = np.array([float(built.get(str(i)) or np.nan) for i in dam.NIDID], float)
    q, k = shapely.STRtree(v2.geometry.values).query(dam.geometry.values, predicate="dwithin", distance=DAM_NAMED_M)
    near = shapely.distance(dam.geometry.values[q], v2.geometry.values[k]) <= OWN_M
    river, line = dam.RIVER_OR_STREAM.to_numpy() if "RIVER_OR_STREAM" in dam else np.full(len(dam), None), v2.gnis_name.to_numpy()
    # (the inventory's "TR-LONG RIVER" stands on a tributary, its "LONG RIVER-OS" beside the river)
    said = {i: siteplace.says(river[i]) for i in np.unique(q[~near]) if isinstance(river[i], str)
            and not re.search(r"^\s*(?:tr|trib\w*|unt?|unnamed)\b|\bos\s*$|\boff[- ]?stream", river[i], re.I)}
    near |= np.array([not n and i in said and isinstance(line[j], str) and siteplace.role(line[j], said[i]) in ("own", "like") for n, i, j in zip(near, q, k)], bool)
    q, k = q[near], k[near]
    at = v2.iloc[k].assign(built=np.where(built[q] > 1600, built[q], np.nan))
    for i, (p, c, a) in enumerate(zip(own, d.comid, d.da_km2)):
        if c in seq.index:                 # (hydroseq grows upstream)
            q = at[(at.path == p) & (at.hydroseq >= seq[c]) & (at.totdasqkm * MAX_GROWTH >= a)]
            out[i] = len(q) > 0
            year[i] = q.built.max(skipna=False) if len(q) else np.nan
    return out, year


def _bad_record(d, miss, left):
    """Which sites of d stand far off for no reason of their own water, and so speak for no stretch: those the fit left out as
    outliers (left: a logger in a spring's mouth or out of the water, a mislabelled unit) and those it never saw that miss by
    as much, except the cold ones below a dam or on limestone (COLD_CARB), the warm ones just below a lake (WARM_LAKE), and
    those that something else confirms: a second summer that misses at least half as far the same way, or another
    thermometer on the same river (_along_river, CONFIRM_KM) that does. On a spring creek the thermometer is right and the
    fit is wrong (the outside audit, 2026-12-29). -> (bad, far off, why each far one speaks: "" where it doesn't)"""
    import summerair
    miss = np.asarray(miss, float)
    out = d.index.isin(left)
    cut = np.nanmin(np.abs(miss[out])) if np.isfinite(miss[out]).any() else np.inf
    if "judged" in d:
        out |= ~d["judged"].to_numpy(bool) & (np.abs(miss) >= cut)
    cold, warm = miss < 0, miss > 0
    share = lambda c: pd.to_numeric(d[c], errors="coerce").fillna(0).to_numpy(float)
    why = np.where(out & cold & d["dam"].to_numpy(bool), "a dam above", "").astype(object)
    why[out & cold & (why == "") & (share("carb") >= COLD_CARB)] = "limestone"
    why[out & warm & (share("lake") >= WARM_LAKE)] = "a lake above"
    if (out & (why == "")).any() and "yrs" in d:
        dep, slope, hand = summerair.summer(), (SLOPE or (SUMMER_SLOPE,))[0], _by_hand(d)
        stretch, km = _along_river(d)
        for i in np.flatnonzero(out & (why == "")):
            like = lambda v: np.sign(v) == np.sign(miss[i]) and abs(v) >= abs(miss[i]) / 2
            guess = d.wn.iat[i] - miss[i]
            y = [like(w - slope * dep.get(a, 0.0) - guess) for a, _, w in _summers_of(d.iloc[i], not hand[i])]
            # (a logger, or readings of another summer: one crew's readings of one week share their thermometer's fault)
            near = [j for j in np.flatnonzero((stretch == stretch[i]) & (np.abs(km - km[i]) <= CONFIRM_KM)) if j != i and like(miss[j])
                    and (not hand[j] or not {a for a, *_ in _summers_of(d.iloc[j], False)} <= {a for a, *_ in _summers_of(d.iloc[i], False)})]
            why[i] = f"{sum(y)} summers" if sum(y) >= 2 else f"another thermometer, {abs(km[near[0]] - km[i]) / 1.609344:.1f} mi away" if near else ""
    return out & (why == ""), out, why


FAR = None               # a path: the thermometers far off the fit are written there (for a list of cold creeks)


def _own_sites(d, used, rec, left=()):
    """What was measured at each site since 1995, for the reach it stands on (MEASURED): `c`, its July-August temperature in
    a normal summer (C); `rel`, how well it is known, 0-1 (the fit's weight: tau^2 / (tau^2 + the noise of its readings));
    readings or days, summers, first and last year, by whom; `use`: a logger's summer, or readings in two summers or more
    where no logger stands on the same river nearby (_logger_near: then logger_km, how far; logger_by, whose; logger_miss,
    what the fit (rec) misses there, C; logger_rel, how well it is known: the stretch takes that miss instead); `mark`: may
    it bring the reach over the 74 F mark (_may_mark). Only sites on a reach the map draws (_placed), without the bad records
    (_bad_record; left: what the fit threw out); `water`: that reach's name, `printed`: the drainage its agency states."""
    import summerair, tempsites
    if "drawn" in d:
        d = d[d.drawn.to_numpy(bool)]
    if rec.get("ok") and len(d):
        miss = d.wn.to_numpy(float) - _estimate(rec, d.air, d.elev, d.da_km2, d.lake, d.carb, _ground_of(d))
        bad, far, why = _bad_record(d.assign(judged=d.index.isin(used.index) | d.index.isin(left)), miss, left)
        if far.any():
            print(f"{int(far.sum())} thermometers far off the fit: {int(bad.sum())} speak for no stretch; {int((far & ~bad).sum())} do: "
                  + "; ".join(f"{k} {v}" for k, v in pd.Series(np.where(np.char.find(why.astype(str), "summers") > 0, "two summers or more",
                      np.where(np.char.startswith(why.astype(str), "another"), "another thermometer agrees", why))[far & ~bad]).value_counts().items()))
        d.assign(guess=d.wn - miss, why=why)[far].drop(columns="geometry", errors="ignore").to_pickle(FAR) if FAR else None
        d = d[~bad]
    dep, rows = summerair.summer(), []
    noise = float(d.sigma_n2.iloc[0]) if len(d) else 0.0
    tau2 = max(float(np.median(1 / used.wt - used.sigma_w2 / used.n)), 0.1)
    who = _by(d)
    est = _estimate(rec, d.air, d.elev, d.da_km2, d.lake, d.carb, _ground_of(d)) if rec.get("ok") else np.full(len(d), np.nan)

    def known(r, logger):
        """(summers, days or readings, C in a normal summer, how well known) of a site"""
        y = _summers_of(r, logger)
        n = sum(v[1] for v in y)
        c = sum(v[1] * (v[2] - SLOPE[0] * dep.get(v[0], 0.0)) for v in y) / n if logger and n else r.wn
        return y, n, c, tau2 / (tau2 + noise / n) if n else 0.0
    for (i, r), by, hand, j, far, mark in zip(d.iterrows(), who, _by_hand(d), *_logger_near(d, [b is not None for b in who]), _may_mark(d)):
        if by is None:
            continue
        logger = not hand
        y, n, c, rel = known(r, logger)
        if not y:
            continue
        near = (None, None, None, None)
        if j >= 0 and np.isfinite(est[j]):
            _, _, c_, rel_ = known(d.iloc[j], True)
            near = (round(far, 2), who[j], round(c_ - est[j], 3), round(rel_, 4))
        rows.append((r["name"], r.lat, r.lon, r.da_km2, round(c, 3), round(rel, 4), n, len(y), min(y)[0], max(y)[0],
                     by, logger, logger or (len(y) >= 2 and near[0] is None), bool(mark), *near, r.get("water"), r.get("printed"), bool(r.get("older", False)),
                     round(sum(v[1] * v[2] for v in y) / n, 3), r.source, " ".join(f"{a}:{k}:{w}" for a, k, w in y)))
    return pd.DataFrame(rows, columns=["name", "lat", "lon", "da_km2", "c", "rel", "n", "summers", "y0", "y1", "by", "logger", "use", "mark",
                                       "logger_km", "logger_by", "logger_miss", "logger_rel", "water", "printed", "older", "read", "source", "yrs"])


def _logger_weight(summers, last, year=None):
    """How much of the way from the estimate to its own logger's figure a stretch goes: 0.93 for one summer just past, 0.65 for
    one of ten years ago or more, 0.94 for three just past. From summers held back at the 911 loggers (596 creeks) of the 14 maps with two
    or more (2026-12-30, r.m.s., creeks held back): the published figure of the stretch misses the summer held back by 4.1 F, one
    to three other summers of the logger by 1.8, with this weight 1.7; ten years or more apart 2.7, 2.4 and 2.2. As read, a single summer
    misses the mean of the others by 2.0 F, put on a normal summer by its air 1.5: so the figure is `c`, not `read`."""
    age = np.clip((dt.date.today().year if year is None else year) - np.asarray(last, float), 0, LOGGER_YEARS)
    return 1 / (1 + LOGGER_FEW / np.asarray(summers, float) + LOGGER_YEAR * age)


def loggers(write=True):
    """What the thermometers on this map's reaches measured, two tables. RIVERS: loggers and readings by hand on streams of
    tailwaters.RIVER_MIN_KM2 or more. LOGGERS, for the maps with SUMMERS off: _own_sites()' rows of loggers since
    tempsites.START_YEAR, `read` their July-August mean over the summers they stood there (C), `c` the same in a normal summer. The
    rules are those with SUMMERS on: on the right creek (_placed), a licence that lets a card show it, no bad record, none in a
    lake, none its own name or printed drainage contradicts. Run with SUMMERS on; it writes this one table."""
    import siteplace
    if not ON:
        raise SystemExit("watertemp.loggers: run it with WATER_SUMMERS on")
    d = _sites_on(True)
    d = d.drop(columns=[k for k in GROUND if k in d])          # (the plain fit is enough to tell a bad record)
    rec, used, left = _fit_sites(d)
    own = _own_sites(d[~d.in_lake], used, rec, left.index)
    wrong = [siteplace.disagree(*r) for r in own[["name", "water", "da_km2", "printed"]].itertuples(index=False, name=None)]
    for r, why in zip(own.itertuples(), wrong):
        if why and r.logger:
            print(f"  {r.name}: {why}; it speaks for no stretch")
    own = own[[not w for w in wrong]].reset_index(drop=True)
    from tailwaters import RIVER_MIN_KM2
    rivers = own.loc[own.da_km2 >= RIVER_MIN_KM2, ["name", "lat", "lon", "da_km2", "water", "c", "read", "n", "summers", "y0", "y1", "by", "logger"]]
    own = own[own.logger.astype(bool)].reset_index(drop=True)
    own["rel"] = _logger_weight(own.summers, own.y1).round(4)
    if write:
        for t, f in ((rivers, RIVERS), (own, LOGGERS)):
            t.to_csv(f + ".tmp", index=False)
            os.replace(f + ".tmp", f)
    print(f"  {len(own)} loggers for the stretch they stand on: {LOGGERS}")
    return own


def _own_test(d, read, own, wn):
    """Does a thermometer's own reach do better on what it measured (weight rel) than on the fit pulled part of the way
    (rel / (NEAR_K0 + rel), as the near-site correction does)? Each summer of a site is held to a guess from its other
    summers and the fit without its creek. -> (error of the pull, error of the measured value, sites), each site
    counting once; C, mean miss."""
    import summerair, tempsites
    dep, out = summerair.summer(), []
    hand = pd.Series(_by_hand(read), index=read.index)
    guess = pd.Series(hidden(d, hidden_groups(read.loc[d.index])[0], wn), index=d.index)
    noise = float(read.sigma_n2.iloc[0])
    tau2 = float(np.median(own.rel * noise / own.n / (1 - own.rel).clip(lower=1e-6))) if len(own) else 0.1
    for i in d.index:
        logger = not hand[i]
        y = [(a, n, w - SLOPE[0] * dep[a]) for a, n, w in tempsites.parse_summers(read.yrs[i])
             if a >= tempsites.START_YEAR and a in dep and (n >= OWN_DAYS or not logger)]
        if len(y) < (2 if logger else 3) or read.in_lake[i] or not np.isfinite(guess[i]) or not np.isfinite(d.da_km2[i]):
            continue
        e = []
        for a, n, w in y:
            o = [v for v in y if v[0] != a]
            m = sum(v[1] for v in o)
            r, x = tau2 / (tau2 + noise / m), sum(v[1] * v[2] for v in o) / m - guess[i]
            e.append((abs(w - guess[i] - r / (NEAR_K0 + r) * x), abs(w - guess[i] - r * x)))
        out.append(np.mean(e, 0))
    if len(out) < 5:
        return 0.0, 0.0, 0
    return (*(float(v) for v in np.mean(out, 0)), len(out))


def measured_on(s, km2):
    """The thermometer standing on each reach of s (a GeoDataFrame; km2: the reaches' drainage), one row a reach: c (C, for
    the summers the map means) and MEASURED's other columns; NaN where none stands. A site stands on the
    reach nearest to it within OWN_M whose drainage fits its own (within siteplace.FAR_M where its name and printed drainage say so); of two on one reach, the better known, a newer one first.
    With SUMMERS off, LOGGERS': c in a normal summer, and `read`, as it was measured, for the card's words."""
    import shapely
    cols = ["c", "rel", "use", "n", "summers", "y0", "y1", "by", "logger", "mark", "logger_km", "logger_by", "logger_miss", "logger_rel"] + ([] if ON else ["read"])
    out = pd.DataFrame(index=range(len(s)), columns=cols, dtype=object)
    rec, table = fit_record() or {}, MEASURED if ON else LOGGERS
    if not os.path.exists(table) or (ON and "summers" not in rec) or "geometry" not in s or not len(s):
        return out.set_axis(s.index)
    m = pd.read_csv(table)
    if not len(m):
        return out.set_axis(s.index)
    m["now_"] = ~m.older.astype(bool) if "older" in m else True          # (a record of before 1995 never pushes out a newer one)
    m = m.sort_values(["now_", "use", "rel", "n"], ascending=False)
    g = s.geometry.values
    tree, at = shapely.STRtree(g), gpd.points_from_xy(m.lon, m.lat, crs=4326).to_crs(s.crs)
    import siteplace
    near = siteplace.FAR_M * 1.5 / (1.0 if s.crs.is_projected else 111000 * np.cos(np.radians(m.lat.max())))
    km2 = np.asarray(km2, float)
    pick, seen = [], set()
    for q, (_, r) in zip(at, m.iterrows()):
        k = tree.query(q, predicate="dwithin", distance=near)
        pick.append(k)
    todo = np.unique(np.concatenate(pick)) if pick else np.array([], int)
    line = dict(zip(todo, gpd.GeoSeries(g[todo], crs=s.crs).to_crs(CRS).values))
    here = gpd.points_from_xy(m.lon, m.lat, crs=4326).to_crs(CRS)
    name = s["name"].to_numpy() if "name" in s and "water" in m else None        # (the reach the site was put on, by its name too)
    use_all = not ON or bool(rec["summers"].get("on_site"))
    for q, k, (_, r) in zip(here, pick, m.iterrows()):
        best = None
        for j in k:
            far = line[j].distance(q)
            off = abs(np.log(max(km2[j], 0.1) / max(r.da_km2, 0.1))) if np.isfinite(r.da_km2) and np.isfinite(km2[j]) else 0.0
            if name is not None and isinstance(r.water, str) and isinstance(name[j], str) and name[j] and name[j] != r.water:
                continue
            # (siteplace.farther(): its creek by name and printed drainage, its map point off the line)
            sure = off <= np.log(siteplace.SAME) and name is not None and isinstance(r.water, str) and name[j] == r.water and pd.notna(r.get("printed"))
            if far <= (siteplace.FAR_M if sure else OWN_M) and off < OWN_SIZE and (best is None or (round(off, 1), far) < best[0]):
                best = (round(off, 1), far), j
        if best and best[1] not in seen:
            seen.add(best[1])
            out.loc[best[1]] = [r.c + recent_shift(rec, measured=True), r.rel, bool(r.use) and use_all, r.n, r.summers, r.y0, r.y1, r.by, bool(r.logger),
                                 bool(r["mark"]), *((r.logger_km, r.logger_by, r.logger_miss, r.logger_rel) if use_all else (np.nan,) * 4), *([] if ON else [r["read"]])]
    return out.set_axis(s.index)


def own_pull(own, guess, mark=False):
    """C to add to the estimate `guess` of each reach that goes by a thermometer (own: measured_on()'s table), NaN on the
    others: on its own stretch up to what it measured, as well as that is known; on a stretch read by hand near a logger,
    what the fit misses at the logger. `mark`: for the water the 74 F mark reads (guess: estimate(mark=True))."""
    num_ = lambda k: pd.to_numeric(own[k]).to_numpy(float)
    to = recent_shift(measured=True, mark=mark)
    here = num_("rel") * (num_("c") - recent_shift(measured=True) + to - guess)
    there = num_("logger_rel") * (num_("logger_miss") + to - recent_shift(mark=mark)) * (1 - regional_share())
    return np.where(own["use"].eq(True).to_numpy(), here, there)


def lava_at(pts):
    """The share of each site's watershed on young lava (bedrock.young_lava), as carb_at()."""
    return carb_at(pts, lava=True)


def carb_at(pts, lava=False):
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
                                     km2_full={r: pts.da_km2.to_numpy(float)[i] for r, i in by.items()},
                                     **(dict(rock=bedrock.young_lava) if lava else {}))
        for r, i in by.items():
            out.iloc[i] = sh[r].share if lava else sh[r].inside         # (the rock of the water from outside gains nothing here: 11f_bedrock.py)
    except Exception as e:                  # noqa: BLE001  (no bedrock data: no credit, the fit as before)
        if lava:
            raise
        print(f"NOTE: no limestone share at the measured sites ({e}); no limestone credit")
    return out


def _carb_credit(rec, used):
    """The limestone credit (module docstring): {"carb_credit": coefficient, its test's numbers} where the test is
    passed, else the test's numbers alone."""
    if not rec.get("ok") or "terms" not in rec or "carb" not in used:
        return {}
    d = used[(used["area"] == AREA) & used["carb"].notna()]
    terms = rec["terms"]
    c = _cols_of(d)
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
    return float(rec["mean_sites"]) + recent_shift(rec)


_fit = None
def fit_record():
    """The area's stored fit, or None if there is none yet."""
    global _fit
    if _fit is None and os.path.exists(FIT):
        with open(FIT) as f:
            _fit = json.load(f)
        if ("summers" in _fit) != ON:
            raise SystemExit(f"{FIT} was made with WATER_SUMMERS {'on' if 'summers' in _fit else 'off'}, this step runs with "
                             f"it {SUMMERS!r}: run watertemp.py again")
    return _fit


def estimate(air_aug, elev_m, area_km2=None, lake=None, carb=None, ground=None, mark=False, sure=True, alone=False):
    """Estimated July-August daytime water temperature (C); NaN where an input the fit uses is missing, or the area
    has no fit with skill. Inputs outside the fitted sites' range are held at its edge: a straight line carried
    far past the measured sites isn't evidence. `lake`: lake_term() of each reach; `carb`: the share of each reach's
    watershed on limestone or dolomite (bedrock.py), cooling it by the area's limestone credit where it has one and the
    share is bedrock.DRAINS_MIN or more (the fit itself reads every site's share as it is); `ground`: ground() of each reach.
    It stands for the last ten summers where todays(mark) (recent_shift); `mark`: the one the 74 F mark reads.
    With WATER_REGIONAL on, as much of it as the map's test takes is the model of all maps (regionaltemp.py; `sure`: for the
    mark, no more than the places say whose readings by hand aren't too few or too old for it; `alone`: without asking the map's own fit)."""
    rec = fit_record()
    out = _estimate(rec, air_aug, elev_m, area_km2, lake, carb, ground) + recent_shift(rec, mark=mark)
    k = regional_share()
    if not k or ground is None:                # (no place, no model of all maps)
        return out
    r = regional(air_aug, elev_m, area_km2, lake, carb, ground)
    k = r["share"].to_numpy(float)             # (the map's share, less above its highest thermometers where the map's own fit does better there)
    r = r["mark" if mark and sure else "est"].to_numpy(float) + recent_shift(rec, measured=True, mark=mark)
    # (where one of the two has no value, the other)
    both = np.where(np.isfinite(r), np.where(np.isfinite(out), k * r + (1 - k) * out, r), out)
    # A creek is marked down only where it is near certain to be too warm: where the map's own fit says so as well. At 6,691
    # hidden places (2026-12-29) 81 % of the own fits' marks were right, 79 % of the model's, 86 % of those both make
    return np.fmin(both, out) if mark and not alone else both


def regional_share():
    """How much of this map's estimate is the model of all maps: 0, a half or 1, by its hidden rivers (regionaltemp.py)."""
    if not REGIONAL:
        return 0.0
    import regionaltemp
    return regionaltemp.share(AREA)


_regional = {}


def _stretch(air_aug, elev_m, area_km2, lake, carb, ground):
    """estimate()'s inputs of each reach as one table (ground: ground()'s with REGIONAL on, with the reaches' places)."""
    t = ground[_PLACE].copy()
    for k, v in dict(air=air_aug, elev=elev_m, da_km2=area_km2, lake=lake, carb=carb).items():
        t[k] = np.nan if v is None else np.asarray(v, float)
    return t


def _watershed(q):
    """_stretch()'s table with what is read of each reach's own flowline: its river's main line, wetness, ground water, a dam above."""
    return q.assign(path=_paths(q.comid), wet=wetness(q.comid), bfi=baseflow(q.comid), dam=_dam_above(q)[0])


_all_stretches = {}


def stretches(sids):
    """The drawn reaches named sids as the fish score reads them (scoring.water_inputs), one row each by sid, with all their
    watershed's figures: what the estimate of a card is made from. The hidden rivers are tested on it, not on what is known of
    a thermometer's own spot: until 2026-12-29 they were, and a fault of the reaches alone (own_line) went unseen.
    None before the map's reaches have their tables (05_score.py to 11_context.py)."""
    import bedrock, scoring
    from config import MAP_OUT
    if AREA not in _all_stretches:
        dirs = [f"{MAP_OUT}/{r}" for r in REGIONS if os.path.exists(f"{MAP_OUT}/{r}/streams_scored.gpkg")]
        if not dirs or not all(os.path.exists(f"{d}/{n}_streams.csv") for d in dirs for n in ("area", "flow", "context")):
            print("NOTE: the map's reaches aren't scored yet: the water temperature is tested at the thermometers' own spots, not as the cards read it")
            return None
        s = gpd.GeoDataFrame(pd.concat([gpd.read_file(f"{d}/streams_scored.gpkg") for d in dirs], ignore_index=True), crs=4326)
        s = bedrock.attach(scoring.attach(s.drop(columns="fish_score", errors="ignore"), "sid", dirs, "streams"), dirs)
        _all_stretches[AREA] = stretches_of(s)
    t = _all_stretches[AREA]
    return _watershed(t[t.index.isin(set(sids))])


def stretches_of(s):
    """_stretch()'s table of the reaches s, by sid."""
    import scoring
    q = scoring.water_inputs(s)
    return _stretch(*q[:5], _land(s, q[2])).assign(sid=s.sid.to_numpy()).drop_duplicates("sid").set_index("sid")


def _stands_on(t):
    """The sid of the drawn reach each site of t stands on (_placed gave it that reach's drainage and name); NaN without one."""
    import shapely
    g = _drawn()
    if g is None:
        return pd.Series(np.nan, index=t.index, dtype=object)
    here = gpd.GeoSeries(gpd.points_from_xy(t.lon, t.lat), crs=4326).to_crs(CRS).values
    i, j = shapely.STRtree(g.geometry.values).query(here, predicate="dwithin", distance=2 * OWN_M)
    name = lambda v: np.array([x if isinstance(x, str) else "" for x in v], object)
    q = pd.DataFrame(dict(i=i, j=j, m=shapely.distance(here[i], g.geometry.values[j])))
    q = q[(np.abs(g.area_.to_numpy(float)[j] - t.da_km2.to_numpy(float)[i]) < 1e-6) & (name(g.name_)[j] == name(t["water"] if "water" in t else [None] * len(t))[i])]
    q = q.sort_values("m").drop_duplicates("i").set_index("i").j
    return pd.Series(g.sid.to_numpy()[q.to_numpy()], index=t.index[q.index], dtype=object).reindex(t.index)


def _as_drawn(d, places):
    """The sites d with what a card's estimate reads of the drawn stretch each stands on (stretches()) in place of what was
    read at the site itself, which stays where the map draws none. places: d's rows with their creek (water)."""
    sid = _stands_on(places.loc[d.index])
    s = stretches(sid.dropna()) if sid.notna().any() else None
    if s is None:
        return d
    s, d = s.reindex(sid.to_numpy()), d.copy()
    has = s.air.notna().to_numpy()
    for c in ["air", "elev", "da_km2", "lake", "carb", *[k for k in GROUND if k in d]]:
        d[c] = np.where(has, s[c].to_numpy(float), d[c].to_numpy(float))
    return d


def regional(air_aug, elev_m, area_km2, lake, carb, ground):
    """regionaltemp.estimate() of the reaches of estimate()'s inputs (ground: ground()'s, with the reaches' places): est, mark, width
    (C), share. Kept on disk (REGIONAL_KEPT) and worked out again when the model or anything it reads of a reach has changed."""
    import regionaltemp
    t = _stretch(air_aug, elev_m, area_km2, lake, carb, ground)
    salt = np.uint64(int(regionaltemp.model()["record"]["stamp"], 16))
    key = lambda q: pd.util.hash_pandas_object(q, index=False).to_numpy() ^ salt
    said = key(t)
    if not _regional and os.path.exists(REGIONAL_KEPT):
        q = pd.read_csv(REGIONAL_KEPT, dtype={"key": "uint64"}).reindex(columns=["key", *_WORTH]).dropna(subset=["share"])
        _regional.update(zip(q.key.tolist(), q[_WORTH].itertuples(index=False, name=None)))
    new = np.array([k not in _regional for k in said.tolist()], bool)
    if new.any():
        q = t[new].drop_duplicates().reset_index(drop=True)
        keys = key(q)
        got = regionaltemp.estimate(_watershed(q), AREA).round(3)
        _regional.update(zip(keys.tolist(), got.itertuples(index=False, name=None)))
        now = pd.DataFrame([(k, *_regional[k]) for k in dict.fromkeys(said.tolist())], columns=["key", *_WORTH])
        if len(now) >= 1000:                 # (a whole map, not a test's few reaches)
            old = pd.read_csv(REGIONAL_KEPT, dtype={"key": "uint64"}) if os.path.exists(REGIONAL_KEPT) else now.iloc[:0]
            pd.concat([now, old]).drop_duplicates("key").head(3 * len(now)).to_csv(REGIONAL_KEPT + ".tmp", index=False)
            os.replace(REGIONAL_KEPT + ".tmp", REGIONAL_KEPT)
    return pd.DataFrame([_regional[k] for k in said.tolist()], columns=_WORTH)


def recent_shift(rec=None, measured=False, mark=False):
    """C added for today's summers: the map's slope x how far the last ten summers' July-August air lay above the
    1991-2020 normal; 0 unless todays(mark). On the fit's estimate less what that lies above a normal summer
    already (`offset`); `measured`: on what a thermometer would read in a normal summer."""
    s = ((fit_record() if rec is None else rec) or {}).get("summers")
    return s["slope"] * s["recent_air"] - (0.0 if measured else s["offset"]) if todays(mark) and s else 0.0


def own_line(comids, km2):
    """The flowline of each reach where it is the reach's own: NaN where it drains more than siteplace.FIT times as much or as
    little (km2: the reaches' drainage). A creek NHDPlus doesn't have carries the line of the river below it (05b_flow.py), and
    that river's watershed says nothing of the creek: the spring creeks beside the Snake (50 F) were read as the Snake's own
    water, 10 F too warm, on half the miles of Jackson's map, until 2026-12-29. _placed holds the thermometers to the same."""
    import siteplace
    c = pd.to_numeric(pd.Series(np.asarray(comids)), errors="coerce").to_numpy(float)
    v2 = gpd.read_file(f"{SHARED}/flow/nhdplus_v2.gpkg", columns=["comid", "totdasqkm"], ignore_geometry=True).drop_duplicates("comid").set_index("comid").totdasqkm
    line, own = pd.Series(c).map(v2).to_numpy(float), np.asarray(km2, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        far = np.abs(np.log(np.maximum(own, 0.1) / np.maximum(line, 0.1))) > np.log(siteplace.FIT)
    return np.where(far, np.nan, c)


def ground(s, km2=None):
    """What this map's fit reads of each reach's watershed beside its size (GROUND: the wetness index, the base-flow index, the
    share on young lava), one column each; None where it reads none. km2: the reaches' drainage (own_line)."""
    use = [k for k in GROUND if k in (fit_record() or {}).get("coef", {})]
    if km2 is not None and "comid" in s and (use or REGIONAL):
        s = s.assign(comid=own_line(s["comid"], km2))
    if REGIONAL and "comid" in s and "geometry" in s:      # (and where each reach lies, its slope and shade: for regional())
        return _land(s).assign(**{k: wetness(s["comid"]) if k == "wet" else baseflow(s["comid"]) for k in use if k != "lava"})
    if not use or "comid" not in s:
        return None
    return pd.DataFrame({k: wetness(s["comid"]) if k == "wet" else baseflow(s["comid"]) if k == "bfi" else lava_of(s["sid"]) for k in use}, index=s.index)


def _land(s, km2=None):
    """Where each reach of s lies, its slope, shade and share of young lava, and its own flowline (km2: own_line())."""
    mid = gpd.GeoSeries(s.geometry.interpolate(0.5, normalized=True), crs=s.crs)
    at, ll = mid.to_crs(5070), mid.to_crs(4326)
    col = lambda k: pd.to_numeric(s[k], errors="coerce").to_numpy(float) if k in s else np.full(len(s), np.nan)
    return pd.DataFrame({"lava": lava_of(s["sid"]), "comid": col("comid") if km2 is None else own_line(s["comid"], km2),
                         "x": at.x.round(1).to_numpy(), "y": at.y.round(1).to_numpy(), "lat": ll.y.round(5).to_numpy(), "lon": ll.x.round(5).to_numpy(),
                         "slope_pct": col("gradient_pct"), "canopy": col("canopy_pct")}, index=s.index)


_WORTH = ["est", "mark", "width", "share"]
_PLACE = ["lava", "comid", "x", "y", "lat", "lon", "slope_pct", "canopy"]
REGIONAL_KEPT = f"{SHARED}/water_temp_regional.csv"


LAVA = f"{SHARED}/lava.csv"        # sid, the share of its watershed on young lava


def lava_of(sids):
    """The share on young lava of each reach's watershed (NaN: not known), read at the reach's own point as 11f_bedrock.py reads
    its limestone; kept in LAVA, worked out again when the map's reaches have changed."""
    import bedrock
    from config import MAP_OUT
    pts, full, sid = {}, {}, {}
    for r in REGIONS:
        f = f"{MAP_OUT}/{r}/streams_scored.gpkg"
        if os.path.exists(f):
            g = gpd.read_file(f, columns=["sid", "own_x", "own_y"]).to_crs(CRS)
            own = g[["own_x", "own_y"]].to_numpy(float).copy()
            for i in np.flatnonzero(~np.isfinite(own).all(1)):
                own[i] = g.geometry.iloc[i].coords[-2 if len(g.geometry.iloc[i].coords) >= 2 else 0][:2]
            pts[r], sid[r] = own, g.sid.to_numpy()
            full[r] = pd.read_csv(f"{MAP_OUT}/{r}/area_streams.csv").drop_duplicates("sid").set_index("sid").area_full_km2.reindex(g.sid).to_numpy(float)
    want = {x for v in sid.values() for x in v}
    t = pd.read_csv(LAVA).set_index("sid").lava if os.path.exists(LAVA) else pd.Series(dtype=float)
    if set(t.index) != want:
        sh = bedrock.carbonate_share(pts, snap=None, km2_full=full, rock=bedrock.young_lava)
        t = pd.concat([pd.Series(np.round(sh[r].share, 3), index=sid[r]) for r in pts])
        t = t[~t.index.duplicated()].rename("lava").rename_axis("sid")
        t.to_csv(LAVA + ".tmp")
        os.replace(LAVA + ".tmp", LAVA)
    return pd.Series(np.asarray(sids)).map(t).to_numpy(float)


WET = f"{SHARED}/wetness.csv"      # comid, the wetness index of the watershed above each NHDPlus V2 flowline / 100
BASE = f"{SHARED}/baseflow.csv"    # comid, the share of its flow that is groundwater (0-1)


def wetness(comids):
    """The wetness index (StreamCat's wetindexws: the mean compound topographic index of the watershed, higher on flat
    ground that gathers water) / 100 of each NHDPlus V2 flowline; NaN where there is none (_streamcat, in WET)."""
    return _streamcat(comids, "wetindex", "wet", WET, "wetness index")


def baseflow(comids):
    """The base-flow index (StreamCat's bfiws: Wolock 2003, the share of the watershed's flow that comes out of the ground,
    drawn between gauges) as a share of 1 of each NHDPlus V2 flowline; NaN where there is none (_streamcat, in BASE)."""
    return _streamcat(comids, "bfi", "bfi", BASE, "base-flow index")


def _streamcat(comids, metric, col, path_, what):
    """A StreamCat watershed value / 100 of each flowline, kept in path_ (comid, col), asked of EPA's service (public domain)
    once, a request a state of the map; asked again only when the map's flowlines have changed."""
    import sqlite3
    comids = pd.to_numeric(pd.Series(np.asarray(comids)), errors="coerce")
    path = f"{SHARED}/flow/nhdplus_v2.gpkg"
    if not os.path.exists(path):
        return np.full(len(comids), np.nan)
    if not os.path.exists(path_) or os.path.getmtime(path_) < os.path.getmtime(path) and \
            not set(comids.dropna().astype("int64")) <= set(pd.read_csv(path_).comid):
        import netfetch, tempsites
        from config import AREA_STATES
        with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as g:
            tb = g.execute("select table_name from gpkg_contents where data_type='features'").fetchone()[0]
            mine = {int(r[0]) for r in g.execute(f'select comid from "{tb}"') if r[0] is not None}

        def get():
            parts = []
            for s in AREA_STATES:
                js = netfetch.fetch("GET", "https://api.epa.gov/StreamCat/streams/metrics", headers=tempsites.UA, tries=2,
                                    timeout=600, params=dict(name=metric, areaOfInterest="ws", state=s)).json()
                parts.append(pd.DataFrame(js["items"], columns=["comid", f"{metric}ws"]))
            t = pd.concat(parts).dropna().drop_duplicates("comid").set_index("comid")[f"{metric}ws"] / 100
            t = t.reindex(sorted(mine)).round(3)
            if t.notna().mean() < 0.5:
                raise netfetch.FetchError(f"StreamCat: values for {t.notna().mean():.0%} of the map's flowlines")
            t.rename(col).rename_axis("comid").to_csv(path_ + ".tmp")
            os.replace(path_ + ".tmp", path_)
        netfetch.keep_old(path_, get, f"{what} (EPA StreamCat)")
    t = pd.read_csv(path_).set_index("comid")[col]
    return comids.map(t).to_numpy(float)


def _estimate(rec, air_aug, elev_m, area_km2=None, lake=None, carb=None, ground=None):
    n = len(np.asarray(air_aug))
    if rec is None or not rec.get("ok"):
        return np.full(n, np.nan)
    # (a watershed without a value: the map's middle one)
    ground = {k: np.nan_to_num(np.full(n, np.nan) if ground is None or k not in ground else np.asarray(ground[k], float),
                               nan=rec["summers"][f"{k}_mid"]) for k in GROUND if k in rec["coef"]}
    c = _cols(air_aug, elev_m, np.full(n, np.nan) if area_km2 is None else area_km2, lake, ground)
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


def _near_test(rec, used, write=True, obs=None, truth=None, level=0.0):
    """The near-site correction's leave-one-out test on the map's own sites (module text at NEAR_KM): each site is
    corrected by the others' leave-one-out misses, the error compared with the fit's own. Writes the sites' misses
    against the full fit to NEAR for near_correction(). -> {"near": {...}}
    With SUMMERS on: `obs`, what each site's miss is taken from (else what the fit read), `truth`, what the errors are held
    to, `level`, what rec's intercept was moved by after the fit (_level)."""
    if not rec.get("ok") or "terms" not in rec or "group" in rec or "comid" not in used or not os.path.exists(f"{SHARED}/flow/nhdplus_v2.gpkg"):
        return {}
    d = used[(used["area"] == AREA) & used.comid.notna()].copy()
    terms = rec["terms"]
    c = _cols_of(d)
    X = np.column_stack([np.ones(len(d))] + [np.asarray(c[t], float) for t in terms])
    ok = np.isfinite(X).all(1)
    d, X = d[ok], X[ok]
    y, w = d.w.to_numpy(float), d.wt.to_numpy(float)
    zero = np.zeros(len(d))
    fit_y = y
    y = y if obs is None else obs.loc[d.index].to_numpy(float)
    true = y if truth is None else truth.loc[d.index].to_numpy(float)
    land = _ground_of(d)
    credit = _estimate(rec, zero, zero, zero, zero, d.carb, land) - _estimate(rec, zero, zero, zero, zero, None, land)   # the limestone credit
    loo = np.array([X[i] @ wls(np.delete(X, i, 0), np.delete(fit_y, i), np.delete(w, i)) for i in range(len(y))]) + credit
    if ON:
        loo = loo - level
    r_loo = y - loo
    r_fit = y - _estimate(rec, d.air, d.elev, d.da_km2, d.lake, d.carb, land)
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
    cool = true < gate
    with_warm = _near_rule(corr, weight, True)
    gated_cool = lambda c_: int((cool & (loo + c_ >= gate)).sum())
    warm = gated_cool(with_warm) <= gated_cool(0.0)
    corr = with_warm if warm else _near_rule(corr, weight, False)
    before = float(np.sqrt(np.sum(w * (true - loo) ** 2) / np.sum(w)))
    after = float(np.sqrt(np.sum(w * (true - loo - corr) ** 2) / np.sum(w)))
    more = {}
    if ON:                             # the same question on the map of today's summers: every site and guess that much warmer
        s_ = rec["summers"]["slope"] * rec["summers"]["recent_air"] - rec["summers"]["offset"]
        g_ = lambda c_: int(((true + s_ < gate) & (loo + s_ + c_ >= gate)).sum())
        more["warms_recent"] = bool(g_(_near_rule(corr if warm else with_warm, weight, True)) <= g_(0.0))
    if write:
        pd.DataFrame(dict(comid=d.comid.astype("int64"), name=d["name"], miss=np.round(r_fit, 3), rel=np.round(rel, 4),
                          da_km2=d.da_km2.round(2), **({"mark": _may_mark(d)} if ON else {}))) \
            .to_csv(NEAR + ".tmp", index=False)
        os.replace(NEAR + ".tmp", NEAR)
    return {"near": dict(km=NEAR_KM, k0=NEAR_K0, warm_k=NEAR_WARM_K, size=NEAR_SIZE, sites=int(len(d)),
                         rmse_loo=[round(before, 3), round(after, 3)], used=bool(after < before), warms=bool(warm),
                         gated_cool=[gated_cool(0.0), gated_cool(with_warm)], **more)}


RIVER_TRIB = 1.5         # a large tributary: the river below it drains this many times what it drains above


def _along_river(d):
    """Where each site of d stands along its river: (stretch, km above the river's mouth). Two sites of one stretch stand on
    one river line (NHDPlus V2's levelpathi) with nothing between them that parts its water: no lake the map draws, no dam
    or diversion (the inventories' points, 11_context.py and 11g_barriers.py), no large tributary (RIVER_TRIB). A site
    whose line isn't known has a stretch of its own."""
    import shapely, cardflow
    from config import MAP_OUT
    stretch, at = -1.0 - np.arange(len(d)), np.full(len(d), np.nan)
    path = pd.read_csv(f"{SHARED}/flow/nhdplus_v2_paths.csv").drop_duplicates("comid").set_index("comid").levelpathi
    own = d.comid.map(path)
    two = own.value_counts()
    v2 = gpd.read_file(f"{SHARED}/flow/nhdplus_v2.gpkg", columns=["comid", "hydroseq", "lengthkm", "totdasqkm"]).drop_duplicates("comid")
    v2 = v2.assign(path=v2.comid.map(path))
    v2 = v2[v2.path.isin(two.index[two >= 2])].to_crs(CRS).sort_values(["path", "hydroseq"])      # the mouth first
    if not len(v2):
        return stretch, at
    line = shapely.line_merge(shapely.force_2d(v2.geometry.values))
    v2["base"] = v2.groupby("path").lengthkm.cumsum() - v2.lengthkm
    # km of each point on its flowline: the lines run downstream
    pos = lambda i, pt: v2.base.to_numpy()[i] + v2.lengthkm.to_numpy()[i] * (1 - shapely.line_locate_point(line[i], pt, normalized=True))
    cuts = {}
    drains = v2.totdasqkm.to_numpy(float)
    for i in np.flatnonzero((v2.path.to_numpy()[1:] == v2.path.to_numpy()[:-1]) & (drains[:-1] >= RIVER_TRIB * drains[1:])) + 1:
        cuts.setdefault(v2.path.iat[i], []).append(v2.base.iat[i])
    for i in np.flatnonzero(v2.hydroseq.isin(_network()[3])):
        cuts.setdefault(v2.path.iat[i], []).append(v2.base.iat[i] + v2.lengthkm.iat[i] / 2)
    ctx = {n: gpd.read_file(f"{MAP_OUT}/context/{n}.gpkg") for n in ("nid_dams", "barriers") if os.path.exists(f"{MAP_OUT}/context/{n}.gpkg")}
    if len(ctx) < 2:
        print(f"NOTE: no {' or '.join({'nid_dams', 'barriers'} - set(ctx))} table (11_context.py, 11g_barriers.py): the dams of it part no river here")
    dam = cardflow.points(ctx.get("nid_dams"), ctx.get("barriers"), CRS).values
    for k, i in zip(*shapely.STRtree(line).query(dam, predicate="dwithin", distance=OWN_M)):
        cuts.setdefault(v2.path.iat[i], []).append(float(pos(i, dam[k])))
    row = pd.Series(np.arange(len(v2)), index=v2.comid.to_numpy())
    xy = gpd.GeoSeries(gpd.points_from_xy(d.lon, d.lat), crs=4326).to_crs(CRS).values
    names = {}
    for j, (c, p) in enumerate(zip(d.comid, own)):
        if c in row.index:
            at[j] = pos(row[c], xy[j])
            stretch[j] = names.setdefault((p, int(np.sum(np.array(cuts.get(p, [])) < at[j]))), len(names))
    return stretch, at


def _size_k(la, lb):
    """The weight for two streams' sizes (log10 drainage km2); 1 where either isn't known."""
    return float(np.exp(-((la - lb) / NEAR_SIZE) ** 2)) if np.isfinite(la) and np.isfinite(lb) else 1.0


def _near_rule(corr, weight, warms=True):
    """A correction as used: cooling always, warming only on evidence weighing NEAR_WARM_K or more, and only on a map
    whose test takes the warming half (warms)."""
    corr = np.asarray(corr, float)
    return np.where((corr > 0) & (~np.asarray(warms, bool) | (np.asarray(weight) < NEAR_WARM_K)), 0.0, corr)


def near_correction(comids, km2=None, **k):
    """C to add to each reach's estimate (comids: the reaches' NHDPlus V2 comids, 05b's; km2: their drainage, as the
    estimate's size term reads it): the misses of the fit at the measured sites linked to it by flow, as the module text
    at NEAR_KM says; 0 where none is, or where the map's test didn't take the correction."""
    return near_detail(comids, km2, **k)["near_c"].to_numpy(float) * (1 - regional_share())      # (the model of all maps has its neighbours' in it)


def near_detail(comids, km2=None, sure=False):
    """near_correction() with what it rests on: per reach, near_c (C), weight (sum of k), and the measured site that
    weighs most in it: site, site_miss_c (what the fit misses there, C), site_km (flow distance). `sure`: only from
    the sites that may bring a reach over the 74 F mark (_may_mark)."""
    comids = np.asarray(pd.to_numeric(pd.Series(comids), errors="coerce"), float) if comids is not None else np.zeros(0)
    n = len(comids)
    out = pd.DataFrame(dict(near_c=np.zeros(n), weight=np.zeros(n), site=[None] * n, site_miss_c=np.nan, site_km=np.nan))
    rec = fit_record()
    if not rec or not rec.get("ok") or not rec.get("near", {}).get("used") or not os.path.exists(NEAR) or not n:
        return out
    # (the warming half's test asks what the 74 F mark would do with it: on the summers the mark reads, for the card too)
    warms = rec["near"].get("warms_recent" if todays(mark=True) else "warms", True)
    sites = pd.read_csv(NEAR)
    if sure:
        sites = sites[sites["mark"].astype(bool)].reset_index(drop=True)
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


NAMES = {"wet": "wetness index of the watershed / 100", "bfi": "share of its flow that is groundwater", "lava": "share of the watershed on young lava", "air": "August air (C)", "elev_km": "elevation (km)", "log_area": "log10 drainage area (km2)",
         "lake": "share of the drainage that comes through a lake within 200 m upstream (fading out on rivers of 50 to 500 km2)"}


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["loggers"]:
        loggers()
        raise SystemExit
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
    if "summers" in rec:
        su = rec["summers"]
        print(f"  WATER_SUMMERS={SUMMERS}: " + "; ".join(f"{k}: hidden sites off by {', '.join(map(str, v[:len(v) // 2]))} F, with it "
              f"{', '.join(map(str, v[len(v) // 2:]))}: {'taken' if ok else 'left out'}" for k, *v, ok in su["test_f"]))
        print(f"  a hidden creek is off by {su['hidden_f'][0]} F on average ({su['hidden_f'][2]} sites); water +{su['slope']} per degree of a "
              f"summer's air; the summers of {su['recent_years'][0]}-{su['recent_years'][1]}: air {su['recent_air'] * 1.8:+.2f} F, water "
              f"{su['slope'] * su['recent_air'] * 1.8:+.2f} F ({(su['slope'] * su['recent_air'] - su['offset']) * 1.8:+.2f} F on this fit)")
    if REGIONAL:
        import regionaltemp
        if regionaltemp.model():
            r_ = regionaltemp.model()["record"]
            print(f"  WATER_REGIONAL=on: {regional_share():g} of this map's estimate is the model of all maps, {r_['stamp']} (learned {r_['learned']} from {r_['places']:,} places)")
    print("  sites by source: " + ", ".join(f"{k} {v}" for k, v in d["source"].value_counts().items()))
    print("  left out (over 30 C, or far off the first fit):", ", ".join(f"{n} ({w:.1f} C)" for n, w in zip(left.name, left.w)) or "none")
    print(f"  written to {FIT}")
    if OWN and not ON:                 # (in a process of its own: SUMMERS is one setting for the whole of one)
        import subprocess, netfetch
        if subprocess.run([sys.executable, os.path.abspath(__file__), "loggers"], env={**os.environ, "WATER_SUMMERS": "normal", "WATER_REGIONAL": "off"}).returncode:
            netfetch.note("what the loggers measured was not read; their stretches keep the last table's" if os.path.exists(LOGGERS) else
                          "what the loggers measured was not read; their stretches show the estimate")
