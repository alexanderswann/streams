"""A small reader from the gap-#12 "duplicate" follow-up (2026-12-10, the agency-data inventory).

The inventory rows classed as duplicates of USGS gauges, CDEC/CWMS series or water-rights points were each measured
(the numbers are in CHOICES.md and the rows' evidence). One of them held something the pipeline did not read:

  streamstats_sc(area4326)   South Carolina DES's USGS StreamStats layer (gis.des.sc.gov, water/USGS_stream_stats). It
    is not a layer of USGS gauges, as its inventory row said: it is 2,533 batch-delineated points (Name D####) with the
    regional-regression peak-flood flows (PK2 ... PK500) and the basin characteristics StreamStats worked out for
    them; 196 lie inside the w_nc map (none within 330 ft of a USGS gauge). Read for the areas of a state the layer
    covers (SC in derive.states): the points inside the area and their statistics -> _shared/flow/ss_points_sc.csv
    (Name, HUCID, lon, lat, the drainage area StreamStats found) and ss_stats_sc.csv.gz (Name, table, StatLabel,
    StatName, Value, Units, region, the prediction interval and standard error).

Not read, measured (rows 1621 and others): CDEC's water-temperature sensor 25 answered no rows for the Corps' Kings River
stations (KRT, also KBC, KRR, NKD) hourly or daily, so those temperatures exist only in CWMS (Temp-Water series), whose
station list needs its own reader (status open on the row).
"""
import pandas as pd, shapely
import netfetch
from config import SHARED, AREA_STATES

FLOW = f"{SHARED}/flow"
SC_SS = "https://gis.des.sc.gov/gisserver/rest/services/water/USGS_stream_stats/MapServer"
IN_CHUNK = 100             # point names to a statistics request (a GET's length)


def _get(url, **kw):
    return netfetch.fetch("GET", url, headers=netfetch.UA, timeout=180, **kw)


def _query(layer, what, **p):
    """Every row of an ArcGIS query on the StreamStats service, paged at its maxRecordCount."""
    out, off = [], 0
    while True:
        js = _get(f"{SC_SS}/{layer}/query", params=dict(p, f="json", outSR=4326, resultOffset=off,
                                                         resultRecordCount=2000)).json()
        if "error" in js:
            raise netfetch.FetchError(f"{what}: {str(js['error'])[:100]}")
        f = js.get("features", [])
        out += f
        if not js.get("exceededTransferLimit") or not f:
            return out
        off += len(f)


def streamstats_sc(area4326):
    """(points, stats) of South Carolina's StreamStats batch points inside the area, or (None, None) outside SC's
    reach. points: Name, HUCID, ReachCode, Measure, lon, lat, DRNAREA_sqmi; stats: Name, table (FLOWSTATS or
    CHARACTERISTICS), RegionName, StatLabel, StatName, Value, Units, PIl, PIu, SE, SEp (blank where the table has none)."""
    if "SC" not in AREA_STATES:
        return None, None
    w, s, e, n = area4326.bounds
    box = dict(geometry=f"{w},{s},{e},{n}", geometryType="esriGeometryEnvelope", inSR=4326,
               spatialRel="esriSpatialRelIntersects")
    f = netfetch.last_good(f"ss-sc-points-{netfetch.key(w, s, e, n)}", lambda: _query(
        0, "StreamStats points", where="1=1", outFields="Name,HUCID,ReachCode,Measure,Descript", returnGeometry="true", **box),
        "South Carolina StreamStats points")
    rows = [dict(f_["attributes"], lon=f_["geometry"]["x"], lat=f_["geometry"]["y"]) for f_ in f if f_.get("geometry")]
    pts = pd.DataFrame(rows, columns=["Name", "HUCID", "ReachCode", "Measure", "Descript", "lon", "lat"])
    pts = pts[shapely.contains(area4326, shapely.points(pts.lon.to_numpy(float), pts.lat.to_numpy(float)))] if len(pts) else pts
    names = sorted(set(pts.Name))
    st = []
    for tid, tab in ((5, "FLOWSTATS"), (4, "CHARACTERISTICS")):
        for i in range(0, len(names), IN_CHUNK):
            ch = names[i:i + IN_CHUNK]
            where = "Name IN (" + ",".join(f"'{x}'" for x in ch) + ")"
            fs = netfetch.last_good(f"ss-sc-{tab}-{netfetch.key(ch)}", lambda: _query(
                tid, tab, where=where, outFields="*", returnGeometry="false"), f"StreamStats {tab}")
            st += [dict(f_["attributes"], table=tab) for f_ in fs]
    cols = ["Name", "table", "RegionName", "StatLabel", "StatName", "Value", "Units", "PIl", "PIu", "SE", "SEp"]
    stats = pd.DataFrame(st).reindex(columns=cols)
    da = stats[(stats.table == "CHARACTERISTICS") & (stats.StatLabel == "DRNAREA")].drop_duplicates("Name")
    pts["DRNAREA_sqmi"] = pts.Name.map(dict(zip(da.Name, pd.to_numeric(da.Value, errors="coerce"))))
    return pts.drop(columns="Descript").reset_index(drop=True), stats


def fetch(area4326):
    """02b_download_flow.py: write the tables above into _shared/flow/ (only where its source reaches the area)."""
    pts, stats = streamstats_sc(area4326)
    if pts is not None:
        pts.to_csv(f"{FLOW}/ss_points_sc.csv", index=False)
        stats.to_csv(f"{FLOW}/ss_stats_sc.csv.gz", index=False)
        print(f"StreamStats (SC): {len(pts)} points, {len(stats)} statistics")
