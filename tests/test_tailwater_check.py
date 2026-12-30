"""Is the water below a dam cold? Only where a record says so (tailwaters.temper). Made-up rivers below made-up dams, no network:
  - a thermometer below the dam wins, cold or warm, over a deep reservoir and a shallow one alike; one reading by hand of one summer is no record
  - with none, a deep reservoir that holds its water long is cold; one that is shallow, or fills in days, or whose storage nobody
    states is not, but for the state's own class for the river below it
  - the water warms on its way down, sooner on a small river, by a creek that joins it and across a lake; the tailwater ends at 68 F and what follows
    keeps the water's own temperature while that is under the estimate
  - every reach the release feeds keeps its year-round flow, cold or not; the dam's water ends where another river doubles it
  - the score: a cold tailwater in full and no warm-water mark; below it by the water's temperature; the words on the card
AREA is ne_ct; reads the area's config only."""
import json, os, sys, tempfile
SCR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
sys.path.insert(0, SCR)
os.environ.update(AREA="ne_ct", WATER_SUMMERS="off", WATER_REGIONAL="off", WATER_MEASURED="on", BUILD_STAMP="off", NET_FAIL="1")
import types
import geopandas as gpd, numpy as np, pandas as pd
from shapely.geometry import LineString, Point, box
import tailwaters as T
nan, F, C = np.nan, lambda c: c * 9 / 5 + 32, lambda f: (f - 32) * 5 / 9
CRS, N, X0, Y0 = 26918, 12, 700000, 4600000

# ---- one river of 12 reaches of 2 km below a lake of 200 ha (494 acres), and a creek that starts at its last trout reach's end
line = lambda k: LineString([(X0 + 2000 * k, Y0), (X0 + 2000 * (k + 1), Y0)])
river = gpd.GeoDataFrame(dict(sid=[f"r{k}" for k in range(N)], name="Dam River", len_m=2000.0, area_km2=100.0 + np.arange(N), area_full_km2=100.0 + np.arange(N), in_lake=0, trout_water="Trout water: Dam River", trout_water_own=True),
                         geometry=[line(k) for k in range(N)], crs=CRS)
lakes = gpd.GeoDataFrame(dict(name=["Big Lake"], elev_m=[200.0]), geometry=[box(X0 - 2050, Y0 - 500, X0 - 50, Y0 + 500)], crs=CRS)
dams = lambda acft, ft=200: gpd.GeoDataFrame(dict(NAME=["Big Dam"], NID_HEIGHT=[ft], NORMAL_STORAGE=[acft], NUMBER_OF_LOCKS=[nan]), geometry=[Point(X0 - 100, Y0)], crs=CRS)
at = lambda k: gpd.GeoSeries([Point(X0 + 2000 * k + 1000, Y0 + 20)], crs=CRS).to_crs(4326).iloc[0]


def site(k, f, logger=True, summers=3, n=186, km2=None, water="Dam River"):
    return dict(name="t", lat=at(k).y, lon=at(k).x, da_km2=km2 or 100.0 + k, water=water, c=C(f), read=C(f), n=n, summers=summers, y0=2010, y1=2010 + summers - 1, by="USGS", logger=logger)


def run(acft, *sites, s=river, est=75.0, flow=4.0, lk=lakes, ev=None):
    found = T.rivers(s, np.ones(len(s), bool) if ev is None else ev, lk, dams(acft), CRS)
    out, table = T.temper(s, found, np.full(len(s), C(est)), np.full(len(s), float(flow)), lk, pd.DataFrame(sites) if sites else None, CRS)
    return out, table, T.find(s, None, None, None, CRS, found)[0]


DEEP, SHALLOW = 494 * 60, 494 * 13          # acre-feet: 60 and 13 ft deep
o, t, fed = run(DEEP)
assert t.proof.tolist() == ["deep"] and o.cold.iloc[0] and "no thermometer" in o.why.iloc[0] and "60 ft" in o.why.iloc[0], (t, o)
f = F(o.c.to_numpy())
assert (np.diff(f) > 0).all() and 52 < f[0] < 60 and f[-1] < 75, f                            # (it warms all the way, never past the estimate)
assert (o.cold == (f <= 68)).all() and o.cold.any() and not o.cold.all() and len(fed) == N      # ... and is cold to 68 F; all of it is fed by the dam
small, big = run(DEEP, flow=2.0)[0], run(DEEP, flow=12.0)[0]
assert small.cold.sum() < o.cold.sum() < big.cold.sum()
for a in (SHALLOW, nan, 0):
    o, t, fed = run(a)
    assert t.proof.tolist() == [""] and not o.cold.any() and o.c.isna().all() and o.why.isna().all() and len(fed) == N, a
