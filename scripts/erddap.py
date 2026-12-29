"""Station values from an ERDDAP server (2026-12-28; AOOS, the Alaska Ocean Observing System, serves some 1,300 stations of
eleven networks that have no reader of their own: the state's road weather stations, the railroad's, avalanche centers').
Registry rows of data/stored_layers.csv with how=erddap (11g_stored.py):

  url     the server's base (https://erddap.aoos.org/erddap)
  where   a pattern (regular expression) of the stations wanted, met by "dataset id | title | institution"; blank = all
  fields  a pattern of the variables wanted (air_temperature|snow); a station with none of them is passed over; blank = all

A station is a dataset of one place inside the map's box. Its whole record comes as monthly means, made by the server
(orderByMean), one small request a station: never the hourly values. Kept beside the map: the stations as points
(what each measures, first and last month) and every monthly mean in context/stored/<key>_months.csv.gz.
"""
import functools, io, os, re, time
from urllib.parse import quote
import pandas as pd, geopandas as gpd
import netfetch

UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}
PAUSE_S = 0.5
NOT_VALUES = re.compile(r"(?i)^(time|latitude|longitude|lat|lon|z|depth|altitude|station|station_name)$|_qc(_|$)|qartod|_flag")


def _json(u):
    t = netfetch.fetch("GET", u, headers=UA, timeout=180).json()["table"]
    return pd.DataFrame(t["rows"], columns=t["columnNames"])


def stations(base, bbox):
    """The server's one-place datasets inside bbox (lon/lat): datasetID, title, institution, lon, lat, first and last time."""
    w, s, e, n = bbox
    cols = "datasetID,title,institution,minLongitude,maxLongitude,minLatitude,maxLatitude,minTime,maxTime"
    q = f"{cols}&minLongitude>={w:.4f}&maxLongitude<={e:.4f}&minLatitude>={s:.4f}&maxLatitude<={n:.4f}"
    d = _json(f"{base}/tabledap/allDatasets.json?{quote(q, safe='=&,')}")
    one = (d.maxLongitude - d.minLongitude).abs().lt(0.01) & (d.maxLatitude - d.minLatitude).abs().lt(0.01)
    return d[one].sort_values("datasetID").reset_index(drop=True)


@functools.lru_cache(maxsize=None)
def variables(base, i):
    """{variable: unit} of a dataset's measured values: numbers, not places, times or quality flags."""
    d = _json(f"{base}/info/{i}/index.json")
    v = d[(d["Row Type"] == "variable") & d["Data Type"].isin(["float", "double", "int", "short", "long"])]["Variable Name"]
    unit = d[(d["Row Type"] == "attribute") & (d["Attribute Name"] == "units")].set_index("Variable Name")["Value"].to_dict()
    return {x: unit.get(x, "") for x in v if not NOT_VALUES.search(x)}


def months(base, i, names):
    """[[month, value ...]] : the monthly means of a dataset's whole record."""
    q = f"time,{','.join(names)}&orderByMean(\"time/1month\")"
    r = netfetch.fetch("GET", f"{base}/tabledap/{i}.csv?{quote(q, safe='=&,()/')}", headers=UA, timeout=300,
                       ok=lambda r: r.ok or r.status_code == 404)         # (404: "no matching results", an empty record)
    if r.status_code == 404:
        return []
    d = pd.read_csv(io.StringIO(r.text), skiprows=[1])
    d["time"] = d["time"].astype(str).str[:7]
    return d.astype(object).where(d.notna(), None).values.tolist()


def fetch(row, bbox):
    base = row["url"].strip().rstrip("/")
    rx, vx = (re.compile(row[k], re.I) if row[k] else None for k in ("where", "fields"))
    st = stations(base, bbox)
    if rx is not None:
        st = st[[bool(rx.search(f"{a} | {b} | {c}")) for a, b, c in zip(st.datasetID, st.title, st.institution)]]
    out, fails = [], []
    for r in st.itertuples():
        try:
            vs = {k: u for k, u in variables(base, r.datasetID).items() if vx is None or vx.search(k)}
            rows = months(base, r.datasetID, list(vs)) if vs else []
        except netfetch.Refused:
            raise
        except Exception as e:                       # noqa: BLE001 (one station down: named, the rest are read)
            fails.append(f"{r.datasetID} {type(e).__name__}")
            if len(fails) >= 5 and len(fails) == len(out) + len(fails):
                raise
            continue
        out.append(dict(id=r.datasetID, title=r.title, institution=r.institution, lon=r.minLongitude, lat=r.minLatitude, units=vs, months=rows))
        time.sleep(PAUSE_S)
    got = dict(stations=out, fails=fails)
    return netfetch.Partial(got, f"{len(fails)} stations") if fails else got      # (used now, never kept as the good copy)


def read(row, bbox):
    """(the stations as points with `_layer`, why) of a registry row, as stored.read_file gives a list."""
    import stored
    try:
        got = stored._kept(f"stored-erddap-{netfetch.key(row['url'], row['where'], row['fields'], *bbox)}",
                           lambda: fetch(row, bbox), row["key"])
    except Exception as e:                           # noqa: BLE001
        return None, f"not read ({type(e).__name__}: {str(e)[:120]})"
    pts, tab, mute = [], [], 0
    for s in got["stations"]:
        if not s["units"]:
            mute += 1
            continue
        names = list(s["units"])
        d = pd.DataFrame(s["months"], columns=["month"] + names).melt("month", var_name="variable", value_name="mean").dropna(subset=["mean"])
        tab.append(d.assign(station=s["id"], unit=d.variable.map(s["units"])))
        pts.append(dict(station=s["title"], id=s["id"], institution=s["institution"], measures=", ".join(names), first=d.month.min() if len(d) else "",
                        last=d.month.max() if len(d) else "", months=int(d.month.nunique()), lon=s["lon"], lat=s["lat"]))
    n = sum(map(len, tab))
    why = (f"{len(got['fails'])} stations not read ({', '.join(got['fails'][:4])}); " if got["fails"] else "") + \
          (f"{mute} stations measure none of it; " if mute else "")
    if not pts:
        return gpd.GeoDataFrame({"_layer": []}, geometry=[], crs=4326), why or "no feature inside the study area"
    from config import MAP_OUT
    os.makedirs(f"{MAP_OUT}/context/stored", exist_ok=True)
    pd.concat(tab, ignore_index=True)[["station", "month", "variable", "unit", "mean"]].to_csv(
        f"{MAP_OUT}/context/stored/{row['key']}_months.csv.gz", index=False)
    d = pd.DataFrame(pts)
    g = gpd.GeoDataFrame(d.drop(columns=["lon", "lat"]), geometry=gpd.points_from_xy(d.lon, d.lat), crs=4326)
    g["_layer"] = "stations"
    return g, why + f"monthly means of {len(pts)} stations, {n:,} values"
