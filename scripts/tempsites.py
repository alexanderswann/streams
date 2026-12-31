"""Measured July-August stream temperatures from continuous loggers, for watertemp.py's fit beside the Water Quality
Portal's samples (2026-12-01).

Why: the Water Quality Portal's temperatures are mostly single field readings (on the 8 maps of 2026-12-01, 1 to 57
sites a map had 20+ summer days; most had 1 or 2 readings). A logger's summer gives a site's typical temperature
far better, and the fit weighs sites by how well each is known (watertemp.py: sigma_w^2 / n).

Each source gives one row per site: id, name, lat, lon, w (C: the site's July-August typical temperature, on
watertemp.py's target), n (days measured), y0 / y1 (first and last year), source. Every download goes through
netfetch (a last good copy per request; a source that fails with no copy is left out with a NOTE: the fit then runs
on the sites it has).

  usgs2024 the USGS compilation of multi-agency stream temperatures (Oliver et al. 2024, CC0): NorWeST's loggers
           (western national forests and their partners), EcoSHEDS's (Northeast: CT DEEP, VT Fish & Wildlife, ...) and
           USGS records the API has no daily values for; to 2022. On 2026-12-01 it gave NE Connecticut 246 sites (the
           map had 60), central Vermont 92, Jackson 37, LA 10; the five new maps 2 to 1,711 (Oregon Cascades).
  shen2017 Shenandoah National Park's 115 headwater loggers, 2012-2016 (USGS Leetown, public domain): the Lexington map.
  ns204    the Southeast brook-trout network's 204 paired air/water loggers, 2010-2015 (CC0), north Georgia to
           Pennsylvania: the Smokies, north Georgia, Lexington and western NC maps. Its daily file was downloaded once by
           hand (ScienceBase serves it only through its web page, behind a captcha). The 30-minute file's clock is
           local time though stamped "Z" (water coolest at 7-8 and warmest at 16-17 by it); read so, the median of its
           July-August daily means is on watertemp.py's target, the 07:00-18:00 median: +0.07 C on average, 0.31 C RMS
           at the 204 sites (2026-12-02).
  usgs     USGS continuous water temperature (parameter 00010), daily means (statistic 00003), from the Water Data
           OGC API's `daily` collection (api.waterdata.usgs.gov; public domain). One request per map and year, by the
           map's box: July-August of every year since START_YEAR. w is the median of the July-August daily means.
           On watertemp.py's target, the median of the 07:00-18:00 readings: tested on 2023's 15-minute records at 56
           sites of 5 maps (SE PA, Smokies, Jackson, north Georgia): the median of the daily means misses it by 0.01 C
           on average, 0.30 C RMS (the night's low and the afternoon's high fall either side of the day's mean; the
           daily maximum's half-way point reads 0.8 C too warm).
  ecosheds the EcoSHEDS Water Temperature Database's public export (wtdb.ecosheds.org; USGS / UMass): the daily means
           of the Northeast's and Mid-Atlantic's loggers to the summer just past (usgs2024 stops at 2022), QC-flagged
           days left out, a day kept with 75 % of its series' usual readings (DAY_SHARE). Fetched once a half-year
           (WTDB_DAYS) as one zip, read down to its summer sites. Licences differ by provider (CC0 for most state and
           federal agencies; the rest public with no licence granted): the maps publish only the fit, no logger records.
           2026-12-10: NE Connecticut 458 summer sites, central Vermont 201, Lexington 68, central PA 14.
  srbc     the Susquehanna River Basin Commission's continuous instream monitoring stations (15-minute temperature,
           pH, conductance), the latest SRBC_SUMMERS summers each, a station-summer per request, paced (PACE_S) and
           cached for good; it stops at the first refusal. 46 stations in central PA's box, none within 150 m of a USGS
           compilation logger (2026-12-10).
  cdec     California's CDEC stations with water temperature (sensor 25, hourly), the operators that report only USGS
           gauges left out (those come from usgs): one request a station, paced and cached. 2026-12-10: 41 stations in
           the Feather-Yuba box, 27 Shasta-Lassen, 13 southern Sierra, 10 LA; few have the July-August days.
  ceden    (readings, not sites: READINGS) California's CEDEN field results on data.ca.gov: the water temperature of
           each sampling visit, read like the Water Quality Portal's (watertemp.py: daytime readings, the site's median),
           which carries none of CEDEN's. 2026-12-10: 97 to 208 sites a California map.
On the sites the fits share, the four sources moved the held-out error of the July-August estimate (2026-12-10): LA
5.0 -> 4.7 F, southern Sierra 4.8 -> 4.5 F, Shasta-Lassen 4.8 -> 4.9 F (CEDEN's valley sites pull it 1.4 F warm), the
other five maps they reach within 0.1 F.
"""
import datetime as dt, os
import numpy as np, pandas as pd
import netfetch

START_YEAR = 1995       # as the Water Quality Portal's query (watertemp._wqp)
WD = "https://api.waterdata.usgs.gov/ogcapi/v1/collections"
UA = {"User-Agent": "stream-map-research/0.1 (automated reader; academic)"}
MIN_DAYS = 10           # a logger site needs this many July-August days


def _items(coll, **params):
    """Every feature's properties a query matches, following the "next" links (as 02b_download_flow.items)."""
    js, out = netfetch.fetch("GET", f"{WD}/{coll}/items", headers={**UA, **netfetch.usgs_key(WD)}, tries=2, timeout=300,
                             params=dict(f="json", **params)).json(), []
    while True:
        out += [f["properties"] | {k: f[k] for k in ("id", "geometry") if f.get(k)} for f in js["features"]]
        nxt = next((l["href"] for l in js.get("links", []) if l.get("rel") == "next"), None)
        if nxt is None or not js["features"]:
            return out
        js = netfetch.fetch("GET", nxt, headers={**UA, **netfetch.usgs_key(nxt)}, tries=2, timeout=300).json()


def usgs(bounds):
    """USGS logger sites in the box bounds (W, S, E, N, degrees) with July-August daily mean water temperatures."""
    W, S, E, N = bounds
    bb = f"{W:.3f},{S:.3f},{E:.3f},{N:.3f}"
    today = dt.date.today()
    last = today.year if today.month >= 9 else today.year - 1
    rows = []
    for yr in range(START_YEAR, last + 1):
        name = f"usgs-temp-{netfetch.key(bb, yr)}"
        # a summer two or more years back hardly changes (approval of provisional values): a copy under a year old
        # stands; recent summers are fetched again after 30 days
        got = netfetch.fresh_copy(name, 365 if yr < today.year - 1 else 30)
        if got is None:
            got = netfetch.last_good(name, lambda yr=yr: _items(
                "daily", bbox=bb, parameter_code="00010", statistic_id="00003", time=f"{yr}-07-01/{yr}-08-31",
                skipGeometry="true", limit=50000, properties="monitoring_location_id,time,value"),
                f"USGS daily water temperature {yr}")
        rows += got
    d = pd.DataFrame(rows, columns=["monitoring_location_id", "time", "value"])
    d["v"] = pd.to_numeric(d.value, errors="coerce")
    d["date"] = pd.to_datetime(d.time, errors="coerce")
    d = d[d.v.between(0, 40) & d.date.dt.month.isin([7, 8])]
    site = d.groupby("monitoring_location_id").agg(w=("v", "median"), n=("v", "size"), y0=("date", "min"), y1=("date", "max"))
    site = site[site.n >= MIN_DAYS]
    if not len(site):
        return pd.DataFrame(columns=["id", "name", "lat", "lon", "w", "n", "y0", "y1", "source"])
    site["yrs"] = summers(d.monitoring_location_id, d.date, d.v)
    ids = sorted(site.index)
    ml = netfetch.last_good(f"usgs-temp-sites-{netfetch.key(ids)}", lambda: [
        f for i in range(0, len(ids), 40) for f in _items(
            "monitoring-locations", id=",".join(ids[i:i + 40]), limit=1000,
            properties="monitoring_location_name,site_type_code")], "USGS water temperature sites")
    m = pd.DataFrame([dict(id=f["id"], name=f.get("monitoring_location_name"), type=f.get("site_type_code") or "",
                           lon=f["geometry"]["coordinates"][0], lat=f["geometry"]["coordinates"][1]) for f in ml
                      if f.get("geometry")]).set_index("id")
    m = m[m.type.str.startswith("ST")]        # streams (and their canal and ditch subtypes), as the WQP's siteType
    site = site.join(m[["name", "lat", "lon"]], how="inner")
    site["y0"], site["y1"] = site.y0.dt.year, site.y1.dt.year
    return site.rename_axis("id").reset_index().assign(source="usgs")


MAXMIN_OVER = 0.1      # C the middle of a day's highest and lowest temperature lies above the day's mean: 0.10 +- 0.16 over
                       # 410 summers at gauges of 9 maps that publish all three (2005, 2015, 2023; read 2026-12-29)
LIVE_FROM = 2007       # the first summer the API's 15-minute readings reach back to


