"""watertemp.py's SUMMERS switch (2026-12-29) and what it reads, on made-up tables, no network:
  - summerair: the yearly and daily answers of ACIS, five points on land, the departures, the last ten summers;
  - tempsites: a site's summers as text and back; loggers and readings added from one table; EcoSHEDS's providers and their licences;
  - the switch's values: the card on today's summers with the 74 F mark on 1991-2020; readings by hand too few or too old,
    or with a logger on the same river nearby, mark nothing down; why a card of 74 F or more carries no mark;
  - watertemp: a reading put on a normal summer, a map's slope, the wetness index kept a map, a part taken only where
    hidden sites gain, the level, the shift to today's summers, a thermometer's own reach; and with the switch off none
    of it is used, and a fit file of the other setting is refused;
  - troutcal: the calendar's water with the half-months' own air: taken where hidden sites gain, map_calendar.js works out
    the same half-month (JavaScriptCore), and a table without it gives what it gave."""
import io, json, os, re, subprocess, sys, tempfile, zipfile
import numpy as np, pandas as pd
here = os.path.dirname(os.path.abspath(__file__))
SCR = os.path.join(here, "..", "scripts")
sys.path.insert(0, SCR)
os.environ.update(AREA="ne_ct", WATER_SUMMERS="normal", WATER_REGIONAL="off", BUILD_STAMP="off", NET_FAIL="1")
import geopandas as gpd
from shapely.geometry import LineString
import netfetch, summerair, tempsites, troutcal as tc, watertemp as wt
TMP = tempfile.TemporaryDirectory()
T = TMP.name
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc"


def fails(f, kind=Exception):
    try:
        f()
    except kind:
        return True
    return False


# ---- summerair
yrs = list(range(1950, 2027))
grid = lambda y: [[60 + (y - 2005.5) * 0.18, -999], [62 + (y - 2005.5) * 0.18, 64 + (y - 2005.5) * 0.18]]     # F, one cell sea
js = dict(data=[[f"{y}-08", grid(y)] for y in yrs], meta=dict(lon=[[-72.5, -72.0], [-72.5, -72.0]], lat=[[41.5, 41.5], [42.0, 42.0]]))
lon, lat, y, a = summerair.parse(js, 2026)
assert list(lon) == [-72.5, -72.0] and list(lat) == [41.5, 42.0] and np.isnan(a[:, 0, 1]).all()
assert abs(a[list(y).index(2026), 0, 0] - 2.05) < 0.01                                                 # 20.5 years x 0.1 C
assert fails(lambda: summerair.parse(js, 2027), netfetch.FetchError) and fails(lambda: summerair.parse(dict(error="x"), 2026), netfetch.FetchError)
pts = summerair.points((-72.6, 41.4, -71.9, 42.1), lon, lat, a)
assert (-72.0, 41.5) not in pts and len(pts) == len(set(pts)) <= 5                                      # never the sea's cell
d = pd.date_range("1981-06-01", "2026-08-31")
d = d[(d.month >= 6) & (d.month <= 8)]
s = summerair.parse_days(dict(data=[[t.strftime("%Y-%m-%d"), 70.0 + (9.0 if t == pd.Timestamp("2010-07-10") else 0)] for t in d]), 2026)
assert abs(s[pd.Timestamp("2010-07-10")] - 5) < 0.02 and fails(lambda: summerair.parse_days(dict(data=[["2010-07-01", 70]]), 2026), netfetch.FetchError)
summerair._kept = dict(lon=lon, lat=lat, year=y, dep=a, day=d.strftime("%Y%m%d").astype("int32").to_numpy(), day_dep=s.to_numpy("float32"))
assert abs(summerair.summer()[2026] - 2.05) < 0.01 and len(summerair.recent_years(2026)) == 10 and summerair.recent_years(2026)[0] == 2017
summerair.last_summer = lambda today=None: 2026
assert abs(summerair.recent() - 1.6) < 0.01
r = summerair.days(["2010-07-09", "2010-07-10", "2010-07-12", "2010-07-13", "1975-07-10"])
assert np.allclose(r[:4], [0, 5 / 3, 5 / 3, 0], atol=0.02) and np.isnan(r[4])

