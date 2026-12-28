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
  aksouth  southern Alaska's stream loggers, 1980-2020 (Larson et al. 2024, CC BY 4.0, on Zenodo): 40 sites on the Kenai
           map (2026-12-16), Cook Inletkeeper's, UAF's and the Chugach National Forest's among them.
  aktemp   Alaska's water temperature database (AKTEMP, University of Alaska Anchorage; aktemp.uaa.alaska.edu), the loggers
           its agencies and groups send it: their daily means, from its public API, a station's summers kept until it has
           newer ones. Asked for a map in Alaska only. 2026-12-28: 137 stations in the Kenai map's box, 136 on streams
           (the Kachemak Bay reserve 67, the Kenai Watershed Forum 37, Cook Inletkeeper 10, the Chugach National Forest 10),
           beside aksouth's 40 sites, which stop in 2020.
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
import datetime as dt
import numpy as np, pandas as pd
import netfetch

START_YEAR = 1995       # as the Water Quality Portal's query (watertemp._wqp)
WD = "https://api.waterdata.usgs.gov/ogcapi/v1/collections"
MIN_DAYS = 10           # a logger site needs this many July-August days


def _items(coll, **params):
    """Every feature's properties a query matches, following the "next" links (as 02b_download_flow.items)."""
    js, out = netfetch.fetch("GET", f"{WD}/{coll}/items", headers=netfetch.usgs_key(WD), tries=2, timeout=300,
                             params=dict(f="json", **params)).json(), []
    while True:
        out += [f["properties"] | {k: f[k] for k in ("id", "geometry") if f.get(k)} for f in js["features"]]
        nxt = next((l["href"] for l in js.get("links", []) if l.get("rel") == "next"), None)
        if nxt is None or not js["features"]:
            return out
        js = netfetch.fetch("GET", nxt, headers=netfetch.usgs_key(nxt), tries=2, timeout=300).json()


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
    daily, meta = (_local(d, n_, "stream_temp_usgs2024") for n_ in ("daily_stream_temperature.zip", "site_metadata.csv"))
    parts = []
    for c in pd.read_csv(daily, usecols=["site_id", "date", "mean_temp_degC", "source", "frequency"],
                         dtype={"site_id": str, "date": str, "source": str, "frequency": str}, chunksize=2_000_000):
        # loggers: USGS's continuous records, and NorWeST's and EcoSHEDS's (all loggers; their frequency is left blank)
        c = c[c.source.isin(COMPILED_SOURCES) & ((c.frequency == "continuous") | c.source.isin(["norwest", "ecosheds"]))
              & c.date.str[5:7].isin(["07", "08"])
              & (c.date.str[:4] >= str(START_YEAR))]
        parts.append(c[["site_id", "date", "mean_temp_degC", "source"]])
    t = pd.concat(parts, ignore_index=True)
    t = t[t.mean_temp_degC.between(0, 40)]
    s = t.groupby("site_id").agg(w=("mean_temp_degC", "median"), n=("mean_temp_degC", "size"),
                                 y0=("date", lambda x: int(x.min()[:4])), y1=("date", lambda x: int(x.max()[:4])),
                                 src=("source", "first"))
    m = pd.read_csv(meta, usecols=["site_id", "site_type", "collection_agency", "longitude", "latitude"]) \
        .drop_duplicates("site_id").set_index("site_id")
    s = s.join(m, how="inner").rename_axis("site_id").reset_index()
    s.to_csv(out + ".tmp", index=False)
    os.replace(out + ".tmp", out)
    return s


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
        hourly, places = (_local(d, n_, "stream_temp_shen2017")
                          for n_ in ("Water_hourly_WY2012to2016_long_v2.csv", "TempSites_UTMcoords_v2.csv"))
        t = pd.read_csv(hourly)
        t["dt"] = pd.to_datetime(t.DateTime, format="%m/%d/%Y %H:%M:%S", errors="coerce")
        t = t[t.dt.dt.month.isin([7, 8]) & t.TempC.between(0, 40)]
        day = t.groupby(["SiteID", t.dt.dt.date]).TempC.mean().rename("v").reset_index()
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
        daily, sites = (_local(d, n_, "stream_temp_ns204") for n_ in (NS204_DAILY, "NS204_Sites.csv"))
        t = pd.read_csv(daily, usecols=["SiteID", "Date", "WaterTemp_c_MEAN"])
        t["dt"] = pd.to_datetime(t.Date, errors="coerce")
        t = t[t.dt.dt.month.isin([7, 8]) & t.WaterTemp_c_MEAN.between(0, 40)]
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