def usgs_more(bounds, held=()):
    """USGS stream thermometers in the box that publish no July-August daily mean usgs() reads (held: the ids it and the
    compilation gave): those with the day's highest and lowest temperature only (their middle, less MAXMIN_OVER), with a
    daily median, with 15-minute readings only (the day's mean, from days with DAY_SHARE of the usual readings), and
    those whose daily means ended before START_YEAR. Any year: most ran in the 1950s to 1990s, so they are read only
    where each reading is judged against its own summer's air (watertemp.py's SUMMERS). One request for the map's
    series, then one for each 25 thermometers and statistic and one for each live-only thermometer's summer; kept
    180 days. Columns as usgs(), with `yrs`."""
    W, S, E, N = bounds
    bb = f"{W:.3f},{S:.3f},{E:.3f},{N:.3f}"
    cols = ["id", "name", "lat", "lon", "w", "n", "y0", "y1", "source", "yrs"]
    get = lambda coll, **k: _items(coll, skipGeometry="true", limit=50000, **k)

    def kept(name, what, f, days=180):
        got = netfetch.fresh_copy(name, days)
        return got if got is not None else netfetch.last_good(name, f, what)
    ser = kept(f"usgs-temp-series-{netfetch.key(bb)}", "USGS water temperature series", lambda: get(
        "time-series-metadata", bbox=bb, parameter_code="00010",
        properties="monitoring_location_id,statistic_id,begin,end"))
    ser = pd.DataFrame(ser, columns=["monitoring_location_id", "statistic_id", "begin", "end"]) \
        .rename(columns={"monitoring_location_id": "id"})
    ser = ser[~ser.id.isin({f"USGS-{str(x).removeprefix('USGS-')}" for x in held})]
    if not len(ser):
        return pd.DataFrame(columns=cols)
    has_ = ser.groupby("id").statistic_id.agg(lambda s: set(s.dropna()))
    how = has_.map(lambda s: "00003" if "00003" in s else "maxmin" if {"00001", "00002"} <= s else "00008" if "00008" in s else "live")
    day = []
    for stat, sites in (("00003", how.index[how == "00003"]), ("00008", how.index[how == "00008"]),
                        ("00001", how.index[how == "maxmin"]), ("00002", how.index[how == "maxmin"])):
        for i in range(0, len(sites), 25):
            ids = sorted(sites)[i:i + 25]
            rows = kept(f"usgs-temp-more-{netfetch.key(ids, stat)}", f"USGS daily water temperature ({stat})", lambda: [
                x for x in get("daily", monitoring_location_id=",".join(ids), parameter_code="00010", statistic_id=stat,
                               properties="monitoring_location_id,time,value") if x["time"][5:7] in ("07", "08")])
            day += [(x["monitoring_location_id"], x["time"][:10], stat, x["value"]) for x in rows]
    today = dt.date.today()
    last = today.year if today.month >= 9 else today.year - 1
    live = ser[ser.id.isin(how.index[how == "live"]) & ser.end.notna()]
    for x in live.itertuples():
        for yr in range(max(LIVE_FROM, int(x.begin[:4])), min(last, int(x.end[:4])) + 1):
            if x.begin[:10] > f"{yr}-08-22" or x.end[:10] < f"{yr}-07-10":
                continue
            rows = kept(f"usgs-temp-live-{netfetch.key(x.id, yr)}", f"USGS live water temperature {x.id} {yr}",
                        lambda: _live_days(x.id, yr), 3650 if yr < last else 30)
            day += [(x.id, a, "live", b) for a, b in rows]
    d = pd.DataFrame(day, columns=["id", "date", "stat", "v"])
    d["v"] = pd.to_numeric(d.v, errors="coerce")
    d = d[d.v.between(0, 40)].drop_duplicates(["id", "date", "stat"])
    p = d.pivot(index=["id", "date"], columns="stat", values="v").reindex(columns=["00001", "00002", "00003", "00008", "live"])
    v = p["00003"].fillna(p["00008"]).fillna(p["live"]).fillna((p["00001"] + p["00002"]) / 2 - MAXMIN_OVER)
    d = v.dropna().rename("v").reset_index()
    d["date"] = pd.to_datetime(d.date)
    d = d[d.date.dt.year >= MORE_FROM]
    s = d.groupby("id").agg(w=("v", "median"), n=("v", "size"), y0=("date", "min"), y1=("date", "max"))
    s["yrs"] = summers(d.id, d.date, d.v)
    s = s[s.n >= MIN_DAYS]
    if not len(s):
        return pd.DataFrame(columns=cols)
    ids = sorted(s.index)
    ml = kept(f"usgs-temp-more-sites-{netfetch.key(ids)}", "USGS water temperature sites", lambda: [
        f for i in range(0, len(ids), 40) for f in _items("monitoring-locations", id=",".join(ids[i:i + 40]), limit=1000,
                                                          properties="monitoring_location_name,site_type_code")])
    m = pd.DataFrame([dict(id=f["id"], name=f.get("monitoring_location_name"), type=f.get("site_type_code") or "",
                           lon=f["geometry"]["coordinates"][0], lat=f["geometry"]["coordinates"][1]) for f in ml
                      if f.get("geometry")]).set_index("id")
    s = s.join(m[m.type.str.startswith("ST")][["name", "lat", "lon"]], how="inner")
    s["y0"], s["y1"] = s.y0.dt.year, s.y1.dt.year
    return s.rename_axis("id").reset_index().assign(source="usgs_more")[cols]


MORE_FROM = 1950        # summerair.py's first summer


def _live_days(site, yr):
    """[(day, mean C)] of a USGS thermometer's 15-minute readings in July-August of yr (local days taken as UTC less 6 h,
    near enough for a day's mean); days with under DAY_SHARE of the series' usual readings are left out."""
    got = _items("continuous", monitoring_location_id=site, parameter_code="00010", skipGeometry="true", limit=10000,
                 time=f"{yr}-07-01T06:00:00Z/{yr}-09-01T06:00:00Z", properties="time,value")
    t = pd.DataFrame(got, columns=["time", "value"])
    if not len(t):
        return []
    t["v"] = pd.to_numeric(t.value, errors="coerce")
    t["day"] = (pd.to_datetime(t.time, utc=True) - pd.Timedelta(hours=6)).dt.date
    g = t[t.v.between(0, 40)].groupby("day").v.agg(["mean", "size"])
    g = g[g["size"] >= DAY_SHARE * g["size"].median()]
    return [(str(a), round(float(b), 3)) for a, b in g["mean"].items()]


COMPILED = "https://www.sciencebase.gov/catalog/file/get/5f60d95e82ce3550e3c23133?f=__disk__"
COMPILED_FILES = {"site_metadata.csv": "7a%2F9a%2F01%2F7a9a0194fc91ba06f4e950c2c16e2279ea699e62",
                  "daily_stream_temperature.zip": "66%2F74%2Fa4%2F6674a4d1367ef06084ea734a5d264fb5f62dbe1a"}
COMPILED_SOURCES = ("norwest", "ecosheds", "nwis_uv", "nwis_dv")   # not its Water Quality Portal part: watertemp.py
                                                                    # reads the Portal itself


def _local(d, name, key):
    """The file in the data folder, else the user's copy. www.sciencebase.gov refuses Claude's agents: never fetched."""
    import os
    if os.path.exists(f"{d}/{name}"):
        return f"{d}/{name}"
    import surveyfiles
    f = surveyfiles.user_file(key, name.lower())
    if not f:
        raise FileNotFoundError(f"{name}: a file for the user to download into {surveyfiles.INBOX}/us/{key}/")
    return f


def compiled_summary():
    """The national July-August table of the USGS compilation (Oliver et al. 2024), one row per site, made once
    from the 2.4 GB daily file and kept beside it: <NATIONAL>/stream_temp_usgs2024/summer_sites.csv."""
    import os
    from config import NATIONAL
    d = f"{NATIONAL}/stream_temp_usgs2024"
    out = f"{d}/summer_sites.csv"
    if os.path.exists(out):
        return pd.read_csv(out)
    os.makedirs(d, exist_ok=True)
    meta = _local(d, "site_metadata.csv", "stream_temp_usgs2024")
    t = _compiled_days()
    s = t.groupby("site_id").agg(w=("mean_temp_degC", "median"), n=("mean_temp_degC", "size"),
                                 y0=("date", lambda x: int(x.min()[:4])), y1=("date", lambda x: int(x.max()[:4])),
                                 src=("source", "first"))
    m = pd.read_csv(meta, usecols=["site_id", "site_type", "collection_agency", "longitude", "latitude"]) \
        .drop_duplicates("site_id").set_index("site_id")
    s = s.join(m, how="inner").rename_axis("site_id").reset_index()
    s.to_csv(out + ".tmp", index=False)
    os.replace(out + ".tmp", out)
    return s


def _compiled_days():
    """The compilation's July-August daily means of loggers since START_YEAR: site_id, date (text), mean_temp_degC, source."""
    from config import NATIONAL
    daily = _local(f"{NATIONAL}/stream_temp_usgs2024", "daily_stream_temperature.zip", "stream_temp_usgs2024")
    parts = []
    for c in pd.read_csv(daily, usecols=["site_id", "date", "mean_temp_degC", "source", "frequency"],
                         dtype={"site_id": str, "date": str, "source": str, "frequency": str}, chunksize=2_000_000):
        # loggers: USGS's continuous records, and NorWeST's and EcoSHEDS's (all loggers; their frequency is left blank)
        c = c[c.source.isin(COMPILED_SOURCES) & ((c.frequency == "continuous") | c.source.isin(["norwest", "ecosheds"]))
              & c.date.str[5:7].isin(["07", "08"])
              & (c.date.str[:4] >= str(START_YEAR))]
        parts.append(c[["site_id", "date", "mean_temp_degC", "source"]])
    t = pd.concat(parts, ignore_index=True)
    return t[t.mean_temp_degC.between(0, 40)]