# ---- tempsites
sm = tempsites.summers(pd.Series(["a", "a", "a", "b"]), pd.Series(["2014-07-01", "2014-07-02", "2015-08-01", "2015-08-01"]), pd.Series([15.0, 16.0, 18.0, 20.0]))
assert tempsites.parse_summers(sm["a"]) == [(2014, 2, 15.5), (2015, 1, 18.0)] and tempsites.parse_summers(None) == []
import config
config.NATIONAL = T
os.makedirs(f"{T}/stream_temp_wtdb")
README = """Data by provider:
Code           Name                                   Stations  Daily values
-------------  -------------------------------------  --------  ------------
CTDEEP         CT Department of Energy and so on          1209        691592
VTFWD          VT Fish and Wildlife Department             441        212345

License:
The data from these providers is released under the Creative Commons
CC0 1.0 Universal Public Domain Dedication (https://creativecommons.org/publicdomain/zero/1.0/):
- VT Fish and Wildlife Department

License not specified:
- CT Department of Energy and so on
"""
with zipfile.ZipFile(f"{T}/stream_temp_wtdb/ecosheds-wtdb-staged-daily.zip", "w") as z:
    z.writestr("README.txt", README)
P = tempsites.wtdb_providers()
assert bool(P.cc0["VTFWD"]) and not bool(P.cc0["CTDEEP"]) and P["name"]["CTDEEP"].startswith("CT Department")

# sites added from one table: a logger's months, a reading; the licence; a table with a column or a kind it doesn't know
box_ = (-73.0, 41.0, -72.0, 42.0)
tempsites.MORE = f"{T}/more.csv.gz"
assert not len(tempsites.added(box_)) and not len(tempsites.added_readings(box_)) and tempsites.added_by() == {}      # no file
A_ = pd.DataFrame([("Mill Brook at A", 41.5, -72.5, 2021, 7, 68.0, 31, "logger", "A power company", "yes", "x", None, None),
                   ("Mill Brook at A", 41.5, -72.5, 2021, 8, 66.0, 31, "logger", "A power company", "yes", "x", None, None),
                   ("Mill Brook at A", 41.5, -72.5, 2022, 8, 64.4, 20, "logger", "A power company", "yes", "x", None, None),
                   ("Far", 45.5, -72.5, 2021, 7, 60.0, 31, "logger", "B", "no", "x", None, None),
                   ("Mill Brook at B", 41.6, -72.5, 2013, 7, 59.0, 1, "reading", "C", "no", "x", "2013-07-09", 14),
                   ("Mill Brook at B", 41.6, -72.5, 2013, 7, 59.0, 1, "reading", "C", "no", "x", "2013-07-09", 23)],
                  columns=["place", "lat", "lon", "year", "month", "mean_f", "days", "kind", "by", "show", "source", "date", "hour"])
A_.to_csv(f"{T}/{tempsites.ADDED}", index=False)
g_ = tempsites.added(box_)
assert len(g_) == 1 and g_.n[0] == 82 and tempsites.parse_summers(g_.yrs[0]) == [(2021, 62, 19.44), (2022, 20, 18.0)] and abs(g_.w[0] - (62 * 19.444 + 20 * 18) / 82) < 0.01
q_ = tempsites.added_readings(box_)
assert len(q_) == 1 and abs(q_.v.iloc[0] - 15) < 0.01 and q_.hour.iloc[0] == 14 and q_.date.iloc[0].year == 2013           # not the one at night
assert wt._by(pd.DataFrame(dict(source="added", name=["Mill Brook at A", "Far"]))) == ["A power company", None]
assert wt._by_hand(pd.DataFrame(dict(source=["added", "added_reading"]))).tolist() == [False, True]
A_.iloc[:3].assign(place="Mill Brook at C", by="D").to_csv(tempsites.MORE, index=False)                                # the repo's own table beside it
assert set(tempsites.added(box_).name) == {"Mill Brook at A", "Mill Brook at C"} and tempsites.added_by()["Mill Brook at C"] == "D"
os.remove(tempsites.MORE)
A_.assign(kind="graph").to_csv(f"{T}/{tempsites.ADDED}", index=False)
assert fails(lambda: tempsites.added(box_), ValueError)
A_.drop(columns="days").to_csv(f"{T}/{tempsites.ADDED}", index=False)
assert fails(lambda: tempsites.added(box_), ValueError)
os.remove(f"{T}/{tempsites.ADDED}")

# ---- watertemp: a reading on a normal summer's middle of the day, the slope
R = pd.DataFrame(dict(date=pd.to_datetime(["2010-07-10", "2010-07-20", "2010-07-20", "2010-07-20", "1970-07-20"]), hour=[12, 16, 16, np.nan, 12],
                      stat=[False, False, True, False, False]))
v = wt._above_normal(R).to_numpy()
assert np.allclose(v[:4], [0.5 * 5 / 3, 0.25 * 4, 0, 0], atol=0.02) and abs(v[4] - 0.75 * summerair.summer()[1970]) < 0.02
dep = summerair.summer()
text = " ".join(f"{q}:50:{15 + 1.2 * dep[q]:.3f}" for q in range(1996, 2026))
sl, n, m, own = wt.summer_slope([text] * 4)
assert (n, m) == (4, 120) and abs(own - 1.2) < 0.01 and abs(sl - (120 * 1.2 + 60 * 0.75) / 180) < 0.01
assert wt.summer_slope([]) [0] == 0.75 and wt.summer_slope(["2010:50:15 2011:50:16"])[1] == 0            # too few summers

