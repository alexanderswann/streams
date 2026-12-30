"""Each summer's own air over this map: how far the July-August air of one year, and the air of single summer days, lay
from the 1991-2020 normal (2026-12-29; for watertemp.py's fit and its map of today's summers).

Source: PRISM's 4 km grid of mean air temperature (PRISM Climate Group, Oregon State University) through the Applied
Climate Information System of the Regional Climate Centers (data.rcc-acis.org/GridData, grid 21; no key).
  years   the mean of July and August of every year since FIRST at every cell of the map's boxes: one request a map
  days    the daily means of June 15 - August 31 since DAYS_FROM (the daily grid starts in 1981) at five points of
          the boxes, their mean: five small requests a map
Both are kept as departures (C) in <area>/_shared/summer_air.npz (about 0.4 MB) and asked again once a year, after a
summer ends, or when the boxes have grown.

One figure a map and year: the map's mean departure tells as much of a thermometer's warm and cool summers as its own
cell's does (within loggers of 3+ summers on 14 maps, 2026-12-29: what is left of their year-to-year scatter is the same
to 0.12 F, on most maps a little less), and the cells carry steps where a weather station came or went.

  summer()          {year: C}, the map's mean July-August departure
  days(dates)       C, the mean departure of the date and the two days before it; NaN before DAYS_FROM
  recent()          C, the mean departure of the last RECENT summers
  months(lat, lon)  C, the 1991-2020 normal air of each month at points
  normals(lat, lon) C, the 1991-2020 normal air of each of the 24 half-months at points (for the trout calendar's water,
                    troutcal.water_season_on): PRISM's twelve monthly normals on the 4 km grid, from the same FTP server
                    as watertemp.air_tif's August one, kept once in <NATIONAL>/prism_tmean_4km/ (29 MB)
"""
import datetime as dt, json, os, time
import numpy as np, pandas as pd
import netfetch
from config import NATIONAL, SHARED

URL = "https://data.rcc-acis.org/GridData"
UA = {"User-Agent": "stream-map-research/0.1 (automated reader; academic)"}
FIRST = 1950                 # the oldest thermometer records read (tempsites.usgs_more)
DAYS_FROM = 1981
NORMAL = (1991, 2020)
RECENT = 10                  # "today's summers": the last ten
RUN = 3                      # days of air a reading answers to: 1 to 3 days explain most of a reading's scatter within its
                             # site, 7 or more less (2026-12-29)
PAD = 0.06                   # degrees round the boxes: one grid cell and a half
POINTS = ((.5, .5), (.25, .25), (.25, .75), (.75, .25), (.75, .75))
FILE = f"{SHARED}/summer_air.npz"


def last_summer(today=None):
    """The latest year whose July and August are over (and PRISM has them: from mid-September)."""
    t = today or dt.date.today()
    return t.year if (t.month, t.day) >= (9, 15) else t.year - 1


def recent_years(last=None):
    """The last RECENT summers that are known: the kept copy may end a summer short of last_summer() (ACIS didn't answer in
    the September a new one was due)."""
    last = last or min(last_summer(), int(_file()["year"].max()))
    return range(last - RECENT + 1, last + 1)


def bounds():
    import geopandas as gpd
    from shapely.geometry import box
    from config import CRS, REGIONS
    W, S, E, N = gpd.GeoSeries([box(*v["bbox"]).buffer(3000) for v in REGIONS.values()], crs=CRS).to_crs(4326).total_bounds
    return W - PAD, S - PAD, E + PAD, N + PAD


def parse(js, last):
    """The yearly answer (F) as (lon, lat, years, departures in C from its own NORMAL mean, float32)."""
    if not js.get("data"):
        raise netfetch.FetchError(f"ACIS: {str(js.get('error', 'no data'))[:120]}")
    y = np.array([int(r[0][:4]) for r in js["data"]])
    a = np.array([r[1] for r in js["data"]], float)
    a[a < -90] = np.nan
    lon, lat = np.array(js["meta"]["lon"], float), np.array(js["meta"]["lat"], float)
    lon, lat = (lon[0] if lon.ndim == 2 else lon), (lat[:, 0] if lat.ndim == 2 else lat)
    norm = (y >= NORMAL[0]) & (y <= NORMAL[1])
    if norm.sum() < 30 or y.max() < last:
        raise netfetch.FetchError(f"ACIS: years {y.min()}-{y.max()}, {norm.sum()} of the normal's 30")
    return lon, lat, y, ((a - a[norm].mean(0)) * 5 / 9).astype("float32")


def parse_days(js, last):
    """One point's daily answer (F) as a Series by day: the departure (C) from its July-August mean of NORMAL."""
    s = pd.Series({r[0]: r[1] for r in js.get("data", [])}, dtype=float)
    s.index = pd.to_datetime(s.index)
    s = s.where(s > -90)
    ja = s[s.index.month.isin([7, 8]) & (s.index.year >= NORMAL[0]) & (s.index.year <= NORMAL[1])]
    if ja.notna().sum() < 0.95 * 62 * 30 or s.index.max() < pd.Timestamp(last, 8, 31):
        raise netfetch.FetchError(f"ACIS: {ja.notna().sum()} of the normal's days, to {s.index.max()}")
    return ((s - ja.mean()) * 5 / 9)[(s.index.month >= 6) & (s.index.month <= 8)]