def usgs2024(bounds):
    """Continuous loggers in the USGS compilation of multi-agency stream temperatures, 1894-2022 (Oliver et al. 2024,
    doi:10.5066/P9EMWZ35, CC0): the US Forest Service's NorWeST loggers (national forests, state agencies, tribes and
    watershed councils across the West), the EcoSHEDS loggers (USGS / UMass: state agencies, Trout Unlimited, universities
    across the Northeast and Mid-Atlantic), and USGS records the daily API doesn't serve (sites with 15-minute readings
    and no published daily values). w: the median of the July-August daily means, as usgs()."""
    W, S, E, N = bounds
    s = compiled_summary()
    s = s[s.longitude.between(W, E) & s.latitude.between(S, N) & s.site_type.fillna("ST").str.startswith("ST")
          & (s.n >= MIN_DAYS)]
    return pd.DataFrame(dict(id=s.site_id, name=s.site_id, lat=s.latitude, lon=s.longitude, w=s.w, n=s.n, y0=s.y0,
                             y1=s.y1, source=np.where(s.src.isin(["norwest", "ecosheds"]), s.src, "usgs")))


SHEN = "https://www.sciencebase.gov/catalog/file/get/594bdc88e4b062508e385039?f=__disk__"
SHEN_FILES = {"TempSites_UTMcoords_v2.csv": "d8%2F79%2F47%2Fd8794736f40ce1a5d40499702f5c7dea886833b4",
              "Water_hourly_WY2012to2016_long_v2.csv": "b6%2Fdb%2Fc2%2Fb6dbc2881eca551776a1425164c041c028c1f7b0"}


def shen2017(bounds):
    """Shenandoah National Park's headwater loggers (USGS Leetown Science Center: Johnson, Snyder & Hitt 2017, "Air-water
    temperature data for the study of groundwater influence on stream thermal regime", doi:10.5066/F7B56H72; public
    domain): about 120 sites in 17 watersheds, hourly, 2012-2016. The hourly file is read once into the sites' July-August
    medians of daily means (as usgs()), kept beside it: <NATIONAL>/stream_temp_shen2017/summer_sites.csv."""
    import os
    from config import NATIONAL
    d = f"{NATIONAL}/stream_temp_shen2017"
    out = f"{d}/summer_sites.csv"
    if not os.path.exists(out):
        os.makedirs(d, exist_ok=True)
        places = _local(d, "TempSites_UTMcoords_v2.csv", "stream_temp_shen2017")
        day = _shen_days()
        s = day.groupby("SiteID").agg(w=("v", "median"), n=("v", "size"), y0=("dt", lambda x: min(x).year),
                                      y1=("dt", lambda x: max(x).year))
        xy = pd.read_csv(places).set_index("SiteID")
        import geopandas as gpd
        p = gpd.GeoSeries(gpd.points_from_xy(xy.Easting, xy.Northing), crs=26917).to_crs(4326)   # NAD83 / UTM 17N
        xy["lon"], xy["lat"] = p.x.values, p.y.values
        s = s.join(xy[["lat", "lon"]], how="inner").rename_axis("site").reset_index()
        s.to_csv(out + ".tmp", index=False)
        os.replace(out + ".tmp", out)
    s = pd.read_csv(out)
    W, S, E, N = bounds
    s = s[s.lon.between(W, E) & s.lat.between(S, N) & (s.n >= MIN_DAYS)]
    return pd.DataFrame(dict(id="SHEN-" + s.site, name="Shenandoah NP logger " + s.site, lat=s.lat, lon=s.lon, w=s.w,
                             n=s.n, y0=s.y0, y1=s.y1, source="shen2017"))


def _shen_days():
    """Shenandoah's July-August daily means: SiteID, dt (the day), v."""
    from config import NATIONAL
    t = pd.read_csv(_local(f"{NATIONAL}/stream_temp_shen2017", "Water_hourly_WY2012to2016_long_v2.csv", "stream_temp_shen2017"))
    t["dt"] = pd.to_datetime(t.DateTime, format="%m/%d/%Y %H:%M:%S", errors="coerce")
    t = t[t.dt.dt.month.isin([7, 8]) & t.TempC.between(0, 40)]
    return t.groupby(["SiteID", t.dt.dt.date]).TempC.mean().rename("v").reset_index()


NS204 = "https://www.sciencebase.gov/catalog/file/get/635c2482d34ebe442504b33b?f=__disk__"
NS204_SITES = "78%2F53%2Fe6%2F7853e64a7fe362ffc23093b5203191c1137a5c3a"     # NS204_Sites.csv (direct download)
NS204_DAILY = "NS204_temps_daily.csv"   # ScienceBase's cloud store: downloaded once by hand (no direct link)


def ns204(bounds):
    """The Southeast brook-trout network's paired air/water loggers (USGS, U.S. Forest Service and partners: "Paired air
    and stream temperature measurements in the Southeastern United States from 2010 to 2015",
    sciencebase.gov/catalog/item/635c2482d34ebe442504b33b; CC0): 204 sites from north Georgia to Pennsylvania, most on
    brook trout headwaters, daily means 2010-2015. The daily file sits in ScienceBase's cloud store, which serves it only
    through its web page, so it was downloaded once by hand into <NATIONAL>/stream_temp_ns204/ (2026-12-02); the sites
    file comes through netfetch with a last good copy. Read once into the sites' July-August medians of daily means (as
    usgs()), kept beside them: <NATIONAL>/stream_temp_ns204/summer_sites.csv. No daily file: no sites (a NOTE)."""
    import os
    from config import NATIONAL
    d = f"{NATIONAL}/stream_temp_ns204"
    out = f"{d}/summer_sites.csv"
    if not os.path.exists(out):
        sites = _local(d, "NS204_Sites.csv", "stream_temp_ns204")
        t = _ns204_days()
        s = t.groupby("SiteID").agg(w=("WaterTemp_c_MEAN", "median"), n=("WaterTemp_c_MEAN", "size"),
                                    y0=("dt", lambda x: x.min().year), y1=("dt", lambda x: x.max().year))
        xy = pd.read_csv(sites).set_index("SiteID")[["Lat", "Long"]].rename(columns={"Lat": "lat", "Long": "lon"})
        s = s.join(xy, how="inner").rename_axis("site").reset_index()
        s.to_csv(out + ".tmp", index=False)
        os.replace(out + ".tmp", out)
    s = pd.read_csv(out)
    W, S, E, N = bounds
    s = s[s.lon.between(W, E) & s.lat.between(S, N) & (s.n >= MIN_DAYS)]
    return pd.DataFrame(dict(id="NS204-" + s.site.astype(str), name="SE brook trout logger " + s.site.astype(str),
                             lat=s.lat, lon=s.lon, w=s.w, n=s.n, y0=s.y0, y1=s.y1, source="ns204"))


def _ns204_days():
    """The network's July-August daily means: SiteID, dt, WaterTemp_c_MEAN."""
    from config import NATIONAL
    t = pd.read_csv(_local(f"{NATIONAL}/stream_temp_ns204", NS204_DAILY, "stream_temp_ns204"),
                    usecols=["SiteID", "Date", "WaterTemp_c_MEAN"])
    t["dt"] = pd.to_datetime(t.Date, errors="coerce")
    return t[t.dt.dt.month.isin([7, 8]) & t.WaterTemp_c_MEAN.between(0, 40)]


WTDB = "https://wtdb.ecosheds.org/api/v1/public/staged/"
WTDB_DAYS = 180          # the staged file is rebuilt nightly; its summer table is made again when this old
DAY_SHARE = 0.75         # a logger day counts when it holds this share of the series' usual readings a day


def wtdb():
    """The national July-August table of the EcoSHEDS Water Temperature Database (USGS / UMass Amherst), one row per
    station: its nightly export of every station's daily means (one zip, ~45 MB), read into the stations' medians of
    July-August daily means and kept as <NATIONAL>/stream_temp_wtdb/summer_sites.csv (made again after WTDB_DAYS).
    Days flagged FAIL or SUSPECT by the database's checks are left out, and so are partial days (under DAY_SHARE of the
    series' usual count of readings: a logger put in or taken out that day)."""
    import os, time
    from config import NATIONAL
    d = f"{NATIONAL}/stream_temp_wtdb"
    out = f"{d}/summer_sites.csv"
    if os.path.exists(out) and time.time() - os.path.getmtime(out) < WTDB_DAYS * 86400:
        return pd.read_csv(out)
    os.makedirs(d, exist_ok=True)
    z = f"{d}/ecosheds-wtdb-staged-daily.zip"
    try:
        js = netfetch.fetch("GET", WTDB, tries=2, timeout=60, headers=netfetch.UA).json()
        url = next(f["download_url"] for f in js["files"] if f.get("kind") == "all" and f.get("resolution") == "daily")
        netfetch.urlretrieve(url, z + ".part", read=300, limit=3600)
        os.replace(z + ".part", z)
    except Exception as e:             # noqa: BLE001 (no new export: the last table, or the last zip, stands)
        if os.path.exists(out):
            netfetch.note(f"EcoSHEDS export not fetched ({netfetch._short(e)}); its table of {dt.datetime.fromtimestamp(os.path.getmtime(out)):%Y-%m-%d} stands")
            return pd.read_csv(out)
        if not os.path.exists(z):
            raise
    t = _wtdb_days()
    s = t.groupby(["provider_code", "station_code"]).agg(
        w=("mean_value", "median"), n=("mean_value", "size"), y0=("date_local", lambda x: int(x.min()[:4])),
        y1=("date_local", lambda x: int(x.max()[:4])), lat=("latitude", "first"), lon=("longitude", "first")).reset_index()
    s.to_csv(out + ".tmp", index=False)
    os.replace(out + ".tmp", out)
    return s