# ---- the parts: taken where hidden sites gain. 240 creeks whose water follows size, and wet ground only on one map
rng = np.random.default_rng(3)
N = 240


def sites(wet_c, weather, tilt=False, sd=0.6):
    """few: sites read in single summers (weather: C each site's own days lay above the normal; tilt: more so the bigger the creek)."""
    la, wet = rng.uniform(0, 3, N), rng.normal(6.5, 0.7, N)
    true = 14 + 2 * la + wet_c * (wet - 6.5) + rng.normal(0, sd, N)
    t = pd.DataFrame(dict(wn=true, w=true + weather * (la - 1.5 if tilt else 1), n=30, name=[f"s{i}" for i in range(N)], lat=41.6 + 0.3 * rng.random(N), lon=-72.4 + 0.4 * rng.random(N),
                          source="usgs", air=20.0, elev=100.0, da_km2=10 ** la, lake=0.0, carb=0.0, sigma_w2=0.5, sigma_n2=0.5, area="ne_ct", in_lake=False,
                          comid=np.arange(N) + 1.0, wet=wet, yrs="2012:30:15", dam=False, dam_named=False, older=False), index=[f"k{i}" for i in range(N)])
    return t


wt.hidden_groups = lambda d_: (np.arange(len(d_)) % 40, np.arange(len(d_)) % 17)
hot = sites(0.0, 1.0, tilt=True)                           # the big rivers happened to be read on hot days
none = hot.iloc[:0]
parts, log = wt._choose(hot, hot, none)
took = lambda p_: {k for k, v_ in p_.items() if v_}
assert took(parts) == {"own_air"}, (parts, log)
flat = sites(1.5, 0.0)
parts, log = wt._choose(flat, flat, none)
assert took(parts) == {"wet"} and [r_[0] for r_ in log] == [k for k in wt.PARTS if k not in ("older", "bfi", "lava")]        # (no old records, no such columns)
spring = sites(0.0, 0.0)                                   # a third of the creeks come out of young lava, 5 C colder; one map without any
spring["lava"], spring["bfi"] = np.where(rng.random(N) < 0.33, 0.9, 0.0), rng.uniform(0.4, 0.8, N)
for c in ("w", "wn"):
    spring[c] -= 5 * spring.lava
parts, log = wt._choose(spring, spring, none)
assert took(parts) == {"lava"}, log
rec_ = wt._fit_sites(wt._with_parts(spring, parts))[0]
assert rec_["coef"]["lava"] < -4 and "wet" not in rec_["coef"]
rec_["summers"] = dict(lava_mid=0.0)
of_ = lambda g_: wt._estimate(rec_, np.full(3, 20.0), np.full(3, 100.0), np.full(3, 30.0), np.zeros(3), None, g_)
assert np.allclose(of_(pd.DataFrame(dict(lava=[0.0, 0.9, np.nan]))) - of_(None), [0, 0.9 * rec_["coef"]["lava"], 0], atol=0.01)      # not known: the map's middle
assert "lava" not in [r_[0] for r_ in wt._choose(flat.assign(lava=0.0), flat.assign(lava=0.0), none)[1]]
extra = sites(0.0, 0.0)                                    # 12 sites on creeks of one size, which can't show what size does,
la = np.log10(extra.da_km2)                                # and three far bigger ones, which only the new readings explain
few_ = pd.concat([extra[la.between(0.4, 0.8)].iloc[:12], extra[la > 2.7].iloc[:3]])
few_ = few_.assign(sigma_w2=0.5)
some = extra.copy()
parts, log = wt._choose(few_, some, none)
assert parts["more"] and not parts["own_air"], log
# the same readings from before 1995: read where they help, and not where they are far off
old_ = some[~some.index.isin(few_.index)].assign(older=True)
parts, log = wt._choose(few_, few_, old_)
assert parts["older"] and set(wt._read(few_, few_, old_, parts).index) == set(some.index), log
parts, log = wt._choose(flat, flat, sites(0.0, 0.0, sd=8.0).add_prefix("", axis=0).rename(index=lambda k: k + ":older").assign(older=True))
assert not parts["older"], log
# sites below dams: cold rivers that air and size can't know. Left out where the other creeks gain, never judged, and those whose
# source names the dam never read
dams = sites(0.0, 0.0, sd=0.5)
cold = np.argsort(-dams.da_km2.to_numpy())[:60:2]
for c in ("w", "wn"):
    dams.iloc[cold, dams.columns.get_loc(c)] -= 7.0
