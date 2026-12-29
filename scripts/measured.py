"""What was measured in the creeks themselves, one table a map: summer and winter water and alkalinity at each stream site
(the user, 2026-12-28, of the stream types: "these classifications are incredibly important for fish score too"; checking
them found a tailwater scored as cold where it measures 71 F).

  who reads it    scoring.py: a tailwater's own water in place of "cold because it's below a dam" (tailwaters.temperature);
                  streamtype.py: spring creeks by their steady water, limestone and freestone by their chemistry
  where from      the Water Quality Portal's stream sites (USGS, states, volunteers) since 1995, and the continuous loggers of
                  tempsites.py for the summer; alkalinity since 2000. Medians: July-August daytime water (watertemp.py's own
                  readings), December-February water, alkalinity in mg/L as CaCO3
  written by      watertemp.py's step, SHARED/measured_spots.csv; a map without the file is scored and typed as before it

A site is put on the reach within SNAP_M of it; where reaches with drainages more than twice apart lie there (a confluence),
on the one its name names, else on none: which creek it reads is not known."""
import os, re
import numpy as np, pandas as pd, geopandas as gpd, shapely

from config import CRS, SHARED

FILE = f"{SHARED}/measured_spots.csv"
SNAP_M, SNAP_SPAN = 120.0, 2.0
ALK = ("Alkalinity", "Alkalinity, total")
ALK_MAX = 600.0
ALK_UNITS = {"mg/l": 1.0, "mg/l caco3": 1.0, "mg/l caco3**": 1.0, "ueq/l": 0.05, "meq/l": 50.0}
_WORDS = re.compile(r" \(side channel\)|\b(river|creek|run|branch|brook|fork|stream)\b")
_core = lambda x: re.sub(r"\s+", " ", _WORDS.sub("", str(x).lower())).strip()


def _alkalinity(bounds):
    """per station: alk (median, mg/L as CaCO3), na, name, lat, lon"""
    import netfetch, watertemp
    W, S, E, N = bounds

    def table(kind):
        def fetch(p):
            r = netfetch.fetch("GET", f"https://www.waterqualitydata.us/data/{kind}/search", tries=2, timeout=900, params=dict(
                bBox=f"{W:.3f},{S:.3f},{E:.3f},{N:.3f}", characteristicName=list(ALK), siteType="Stream",
                startDateLo="01-01-2000", mimeType="csv", **({"dataProfile": "narrowResult"} if kind == "Result" else {})),
                headers={"User-Agent": "stream-analysis/0.1 (personal GIS project)"})
            open(p, "wb").write(r.content)
        return pd.read_csv(watertemp._cached(f"wqp_{kind.lower()}_alkalinity.csv", fetch), low_memory=False)
    I = "MonitoringLocationIdentifier"
    r, st = table("Result"), table("Station").drop_duplicates(I).set_index(I)
    u = r["ResultMeasure/MeasureUnitCode"].astype(str).str.strip().str.lower()
    r = r.assign(v=pd.to_numeric(r.ResultMeasureValue, errors="coerce") * u.map(ALK_UNITS))
    r = r[r.v.between(0, ALK_MAX)]
    t = r.groupby(I).v.agg(alk="median", na="size").join(st[["MonitoringLocationName", "LatitudeMeasure", "LongitudeMeasure"]], how="inner")
    return t.rename(columns={"MonitoringLocationName": "name", "LatitudeMeasure": "lat", "LongitudeMeasure": "lon"})