def _ask(**p):
    return netfetch.fetch("GET", URL, headers=UA, tries=2, timeout=300,
                          params=dict(params=json.dumps(dict(grid="21", **p)))).json()


def points(b, lon, lat, a):
    """POINTS of the box as (lon, lat), each at the nearest cell that has air (Los Angeles' box reaches over the sea)."""
    land = np.argwhere(np.isfinite(a).all(0))
    out = []
    for fx, fy in POINTS:
        x, y = b[0] + fx * (b[2] - b[0]), b[1] + fy * (b[3] - b[1])
        i, j = land[np.argmin((lat[land[:, 0]] - y) ** 2 + ((lon[land[:, 1]] - x) * np.cos(np.radians(y))) ** 2)]
        out.append((float(lon[j]), float(lat[i])))
    return list(dict.fromkeys(out))


def _fetch(b, last):
    lon, lat, y, a = parse(_ask(bbox=[round(float(x), 3) for x in b], sdate=f"{FIRST}-08", edate=f"{last}-08", meta="ll",
                                elems=[dict(name="mly_avgt", interval=[1, 0], duration=2, reduce="mean")]), last)
    d = []
    for x, y_ in points(b, lon, lat, a):
        time.sleep(1)
        d.append(parse_days(_ask(loc=f"{x:.3f},{y_:.3f}",
                                 sdate=f"{DAYS_FROM}-06-01", edate=f"{last}-08-31", elems=["avgt"]), last))
    d = pd.concat(d, axis=1).mean(axis=1)
    np.savez_compressed(FILE + ".tmp.npz", lon=lon, lat=lat, year=y, dep=np.round(a, 2),
                        day=d.index.strftime("%Y%m%d").astype("int32").to_numpy(), day_dep=np.round(d.to_numpy("float32"), 2))
    os.replace(FILE + ".tmp.npz", FILE)


_kept = None


def _file():
    """The area's kept departures, asked for when missing, a summer behind or short of the boxes."""
    global _kept
    if _kept is None:
        b, last, c = bounds(), last_summer(), 0.05       # (c: a cell's width; the grid's outer centres lie inside the box)

        def ok():
            if not os.path.exists(FILE):
                return False
            z = np.load(FILE)
            return "day" in z and z["year"].max() >= last and z["lon"].min() <= b[0] + c and z["lon"].max() >= b[2] - c \
                and z["lat"].min() <= b[1] + c and z["lat"].max() >= b[3] - c
        if not ok():
            netfetch.keep_old(FILE, lambda: _fetch(b, last), "PRISM summer air by year and day (ACIS)")
        with np.load(FILE) as z:
            _kept = {k: z[k] for k in z.files}
    return _kept


def summer():
    """{year: C the July-August air of the map lay above its 1991-2020 normal}."""
    z = _file()
    return {int(y): float(np.nanmean(a)) for y, a in zip(z["year"], z["dep"].astype(float))}


def days(dates):
    """C the air of each date and the RUN - 1 days before it lay above the July-August normal; NaN where not known."""
    z = _file()
    s = pd.Series(z["day_dep"].astype(float), index=pd.to_datetime(z["day"].astype(str), format="%Y%m%d"))
    run = pd.concat([s.shift(k, freq="D") for k in range(RUN)], axis=1).reindex(s.index)
    run = run.mean(axis=1).where(run.notna().sum(axis=1) >= RUN - 1)
    return pd.to_datetime(pd.Series(np.asarray(dates))).dt.normalize().map(run).to_numpy(float)


MONTHLY = "ftp://prism.oregonstate.edu/normals/us/4km/tmean/monthly/prism_tmean_us_25m_2020{:02d}_avg_30y.zip"
HALF_MID = np.array([k // 2 + (0.27 if k % 2 == 0 else 0.74) for k in range(24)])     # the half-months' middles, in months


def months(lat, lon):
    """C, points x 12: each month's normal air."""
    import rasterio
    d, out = f"{NATIONAL}/prism_tmean_4km", []
    os.makedirs(d, exist_ok=True)
    pts = list(zip(np.asarray(lon, float), np.asarray(lat, float)))
    for mo in range(1, 13):
        u = MONTHLY.format(mo)
        z = f"{d}/{os.path.basename(u)}"
        if not os.path.exists(z):
            netfetch.urlretrieve(u, z + ".part")
            os.replace(z + ".part", z)
        with rasterio.open(f"/vsizip/{z}/{os.path.basename(u)[:-4]}.tif") as src:
            v = np.array([x[0] for x in src.sample(pts)], float)
        out.append(np.where(v < -60, np.nan, v))
    return np.array(out).reshape(12, len(pts)).T


def normals(lat, lon):
    """C, points x 24: each half-month's normal air, read between the monthly normals set at the months' middles."""
    a = months(lat, lon)
    a = np.c_[a[:, -1:], a, a[:, :1]]
    return np.array([np.interp(HALF_MID, np.arange(-1, 13) + 0.5, r) for r in a]).reshape(len(a), 24)


def recent():
    """C the July-August air of the last RECENT summers lay above the 1991-2020 normal, on average."""
    s = summer()
    return float(np.mean([s[y] for y in recent_years() if y in s]))