dams.iloc[cold, dams.columns.get_loc("dam")] = True
parts, log = wt._choose(dams, dams, none)
assert parts["dams_out"] and not wt._with_parts(dams, parts).index.isin(dams.index[cold]).any(), log
assert not wt._with_parts(dams.assign(dam_named=dams["dam"]), dict.fromkeys(wt.PARTS, False)).index.isin(dams.index[cold]).any()
# an older record speaks for its own summers, never for the 74 F mark; a newer record's old summers don't count
o_ = pd.DataFrame(dict(source="usgs_more", daily=None, yrs="1975:62:24.0 1976:62:25.0 1977:62:25.0", older=[True, False]))
assert [len(wt._summers_of(r_, True)) for r_ in o_.itertuples()] == [3, 0] and wt._may_mark(o_).tolist() == [False, True]

# sites in a lake: lake buoys filed as streams, on small drainages, read warm. Left out where creeks gain, never judged
import shapely
from config import CRS
buoys = sites(0.0, 0.0, sd=1.0)
small = np.argsort(buoys.da_km2.to_numpy())[:50]
for c in ("w", "wn"):
    buoys.iloc[small, buoys.columns.get_loc(c)] += 4.0
at_ = gpd.GeoSeries(gpd.points_from_xy(buoys.lon, buoys.lat), crs=4326).to_crs(CRS).values
wt._lakes = np.array([at_[i].buffer(40) for i in small], dtype=object)
inside = wt._in_lake(buoys)
assert set(np.flatnonzero(inside)) >= set(small) and inside.sum() < 70
wt._lakes = np.array([at_[small[0]].buffer(5)], dtype=object)
assert not wt._in_lake(buoys).any()                          # on the shore: a creek's mouth or outlet, kept
buoys["in_lake"] = inside
parts, log = wt._choose(buoys, buoys, none)
assert parts["lakes_out"] and not set(wt._with_parts(buoys, parts).index) & set(buoys.index[inside]), log

# the level, one fit file for both summers, the shift, the switch
wt._near_test = lambda *a_, **k_: {}
along, wt._along_river = wt._along_river, lambda d_: (np.arange(len(d_)) * -1.0, np.full(len(d_), np.nan))         # no two on one river
wt.FIT, wt.MEASURED, wt.CACHE = f"{T}/fit.json", f"{T}/measured.csv", T
warm = sites(0.0, 1.0)                                    # every site read in summers 1 C above the normal
warm["yrs"] = [f"2014:62:{q:.2f} 2015:62:{q:.2f} 2016:62:{q:.2f}" for q in warm.w]
wt._sites_on = lambda more: warm
wt._sites_older = lambda newer: newer.iloc[:0].assign(held=False)
wt.SLOPE = (0.8, 5, 50, 0.8)
rec, used, _ = wt._fit_on()
su = rec["summers"]
assert su["own_air"] and abs(su["read_air"] - 1.0) < 0.01 and su["offset"] == 0           # (1 C too warm everywhere: a gain of the first part)
wt._fit = None
at = lambda: float(wt.estimate(np.array([20.0]), np.array([100.0]), np.array([10.0]), np.array([0.0]))[0])
normal = at()
assert abs(normal - 16.0) < 0.3, normal                     # 14 + 2, not the 17 the readings say
wt.SUMMERS = "recent"
assert abs(at() - normal - 0.8 * summerair.recent()) < 0.01
wt.SUMMERS, wt.ON, wt._fit = "off", False, None
assert fails(wt.fit_record, SystemExit)                      # a fit of the other setting is not read
assert wt.recent_shift(rec) == 0.0
wt.SUMMERS, wt.ON, wt._fit = "normal", True, None
# without either part the fit stays on its readings' level, and today's summers add only what those lacked
wt._choose = lambda few, all_, old: (dict.fromkeys(wt.PARTS, False), [])
rec, used, _ = wt._fit_on()
assert abs(rec["summers"]["offset"] - 1.0) < 0.01
wt._fit = None
plain = at()
assert abs(plain - normal - 1.0) < 0.05
wt.SUMMERS = "recent"
assert abs(at() - plain - (0.8 * summerair.recent() - 1.0)) < 0.01
assert abs(wt.recent_shift(measured=True) - 0.8 * summerair.recent()) < 0.01        # a thermometer's reading is put on the normal
wt.SUMMERS, wt._fit = "normal", None

# ---- wetness: kept once a map, NaN where there is none
import sqlite3
wt.WET, wt.SHARED = f"{T}/wetness.csv", T
os.makedirs(f"{T}/flow")
with sqlite3.connect(f"{T}/flow/nhdplus_v2.gpkg") as g:
    g.execute("create table gpkg_contents (table_name text, data_type text)")
    g.execute("insert into gpkg_contents values ('lines', 'features')")
    g.execute("create table lines (comid integer)")
    g.executemany("insert into lines values (?)", [(1,), (2,), (3,)])