AKSOUTH = "https://zenodo.org/api/records/12796476/files/"
AKSOUTH_FILES = ("tempSitesMetadata.csv", "dailyTemps.csv")


def aksouth(bounds):
    """Southern Alaska's stream loggers, 1980-2020 (Larson, Shaftel, Jones et al. 2024, "Stream Thermal Sensitivities in
    Southern Alaska", doi:10.5281/zenodo.12796476; CC BY 4.0): the daily means of 420 sites from Bristol Bay and Kodiak
    to Prince William Sound, gathered from Cook Inletkeeper (130 sites), the Alaska Center for Conservation Science,
    USGS, the University of Washington's Alaska Salmon Program, the Chugach National Forest, the Fish and Wildlife
    Service, UAF, the Park Service, the Kenai Watershed Forum and others. 40 of them on the Kenai map, beside 56 from the
    Water Quality Portal and USGS (2026-12-16). Read once into the sites' July-August medians of daily means (as usgs()),
    kept beside the downloads: <NATIONAL>/stream_temp_aksouth/summer_sites.csv."""
    import os
    from config import NATIONAL
    d = f"{NATIONAL}/stream_temp_aksouth"
    out = f"{d}/summer_sites.csv"
    if not os.path.exists(out):
        os.makedirs(d, exist_ok=True)
        for f in AKSOUTH_FILES:
            if not os.path.exists(f"{d}/{f}"):
                netfetch.urlretrieve(f"{AKSOUTH}{f}/content", f"{d}/{f}.part", read=300, limit=1800)
                os.replace(f"{d}/{f}.part", f"{d}/{f}")
        t = pd.read_csv(f"{d}/dailyTemps.csv", usecols=["SiteID", "sampleDate", "meanDT"])
        t["dt"] = pd.to_datetime(t.sampleDate.str[:10], errors="coerce")
        t = t[t.dt.dt.month.isin([7, 8]) & t.meanDT.between(0, 40)]
        s = t.groupby("SiteID").agg(w=("meanDT", "median"), n=("meanDT", "size"), y0=("dt", lambda x: x.min().year),
                                    y1=("dt", lambda x: x.max().year))
        m = pd.read_csv(f"{d}/tempSitesMetadata.csv", usecols=["SiteID", "SourceName", "Latitude", "Longitude",
                                                               "Waterbody_name"]).drop_duplicates("SiteID").set_index("SiteID")
        s = s.join(m, how="inner").rename(columns={"Latitude": "lat", "Longitude": "lon"}).rename_axis("site").reset_index()
        s.to_csv(out + ".tmp", index=False)
        os.replace(out + ".tmp", out)
    s = pd.read_csv(out)
    W, S, E, N = bounds
    s = s[s.lon.between(W, E) & s.lat.between(S, N) & (s.n >= MIN_DAYS)]
    return pd.DataFrame(dict(id="AKS-" + s.site.astype(str), name=s.Waterbody_name.fillna(s.site).astype(str) + " logger ("
                             + s.SourceName.astype(str) + ")", lat=s.lat, lon=s.lon, w=s.w, n=s.n, y0=s.y0, y1=s.y1,
                             source="aksouth"))


WTDB = "https://wtdb.ecosheds.org/api/v1/public/staged/"
WTDB_DAYS = 180          # the staged file is rebuilt nightly; its summer table is made again when this old
DAY_SHARE = 0.75         # a logger day counts when it holds this share of the series' usual readings a day


def wtdb():
    """The national July-August table of the EcoSHEDS Water Temperature Database (USGS / UMass Amherst), one row per
    station: its nightly export of every station's daily means (one zip, ~45 MB), read into the stations' medians of
    July-August daily means and kept as <NATIONAL>/stream_temp_wtdb/summer_sites.csv (made again after WTDB_DAYS).
    Days flagged FAIL or SUSPECT by the database's checks are left out, and so are partial days (under DAY_SHARE of the
    series' usual count of readings: a logger put in or taken out that day)."""
    import os, time, zipfile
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
    t = t[t.qc_flag.isna() & t.mean_value.between(0, 40) & (t.n_values >= DAY_SHARE * full)]
    s = t.groupby(["provider_code", "station_code"]).agg(
        w=("mean_value", "median"), n=("mean_value", "size"), y0=("date_local", lambda x: int(x.min()[:4])),
        y1=("date_local", lambda x: int(x.max()[:4])), lat=("latitude", "first"), lon=("longitude", "first")).reset_index()
    s.to_csv(out + ".tmp", index=False)
    os.replace(out + ".tmp", out)
    return s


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