o, t, fed = run(DEEP, flow=60.0)                                       # (the river fills it in 7 days)
assert t.held_days.iloc[0] < 10 and t.proof.tolist() == [""] and not o.cold.any()
# the state's own class, on the river itself; not where the river only touches a side creek's
s = river.assign(trout_water="Wild trout stream, class II (VA DWR): Dam River")
assert run(nan, s=s)[1].proof.tolist() == ["class"] and run(nan, s=s)[0].cold.iloc[0]
assert not run(nan, s=s.assign(trout_water_own=False))[0].cold.any()

# ---- thermometers
o, t, _ = run(DEEP, site(1, 77.0))                                     # Raystown Lake: deep, and warm below
assert t.proof.tolist() == ["thermometer"] and not o.cold.any() and (F(o.c) > 72).all() and abs(F(o.c.iloc[1]) - 77) < 1.5 and o.sd.iloc[1] < o.sd.iloc[11], (t, F(o.c))
o, t, _ = run(SHALLOW, site(0, 55.0), site(8, 66.0))                   # a shallow one, and cold
assert o.cold.iloc[:9].all() and abs(F(o.c.iloc[0]) - 55) < 2.5 and abs(F(o.c.iloc[8]) - 66) < 2.5 and o.why.iloc[0] == "a thermometer 0.6 mi below the dam: 55 °F, USGS, 2010–2012", (F(o.c), o.why.iloc[0])
o, t, _ = run(SHALLOW, site(1, 72.0, False, 6, 7))                     # Kettle Creek: seven readings by hand in six summers
assert t.proof.tolist() == ["thermometer"] and not o.cold.any()
o, t, _ = run(SHALLOW, site(1, 55.0, False, 1, 1))                     # one reading on one day
assert t.proof.tolist() == [""] and not o.cold.any()
assert run(SHALLOW, site(1, 55.0, km2=20.0))[1].proof.tolist() == [""] == run(SHALLOW, site(1, 55.0, water="Side Creek"))[1].proof.tolist()      # another creek's
o, t, _ = run(DEEP, site(0, 55.0), site(9, 73.0))                      # it has warmed by mile 11
assert o.cold.iloc[0] and not o.cold.iloc[9] and o.c.notna().iloc[9] and 71 < F(o.c.iloc[9]) < 74 and 0 < t.cold_mi.iloc[0] < t.fed_mi.iloc[0], F(o.c)

assert [T._plain(x) for x in ("VIRGINIA DEPARTMENT OF ENVIRONMENTAL QUALITY", "NCDENR-DWQ", "USGS")] == ["Virginia Department of Environmental Quality", "NCDENR-DWQ", "USGS"]

# ---- what warms it
e, one = np.full(4, 25.0), np.ones(4)
c = lambda flow, area=one * 50, surface=one * 3e4: T.carry(e, area, one * flow, surface, 10.0, 1.0)[0]
assert (c(2.0) > c(20.0)).all() and c(20.0, area=np.array([50, 80, 80, 80.0]))[1] > c(20.0)[1] and c(20.0, surface=np.array([3e4, 2e6, 3e4, 3e4]))[1] > c(20.0)[1] + 1
assert abs(T.carry(e, one * 50, one * 1e9, one, 10.0, 1.0)[0] - 10).max() < 1e-3                  # (a river without end stays as it was)

# ---- the dam's water goes on past the last trout record, but not past the river that doubles it; a braid that comes back is its water
ev = np.arange(N) < 5
o = run(DEEP, ev=ev)[0]
assert o.c.notna().all()
joined = river.assign(area_full_km2=np.where(np.arange(N) < 5, 100.0, 900.0))
o, _, fed = run(DEEP, s=joined, ev=ev)
assert o.c.notna().tolist() == [True] * 5 + [False] * 7 and "r5" in fed                    # (it still keeps the next ones flowing)
arm = gpd.GeoDataFrame(dict(sid=["b0", "b1"], name=None, len_m=2100.0, area_km2=1.0, area_full_km2=1.0, in_lake=0, trout_water=None, trout_water_own=False),
                       geometry=[LineString([(X0 + 4000, Y0), (X0 + 5000, Y0 + 300), (X0 + 6000, Y0 + 300)]), LineString([(X0 + 6000, Y0 + 300), (X0 + 7000, Y0 + 300), (X0 + 8000, Y0)])], crs=CRS)