def build(pts, bounds):
    """watertemp.fit()'s sites pts (w, n, name, lat, lon; by the Portal's place key) with their winter, and the alkalinity
    sites, written to FILE. A source that can't be read leaves its columns empty, with a note."""
    import netfetch, watertemp, wqprows
    t = pd.DataFrame(pts[["name", "lat", "lon", "w", "n"]]).copy()
    try:
        res, st = watertemp._wqp("Result", bounds), watertemp._wqp("Station", bounds).set_index("MonitoringLocationIdentifier")
        r = wqprows.readings(res, fahrenheit=True, daytime=True, lo=-1, hi=40)
        r = r[r.date.dt.month.isin([12, 1, 2])].join(st[["LatitudeMeasure", "LongitudeMeasure"]], on="MonitoringLocationIdentifier")
        key = r.LatitudeMeasure.round(3).astype(str) + "," + r.LongitudeMeasure.round(3).astype(str)
        t = t.join(r.groupby(key).v.agg(win="median", nw="size"))
    except Exception as e:               # noqa: BLE001 (no winter: the summers alone)
        netfetch.note(f"measured spots: no winter water ({netfetch._short(e)})")
    try:
        t = pd.concat([t, _alkalinity(bounds)], ignore_index=True)
    except Exception as e:               # noqa: BLE001 (no chemistry: the temperatures alone)
        netfetch.note(f"measured spots: no alkalinity ({netfetch._short(e)})")
    t = t.reindex(columns=["name", "lat", "lon", "w", "n", "win", "nw", "alk", "na"])
    t.round({"lat": 6, "lon": 6, "w": 2, "win": 2, "alk": 1}).to_csv(FILE + ".tmp", index=False)
    os.replace(FILE + ".tmp", FILE)
    print(f"  measured spots: {int(t.w.notna().sum())} with summer water, {int(t.win.notna().sum())} of them with winter, "
          f"{int(t.alk.notna().sum())} with alkalinity -> {FILE}")


def load():
    """the table, or None where the map has none"""
    return pd.read_csv(FILE) if os.path.exists(FILE) else None


def snap(t, geom, names, area, crs=CRS):
    """per row of t (lat, lon, name) the position of the reach it reads, -1 for none. geom: the reaches in crs"""
    p = gpd.GeoSeries(gpd.points_from_xy(t.lon, t.lat), crs=4326).to_crs(crs).values
    geom, area = np.asarray(geom), np.asarray(area, float)
    i, j = shapely.STRtree(geom).query(p, predicate="dwithin", distance=SNAP_M)
    q = pd.DataFrame(dict(i=i, j=j, m=shapely.distance(p[i], geom[j]))).sort_values(["i", "m"])
    core, site = [_core(x) if isinstance(x, str) else "" for x in names], t["name"].fillna("").astype(str).str.lower().to_numpy()
    out = np.full(len(t), -1)
    for k, x in q.groupby("i"):
        jj = x.j.to_numpy()
        if np.nanmax(area[jj]) > SNAP_SPAN * max(np.nanmin(area[jj]), 0.01):
            jj = [z for z in jj if len(core[z]) > 2 and core[z] in site[k]]
        if len(jj):
            out[k] = jj[0]
    return out


SEASON_READS = 5          # readings a site needs in the summer and in the winter for its swing
USUAL_SITES = 20          # sites with both a map needs for its usual swing


def on_reaches(geom, names, area, tail, crs=CRS):
    """What the types read, per reach (streamtype.classify): swing (summer less winter water, as a share of the map's usual;
    NaN on tailwaters, whose water the dam steadies) and alk (mg/L), NaN where the reach has no site; and the usual swing (F),
    None where too few sites have both seasons. tail: the reservoir's name on a tailwater reach."""
    n, t = len(geom), load()
    swing, alk, usual = np.full(n, np.nan), np.full(n, np.nan), None
    if t is None or not len(t):
        return pd.DataFrame(dict(swing=swing, alk=alk)), None
    t = t.assign(r=snap(t, geom, names, area, crs))
    t = t[t.r >= 0]
    tailed = pd.Series(tail).map(lambda x: isinstance(x, str) and x != "").to_numpy()
    q = t[(t.n >= SEASON_READS) & (t.nw >= SEASON_READS) & ~tailed[t.r.to_numpy()]]
    if len(q) >= USUAL_SITES:
        d = (q.w - q.win) * 9 / 5
        usual = float(d.median())
        m = (d / usual).groupby(q.r).median()
        swing[m.index.to_numpy()] = m.to_numpy()
    m = t[t.alk.notna()].groupby("r").alk.median()
    alk[m.index.to_numpy()] = m.to_numpy()
    return pd.DataFrame(dict(swing=swing, alk=alk)), usual
