"""watertemp.py's SUMMERS switch (2026-12-29) and what it reads, on made-up tables, no network:
  - summerair: the yearly and daily answers of ACIS, five points on land, the departures, the last ten summers;
  - tempsites: a site's summers as text and back; EcoSHEDS's providers and their licences;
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
os.environ.update(AREA="ne_ct", WATER_SUMMERS="normal", BUILD_STAMP="off", NET_FAIL="1")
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
                          comid=np.arange(N) + 1.0, wet=wet, yrs="2012:30:15"), index=[f"k{i}" for i in range(N)])
    return t


wt.hidden_groups = lambda d_: (np.arange(len(d_)) % 40, np.arange(len(d_)) % 17)
hot = sites(0.0, 1.0, tilt=True)                           # the big rivers happened to be read on hot days
parts, log = wt._choose(hot, hot)
took = lambda p_: {k for k, v_ in p_.items() if v_}
assert took(parts) == {"own_air"}, (parts, log)
flat = sites(1.5, 0.0)
parts, log = wt._choose(flat, flat)
assert took(parts) == {"wet"} and [r_[0] for r_ in log] == list(wt.PARTS)
extra = sites(0.0, 0.0)                                    # 12 sites on creeks of one size, which can't show what size does,
la = np.log10(extra.da_km2)                                # and three far bigger ones, which only the new readings explain
few_ = pd.concat([extra[la.between(0.4, 0.8)].iloc[:12], extra[la > 2.7].iloc[:3]])
few_ = few_.assign(sigma_w2=0.5)
some = extra.copy()
parts, log = wt._choose(few_, some)
assert parts["more"] and not parts["own_air"], log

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
parts, log = wt._choose(buoys, buoys)
assert parts["lakes_out"] and not set(wt._with_parts(buoys, parts).index) & set(buoys.index[inside]), log

# the level, one fit file for both summers, the shift, the switch
wt._near_test = lambda *a_, **k_: {}
wt.FIT, wt.MEASURED, wt.CACHE = f"{T}/fit.json", f"{T}/measured.csv", T
warm = sites(0.0, 1.0)                                    # every site read in summers 1 C above the normal
warm["yrs"] = [f"2014:62:{q:.2f} 2015:62:{q:.2f} 2016:62:{q:.2f}" for q in warm.w]
wt._sites_on = lambda more: warm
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
wt._choose = lambda few, all_: (dict.fromkeys(wt.PARTS, False), [])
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
                  use=[True, False, True])).to_csv(wt.MEASURED, index=False)
rec["summers"]["on_site"] = True
json.dump(rec, open(wt.FIT, "w"))
wt._fit = None
o = wt.measured_on(s, np.array([11.0, 200.0, 5.0]))      # the nearer line drains 200 km2: the 10 km2 thermometer is not on it
assert o.c[0] == 15.0 and o.use[0] is True and pd.isna(o.c[1]) and o.c[2] == 17.0 and o.use[2] is False
wt.SUMMERS = "recent"
assert abs(wt.measured_on(s, np.array([11.0, 200.0, 5.0])).c[0] - 15 - 0.8 * summerair.recent()) < 0.01
wt.SUMMERS = "normal"
who = pd.DataFrame(dict(source=["ecosheds", "ecosheds", "ecosheds", "norwest"], name=["CTDEEP logger 12", "VTFWD logger 3", "CTDEEP-12", "x"]))
assert wt._by(who) == [None, "VT Fish and Wildlife Department", "CT Department of Energy and so on", wt.BY["norwest"]]   # no licence: not shown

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