def _wtdb_days():
    """The EcoSHEDS export's July-August daily means that count (wtdb()): provider_code, station_code, date_local, mean_value."""
    import zipfile
    from config import NATIONAL
    z = f"{NATIONAL}/stream_temp_wtdb/ecosheds-wtdb-staged-daily.zip"
    cols = ["station_code", "latitude", "longitude", "timeseries_id", "date_local", "n_values", "mean_value",
            "provider_code", "qc_flag"]
    with zipfile.ZipFile(z) as zf:
        parts = []
        for c in pd.read_csv(zf.open("timeseries_daily.csv"), usecols=cols, dtype={"station_code": str, "date_local": str,
                             "provider_code": str, "qc_flag": str}, chunksize=1_000_000):
            c = c[c.date_local.str[5:7].isin(["07", "08"]) & (c.date_local.str[:4] >= str(START_YEAR))]
            parts.append(c)
    t = pd.concat(parts, ignore_index=True)
    full = t.groupby("timeseries_id").n_values.transform("median")
    return t[t.qc_flag.isna() & t.mean_value.between(0, 40) & (t.n_values >= DAY_SHARE * full)]


def ecosheds(bounds):
    """Loggers of the EcoSHEDS Water Temperature Database (wtdb()): state agencies (CT DEEP, VT Fish & Wildlife, NY DEC,
    RI DEM, MA, WV DEP ...), the Forest Service, Trout Unlimited chapters, universities and watershed groups across the
    Northeast and Mid-Atlantic, to the summer just past (the 2024 USGS compilation, usgs2024(), stops at 2022 and holds
    fewer of them). w: the median of the July-August daily means, as usgs()."""
    W, S, E, N = bounds
    s = wtdb()
    s = s[s.lon.between(W, E) & s.lat.between(S, N) & (s.n >= MIN_DAYS)]
    return pd.DataFrame(dict(id="WTDB-" + s.provider_code + "-" + s.station_code.astype(str),
                             name=s.provider_code + " logger " + s.station_code.astype(str), lat=s.lat, lon=s.lon,
                             w=s.w, n=s.n, y0=s.y0, y1=s.y1, source="ecosheds"))


class _Refused(RuntimeError):
    """A server refused a request (HTTP 403 or 429): its loop stops there, as the overview's rule asks (2026-12-10)."""


PACE_S = 2.0             # s between two requests to one small agency server (SRBC, CDEC): one at a time


def _paced(url, what, **kw):
    """One GET to a small agency server, PACE_S after the last one; _Refused on a refusal, FetchError on no answer."""
    import time
    time.sleep(PACE_S)
    r = netfetch.request("GET", url, timeout=(20, 300), headers=netfetch.UA, **kw)
    if r.status_code in (401, 403, 429):
        raise _Refused(f"{what}: HTTP {r.status_code}")
    if not r.ok:
        raise netfetch.FetchError(f"{what}: HTTP {r.status_code}")
    return r


def _html_tables(text):
    """Every <table> in an HTML page as a list of rows (each a list of its cells' text), with Python's own parser (the
    pipeline has no lxml; pandas.read_html needs it)."""
    from html.parser import HTMLParser

    class P(HTMLParser):
        def __init__(self):
            super().__init__()
            self.tables, self.row, self.cell = [], None, None

        def handle_starttag(self, tag, attrs):
            if tag == "table":
                self.tables.append([])
            elif tag == "tr" and self.tables:
                self.row = []
            elif tag in ("td", "th") and self.row is not None:
                self.cell = []

        def handle_endtag(self, tag):
            if tag in ("td", "th") and self.cell is not None and self.row is not None:
                self.row.append(" ".join("".join(self.cell).split()))
                self.cell = None
            elif tag == "tr" and self.row is not None and self.tables:
                self.tables[-1].append(self.row)
                self.row = None

        def handle_data(self, data):
            if self.cell is not None:
                self.cell.append(data)
    p = P()
    p.feed(text)
    return p.tables


def _table(text, must):
    """The first table of an HTML page whose header row holds the text `must`, as a DataFrame (None: no such table)."""
    for t in _html_tables(text):
        for i, r in enumerate(t[:3]):
            if any(must in c for c in r):
                body = [x for x in t[i + 1:] if len(x) == len(r)]
                return pd.DataFrame(body, columns=r)
    return None


SRBC_ST = "https://gis.srbc.gov/arcgis/rest/services/Mapping/CIM_Stations/MapServer/0/query"
SRBC_DATA = "https://www.srbc.gov/continuous-instream-monitoring/monitoringData/GetMonitoringDataByStationId"
SRBC_SUMMERS = 3         # a station's latest summers read (its page for one summer is ~6 MB of 15-minute readings)


_SRBC = {}


def srbc(bounds):
    """The stations' sites (_srbc_days)."""
    return _srbc_sites(*_srbc_days(bounds))


def srbc_ph(bounds):
    """pH of SRBC's stations in the box, for chemistry.py: id, name, lat, lon, ph (the median of the July-August days'
    median pH), n (days), y0 and y1 (the first and the latest year). Summer days only, the season acid mine water runs most acid at."""
    rows, st = _srbc_days(bounds)
    d = pd.DataFrame(rows)
    if not len(d) or "ph" not in d or d.ph.isna().all():
        return pd.DataFrame(columns=["id", "name", "lat", "lon", "ph", "n", "y0", "y1"])
    d = d.dropna(subset=["ph"]).assign(y=lambda x: pd.to_datetime(x.date).dt.year)
    g = d.groupby("id").agg(ph=("ph", "median"), n=("ph", "size"), y0=("y", "min"), y1=("y", "max")).reset_index()
    g = g.merge(st[["STATIONID", "SITE", "lat", "lon"]], left_on="id", right_on="STATIONID")
    return pd.DataFrame(dict(id="SRBC-" + g.id.astype(str), name=g.SITE, lat=g.lat, lon=g.lon, ph=g.ph, n=g.n, y0=g.y0, y1=g.y1))


def _srbc_days(bounds):
    """The Susquehanna River Basin Commission's continuous instream monitoring stations (water temperature, pH,
    conductance, oxygen every 15 minutes since 2010; srbc.gov/continuous-instream-monitoring; no licence stated): the
    stations from SRBC's map service, and for each in the box its latest SRBC_SUMMERS summers from its data page, one
    request a summer, PACE_S apart, stopping at the first refusal. A past summer's daily means are kept for good
    (netfetch's last good copy; past summers don't change); w: the median of the July-August daily means, as usgs()."""
    if tuple(bounds) in _SRBC:
        return _SRBC[tuple(bounds)]
    W, S, E, N = bounds
    nm = f"srbc-stations-{netfetch.key(SRBC_ST)}"
    st = netfetch.fresh_copy(nm, 30) or netfetch.last_good(nm, lambda: [
        dict(f["attributes"], lon=f["geometry"]["x"], lat=f["geometry"]["y"]) for f in netfetch.fetch(
            "GET", SRBC_ST, tries=2, timeout=120, headers=netfetch.UA,
            params=dict(where="1=1", outFields="STATIONID,SITE,BEGIN_DATE,END_DATE,SYSTEM", outSR=4326, f="json")
        ).json()["features"]], "SRBC monitoring stations")
    st = pd.DataFrame(st)
    st = st[st.lon.between(W, E) & st.lat.between(S, N)]
    today = dt.date.today()
    last = today.year if today.month >= 9 else today.year - 1
    rows = []
    for _, x in st.iterrows():
        y_begin = pd.to_datetime(x.BEGIN_DATE, errors="coerce")
        y_end = pd.to_datetime(x.END_DATE, errors="coerce")
        y_hi = last if pd.isna(y_end) else min(last, y_end.year)
        years = [y for y in range(y_hi, (y_begin.year if pd.notna(y_begin) else y_hi - SRBC_SUMMERS) - 1, -1)]
        got = 0
        for yr in years:
            if got >= SRBC_SUMMERS:
                break
            name = f"srbc-{x.STATIONID}-{yr}"
            days = netfetch.fresh_copy(name, 3650)
            if days is None:
                try:
                    days = netfetch.last_good(name, lambda yr=yr: _srbc_summer(x.STATIONID, yr),
                                              f"SRBC {x.SITE} {yr}")
                except _Refused as e:
                    netfetch.note(f"SRBC refused a request ({e}); its stations stop here")
                    return rows, st
                except Exception:      # noqa: BLE001 (no answer, no copy: the next summer)
                    continue
            if len(days) >= MIN_DAYS:
                got += 1
            rows += [dict(id=x.STATIONID, date=r_[0], v=r_[1], ph=r_[2]) for r_ in days]
    _SRBC[tuple(bounds)] = rows, st
    return rows, st


