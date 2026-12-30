"""The trout calendar's inputs for this area (troutcal.py says what the calendar is): after 10_sun.py, 11_context.py
and watertemp.py, before 06_map.py.

  output/<area>/calendar.json               the area's tables, which the map pages read (06_map.py: LBL["cal"]):
                                            the water temperature's year (the Water Quality Portal readings watertemp.py
                                            cached), each USGS gauge's year of flow (02b's daily records) and of ice, the
                                            area's year of turbidity, oxygen saturation and hatches, and the limits
  output/<area>/<range>/calendar_streams.csv  per reach: cz (the horizon at troutcal.AZ, one character a bearing, then
                                            the time zone where it isn't the area's), st (its state), for the checks
Downloads (netfetch.py: time limits, the last good copy when one fails), each kept 30 days:
  - the Water Quality Portal's stream turbidity and dissolved oxygen readings, and the oxygen sites, box by box
    (_shared/cache/wqp_{result,station}_{turbidity,oxygen}_<range>.csv, beside watertemp.py's temperature files)
  - the USGS Water Data API's daily discharge flags (estimated, ice) since 2000-10-01 at 02b's gauges
    (_shared/calendar/flags_<site>.csv), several gauges to a request
  - iNaturalist's verifiable records by week of the year in the area's boxes: all, mayflies and caddisflies, the big
    stoneflies, and ants, beetles and grasshoppers; and, in a box troutcal.FLY_PAD deg round them, all and each of
    troutcal.FLY_GROUPS' hatches, for what to fish with (netcache: calendar-inat-*)
  AREA=ne_ct ../.venv/bin/python 11b_calendar.py
"""
import os, json, time, numpy as np, pandas as pd, geopandas as gpd, rasterio
from shapely.geometry import box
from config import REGIONS, CRS, SHARED, MAP_OUT, NATIONAL, AREA, AREA_STATES, raw_dir, out_dir
import netfetch
import troutcal as tc

PTS = 4                                          # points per reach, as 10_sun.py
UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}
CACHE, CAL = f"{SHARED}/cache", f"{SHARED}/calendar"
os.makedirs(CAL, exist_ok=True)
DAYS30 = 30 * 86400
fresh = lambda p: os.path.exists(p) and time.time() - os.path.getmtime(p) < DAYS30 and os.environ.get("REFRESH") != "1"
area = gpd.GeoSeries([box(*v["bbox"]).buffer(3000) for v in REGIONS.values()], crs=CRS)
W_, S_, E_, N_ = area.to_crs(4326).total_bounds


def wqp(kind, char, tag):
    """The Water Quality Portal's stream rows for one characteristic, one request for each of the area's boxes (as
    watertemp.py fetches its temperatures, but box by box: the whole of LA in one request for turbidity was cut off by
    the server twice, 2026-11-24), each kept 30 days; rows two boxes share once."""
    out = []
    for r, v in REGIONS.items():
        W, S, E, N = gpd.GeoSeries([box(*v["bbox"]).buffer(3000)], crs=CRS).to_crs(4326).total_bounds
        p = f"{CACHE}/wqp_{kind.lower()}_{tag}_{r}.csv"
        if not fresh(p):
            def refresh(p=p, W=W, S=S, E=E, N=N):
                q = netfetch.fetch("GET", f"https://www.waterqualitydata.us/data/{kind}/search", tries=3, timeout=900,
                                   params=dict(bBox=f"{W:.3f},{S:.3f},{E:.3f},{N:.3f}", characteristicName=char,
                                               siteType="Stream", startDateLo="01-01-1995", mimeType="csv",
                                               **({"dataProfile": "narrowResult"} if kind == "Result" else {})), headers=UA)
                open(p + ".tmp", "wb").write(q.content)
                os.replace(p + ".tmp", p)
            try:
                netfetch.keep_old(p, refresh, f"Water Quality Portal ({char}, {r})")
            except Exception as e:     # noqa: BLE001 (no answer and no earlier copy: this box goes without)
                print(f"NOTE: Water Quality Portal ({char}, {r}) not fetched and no earlier copy ({e}); left out")
                continue
        try:
            out.append(pd.read_csv(p, low_memory=False))
        except pd.errors.EmptyDataError:
            pass
    if not out:
        return pd.DataFrame()
    t = pd.concat(out, ignore_index=True)
    key = "ResultIdentifier" if "ResultIdentifier" in t else "MonitoringLocationIdentifier" if "MonitoringLocationIdentifier" in t else None
    return t.drop_duplicates(key) if key else t