two = pd.concat([river, arm], ignore_index=True)
o, t, fed = run(DEEP, s=two, ev=np.r_[ev, False, False])
assert {"b0", "b1", "r0", "r4"} <= set(fed) and o.cold.iloc[N] and abs(o.c.iloc[N] - o.c.iloc[2]) < 1.5, sorted(fed)

# ---- the score
import scoring, watertemp as wt
from units import degf, mi
import measuredwords
tmp = tempfile.TemporaryDirectory()
wt.LOGGERS, wt.RIVERS, wt.FIT, wt.NEAR = (f"{tmp.name}/{x}" for x in ("loggers.csv", "rivers.csv", "fit.json", "near.csv"))
json.dump(dict(ok=True, terms=["air"], intercept=0.0, coef={"air": 1.0}, ranges={"air": [0, 40]}, rmse_loo=1.7), open(wt.FIT, "w"))
g = river.assign(flow="intermittent", elev_m=100.0, gradient_pct=2.0, shade_pct=20.0, canopy_pct=20, northness=0.0, approach_med_min=30.0, bike_med_min=0, trout_found=nan, trout_stocked=nan,
                 trout_absent=nan, trout_survey=nan, brook_found=nan, air_aug=C(75.0), below_dam="", burn_year=nan, trout_water=None)


def score(acft, *sites):
    found = T.rivers(g, np.ones(N, bool), lakes, dams(acft), CRS)
    def tail(s, keep=None):
        keep.extend([found, lakes])
        return s.sid.map(T.find(s, None, None, None, CRS, found)[0]).fillna("")
    scoring.find_tailwaters = tail
    pd.DataFrame(sites or [site(0, 60.0)]).iloc[:len(sites)].to_csv(wt.RIVERS, index=False)
    return scoring.score(g.assign(stream_km2=g.area_full_km2, trout_class=None))      # (the two as 11_context.py writes them)


warm, cold = score(SHALLOW), score(DEEP, site(0, 55.0), site(9, 71.5))
assert warm.tailwater.isna().all() and (warm.warm_factor == scoring.WARM_FACTOR).all() and (warm.below_res == "Big Lake").all() and warm.tail_c.isna().all() and warm.tail_why.isna().all()
assert (warm.water_term == 1).all() and (cold.water_term == 1).all()               # the dam keeps both flowing (its own class: intermittent)
assert cold.tailwater.iloc[0] == "Big Lake" and cold.warm_factor.iloc[0] == 1 and cold.t_cool.iloc[0] == 1 and cold.fish_score.iloc[0] > warm.fish_score.iloc[0] + 20
k = 9
assert cold.tailwater.isna().iloc[k] and cold.warm_factor.iloc[k] == 1 and 70 < F(cold.water_aug.iloc[k]) < 73 and 0 < cold.t_cool.iloc[k] < 1
hot = score(DEEP, site(1, 78.0), site(9, 74.4))              # (a thermometer's word that it is warmer than the estimate, 75: the mark where that is sure)
assert hot.tailwater.isna().all() and hot.warm_factor.iloc[1] == scoring.WARM_FACTOR and hot.warm_factor.iloc[k] == 1 and F(hot.water_aug.iloc[1]) > 76.5, hot[["water_aug", "warm_factor"]]
assert "by the thermometers there; a thermometer" in measuredwords.temperature_words(next(hot.iloc[[1]].itertuples()), "", degf, mi)
assert cold.water_aug.iloc[0] == warm.water_aug.iloc[0]        # (a cold tailwater's estimate stays what the creek would be without the dam: the calendar reads it)
r = next(cold.iloc[[k]].itertuples())
w = measuredwords.temperature_words(r, "estimated from elevation", degf, mi)
assert w.startswith("below Big Lake, whose dam releases cold water; it warms on its way down; a thermometer 11.8 mi below the dam: 72 °F, USGS"), w
assert measuredwords.temperature_words(next(warm.iloc[[k]].itertuples()), "estimated from elevation", degf, mi) == "estimated from elevation"
tmp.cleanup()