def _srbc_summer(station, yr):
    """[(day, mean C, median pH)] for one station's July-August of yr, from its data page (15-minute readings in an HTML
    table; days with under DAY_SHARE of 96 readings are left out)."""
    r = _paced(SRBC_DATA, f"SRBC station {station} {yr}", params=dict(
        cimSystemsId=2, monitoringStationsId=station, dateBegin=f"{yr}-07-01", dateEnd=f"{yr}-08-31 11:59:00 PM"))
    t = _table(r.text, "Sample Time")
    if t is None:                      # no table: no readings that summer
        return []
    tc = next((c for c in t.columns if "Temperature" in c and "(C)" in c), None)
    tt = next((c for c in t.columns if "Sample Time" in c), None)
    tp = next((c for c in t.columns if c.strip().lower() == "ph"), None)
    if tc is None or tt is None:
        return []
    t = pd.DataFrame({"dt": pd.to_datetime(t[tt], format="%m/%d/%Y %I:%M:%S %p", errors="coerce"),
                      "v": pd.to_numeric(t[tc], errors="coerce"),
                      "ph": pd.to_numeric(t[tp], errors="coerce") if tp else np.nan})
    t = t[t.dt.dt.month.isin([7, 8]) & t.v.between(0, 40)]
    g = t.groupby(t.dt.dt.date).agg(mean=("v", "mean"), size=("v", "size"), ph=("ph", "median"))
    g = g[g["size"] >= DAY_SHARE * 96]
    # (each day's median pH too, from the same page: chemistry.py's acid-water rule reads it, srbc_ph)
    return [(str(d_), round(float(v_), 3), None if pd.isna(p_) else round(float(p_), 2))
            for d_, v_, p_ in zip(g.index, g["mean"], g["ph"])]


def _srbc_sites(rows, st):
    if not rows:
        return pd.DataFrame(columns=["id", "name", "lat", "lon", "w", "n", "y0", "y1", "source"])
    d = pd.DataFrame(rows)
    s = d.groupby("id").agg(w=("v", "median"), n=("v", "size"), y0=("date", lambda x: int(min(x)[:4])),
                            y1=("date", lambda x: int(max(x)[:4])))
    s["yrs"] = summers(d.id, d.date, d.v)
    s = s[s.n >= MIN_DAYS].join(st.set_index("STATIONID")[["SITE", "lat", "lon"]], how="inner")
    return pd.DataFrame(dict(id="SRBC-" + s.index.astype(str), name="SRBC monitor: " + s.SITE, lat=s.lat, lon=s.lon,
                             w=s.w, n=s.n, y0=s.y0, y1=s.y1, source="srbc", yrs=s.yrs))


CDEC_ST = "https://cdec.water.ca.gov/dynamicapp/staSearch"
CDEC_DATA = "https://cdec.water.ca.gov/dynamicapp/req/CSVDataServlet"
CDEC_SUMMERS = 5         # the latest summers read, in one request a station


def cdec(bounds):
    """California Data Exchange Center stations with a water temperature sensor (25, TEMP W, hourly; DWR and the
    operators that report to it: Reclamation, the Corps, utilities, counties, irrigation districts; public data of the
    State of California): the station list (one request), then each station in the box once, PACE_S apart, for its
    hourly readings over the latest CDEC_SUMMERS summers, stopping at the first refusal. USGS gauges among them are left
    to usgs() (CDEC repeats their readings). Days with under DAY_SHARE of 24 readings are left out; w: the median of the
    July-August daily means, as usgs()."""
    W, S, E, N = bounds
    nm = f"cdec-temp-stations-{netfetch.key(CDEC_ST, 25)}"
    st = netfetch.fresh_copy(nm, 30) or netfetch.last_good(nm, lambda: _table(
        netfetch.fetch("GET", CDEC_ST, tries=2, timeout=120, headers=netfetch.UA, params=dict(
            sta="", sensor_chk="on", sensor=25, collect="NONE SPECIFIED", dur="", active="", elev1=-5, elev2=99000,
            basin="NONE SPECIFIED", hydro="NONE SPECIFIED", county="NONE SPECIFIED", agency_num=160, display="sta")
        ).text, "Station Name").to_dict("records"), "CDEC water temperature stations")
    st = pd.DataFrame(st)
    st["Longitude"], st["Latitude"] = pd.to_numeric(st.Longitude, errors="coerce"), pd.to_numeric(st.Latitude, errors="coerce")
    st = st[st.Longitude.between(W, E) & st.Latitude.between(S, N)
            & ~st.Operator.fillna("").str.fullmatch(r"US Geological Survey")]
    today = dt.date.today()
    last = today.year if today.month >= 9 else today.year - 1
    span = f"{last - CDEC_SUMMERS + 1}-07-01", f"{last}-08-31"
    rows = []
    for _, x in st.iterrows():
        name = f"cdec-temp-{x.ID}-{span[0]}-{span[1]}"
        hours = netfetch.fresh_copy(name, 365)
        if hours is None:
            try:
                hours = netfetch.last_good(name, lambda x=x: _cdec_hours(x.ID, *span), f"CDEC {x.ID} water temperature")
            except _Refused as e:
                netfetch.note(f"CDEC refused a request ({e}); its stations stop here")
                break
            except Exception:          # noqa: BLE001 (no answer, no copy: the next station)
                continue
        rows += [dict(id=x.ID, dt=t_, v=v_) for t_, v_ in hours]
    if not rows:
        return pd.DataFrame(columns=["id", "name", "lat", "lon", "w", "n", "y0", "y1", "source"])
    d = pd.DataFrame(rows)
    d["dt"] = pd.to_datetime(d.dt, errors="coerce")
    d = d[d.dt.dt.month.isin([7, 8])]
    day = d.groupby(["id", d.dt.dt.date]).v.agg(["mean", "size"]).reset_index()
    day = day[day["size"] >= DAY_SHARE * 24]
    s = day.groupby("id").agg(w=("mean", "median"), n=("mean", "size"), y0=("dt", lambda x: min(x).year),
                              y1=("dt", lambda x: max(x).year))
    s["yrs"] = summers(day.id, day.dt, day["mean"])
    s = s[s.n >= MIN_DAYS].join(st.set_index("ID")[["Station Name", "Latitude", "Longitude", "Operator"]], how="inner")
    return pd.DataFrame(dict(id="CDEC-" + s.index, name=s["Station Name"].str.title() + " (CDEC, " + s.Operator + ")",
                             lat=s.Latitude, lon=s.Longitude, w=s.w, n=s.n, y0=s.y0, y1=s.y1, source="cdec", yrs=s.yrs))


def _cdec_hours(sta, t0, t1):
    """[(time, C)] of a CDEC station's hourly water temperature (sensor 25, F) in July-August between t0 and t1."""
    import io
    r = _paced(CDEC_DATA, f"CDEC {sta}", params=dict(Stations=sta, SensorNums=25, dur_code="H", Start=t0, End=t1))
    t = pd.read_csv(io.StringIO(r.text))
    if not len(t) or "VALUE" not in t:
        return []
    t["dt"] = pd.to_datetime(t["OBS DATE"].astype(str), format="%Y%m%d %H%M", errors="coerce")
    t["v"] = (pd.to_numeric(t.VALUE, errors="coerce") - 32) * 5 / 9
    t = t[t.dt.dt.month.isin([7, 8]) & t.v.between(0, 40)]
    return [(str(a), round(float(b), 3)) for a, b in zip(t.dt, t.v)]


CEDEN = "https://data.ca.gov/api/3/action/"
CEDEN_PKG = "surface-water-chemistry-results"
CEDEN_ROWS = 30000       # rows a query asks for at most; a full answer is followed by the next page


