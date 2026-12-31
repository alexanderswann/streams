"""Springs from the states' own inventories, with the flow measured at them, for the cards' stream type (streamtype.py,
12b_facts.py). NHD's spring points (11_context.py: context/springs.gpkg) say only that a spring is there; these say how
much water it gives, where it was measured with a date, which is what tells a spring creek from a creek that has a spring.

  VA  Virginia DEQ's spring database (J. P. Maynard, Groundwater Characterization Program): 1,638 springs, and the
      field measurements at them since 1928 (flow in cfs, temperature). A spring's flow is the median of its measured or
      estimated flows
  WV  the state geological survey's "Springs of West Virginia" (data/wv_springs.csv.gz, by tools/wvsprings.py; 2026-12-30): the
      flow and temperature measured at its springs from 1925 to the 1980s, each with its date. A spring's flow is the median of its
      July-October measurements, of all of them where it has none then (Davis Spring: 15 cfs, 63 by all 15 of its days). And
      West Virginia DEP's karst springs (204) where the survey lists none within SAME_M. DEP's one flow a spring has no date and is no late-summer flow: Davis Spring's
      320 cfs stands beside a mean of about 110 (West Virginia Encyclopedia) and a range of 10 to over 1,000 (GSA 2010), and
      where DEP's list tells the ground a spring drains, six of seven come to 0.7 to 1.1 cfs a square mile, a year's mean flow or
      more, Davis Spring to 4.4. So it says that a spring is there and never how much it gives (listed: the figure as written)
Other states with an inventory (not read yet): PA (DCNR's springs), TN and GA (USGS spring records), FL's kind of list is
rare in the West; where none is read a creek is called a spring creek nowhere, and the card says "not known" or what the
rock says. National: USGS's site inventory holds springs (site type SP) with some flow measurements, through its API."""
import os, re
import numpy as np, pandas as pd, geopandas as gpd
import netfetch

UA = {"User-Agent": "stream-analysis/0.1 (personal GIS project)"}
VA_DEQ = "https://services2.arcgis.com/SbxFMy5nFd6wmwCw/arcgis/rest/services/Springs_Groundwater_Layers/FeatureServer"
WV_KARST = "https://tagis.dep.wv.gov/arcgis/rest/services/WRPA_Web_GIS/Groundwater/MapServer/4"
WV_SURVEY = f"{os.path.dirname(os.path.dirname(os.path.abspath(__file__)))}/data/wv_springs.csv.gz"
SAME_M = 200.0              # DEP's points are the survey's own, rounded: 90 of its 112 on Lexington's map lie within 200 m of one


def _rows(url, key, what, fields="*", page=2000):
    """an ArcGIS layer's rows (attributes, lon, lat), page by page; its last good copy when it can't be read"""
    def fetch():
        out, off = [], 0
        while True:
            r = netfetch.get(f"{url}/query", headers=UA, timeout=(20, 180), params=dict(
                where="1=1", outFields=fields, outSR=4326, f="geojson", resultOffset=off, resultRecordCount=page))
            j = r.json()
            f = j.get("features")
            if f is None:
                raise RuntimeError(f"{what}: {str(j)[:120]}")
            out += [dict(x["properties"], lon=x["geometry"]["coordinates"][0], lat=x["geometry"]["coordinates"][1])
                    for x in f if x.get("geometry")]
            if not netfetch.more(j, len(f), page):
                return out
            off += len(f)
    return pd.DataFrame(netfetch.last_good(key, fetch, what))


def _num(v):
    """a flow as the inventory writes it: "0.01", "4E" (estimated); "E", -9999 and words are none"""
    m = re.fullmatch(r"\s*(\d*\.?\d+)\s*E?\s*", str(v))
    return float(m.group(1)) if m else np.nan


def va():
    s = _rows(f"{VA_DEQ}/0", "springs-va-sites", "Virginia DEQ's springs", "DEQ_NUMBER,LATNAD83DD,LONGNAD83D,COUNTY")
    m = _rows(f"{VA_DEQ}/1", "springs-va-measured", "Virginia DEQ's spring measurements", "DEQ_NUM,DISCHARG_1,DISCHARGE1,Temp_Water,Year")
    cfs, gpm = m.DISCHARG_1.map(_num), m.DISCHARGE1.map(_num)
    m["q"] = cfs.where(cfs.notna(), gpm / 448.83)
    t = pd.to_numeric(m.Temp_Water, errors="coerce")
    m["t"] = t.where(t.between(1, 60))
    a = m.groupby("DEQ_NUM").agg(q=("q", "median"), n=("q", "count"), lo=("q", "min"), hi=("q", "max"), t=("t", "median"), last=("Year", "max"))
    s = s.merge(a, left_on="DEQ_NUMBER", right_index=True, how="left")
    return pd.DataFrame(dict(name=None, q=s.q, n=s.n.fillna(0), lo=s.lo, hi=s.hi, temp=s.t, lon=s.lon, lat=s.lat, who="Virginia DEQ"))


def wv_survey():
    s = pd.read_csv(WV_SURVEY)
    return pd.DataFrame(dict(name=None, q=s.late.fillna(s.q), listed=np.nan, n=s.n, lo=s.lo, hi=s.hi, temp=(s.temp_f - 32) / 1.8, lon=s.lon, lat=s.lat,
                             who="West Virginia Geological and Economic Survey"))


def wv():
    a, b = wv_survey(), wv_karst()
    k = np.cos(np.radians(39.0))
    d = np.hypot((b.lon.to_numpy(float)[:, None] - a.lon.to_numpy(float)) * k, b.lat.to_numpy(float)[:, None] - a.lat.to_numpy(float)) * 111195.0
    return pd.concat([a, b[d.min(axis=1) > SAME_M]], ignore_index=True)


def wv_karst():
    s = _rows(WV_KARST, "springs-wv-karst", "West Virginia DEP's karst springs", page=1000)
    q = pd.to_numeric(s.ft3_sec, errors="coerce")
    return pd.DataFrame(dict(name=s.Spring, q=np.nan, listed=q.where(q > 0), n=0, lo=np.nan, hi=np.nan, temp=np.nan, lon=s.lon, lat=s.lat, who="West Virginia DEP"))


READERS = {"VA": va, "WV": wv}


def read(states, crs, bounds=None):
    """the springs of the states' inventories (name, q cfs or NaN, n measurements, lo and hi the least and most of them, temp C, who, geometry in crs)"""
    p = [READERS[s]() for s in states if s in READERS]
    if not p:
        return gpd.GeoDataFrame(dict(name=[], q=[], n=[], lo=[], hi=[], temp=[], who=[]), geometry=[], crs=crs)
    d = pd.concat(p, ignore_index=True)
    g = gpd.GeoDataFrame(d.drop(columns=["lon", "lat"]), geometry=gpd.points_from_xy(d.lon, d.lat), crs=4326).to_crs(crs)
    if bounds is not None:
        g = g.cx[bounds[0]:bounds[2], bounds[1]:bounds[3]]
    return g[~g.geometry.is_empty].reset_index(drop=True)