# ---- the area's tables ----
st = pd.read_csv(f"{CACHE}/wqp_station_temp.csv", low_memory=False).set_index("MonitoringLocationIdentifier")
st = st[~st.index.duplicated()]
temp = pd.read_csv(f"{CACHE}/wqp_result_temp.csv", low_memory=False)
import watertemp
watertemp.fit_record()      # (stops where the fit was made with the other kind of WATER_SUMMERS: one setting for both)
if watertemp.ON:       # the loggers' whole years and each half-month's own normal air, where hidden sites gain by them
    import summerair, tempsites

    def _pts(lat, lon):
        return gpd.GeoDataFrame(geometry=gpd.points_from_xy(lon, lat), crs=4326).to_crs(CRS)

    def _groups(lat, lon):
        d = pd.DataFrame(dict(lat=np.asarray(lat), lon=np.asarray(lon), yrs=""))
        d["comid"] = watertemp.area_at(_pts(d.lat, d.lon), comid=True)[1]
        return watertemp.hidden_groups(d)
    water = tc.water_year(lambda: tc.water_season_on(
        temp, st, tempsites.half_months((W_, S_, E_, N_)), summerair.normals, lambda la, lo: watertemp.elev_at(_pts(la, lo)), _groups),
        lambda: tc.water_season(temp, st))
    if "test_f" in water:
        print("water by half-month at hidden sites, F (creeks, squares; before -> after): " + "; ".join(
            f"{k} {a}, {b} -> {c}, {d}: {'taken' if t else 'left out'}" for k, a, b, c, d, t in water.pop("test_f")))
else:
    water = tc.water_season(temp, st)
print(f"water temperature's year from {max(water['n'])} sites at most a half-month (fewest {min(water['n'])}); "
      f"Jul-Aug mean {water['S']:.1f} C; Jan 1-15 a site at that mean reads {water['S'] + water['d'][0]:.1f} C, "
      f"May 1-15 {water['S'] + water['d'][8]:.1f} C, Oct 1-15 {water['S'] + water['d'][18]:.1f} C")
flow = f"{SHARED}/flow"
daily = pd.read_csv(f"{flow}/gauges_daily.csv.gz", dtype={"site_no": str})
sites = gpd.read_file(f"{flow}/gauge_sites.gpkg").to_crs(4326)
gauges = tc.flow_shapes(daily, sites)
print(f"flow's year from {len(gauges)} of {len(sites)} gauges")

# ice: the gauges' daily flags (02b keeps the values only), several gauges to a request, as 02b fetches the values,
# with the USGS key when there is one (USGS_API_KEY, or the private file ~/.config/usgs/api_key; netfetch.usgs_key)
WD = "https://api.waterdata.usgs.gov/ogcapi/v1/collections/daily/items"


def flag_pages(ids):
    params = dict(f="json", monitoring_location_id=",".join(f"USGS-{s}" for s in ids), parameter_code="00060",
                  statistic_id="00003", time=f"{tc.ICE_FROM}/{pd.Timestamp.now():%Y-%m-%d}", properties="monitoring_location_id,time,qualifier,time_series_id",
                  skipGeometry="true", limit=50000)
    js, feats = netfetch.fetch("GET", WD, headers={**UA, **netfetch.usgs_key(WD)}, timeout=300,
                               params=params).json(), []
    while True:
        feats += js["features"]
        nxt = next((l["href"] for l in js.get("links", []) if l.get("rel") == "next"), None)
        if nxt is None or not js["features"]:
            return pd.DataFrame([f["properties"] for f in feats],
                                columns=["monitoring_location_id", "time", "qualifier", "time_series_id"])
        js = netfetch.fetch("GET", nxt, headers={**UA, **netfetch.usgs_key(nxt)}, timeout=300).json()