def _paced(url, what, pace=PACE_S, **kw):
    """One GET to a small agency server, `pace` s after the last one; _Refused on a refusal, FetchError on no answer."""
    import time
    time.sleep(pace)
    r = netfetch.request("GET", url, timeout=(20, 300), headers=netfetch.UA, **kw)
    if r.status_code in (401, 403, 429):
        raise _Refused(f"{what}: HTTP {r.status_code}")
    if not r.ok:
        raise netfetch.FetchError(f"{what}: HTTP {r.status_code}")
    return r


AKTEMP = "https://u5ozso2814.execute-api.us-west-2.amazonaws.com/api/public"      # what aktemp.uaa.alaska.edu itself reads
AKTEMP_PACE_S = 0.5      # a station is one request and one more a logger record: about 600 for the Kenai map, once
ALASKA_S = 51.0          # a map north of this may be Alaska's (the lower 48 end at 49.4)


def _summers(t0, t1):
    """Whether the days t0..t1 (ISO times) hold any of July or August."""
    a, b = pd.to_datetime(t0, utc=True, errors="coerce"), pd.to_datetime(t1, utc=True, errors="coerce")
    if pd.isna(a) or pd.isna(b):
        return False
    return any(a <= pd.Timestamp(y, 8, 31, 23, tz="UTC") and b >= pd.Timestamp(y, 7, 1, tz="UTC")
               for y in range(max(a.year, START_YEAR), b.year + 1))


def _aktemp_days(station):
    """[(day, mean C)] of one AKTEMP station's Julys and Augusts: the daily means of its logger records, a day kept with
    DAY_SHARE of the record's usual readings; two records of one day (two loggers, two depths) are averaged."""
    rows = []
    for x in _paced(f"{AKTEMP}/stations/{station}/series", f"AKTEMP station {station}", AKTEMP_PACE_S).json():
        if not _summers(x.get("start_datetime"), x.get("end_datetime")):
            continue
        d = pd.DataFrame(_paced(f"{AKTEMP}/series/{x['id']}/daily", f"AKTEMP record {x['id']}", AKTEMP_PACE_S).json())
        if not len(d):
            continue
        d["n_values"] = pd.to_numeric(d.n_values, errors="coerce")
        d["mean_temp_c"] = pd.to_numeric(d.mean_temp_c, errors="coerce")
        d = d[d.n_values >= DAY_SHARE * d.n_values.median()]
        d = d[d.date.str[5:7].isin(["07", "08"]) & (d.date.str[:4] >= str(START_YEAR)) & d.mean_temp_c.between(0, 40)]
        rows.append(d[["date", "mean_temp_c"]])
    if not rows:
        return []
    g = pd.concat(rows).groupby("date").mean_temp_c.mean()
    return [(str(k)[:10], round(float(v), 3)) for k, v in g.items()]


