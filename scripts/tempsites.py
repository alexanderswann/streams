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
    for f, k in COMPILED_FILES.items():
        if not os.path.exists(f"{d}/{f}"):
            netfetch.urlretrieve(COMPILED + k, f"{d}/{f}.part", read=300, limit=3 * 3600)
            os.replace(f"{d}/{f}.part", f"{d}/{f}")
    parts = []
    for c in pd.read_csv(f"{d}/daily_stream_temperature.zip", usecols=["site_id", "date", "mean_temp_degC", "source", "frequency"],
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
    m = pd.read_csv(f"{d}/site_metadata.csv", usecols=["site_id", "site_type", "collection_agency", "longitude", "latitude"]) \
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
        for f, k in SHEN_FILES.items():
            if not os.path.exists(f"{d}/{f}"):
                netfetch.urlretrieve(SHEN + k, f"{d}/{f}.part", read=300, limit=3600)
                os.replace(f"{d}/{f}.part", f"{d}/{f}")
        t = pd.read_csv(f"{d}/Water_hourly_WY2012to2016_long_v2.csv")
        t["dt"] = pd.to_datetime(t.DateTime, format="%m/%d/%Y %H:%M:%S", errors="coerce")
        t = t[t.dt.dt.month.isin([7, 8]) & t.TempC.between(0, 40)]
        day = t.groupby(["SiteID", t.dt.dt.date]).TempC.mean().rename("v").reset_index()
        s = day.groupby("SiteID").agg(w=("v", "median"), n=("v", "size"), y0=("dt", lambda x: min(x).year),
                                      y1=("dt", lambda x: max(x).year))
        xy = pd.read_csv(f"{d}/TempSites_UTMcoords_v2.csv").set_index("SiteID")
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
        if not os.path.exists(f"{d}/{NS204_DAILY}"):
            raise FileNotFoundError(f"{d}/{NS204_DAILY} (a one-time download by hand from ScienceBase's page)")
        sites = f"{d}/NS204_Sites.csv"
        if not os.path.exists(sites):
            netfetch.urlretrieve(NS204 + NS204_SITES, sites + ".part", read=120, limit=600)
            os.replace(sites + ".part", sites)
        t = pd.read_csv(f"{d}/{NS204_DAILY}", usecols=["SiteID", "Date", "WaterTemp_c_MEAN"])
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


SOURCES = {"usgs": usgs, "usgs2024": usgs2024, "shen2017": shen2017, "ns204": ns204}


def logger_sites(bounds):
    """Every source's sites in the box, one table; a source that can't be had (no network, no copy) is left out."""
    parts = []
    for k, f in SOURCES.items():
        try:
            parts.append(f(bounds))
        except Exception as e:          # noqa: BLE001 (any failure: the fit runs on what it has)
            netfetch.note(f"no {k} logger temperatures ({netfetch._short(e)}); the fit runs without them")
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