asked = []


class Answer:
    def json(self):
        return dict(items=[dict(comid=1, wetindexws=650.0), dict(comid=2, wetindexws=712.4), dict(comid=9, wetindexws=1.0)])


netfetch.fetch = lambda *a_, **k_: asked.append(k_["params"]["state"]) or Answer()
netfetch.keep_old = lambda path, get, what: get()
w = wt.wetness([2, 1, 3, None, 77])
assert np.allclose(w[:2], [7.124, 6.5]) and np.isnan(w[2:]).all() and asked == list(config.AREA_STATES)
wt.wetness([1])
assert len(asked) == len(config.AREA_STATES) and "9," not in open(wt.WET).read()       # not asked twice; only the map's flowlines

# ---- a thermometer's own reach
s = gpd.GeoDataFrame(dict(sid=[1, 2, 3]), geometry=[LineString([(-72.2, 41.8), (-72.19, 41.8)]), LineString([(-72.2, 41.8005), (-72.19, 41.8005)]),
                                                    LineString([(-72.1, 41.7), (-72.09, 41.7)])], crs=4326)
pd.DataFrame(dict(name=["a", "b", "far"], lat=[41.8004, 41.7001, 41.75], lon=[-72.195, -72.095, -72.15], da_km2=[10.0, 5.0, 5.0], c=[15.0, 17.0, 12.0],
                  rel=[0.9, 0.6, 0.9], n=[62, 1, 62], summers=[1, 1, 1], y0=2014, y1=2014, by=["USGS", "a state", "USGS"], logger=[True, False, True],
                  use=[True, False, True], mark=[True, False, True], logger_km=np.nan, logger_by=None, logger_miss=np.nan, logger_rel=np.nan)).to_csv(wt.MEASURED, index=False)
rec["summers"]["on_site"] = True
json.dump(rec, open(wt.FIT, "w"))
wt._fit = None
o = wt.measured_on(s, np.array([11.0, 200.0, 5.0]))      # the nearer line drains 200 km2: the 10 km2 thermometer is not on it
assert o.c[0] == 15.0 and o.use[0] is True and pd.isna(o.c[1]) and o.c[2] == 17.0 and o.use[2] is False
wt.SUMMERS = "recent"
assert abs(wt.measured_on(s, np.array([11.0, 200.0, 5.0])).c[0] - 15 - 0.8 * summerair.recent()) < 0.01
wt.SUMMERS = "normal"
# ... and readings by hand: a logger on the same river nearby speaks instead, not one past a lake, a dam or a large
# tributary; three summers or more, the latest since 2010, for the 74 F mark
from shapely.geometry import Point, box
at_km = lambda x: gpd.GeoSeries([Point(1.9e6 + 1000 * x, 2.3e6)], crs=CRS).to_crs(4326).iloc[0]      # km up one river of nine 5 km lines
flow = [LineString([(1.9e6 + 5000 * (i + 1), 2.3e6), (1.9e6 + 5000 * i, 2.3e6)]) for i in range(9)]    # each line runs down, to 0
os.remove(f"{T}/flow/nhdplus_v2.gpkg")
gpd.GeoDataFrame(dict(comid=np.arange(1, 10), hydroseq=np.arange(100, 109), dnhydroseq=np.arange(99, 108), lengthkm=5.0,
                      totdasqkm=[200.0, 195, 190, 185, 90, 85, 80, 75, 70], gnis_name="Long River"), geometry=flow, crs=CRS).to_file(f"{T}/flow/nhdplus_v2.gpkg")
pd.DataFrame(dict(comid=np.arange(1, 10), levelpathi=7.0)).to_csv(f"{T}/flow/nhdplus_v2_paths.csv", index=False)
os.makedirs(f"{T}/context", exist_ok=True)
# below a dam: on its line, or, its point lying loosely, on the river it is named for; not on that river's tributary, not where the
# river has doubled since
off_ = lambda x: gpd.GeoSeries([Point(1.9e6 + 1000 * x, 2.3e6 + 600)], crs=CRS).to_crs(4326).iloc[0]
keep_ = config.MAP_OUT, wt._dam_years
config.MAP_OUT, wt._dam_years = T, lambda: {"a": 1957, "b": 1920, "c": 1999}
gauge = pd.DataFrame(dict(comid=[2, 5, 7], da_km2=[195.0, 90.0, 80.0]))
for id_, name_, pt_, below, year_ in (("a", "LONG RIVER", off_(28.0), [False, True, False], 1957), ("b", "TR-LONG RIVER", off_(28.0), [False] * 3, None),
                                      ("b", None, off_(28.0), [False] * 3, None), ("b", "LONG RIVER-OS", off_(28.0), [False] * 3, None), ("c", None, at_km(43.0), [False, True, True], 1999), ("z", None, at_km(43.0), [False, True, True], None)):
    gpd.GeoDataFrame(dict(NIDID=[id_], RIVER_OR_STREAM=[name_]), geometry=[pt_], crs=4326).to_file(f"{T}/context/nid_dams.gpkg")
    got_, y_ = wt._dam_above(gauge)
    assert got_.tolist() == below and (np.isnan(y_).all() if year_ is None else set(y_[got_]) == {year_}), (id_, name_, got_, y_)