def aktemp(bounds):
    """Alaska's stream loggers from AKTEMP, the state's shared water temperature database (University of Alaska Anchorage;
    no licence stated on its API: the maps publish only the fit, no logger records). The station list, then each stream
    station in the box one after another; a station's days are kept for good under its last reading's date, so a rebuild
    asks only for those with newer ones. w: the median of the July-August daily means, as usgs()."""
    none = pd.DataFrame(columns=["id", "name", "lat", "lon", "w", "n", "y0", "y1", "source"])
    W, S, E, N = bounds
    if N < ALASKA_S:
        return none
    nm = f"aktemp-stations-{netfetch.key(AKTEMP)}"
    st = pd.DataFrame(netfetch.fresh_copy(nm, 30) or netfetch.last_good(
        nm, lambda: _paced(f"{AKTEMP}/stations", "AKTEMP stations", AKTEMP_PACE_S).json(), "AKTEMP stations"))
    st["lat"], st["lon"] = (pd.to_numeric(st[c], errors="coerce") for c in ("latitude", "longitude"))
    st = st[st.lon.between(W, E) & st.lat.between(S, N) & (st.waterbody_type == "STREAM") & ~st.private.astype(bool)]
    st = st[[_summers(a, b) for a, b in zip(st.series_start_datetime, st.series_end_datetime)]]
    out = []
    for _, x in st.iterrows():
        name = f"aktemp-{x['id']}-{str(x.series_end_datetime)[:10]}"
        days = netfetch.fresh_copy(name, 3650)
        if days is None:
            try:
                days = netfetch.last_good(name, lambda x=x: _aktemp_days(x["id"]), f"AKTEMP station {x.code}")
            except _Refused as e:
                netfetch.note(f"AKTEMP refused a request ({e}); its stations stop here")
                break
            except Exception as e:      # noqa: BLE001 (no answer, no copy: the next station)
                netfetch.note(f"AKTEMP station {x.code} not read ({netfetch._short(e)})")
                continue
        if len(days) < MIN_DAYS:
            continue
        v = pd.Series([v_ for _, v_ in days])
        yrs = [int(d_[:4]) for d_, _ in days]
        water = x.waterbody_name if isinstance(x.waterbody_name, str) and x.waterbody_name else x.code
        out.append(dict(id=f"AKTEMP-{x['id']}", name=f"{water} logger ({x.provider_code})", lat=x.lat, lon=x.lon,
                        w=float(v.median()), n=len(v), y0=min(yrs), y1=max(yrs), source="aktemp"))
    return pd.DataFrame(out) if out else none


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
    median pH), n (days), y1 (the latest year). Summer days only, the season acid mine water runs most acid at."""
    rows, st = _srbc_days(bounds)
    d = pd.DataFrame(rows)
    if not len(d) or "ph" not in d or d.ph.isna().all():
        return pd.DataFrame(columns=["id", "name", "lat", "lon", "ph", "n", "y1"])
    d = d.dropna(subset=["ph"]).assign(y=lambda x: pd.to_datetime(x.date).dt.year)
    g = d.groupby("id").agg(ph=("ph", "median"), n=("ph", "size"), y1=("y", "max")).reset_index()
    g = g.merge(st[["STATIONID", "SITE", "lat", "lon"]], left_on="id", right_on="STATIONID")
    return pd.DataFrame(dict(id="SRBC-" + g.id.astype(str), name=g.SITE, lat=g.lat, lon=g.lon, ph=g.ph, n=g.n, y1=g.y1))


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
    s = s[s.n >= MIN_DAYS].join(st.set_index("STATIONID")[["SITE", "lat", "lon"]], how="inner")
    return pd.DataFrame(dict(id="SRBC-" + s.index.astype(str), name="SRBC monitor: " + s.SITE, lat=s.lat, lon=s.lon,
                             w=s.w, n=s.n, y0=s.y0, y1=s.y1, source="srbc"))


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
    s = s[s.n >= MIN_DAYS].join(st.set_index("ID")[["Station Name", "Latitude", "Longitude", "Operator"]], how="inner")
    return pd.DataFrame(dict(id="CDEC-" + s.index, name=s["Station Name"].str.title() + " (CDEC, " + s.Operator + ")",
                             lat=s.Latitude, lon=s.Longitude, w=s.w, n=s.n, y0=s.y0, y1=s.y1, source="cdec"))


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


READINGS = {"ceden": ceden}      # sources of single field readings (beside the Portal's), not loggers


def readings(bounds):
    """Every READINGS source's summer readings in the box, one table; a source that can't be had is left out."""
    parts = []
    for k, f in READINGS.items():
        try:
            parts.append(f(bounds))
        except Exception as e:          # noqa: BLE001
            netfetch.note(f"no {k} water temperatures ({netfetch._short(e)}); the fit runs without them")
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


SOURCES = {"usgs": usgs, "usgs2024": usgs2024, "shen2017": shen2017, "ns204": ns204, "ecosheds": ecosheds,
           "srbc": srbc, "cdec": cdec, "aksouth": aksouth, "aktemp": aktemp}


def logger_sites(bounds):
    """Every source's sites in the box, one table; a source that can't be had (no network, no copy) is left out."""
    parts = []
    for k, f in SOURCES.items():
        try:
            parts.append(f(bounds))
        except Exception as e:          # noqa: BLE001 (any failure: the fit runs on what it has)
            netfetch.note(f"no {k} logger temperatures ({netfetch._short(e)}); the fit runs without them")
    parts = [p_ for p_ in parts if len(p_)]       # an empty source's table (no dtypes) would make every column text
    out = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=["id", "name", "lat", "lon", "w", "n",
                                                                                 "y0", "y1", "source"])
    for c in ("lat", "lon", "w", "n", "y0", "y1"):
        out[c] = pd.to_numeric(out[c], errors="coerce")
    return out