def ceden(bounds):
    """California's CEDEN water chemistry results (State Water Resources Control Board, data.ca.gov; the CEDEN tables
    hold every program's field readings): the July-August field water temperatures in the box (Analyte Temperature,
    water samples only: CEDEN also holds the air temperature at each visit), daytime (watertemp.py's 07:00-18:00) single
    readings, in the Water Quality Portal's columns so watertemp.measured_sites() reads them with its own. None of
    these reach the Portal's copies of the four California maps (2026-12-10). One query a year's table (the package
    has one per year, and one before 2000), PACE_S apart, stopping at the first refusal; a summer two or more years
    back is kept for good, recent ones are asked again after 30 days."""
    W, S, E, N = bounds
    nm = f"ceden-tables-{netfetch.key(CEDEN_PKG)}"
    res = netfetch.fresh_copy(nm, 30) or netfetch.last_good(nm, lambda: [
        dict(id=r["id"], name=r["name"]) for r in netfetch.fetch(
            "GET", CEDEN + "package_show", tries=2, timeout=60, headers=netfetch.UA, params=dict(id=CEDEN_PKG)
        ).json()["result"]["resources"] if r.get("datastore_active") and "Chemistry Data" in r["name"]
        and r.get("format", "").upper() == "CSV"], "CEDEN's tables")
    today = dt.date.today()
    rows = []
    for t in res:
        yr = int(t["name"][:4]) if t["name"][:4].isdigit() else None
        if yr is not None and yr < START_YEAR:
            continue
        lo, hi = (f"{yr}-07-01", f"{yr}-09-01") if yr else (f"{START_YEAR}-01-01", "2000-01-01")
        name = f"ceden-temp-{netfetch.key(t['id'], lo, hi, round(W, 4), round(S, 4), round(E, 4), round(N, 4))}"
        got = netfetch.fresh_copy(name, 3650 if yr is None or yr < today.year - 1 else 30)
        if got is None:
            try:
                got = netfetch.last_good(name, lambda t=t, lo=lo, hi=hi: _ceden_rows(t["id"], lo, hi, bounds),
                                         f"CEDEN water temperature {t['name'][:4]}")
            except _Refused as e:
                netfetch.note(f"data.ca.gov refused a request ({e}); CEDEN's tables stop here")
                break
            except Exception:          # noqa: BLE001 (no answer, no copy: the next year)
                continue
        rows += got
    cols = ["StationCode", "StationName", "SampleDate", "CollectionTime", "Unit", "Result", "Latitude", "Longitude"]
    t = pd.DataFrame(rows, columns=cols)
    t["date"] = pd.to_datetime(t.SampleDate.astype(str).str[:10], errors="coerce")
    t["hour"] = pd.to_datetime(t.CollectionTime, errors="coerce").dt.hour
    t["v"] = pd.to_numeric(t.Result, errors="coerce")
    t.loc[t.Unit.astype(str).str.lower().str.contains("f"), "v"] = (t.v - 32) * 5 / 9
    t = t[t.date.dt.month.isin([7, 8]) & t.v.between(0, 40) & (t.hour.between(7, 18) | t.hour.isna())]
    return pd.DataFrame(dict(MonitoringLocationIdentifier="CEDEN-" + t.StationCode.astype(str),
                             MonitoringLocationName=t.StationName, LatitudeMeasure=pd.to_numeric(t.Latitude),
                             LongitudeMeasure=pd.to_numeric(t.Longitude), v=t.v, date=t.date, hour=t.hour, src="ceden"))


def _ceden_rows(table, lo, hi, bounds):
    """The rows of one CEDEN table between the days lo and hi in the box, page by page."""
    W, S, E, N = bounds
    out, off = [], 0
    while True:
        q = (f'SELECT "StationCode","StationName","SampleDate","CollectionTime","Unit","Result","Latitude","Longitude" '
             f'FROM "{table}" WHERE "Analyte"=\'Temperature\' AND "MatrixName"=\'samplewater\' '
             f'AND "Longitude" BETWEEN {W:.4f} AND {E:.4f} AND "Latitude" BETWEEN {S:.4f} AND {N:.4f} '
             f'AND "SampleDate" >= \'{lo}\' AND "SampleDate" < \'{hi}\' ORDER BY "_id" LIMIT {CEDEN_ROWS} OFFSET {off}')
        r = _paced(CEDEN + "datastore_search_sql", f"CEDEN {table}", params=dict(sql=q))
        got = r.json()["result"]["records"]
        out += got
        if len(got) < CEDEN_ROWS:
            return out
        off += CEDEN_ROWS


WQX3 = "https://www.waterqualitydata.us/wqx3/Result/search"
WQX3_FROM = "03-11-2024"     # the day the Portal's older service, which watertemp._wqp asks, stopped taking USGS's results


def usgs_hand(bounds):
    """USGS's water temperatures taken by hand since WQX3_FROM, which only the Water Quality Portal's newer service
    (WQX 3.0) gives: July-August, daytime (07:00-18:00), in the columns of the Portal's older one, as ceden(). One
    request a map, kept 30 days."""
    import csv, io
    b = ",".join(f"{x:.3f}" for x in bounds)

    def get():
        r = netfetch.fetch("GET", WQX3, tries=2, timeout=600, headers=UA, params=dict(
            bBox=b, siteType="Stream", providers="NWIS", characteristicName="Temperature, water", startDateLo=WQX3_FROM,
            mimeType="csv", dataProfile="narrow"))
        keep = ("Location_Identifier", "Location_Name", "Location_Latitude", "Location_Longitude", "Activity_StartDate",
                "Activity_StartTime", "Result_Measure", "Result_MeasureUnit")
        rows = list(csv.DictReader(io.StringIO(r.text)))
        if rows and not set(keep) <= set(rows[0]):
            raise netfetch.FetchError(f"WQX 3.0: columns {', '.join(list(rows[0])[:5])} ...")
        return [[x[k] for k in keep] for x in rows]
    name = f"usgs-hand-temp-{netfetch.key(b, WQX3_FROM)}"
    got = netfetch.fresh_copy(name, 30)
    if got is None:
        got = netfetch.last_good(name, get, "USGS hand temperatures since March 2024")
    t = pd.DataFrame(got, columns=["MonitoringLocationIdentifier", "MonitoringLocationName", "LatitudeMeasure",
                                   "LongitudeMeasure", "day", "time", "v", "unit"])
    t["date"], t["v"] = pd.to_datetime(t.day, errors="coerce"), pd.to_numeric(t.v, errors="coerce")
    t["hour"] = pd.to_numeric(t.time.astype(str).str[:2], errors="coerce")
    t.loc[t.unit.astype(str).str.lower().str.contains("f"), "v"] = (t.v - 32) * 5 / 9
    t = t[t.date.dt.month.isin([7, 8]) & t.v.between(0, 40) & (t.hour.between(7, 18) | t.hour.isna())]
    return t.assign(LatitudeMeasure=pd.to_numeric(t.LatitudeMeasure), LongitudeMeasure=pd.to_numeric(t.LongitudeMeasure),
                    src="wqp")[["MonitoringLocationIdentifier", "MonitoringLocationName", "LatitudeMeasure",
                                "LongitudeMeasure", "v", "date", "hour", "src"]]


ADDED = "stream_temp_added.csv"       # under data/raw/_national; no file: nothing is added
MORE = f"{os.path.dirname(os.path.dirname(os.path.abspath(__file__)))}/data/stream_temp_more.csv.gz"      # the same columns, by tools/streamtemps.py (2026-12-30): the Corps of
                                      # Engineers' thermometers below its dams, Vermont's stream project, GLOBE


def _added_table():
    """ADDED and MORE as one table, or None without either file."""
    from config import NATIONAL
    out = []
    for path in (f"{NATIONAL}/{ADDED}", MORE):
        if not os.path.exists(path):
            continue
        t = pd.read_csv(path, dtype={"place": str, "by": str, "show": str, "source": str, "kind": str, "date": str, "dam": str})
        lack = {"place", "lat", "lon", "year", "month", "mean_f", "days", "kind", "by", "show", "source"} - set(t.columns)
        odd = sorted(set(t.kind.dropna()) - {"logger", "reading"}) if "kind" in t else []
        if lack or odd:
            raise ValueError(f"{os.path.basename(path)}: " + (f"no column {', '.join(sorted(lack))}" if lack else f"kind {odd[0]!r} is neither logger nor reading"))
        out.append(t)
    return pd.concat(out, ignore_index=True) if out else None


def _added(bounds, kind):
    """The rows of ADDED and MORE in the box of one kind ("logger" or "reading"), v in C; empty without the files."""
    t = _added_table()
    if t is None:
        return pd.DataFrame()
    W, S, E, N = bounds
    t = t[t.kind.eq(kind) & t.lon.between(W, E) & t.lat.between(S, N)]
    return t.assign(v=((pd.to_numeric(t.mean_f, errors="coerce") - 32) * 5 / 9))


def added(bounds, lo=None, hi=9999):
    """Loggers read out of reports by hand or by another helper (dam-licence studies, state report pages): ADDED, one row a
    logger and month, read only with watertemp.py's SUMMERS on. Columns: place (the logger's name, the same on all its
    rows), lat, lon (WGS84 degrees), year, month (7 or 8), mean_f (the month's mean of the daily means, F), days (days
    measured in it), kind ("logger"), by (the organization that measured, as a card says it; "a volunteer" for a person, never
    a name), show ("yes": its licence lets a card show the
    value; else the fit reads it and no card says so), source (link). kind "reading" is a single reading: mean_f its value,
    with date (YYYY-MM-DD) and hour (0-23, local; empty: not known) beside the others: added_readings(). A column dam ("yes":
    the source names a dam or diversion above it) is optional: such a logger speaks for its own stretch, not for the fit."""
    t = _added(bounds, "logger")
    if not len(t):
        return pd.DataFrame(columns=["id", "name", "lat", "lon", "w", "n", "y0", "y1", "source", "yrs"])
    t = t[t.month.isin([7, 8]) & t.year.between(START_YEAR if lo is None else lo, hi) & t.v.between(0, 40) & (t.days > 0)] \
        .drop_duplicates(["place", "year", "month"])
    if not len(t):
        return pd.DataFrame(columns=["id", "name", "lat", "lon", "w", "n", "y0", "y1", "source", "yrs"])
    g = t.assign(vd=t.v * t.days).groupby(["place", "year"]).agg(vd=("vd", "sum"), n=("days", "sum")).reset_index()
    g["c"], g["n"] = g.vd / g.n, g.n.astype(int)
    s = g.groupby("place").agg(vd=("vd", "sum"), n=("n", "sum"), y0=("year", "min"), y1=("year", "max"))
    s["w"] = s.vd / s.n
    s["yrs"] = (g.year.astype(int).astype(str) + ":" + g.n.astype(str) + ":" + g.c.round(2).astype(str)).groupby(g.place).agg(" ".join)
    s = s[s.n >= MIN_DAYS].join(t.groupby("place")[["lat", "lon"]].first())
    s["dam"] = t.assign(dam=t["dam"].astype(str).str.lower().eq("yes") if "dam" in t else False).groupby("place").dam.any()
    return s.rename_axis("name").reset_index().assign(id=lambda q: "ADDED-" + q.name, source="added")[
        ["id", "name", "lat", "lon", "w", "n", "y0", "y1", "source", "yrs", "dam"]]