config.MAP_OUT, wt._dam_years = keep_
gpd.GeoDataFrame(dict(NIDID=["x"]), geometry=[at_km(32.0)], crs=4326).to_file(f"{T}/context/nid_dams.gpkg")
gpd.GeoDataFrame(dict(kind=["dam"], status=["removed"]), geometry=[at_km(5.0)], crs=4326).to_file(f"{T}/context/barriers.gpkg")
config.MAP_OUT, wt._net = T, None
mid = gpd.GeoSeries([at_km(42.5)], crs=4326).to_crs(CRS).iloc[0]
wt._lakes = np.array([mid.buffer(500)], dtype=object)                      # a lake at km 42.5, on the topmost line
places = [("wqp", 3.0, "2012:1:15 2014:1:15"), ("usgs", 6.0, "2015:62:15"),             # 3 km of open river (a dam taken out between)
          ("wqp", 12.0, "2001:1:26 2002:1:27"), ("wqp", 17.0, "2008:2:15 2012:1:15 2015:1:15"),     # 6 km; and one km below the forks at km 20
          ("usgs", 21.0, "2015:62:15"), ("wqp", 31.0, "2001:1:15 2003:1:15 2005:1:15"), ("usgs", 33.0, "2015:10:15"),       # a dam between; too few days
          ("wqp", 34.0, "2014:1:15 2015:1:15 2016:1:15")]