need = [g[4] for g in gauges if not fresh(f"{CAL}/flags_{g[4]}.csv")]
n_days = (pd.Timestamp.now() - pd.Timestamp(tc.ICE_FROM)).days + 1
per = max(1, 49000 // n_days)
for i in range(0, len(need), per):
    b = need[i:i + per]

    def get(b=b):          # (written only when the whole batch came: a failed one keeps the earlier flags)
        t = flag_pages(b)
        for s in b:
            u = t[t.monitoring_location_id == f"USGS-{s}"]
            if len(u):                                 # a gauge with two series: the one with more days, as 02b keeps
                u = u[u.time_series_id == u.time_series_id.value_counts().idxmax()]
            q = u.qualifier.astype(str)
            pd.DataFrame({"date": u.time.str[:10], "est": q.str.contains("ESTIMATED|ICE").astype(int)}).sort_values(
                "date").to_csv(f"{CAL}/flags_{s}.csv.tmp", index=False)
            os.replace(f"{CAL}/flags_{s}.csv.tmp", f"{CAL}/flags_{s}.csv")
    try:
        netfetch.keep_old([f"{CAL}/flags_{s}.csv" for s in b], get, "USGS daily discharge flags")
    except Exception as e:             # noqa: BLE001 (no answer and no earlier flags: these gauges read no ice)
        print(f"NOTE: USGS flags of {', '.join(b)} not fetched and no earlier copy ({e}): no ice from them")
est = {g[4]: (pd.read_csv(f"{CAL}/flags_{g[4]}.csv") if os.path.exists(f"{CAL}/flags_{g[4]}.csv") else None)
       for g in gauges}
ice = tc.ice_shapes(est, water)
iced = [s for s, v in ice.items() if v is not None and max(v) > 0]
print(f"ice from {sum(v is not None for v in ice.values())} gauges' flags; {len(iced)} with ice-affected days"
      + (f", most in a half-month {max(max(ice[s]) for s in iced):.0%}" if iced else ""))

clarity = tc.clarity_season(wqp("Result", "Turbidity", "turbidity"))
print(f"clarity: turbidity at {max(clarity['n'])} sites at most a half-month; typical NTU by half-month "
      f"{clarity['ntu']}")
do_res, do_st = wqp("Result", "Dissolved oxygen (DO)", "oxygen"), wqp("Station", "Dissolved oxygen (DO)", "oxygen")
elev = {}
if len(do_st):
    import watertemp
    pts = gpd.GeoDataFrame(do_st[["MonitoringLocationIdentifier"]], crs=4326, geometry=gpd.points_from_xy(
        pd.to_numeric(do_st.LongitudeMeasure, errors="coerce"), pd.to_numeric(do_st.LatitudeMeasure, errors="coerce"))).to_crs(CRS)
    elev = dict(zip(pts.MonitoringLocationIdentifier, watertemp.elev_at(pts)))
    elev = {k: v for k, v in elev.items() if np.isfinite(v)}
oxygen = tc.oxygen_season(do_res, temp, elev)
print(f"oxygen: saturation at {max(oxygen['n'])} sites at most a half-month; by half-month {oxygen['sat']}")


def inat(taxa, pad=None):
    """Records by week in the area's box padded by tc.HATCH_PAD deg (pad None), or by pad deg (the fly groups)."""
    d = tc.HATCH_PAD if pad is None else pad

    def get():
        p = dict(swlat=S_ - d, swlng=W_ - d, nelat=N_ + d, nelng=E_ + d,
                 interval="week_of_year", verifiable="true", **({"taxon_id": taxa} if taxa else {}))
        r = netfetch.fetch("GET", "https://api.inaturalist.org/v1/observations/histogram", headers=UA, timeout=120, params=p)
        return r.json()["results"]["week_of_year"]
    box_ = (round(W_, 2), round(S_, 2), round(E_, 2), round(N_, 2)) + (() if pad is None else (pad,))
    name = f"calendar-inat-{netfetch.key(taxa or 'all', *box_)}"
    return netfetch.last_good(name, get, "iNaturalist records by week")


def inat_or_none(taxa, what, pad=None):
    """A further iNaturalist series (the big stoneflies, the terrestrials, the fly groups): None, with a NOTE, where it
    can't be had (the calendar then goes without it)."""
    try:
        return inat(taxa, pad)
    except Exception as e:             # noqa: BLE001 (no answer and no earlier copy)
        print(f"NOTE: iNaturalist {what} not fetched and no earlier copy ({e}); the calendar goes without them")
        return None


try:
    aq, allobs = inat(tc.HATCH_TAXA), inat(None)
    hatch = tc.hatch_curves(aq, allobs, inat_or_none(tc.STONE_TAXA, "big stoneflies"),
                            {k: inat_or_none(t, k) for k, t in tc.TERR_TAXA.items()})
except Exception as e:                 # noqa: BLE001 (no answer and no earlier copy: the part reads neutral)
    print(f"NOTE: iNaturalist not fetched and no earlier copy ({e}); the calendar goes without hatches")
    hatch = dict(rel=[None] * tc.HALF, n=[0] * tc.HALF)
peak = lambda c: "-" if c is None or c["rel"][0] is None else tc.MON[c["rel"].index(max(c["rel"])) // 2] + \
    (" 1-15" if c["rel"].index(max(c["rel"])) % 2 == 0 else " 16-end") + f" ({max(c['rel']):.2f}x)"
print(f"hatches: {sum(hatch['n']):,} aquatic insect records (mayflies, caddisflies, big stoneflies), at most {peak(hatch)}; "
      f"big stoneflies {sum(hatch.get('st', {}).get('n', [0])):,}, at most {peak(hatch.get('st'))}; "
      f"ants, beetles and grasshoppers {sum(hatch.get('terr', {}).get('n', [0])):,}, at most {peak(hatch.get('terr'))}")
print(f"relative to the year's share by half-month: aquatic {hatch['rel']}")
if hatch.get("terr"):
    print(f"terrestrial {hatch['terr']['rel']}")
# what to fish with: each hatch group's records in a box tc.FLY_PAD deg round the area (troutcal.FLY_GROUPS)
try:
    fly = tc.fly_curves({g["k"]: inat_or_none(g["taxa"], g["k"], tc.FLY_PAD) for g in tc.FLY_GROUPS},
                        inat(None, tc.FLY_PAD), (W_ + E_) / 2 < tc.FLY_WEST_LON)
    by_water = {g["k"]: g.get("t") for g in tc.FLY_GROUPS}
    how = lambda k, v: (" (not here)" if v["n"] < tc.FLY_PRESENT else "" if not by_water[k] and v["n"] >= tc.FLY_TIMED
                        and max(v["rel"]) >= tc.FLY_PEAK else " (by water temperature)")
    print(f"hatch groups ({'west' if fly['west'] else 'east'}), records within {tc.FLY_PAD} deg: "
          + ", ".join(f"{k} {v['n']:,}{how(k, v)}" for k, v in fly["g"].items()))
except Exception as e:                 # noqa: BLE001 (no answer and no earlier copy: no fly lines)
    print(f"NOTE: iNaturalist's records round the area not fetched and no earlier copy ({e}); no fly lines")
    fly = None

# ---- per reach: the horizon, the state and its time zone ----
states = gpd.read_file(f"zip://{NATIONAL}/tl_2024_us_state.zip", columns=["STUSPS"]).to_crs(4326)
rows, named_reaches = {}, []
for r in REGIONS:
    if not os.path.exists(f"{out_dir(r)}/streams_scored.gpkg"):
        continue
    s = gpd.read_file(f"{out_dir(r)}/streams_scored.gpkg", columns=["sid", "name", "elev_m", "area_km2"]).to_crs(CRS)
    named_reaches.append(s[["name", "elev_m", "area_km2", "geometry"]])
    fr = (np.arange(PTS) + 0.5) / PTS
    pts = [g.interpolate(f, normalized=True) for g in s.geometry for f in fr]
    with rasterio.open(f"{raw_dir(r)}/dem_10m.tif") as src:
        z = src.read(1).astype("float32")
        z[z < -1000] = np.nan
        T = src.transform
    step = 4000 * PTS
    hz = np.vstack([tc.horizon_codes(z, T, [p.x for p in pts[i:i + step]], [p.y for p in pts[i:i + step]])
                    for i in range(0, len(pts), step)])
    del z
    mid = gpd.GeoSeries(s.geometry.interpolate(0.5, normalized=True), crs=CRS).to_crs(4326)
    j = gpd.sjoin(gpd.GeoDataFrame(geometry=mid.values, crs=4326), states, how="left", predicate="within")
    stv = j.groupby(level=0).STUSPS.first().reindex(range(len(s))).fillna("").values
    rows[r] = pd.DataFrame({"sid": s.sid, "hz": [tc.pack_horizon(hz[i * PTS:(i + 1) * PTS]) for i in range(len(s))],
                            "st": stv, "tz": [tc.tz_of(a, p.x, p.y) for a, p in zip(stv, mid)]})

allr = pd.concat(rows.values(), ignore_index=True)
tz0, dst0 = allr.tz.mode().iloc[0]
for r, t in rows.items():
    t.assign(cz=[tc.pack(h, z[0], tz0) for h, z in zip(t.hz, t.tz)])[["sid", "cz", "st"]].to_csv(
        f"{out_dir(r)}/calendar_streams.csv", index=False)
    print(f"{r}: {len(t)} reaches | states {t.st.value_counts().to_dict()} | horizon due south median "
          f"{np.median([tc.CHARS.index(c[6]) for c in t.hz]):.0f} deg")
other = allr.tz.map(lambda z: z[0] != tz0).sum()
print(f"time zone UTC{tz0:+d}{' with daylight saving time' if dst0 else ''}" + (f"; {other} reaches in another" if other else ""))

# low oxygen below dams (troutcal.OXY_LOW): the oxygen sites with a month at least half under 6 mg/L, on the reach
# each lies on; the pages note them on that river's tailwater reaches between the dam and the site
oxylow = tc.low_oxygen_sites(do_res, do_st, pd.concat(named_reaches, ignore_index=True) if named_reaches else None)
print(f"low oxygen: {len(oxylow)} oxygen sites with a month at least half under {tc.OXY_LOW[2]:.0f} mg/L"
      + "".join(f"\n  {s[4]} ({s[2]}): " + ", ".join(f"{tc.MON[m - 1]} {lo} of {n}" for m, n, lo, _ in s[7]) for s in oxylow))
# the stream-insect samples near the area's reaches (benthic.py): which hatch groups live near each, for the pages
if fly is not None:
    fly["area"] = AREA                 # its own rivers' hatch charts (hatchcharts.py)
    try:
        import benthic
        # the other stream-insect sources the inventory lists (reports, hatch charts, agency files, services' rows in the
        # area's boxes), stored once each (insect_store.py); what each gave goes to the manifest, not to the pages
        import insect_store
        _store = benthic.store_ok()      # None when the external drive is unplugged: nothing is stored then, and
        if _store:                       # benthic.sites() below takes the last summary's samples
            _m = insect_store.update(_store, f"{os.path.dirname(os.path.abspath(__file__))}/../data/insect_sources.csv",
                                     benthic.DAYS, benthic.PACE, AREA, (W_, S_, E_, N_))
            print(f"insect sources stored: {sum(1 for v in _m.values() if v['ok'])} read, "
                  f"{sum(1 for v in _m.values() if not v['ok'])} not")
        smp = benthic.sites(AREA, (W_, S_, E_, N_), gpd.GeoDataFrame(pd.concat(named_reaches, ignore_index=True), crs=CRS),
                            [g["sx"] for g in tc.FLY_GROUPS], tc.FLY_SAMPLE["km"], f"{CAL}/benthic_sites.json",
                            AREA_STATES) \
            if named_reaches else None
    except Exception as e:             # noqa: BLE001 (any failure: the calendar goes without the samples)
        print(f"NOTE: the insect samples not read ({e}); the hatches go by the region's records and the water")
        smp = None
    if smp:
        fly["samples"] = smp
        found = [sum(1 for x in smp["sites"] if x[3] >> i & 1) for i in range(len(tc.FLY_GROUPS))]
        print(f"insect samples: {smp['n']:,} at {len(smp['sites']):,} sites within {tc.FLY_SAMPLE['km']:.0f} km of the "
              f"reaches ({sum(x[5] if len(x) > 5 else x[4] for x in smp['sites']):,} whole-community; before one "
              f"sample's copies are joined: " + ", ".join(f"{k} {v:,}" for k, v in smp.get("src", {}).items())
              + "); sites finding each group: " + ", ".join(f"{g['k']} {n}" for g, n in zip(tc.FLY_GROUPS, found)
                                                            if g["sx"]))
        pu = {tc.FLY_GROUPS[int(i)]["k"]: sum(v) for i, v in smp["pupae"].items()}
        print(f"  samples with pupae: {pu or 'none'}")
json.dump({**tc.table(water, gauges, ice, clarity, oxygen, hatch, int(tz0), bool(dst0), oxylow, fly),
           **({"water_summers": watertemp.SUMMERS} if watertemp.ON else {})}, open(f"{MAP_OUT}/calendar.json", "w"),
          separators=(",", ":"))
print(f"calendar.json: {os.path.getsize(f'{MAP_OUT}/calendar.json'):,} bytes")