def added_readings(bounds):
    """The single readings of ADDED, July-August by day, in the columns of the Portal's older service, as ceden()."""
    t = _added(bounds, "reading")
    if not len(t):
        return pd.DataFrame()
    day, hour = pd.to_datetime(t.date, errors="coerce"), pd.to_numeric(t.hour, errors="coerce")
    k = day.dt.month.isin([7, 8]) & (day.dt.year >= START_YEAR) & t.v.between(0, 40) & (hour.between(7, 18) | hour.isna())
    return pd.DataFrame(dict(MonitoringLocationIdentifier="ADDED-" + t.place, MonitoringLocationName=t.place, LatitudeMeasure=t.lat,
                             LongitudeMeasure=t.lon, v=t.v, date=day, hour=hour, src="added_reading"))[k]


def added_by():
    """{place: who measured, or None where its licence shows nothing} of ADDED and MORE."""
    t = _added_table()
    if t is None:
        return {}
    t = t.drop_duplicates("place")
    return {p: b if str(s).strip().lower() == "yes" and isinstance(b, str) else None for p, b, s in zip(t.place, t.by, t.show)}


READINGS = {"ceden": ceden}      # sources of single field readings (beside the Portal's), not loggers
READINGS_MORE = {"usgs_hand": usgs_hand, "added_reading": added_readings}      # ... read only with watertemp.py's SUMMERS on, and only where the fit gains


def readings(bounds, more=False, on=False):
    """Every READINGS source's summer readings in the box, one table; a source that can't be had is left out. With `more`,
    READINGS_MORE's too."""
    parts = []
    for k, f in {**READINGS, **(READINGS_MORE if more else {})}.items():
        try:
            parts.append(f(bounds))
        except Exception as e:          # noqa: BLE001
            netfetch.note(f"no {k} water temperatures ({netfetch._short(e)}); the fit runs without them")
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def summers(site, date, v):
    """Each site's July-August readings by summer, as text a table can hold: "2014:62:15.31 2015:60:16.02" (the year, the
    days or readings, their median in C)."""
    d = pd.DataFrame(dict(site=np.asarray(site), y=pd.to_datetime(pd.Series(np.asarray(date))).dt.year.to_numpy(),
                          v=np.asarray(v, float))).dropna()
    g = d.groupby(["site", "y"]).v.agg(["size", "median"]).reset_index()
    return (g.y.astype(int).astype(str) + ":" + g["size"].astype(str) + ":" + g["median"].round(2).astype(str)) \
        .groupby(g.site).agg(" ".join)


def parse_summers(text):
    """[(year, readings, median C), ...] of a summers() text; [] for none."""
    return [(int(a), int(b), float(c)) for a, b, c in (x.split(":") for x in str(text).split())] \
        if isinstance(text, str) and text else []


# the sources kept as one national table of summers (summer_sites.csv): the same sites' summers one by one, from the same
# daily files, in summer_years.csv beside it (id as in the source's table, yrs). Made once, and again when the source's
# table is newer; a machine without the daily file uses the copy it was given
def _wtdb_ids(t):
    return "WTDB-" + t.provider_code + "-" + t.station_code.astype(str)


def wtdb_providers():
    """The EcoSHEDS database's data providers by code: name, and whether they released their records (CC0). For the others
    no licence has been granted and the database asks not to republish their data without asking them: the maps fit on it
    and show nothing of it. Read once from the export's README into <NATIONAL>/stream_temp_wtdb/providers.csv."""
    import os, re, zipfile
    from config import NATIONAL
    out = f"{NATIONAL}/stream_temp_wtdb/providers.csv"
    if not os.path.exists(out):
        with zipfile.ZipFile(f"{NATIONAL}/stream_temp_wtdb/ecosheds-wtdb-staged-daily.zip") as z:
            t = z.read("README.txt").decode("utf-8", "replace")
        names = dict(re.findall(r"^(\S+)\s{2,}(\S.*?)\s{2,}\d+\s+\d+\s*$", t, re.M))
        m = re.search(r"CC0 1\.0[^\n]*\n((?:- [^\n]+\n)+)", t)
        free = {x[2:].strip() for x in m.group(1).splitlines()} if m else set()
        if not names or not free or not free & set(names.values()):
            raise ValueError("EcoSHEDS README: no providers or no licences read")
        pd.DataFrame([(k, v, v in free) for k, v in names.items()], columns=["code", "name", "cc0"]).to_csv(out, index=False)
    return pd.read_csv(out, dtype={"code": str}).set_index("code")


def _years_table(folder, days):
    import os
    from config import NATIONAL
    out, table = (f"{NATIONAL}/{folder}/{n_}" for n_ in ("summer_years.csv", "summer_sites.csv"))
    if not os.path.exists(out) or (os.path.exists(table) and os.path.getmtime(table) > os.path.getmtime(out) + 86400):
        try:
            s = summers(*days()).rename("yrs").rename_axis("id").reset_index()
            s.to_csv(out + ".tmp", index=False)
            os.replace(out + ".tmp", out)
        except FileNotFoundError:
            if not os.path.exists(out):
                raise
    return pd.read_csv(out, dtype={"id": str}).set_index("id").yrs


NATIONAL_YEARS = {
    "usgs2024": lambda: _years_table("stream_temp_usgs2024", lambda: (lambda t: (t.site_id, t.date.str[:10], t.mean_temp_degC))(_compiled_days())),
    "shen2017": lambda: _years_table("stream_temp_shen2017", lambda: (lambda t: ("SHEN-" + t.SiteID, t.dt, t.v))(_shen_days())),
    "ns204": lambda: _years_table("stream_temp_ns204", lambda: (lambda t: ("NS204-" + t.SiteID.astype(str), t.dt, t.WaterTemp_c_MEAN))(_ns204_days())),
    "ecosheds": lambda: _years_table("stream_temp_wtdb", lambda: (lambda t: (_wtdb_ids(t), t.date_local, t.mean_value))(_wtdb_days()))}


HALF_MIN, HALF_DAYS = 10, 5     # half_months(): July-August days a logger needs, and days a half-month needs


def half_months(bounds):
    """The loggers' whole years, for the trout calendar's water (troutcal.water_season_on): one row a site in the box, id,
    lat, lon, summer (C, the median of its July-August daily means) and the median of its daily means in each half-month
    ("0" = Jan 1-15 ... "23"). From the national files above, since START_YEAR, read once into
    <NATIONAL>/stream_temp_half_months.csv.gz; a site two of them hold (the same spot to 3 decimals) once."""
    import os
    from config import NATIONAL
    out = f"{NATIONAL}/stream_temp_half_months.csv.gz"
    if not os.path.exists(out):
        parts = [t for t in (_whole_years(k) for k in ("usgs2024", "ecosheds", "ns204", "shen2017")) if t is not None]
        if not parts:
            raise FileNotFoundError(out)
        t = pd.concat(parts, ignore_index=True)
        t = t[~pd.Series(list(zip(t.lat.round(3), t.lon.round(3)))).duplicated()]
        t.to_csv(out + ".tmp", index=False, compression="gzip")
        os.replace(out + ".tmp", out)
    t = pd.read_csv(out, dtype={"id": str})
    W, S, E, N = bounds
    return t[t.lon.between(W, E) & t.lat.between(S, N)].reset_index(drop=True)