pt = [at_km(x) for _, x, _ in places]
D_ = pd.DataFrame(dict(source=[q[0] for q in places], yrs=[q[2] for q in places], lon=[q.x for q in pt], lat=[q.y for q in pt], comid=[int(q[1] // 5) + 1 for q in places]))
wt._along_river = along
stretch, km = wt._along_river(D_)
assert np.allclose(km, [q[1] for q in places], atol=0.02) and pd.factorize(stretch)[0].tolist() == [0, 0, 0, 0, 1, 1, 2, 2], stretch
row, far = wt._logger_near(D_, [True] * 8)
assert row.tolist() == [1] + [-1] * 7 and abs(far[0] - 3) < 0.05 and np.isnan(far[1:]).all(), (row, far)
long_ = D_.assign(yrs=[" ".join(f"{q}:1:15" for q in range(2010, 2015))] + list(D_.yrs[1:]))
assert (wt._logger_near(long_, [True] * 8)[0] == -1).all()                # five summers by hand speak for themselves
assert (wt._logger_near(D_, [False] * 8)[0] == -1).all()                # a logger whose record may not be shown: not on a stretch either
# ... and what the stretch then reads: the estimate, and all the fit misses at the logger
D_ = D_.assign(name=list("abcdefgh"), dam=False, wn=[15.0, 15, 26.5, 15, 15, 15, 15, 15], w=15.0, n=3, da_km2=100.0, air=20.0, elev=100.0, lake=0.0, carb=0.0, sigma_n2=1.0, source=D_.source)
by_, wt._by = wt._by, lambda d_: ["USGS"] * len(d_)
one = dict(ok=True, intercept=13.0, coef=dict(air=0.0), ranges=dict(air=[0, 40]), summers=dict(slope=0.8, recent_air=1.0, offset=0.3, on_site=True))
M_ = wt._own_sites(D_, pd.DataFrame(dict(wt=[0.2] * 8, sigma_w2=1.0, n=3)), one).set_index("name")
assert M_.use.tolist() == [False, True, True, True, True, True, True] and M_.logger_by["a"] == "USGS" and "g" not in M_.index       # (g: too few days)
top = 15 - 0.8 * summerair.summer()[2015] - 13
assert abs(M_.logger_miss["a"] - top) < 0.01 and pd.isna(M_.logger_rel["c"])
own_ = pd.DataFrame(dict(c=[20.0, 20.0, np.nan], rel=[0.5, 0.5, np.nan], use=[True, False, None], logger_miss=[np.nan, 2.0, np.nan], logger_rel=[np.nan, 0.9, np.nan]))
wt._fit = one
assert np.allclose(wt.own_pull(own_, np.array([14.0, 14, 14])), [3, 1.8, np.nan], equal_nan=True)
wt.SUMMERS = "recent_mark_normal"                          # the card's c is for today's summers; the mark's for the normal one
assert np.allclose(wt.own_pull(own_, np.array([14.0, 14, 14])), [3, 0.9 * 2.3, np.nan], equal_nan=True)
assert np.allclose(wt.own_pull(own_, np.array([14.0, 14, 14]), mark=True), [0.5 * (20 - 0.8 - 14), 1.8, np.nan], equal_nan=True)
wt.SUMMERS, wt._fit = "normal", None
assert wt._may_mark(D_).tolist() == [False, True, False, True, True, False, True, True]
wt._by = by_
who = pd.DataFrame(dict(source=["ecosheds", "ecosheds", "ecosheds", "norwest"], name=["CTDEEP logger 12", "VTFWD logger 3", "CTDEEP-12", "x"]))
assert wt._by(who) == [None, "VT Fish and Wildlife Department", "CT Department of Energy and so on", wt.BY["norwest"]]   # no licence: not shown

# ---- the switch's four values: which summers the card's figure and the 74 F mark stand for
want = dict(normal=(0, 0), recent=(1, 1), recent_mark_normal=(1, 0))
for k_, (fig, mark) in want.items():
    wt.SUMMERS = k_
    up_ = [wt.recent_shift(rec, measured=True, mark=q) / (0.8 * summerair.recent()) for q in (False, True)]
    assert np.allclose(up_, [fig, mark]) and (wt.todays(), wt.todays(mark=True)) == (bool(fig), bool(mark)), k_
assert fails(lambda: subprocess.run([sys.executable, "-c", "import watertemp"], cwd=SCR, check=True, capture_output=True,
                                    env={**os.environ, "WATER_SUMMERS": "warm"}), subprocess.CalledProcessError)

# the mark: on the normal summer; not by readings by hand too few or too old, neither on their stretch nor through the
# near-site correction; the card says why it carries none
import scoring
c74 = (74 - 32) / 1.8
base = np.array([c74 - 1.0, c74 - 0.2, c74 + 0.2, c74 - 1.0, c74 - 1.0, c74 - 1.0, c74 + 0.5, c74 + 0.5, c74 - 3.0, c74 - 1.0])      # the estimate, a normal summer
shift = 1.5
near_all = np.array([0, 0, 0, 0, 0, 1.5, 0, 0, 0, 1.5], float)                          # what all sites near by add ...
near_sure = np.array([0, 0, 0, 0, 0, 0.0, 0, 0, 0, 1.5], float)                         # ... and those that may mark
r_ = pd.DataFrame(dict(comid=np.arange(10), trout_survey=[np.nan] * 6 + [scoring.THIS_YEAR - 2, np.nan, np.nan, np.nan], trout_absent=np.nan))
own_ = pd.DataFrame(dict(c=[np.nan] * 3 + [c74 + 1, c74 + 1] + [np.nan] * 5, rel=1.0, use=[None] * 3 + [True, True] + [None] * 5,
                         mark=[None] * 3 + [True, False] + [None] * 5, logger_miss=np.nan, logger_rel=np.nan))
keep_, brook_ = (wt.estimate, wt.near_correction, scoring.brook_water), np.arange(10) == 7
wt.estimate = lambda *a_, mark=False: base + (shift if wt.todays(mark) else 0)
wt.near_correction = lambda c_, km2=None, sure=False: (near_sure if sure else near_all)[np.asarray(c_)]
wt.recent_shift = lambda rec=None, measured=False, mark=False: shift if wt.todays(mark) else 0.0
scoring.brook_water = lambda s_: brook_
none = pd.Series("", index=r_.index)


def score_at(mode):
    wt.SUMMERS = mode
    o_ = own_.assign(c=own_.c + wt.recent_shift(measured=True))
    here = o_.use.eq(True).to_numpy()
    fig = wt.estimate() + np.where(here, o_.c - wt.estimate(), near_all)
    m_, hand_ = scoring.mark_water(r_, (None, None, np.ones(10)), o_, np.where(here, o_.c - wt.estimate(), near_all))
    t_ = r_.assign(water_aug=np.round(fig, 1), water_mark=np.round(m_, 2))
    f_ = scoring.warm_factor(r_, m_, none)
    return f_ < 1, scoring.no_mark(t_, f_, hand_, none, brook_).tolist(), fig


hit, why, fig_n = score_at("normal")
assert np.flatnonzero(hit).tolist() == [2, 3, 9], hit
assert why[:4] == [None, "it is just under 74 °F", None, None] and "by hand" in why[4] and "by hand" in why[5], why
assert "survey found trout here in" in why[6] and "brook trout" in why[7] and why[8:] == [None, None]
hit, _, fig_r = score_at("recent")
assert np.flatnonzero(hit).tolist() == [0, 1, 2, 3, 4, 5, 9] and np.allclose(fig_r - fig_n, shift)     # (the estimate alone says so)
hit, why, fig = score_at("recent_mark_normal")                                    # today's figure, the normal summer's mark
assert np.flatnonzero(hit).tolist() == [2, 3, 9] and np.allclose(fig, fig_r)
assert why[0] == "in an average summer of 1991–2020 it is about 72 °F" and why[1].endswith("it is just under 74 °F") and why[2] is None, why
assert "by hand" in why[4] and "by hand" in why[5] and why[8] is None
wt.estimate, wt.near_correction, scoring.brook_water = keep_
wt.SUMMERS = "normal"

# ---- the calendar's water: sites whose spring comes later with height
n = 90
el, g_lon, g_lat = rng.uniform(0, 2000, n), -120 + rng.random(n), 39 + rng.random(n)
base = np.array([2, 2, 3, 4, 5, 7, 9, 11, 13, 15, 17, 18, 19, 19, 19, 18, 16, 14, 12, 9, 7, 5, 3, 2], float)
season = np.clip(np.sin((np.arange(24) - 4) / 24 * 2 * np.pi), 0, None)
air = base[None, :] - 4 * season[None, :] * (el[:, None] - 1000) / 1000
S_ = 15 + rng.normal(0, 1, n)
Pm = base[None, :] + (S_[:, None] - 15) * 0.6 - 2.5 * season[None, :] * (el[:, None] - 1000) / 1000 + rng.normal(0, 0.3, (n, 24))
tc.site_seasons = lambda res, st, lg: (pd.DataFrame(Pm, index=[f"p{i}" for i in range(n)]), pd.Series(S_, index=[f"p{i}" for i in range(n)]),
                                       pd.DataFrame(dict(lat=g_lat, lon=g_lon), index=[f"p{i}" for i in range(n)]))
ws = tc.water_season_on(None, None, None, lambda a_, b_: air, lambda a_, b_: el, lambda a_, b_: (np.arange(len(a_)) % 9, np.arange(len(a_)) % 7))
assert "air" in ws and len(ws["air"]["c"]) == 24 and ws["test_f"][-1][0] == "air" and ws["test_f"][-1][-1]
assert abs(ws["air"]["c"][10][0] + 2.5 * season[10]) < 0.4 and abs(tc.air_part(ws, 2000.0, -119.5, 39.5, 10) + 2.5 * season[10]) < 0.5
assert tc.air_part({k: v_ for k, v_ in ws.items() if k != "air"}, 2000.0, -119.5, 39.5, 10) == 0.0
same = tc.water_season_on(None, None, None, lambda a_, b_: np.zeros((n, 24)) + base, lambda a_, b_: el, lambda a_, b_: (np.arange(len(a_)) % 9, np.arange(len(a_)) % 7))
assert "air" not in same                                    # one air for all: nothing to gain, not taken

# the page's sum is Python's, with and without the air part
gauges = [[1.0, 39.5, -119.5, [1.0] * 24, "g", None]]
cur = dict(rel=[None] * 24)
js_src = open(f"{SCR}/map_calendar.js", encoding="utf-8").read()
fn = lambda name: re.search(rf"  (?:const {name} = |function {name}\()[\s\S]*?\n(?=  (?://|const|function|let))", js_src).group(0)
code = fn("airPart") + fn("hatchShift")
for w_ in (ws, {k: v_ for k, v_ in ws.items() if k != "air"}):
    tab = dict(hshift=list(tc.HSHIFT) if hasattr(tc, "HSHIFT") else [0.5, 3])
    want = [[tc.air_part(w_, 1700.0, -119.3, 39.2, h), tc.hatch_shift(w_, 13.0, h, tab, tc.air_part(w_, 1700.0, -119.3, 39.2, h))] for h in range(24)]
    with open(f"{T}/a.js", "w") as f:
        f.write(code + f"\nconst W = {json.dumps(w_)}, T = {json.dumps(tab)}, o = [];\n"
                "for (let h = 0; h < 24; h++) { const a = airPart(W, 1700.0, -119.3, 39.2, h); o.push([a, hatchShift(T, W, 13.0, h, a)]); }\nprint(JSON.stringify(o));")
    if os.path.exists(JSC):
        got = json.loads(subprocess.run([JSC, f"{T}/a.js"], capture_output=True, text=True, check=True).stdout)
        assert np.allclose(got, want, atol=1e-9)
print("test_water_summers: ok")