def _whole_years(k):
    """half_months()'s rows of one national file; None where the file isn't here."""
    import zipfile
    from config import NATIONAL
    key = {"usgs2024": "stream_temp_usgs2024", "ecosheds": "stream_temp_wtdb", "ns204": "stream_temp_ns204", "shen2017": "stream_temp_shen2017"}[k]
    d, parts = f"{NATIONAL}/{key}", []
    try:
        if k == "usgs2024":
            at = pd.read_csv(_local(d, "site_metadata.csv", key), usecols=["site_id", "site_type", "longitude", "latitude"],
                             dtype={"site_id": str}).drop_duplicates("site_id")
            at = at[at.site_type.fillna("ST").str.startswith("ST")].set_index("site_id")[["latitude", "longitude"]]
            for c in pd.read_csv(_local(d, "daily_stream_temperature.zip", key), chunksize=2_000_000, dtype={"site_id": str, "date": str,
                                 "source": str, "frequency": str}, usecols=["site_id", "date", "mean_temp_degC", "source", "frequency"]):
                c = c[c.source.isin(COMPILED_SOURCES) & ((c.frequency == "continuous") | c.source.isin(["norwest", "ecosheds"]))
                      & (c.date.str[:4] >= str(START_YEAR)) & c.site_id.isin(at.index)]
                parts.append(pd.DataFrame(dict(id=c.site_id, day=c.date.str[5:10], v=c.mean_temp_degC.astype("float32"))))
        elif k == "ecosheds":
            with zipfile.ZipFile(f"{d}/ecosheds-wtdb-staged-daily.zip") as z:
                t = pd.read_csv(z.open("timeseries_daily.csv"), usecols=["station_code", "latitude", "longitude", "date_local",
                                "mean_value", "provider_code", "qc_flag"], dtype={"station_code": str, "date_local": str,
                                "provider_code": str, "qc_flag": str})
            t = t[t.qc_flag.isna() & (t.date_local.str[:4] >= str(START_YEAR))]
            t["id"] = _wtdb_ids(t)
            at = t.groupby("id")[["latitude", "longitude"]].first()
            parts.append(pd.DataFrame(dict(id=t["id"], day=t.date_local.str[5:10], v=t.mean_value)))
        elif k == "ns204":
            t = pd.read_csv(_local(d, NS204_DAILY, key), usecols=["SiteID", "Date", "WaterTemp_c_MEAN"])
            at = pd.read_csv(_local(d, "NS204_Sites.csv", key)).set_index("SiteID")[["Lat", "Long"]]
            at.index = "NS204-" + at.index.astype(str)
            parts.append(pd.DataFrame(dict(id="NS204-" + t.SiteID.astype(str), v=t.WaterTemp_c_MEAN,
                                           day=pd.to_datetime(t.Date, errors="coerce").dt.strftime("%m-%d"))))
        else:
            t = pd.read_csv(_local(d, "Water_hourly_WY2012to2016_long_v2.csv", key))
            t["dt"] = pd.to_datetime(t.DateTime, format="%m/%d/%Y %H:%M:%S", errors="coerce")
            t = t[t.TempC.between(-1, 40)].groupby(["SiteID", t.dt.dt.normalize().rename("d")]).TempC.mean().reset_index()
            s = pd.read_csv(f"{d}/summer_sites.csv").set_index("site")[["lat", "lon"]]
            at = s.set_axis("SHEN-" + s.index, axis=0)
            parts.append(pd.DataFrame(dict(id="SHEN-" + t.SiteID, day=t.d.dt.strftime("%m-%d"), v=t.TempC)))
    except FileNotFoundError:
        return None
    t = pd.concat(parts, ignore_index=True).dropna()
    t = t[t.v.between(-1, 40)]
    m, dd = t.day.str[:2].astype(int), t.day.str[3:5].astype(int)
    t["h"] = (m - 1) * 2 + (dd > 15).astype(int)
    ja = t[m.isin([7, 8])].groupby("id").v.agg(["median", "size"])
    g = t.groupby(["id", "h"]).v.agg(["median", "size"])
    P = g["median"].where(g["size"] >= HALF_DAYS).unstack().reindex(columns=range(24)).round(2)
    P.columns = [str(c) for c in P.columns]
    P.insert(0, "summer", ja["median"].where(ja["size"] >= HALF_MIN).round(2))
    P = P[P.summer.notna()]
    P = P[P.drop(columns=["summer", "12", "13", "14", "15"]).notna().any(axis=1)]     # a year beyond its summer
    at = at.set_axis(["lat", "lon"], axis=1).reindex(P.index).astype(float).round(5)
    return pd.concat([at, P], axis=1)[at.lat.notna()].rename_axis("id").reset_index()


def _compiled_older():
    """The compilation's loggers before START_YEAR (MORE_FROM on): site_id, name, lat, lon, source, yrs; read once from the
    national files into older_years.csv beside them."""
    import os
    from config import NATIONAL
    out = f"{NATIONAL}/stream_temp_usgs2024/older_years.csv"
    if not os.path.exists(out):
        daily = _local(f"{NATIONAL}/stream_temp_usgs2024", "daily_stream_temperature.zip", "stream_temp_usgs2024")
        parts = []
        for c in pd.read_csv(daily, usecols=["site_id", "date", "mean_temp_degC", "source", "frequency"],
                             dtype={"site_id": str, "date": str, "source": str, "frequency": str}, chunksize=2_000_000):
            c = c[c.source.isin(COMPILED_SOURCES) & ((c.frequency == "continuous") | c.source.isin(["norwest", "ecosheds"]))
                  & c.date.str[5:7].isin(["07", "08"]) & c.date.str[:4].between(str(MORE_FROM), str(START_YEAR - 1)) & c.mean_temp_degC.between(0, 40)]
            parts.append(c[["site_id", "date", "mean_temp_degC", "source"]])
        t = pd.concat(parts, ignore_index=True)
        m = pd.read_csv(f"{NATIONAL}/stream_temp_usgs2024/site_metadata.csv", usecols=["site_id", "site_type", "longitude", "latitude"], dtype={"site_id": str}) \
            .drop_duplicates("site_id").set_index("site_id")
        s = t.groupby("site_id").agg(source=("source", "first"))
        s["yrs"] = summers(t.site_id, pd.to_datetime(t.date), t.mean_temp_degC)
        s = s.join(m[m.site_type.fillna("ST").str.startswith("ST")][["latitude", "longitude"]], how="inner")
        s.rename_axis("id").reset_index().rename(columns=dict(latitude="lat", longitude="lon")).to_csv(out + ".tmp", index=False)
        os.replace(out + ".tmp", out)
    return pd.read_csv(out, dtype={"id": str})


def older(bounds):
    """Loggers in the box whose summers all lie before START_YEAR (MORE_FROM on), as logger_sites(years=True): the
    compilation's, ADDED's and USGS's own (usgs_more). Read only with watertemp.py's SUMMERS on, each summer against its own
    air; a place with a summer since is left to the newer record."""
    W, S, E, N = bounds
    parts, held = [], []
    try:
        c, now_ = _compiled_older(), usgs2024(bounds)
        c = c[c.lon.between(W, E) & c.lat.between(S, N) & ~c["id"].isin(set(now_["id"]))]
        held = list(now_["id"][now_.source == "usgs"])
        parts.append(c.assign(name=c["id"]))
    except Exception as e:          # noqa: BLE001 (any failure: the fit runs on what it has)
        netfetch.note(f"no loggers before {START_YEAR} from the compilation ({netfetch._short(e)}); the fit runs without them")
    parts.append(added(bounds, MORE_FROM, START_YEAR - 1).assign(dam=False))
    try:
        u = usgs_more(bounds, [*usgs(bounds)["id"], *held])        # (as logger_sites asks for them: the same saved answers)
        parts.append(u[u.yrs.map(lambda t: max((y for y, *_ in parse_summers(t)), default=0) < START_YEAR)])
    except Exception as e:          # noqa: BLE001
        netfetch.note(f"no USGS thermometers before {START_YEAR} ({netfetch._short(e)}); the fit runs without them")
    parts = [p_ for p_ in parts if len(p_)]
    if not parts:
        return pd.DataFrame(columns=["id", "name", "lat", "lon", "source", "yrs"])
    t = pd.concat(parts, ignore_index=True)[["id", "name", "lat", "lon", "source", "yrs"]]
    return t[t.yrs.map(lambda s: sum(n for _, n, _ in parse_summers(s)) >= MIN_DAYS)].reset_index(drop=True)


SOURCES = {"usgs": usgs, "usgs2024": usgs2024, "shen2017": shen2017, "ns204": ns204, "ecosheds": ecosheds,
           "srbc": srbc, "cdec": cdec}


def logger_sites(bounds, years=False, more=False):
    """Every source's sites in the box, one table; a source that can't be had (no network, no copy) is left out. With
    `years`, each site's summers one by one too (yrs: summers()); with `more`, the thermometers read only with watertemp.py's SUMMERS on (usgs_more)."""
    parts = []
    for k, f in {**SOURCES, **({"added": added} if years else {})}.items():
        try:
            p_ = f(bounds)
            if years and k in NATIONAL_YEARS and len(p_):
                p_["yrs"] = p_["id"].map(NATIONAL_YEARS[k]())
            parts.append(p_)
        except Exception as e:          # noqa: BLE001 (any failure: the fit runs on what it has)
            netfetch.note(f"no {k} logger temperatures ({netfetch._short(e)}); the fit runs without them")
    if more:
        try:
            parts.append(usgs_more(bounds, [i for p_ in parts for i, s_ in zip(p_["id"], p_["source"]) if s_ == "usgs"]))
        except Exception as e:          # noqa: BLE001
            netfetch.note(f"no USGS thermometers without a daily mean ({netfetch._short(e)}); the fit runs without them")
    parts = [p_ for p_ in parts if len(p_)]       # an empty source's table (no dtypes) would make every column text
    out = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=["id", "name", "lat", "lon", "w", "n",
                                                                                 "y0", "y1", "source"])
    for c in ("lat", "lon", "w", "n", "y0", "y1"):
        out[c] = pd.to_numeric(out[c], errors="coerce")
    return out
