"""The water temperature is tested where a card reads it: at the drawn stretch, through the score's own function. Made-up map, no network:
  - own_line: a creek NHDPlus doesn't have takes nothing from the river's flowline it was given; one that fits keeps it
  - watertemp.stretches_of (what the hidden rivers are tested on) and scoring.water_inputs -> watertemp.regional (what a card
    shows) hand the model of all maps the same figures, column for column. Were they to part again, this fails
  - _as_drawn: the map's own fit is tested on the same figures; the hidden places' guess is read there (hidden(at=))
  - regionaltemp.learn: a map whose places fit but whose stretches are read wrong takes nothing of the model; a table without the
    stretches is refused; hold_at at the places themselves is hold
AREA is ne_ct; reads the area's config only."""
import json, os, sys, tempfile
SCR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
sys.path.insert(0, SCR)
os.environ.update(AREA="ne_ct", WATER_SUMMERS="recent_mark_normal", WATER_REGIONAL="on", BUILD_STAMP="off", NET_FAIL="1")
import geopandas as gpd, numpy as np, pandas as pd
from shapely.geometry import LineString
import regionaltemp as rt, scoring, watertemp as wt
from config import CRS
nan, r = np.nan, np.random.default_rng(3)
tmp = tempfile.TemporaryDirectory()
os.makedirs(f"{tmp.name}/flow")
wt.SHARED = tmp.name
line = lambda x, y: LineString([(300000 + x, 4600000 + y), (301000 + x, 4600000 + y)])
gpd.GeoDataFrame(dict(comid=[1, 2, 3], totdasqkm=[250.0, 3.0, 20.0], geometry=[line(0, 0), line(0, 2000), line(0, 4000)]), crs=CRS).to_file(f"{tmp.name}/flow/nhdplus_v2.gpkg")

# ---- own_line: the river; its small neighbour with the river's line; a creek with its own; 1.9 and 2.1 times off; no line
got = wt.own_line([1, 1, 2, 3, 3, nan, 99], [251.0, 0.8, 3.3, 10.6, 9.4, 5.0, 5.0])
assert np.array_equal(np.isnan(got), [False, True, False, False, True, True, False]), got       # (99: no flowline of this map's file: left as it is)

# ---- a map of four stretches; what is read of a flowline is its number, so that it can't be mistaken
s = gpd.GeoDataFrame(dict(sid=["a:s0", "a:s1", "a:s2", "a:s3"], name=["River", None, "Mill Creek", "Dry Run"], comid=[1, 1, 2, nan], area_km2=[250.0, 0.8, 3.1, 0.7],
                          area_full_km2=[250.0, 0.8, 3.1, 0.7], area_edge_km2=0.0, below_dam=None, lake_share=0.0, in_lake=False, elev_m=[100.0, 150.0, 200.0, 250.0], air_aug=[21.0, 20.5, 20.0, 19.5],
                          gradient_pct=[0.2, 3.0, 2.0, 4.0], canopy_pct=[20.0, 80.0, 70.0, 90.0], carb_ws=[0.1, 0.0, 0.5, 0.0], carb_in=[0.1, 0.0, 0.5, 0.0]),
                     geometry=[line(0, 0), line(0, 300), line(0, 2000), line(0, 6000)], crs=CRS)
wt.lake_parts = lambda q: (np.array([0.0, 0.0, 0.3, 0.0])[:len(q)],) * 3
wt.lava_of = lambda sids: np.zeros(len(list(sids)))
number = lambda c: pd.to_numeric(pd.Series(np.asarray(c)), errors="coerce").to_numpy(float)
wt.wetness, wt.baseflow, wt._paths, wt._dam_above = (lambda c: number(c) * 10), (lambda c: number(c) / 10), (lambda c: number(c) * 100), lambda q: (np.asarray(q.comid) == 1, None)
wt._fit, wt.regional_share = dict(ok=True, terms=["air"], intercept=0.0, coef={"air": 1.0}, ranges={"air": [0, 40]}, summers=dict(slope=0.8, recent_air=1.0, offset=0.0)), lambda: 1.0
seen = []


def estimate(q, area, X=None):
    seen.append(q.reset_index(drop=True))
    return pd.DataFrame(dict(est=np.full(len(q), 18.0), mark=18.0, width=2.0, share=1.0))


rt.model, rt.estimate, real = (lambda: dict(record=dict(stamp="a1"))), estimate, (rt.model, rt.estimate)
wt.REGIONAL_KEPT = f"{tmp.name}/kept.csv"
wt.regional(*scoring.water_inputs(s))
card, test = seen[0], wt._watershed(wt.stretches_of(s))
cols = ["air", "elev", "da_km2", "lake", "carb", "slope_pct", "canopy", "lava", "comid", "x", "y", "lat", "lon", "path", "wet", "bfi", "dam"]
order = lambda q: q.sort_values("elev")[cols].astype(float).reset_index(drop=True)
pd.testing.assert_frame_equal(order(card), order(test), check_exact=False, atol=1e-3)
at = test.loc[["a:s0", "a:s1", "a:s2", "a:s3"]]
assert at.wet.tolist()[0] == 10 and np.isnan(at.wet.iat[1]) and at.wet.iat[2] == 20 and np.isnan(at.wet.iat[3]), at.wet      # (the small creek beside the river reads nothing of it)
assert at.dam.tolist() == [True, False, False, False] and at.lake.iat[2] == 0.3 and at.carb.iat[2] == 0.5

# ---- the sites as their stretches: the fit is asked there, and where the map draws none, at the site
d = pd.DataFrame(dict(w=18.0, air=30.0, elev=1.0, da_km2=9.0, lake=0.0, carb=0.0, wet=5.0, lat=41.0, lon=-73.0), index=["p", "q", "z"])
wt._stands_on, wt.stretches = lambda t: pd.Series(["a:s2", "a:s1", nan], index=t.index), lambda sids: at[at.index.isin(set(sids))]
got = wt._as_drawn(d, d)
assert got.air.tolist() == [20.0, 20.5, 30.0] and got.wet.iat[0] == 20 and np.isnan(got.wet.iat[1]) and got.wet.iat[2] == 5 and d.air.eq(30).all()
kept, wt._fit_sites = wt._fit_sites, lambda q: (dict(ok=True, terms=["air"], intercept=0.0, coef={"air": 1.0}, ranges={"air": [0, 40]}), q, q.iloc[:0])
wt._carb_credit = lambda rec, used: {}
assert wt.hidden(d.drop(columns="wet"), np.arange(3), None, at=got.drop(columns="wet")).tolist() == [20.0, 20.5, 30.0] and wt.hidden(d.drop(columns="wet"), np.arange(3), None).tolist() == [30.0] * 3
rt.model, rt.estimate = real

# ---- the model: judged at the stretches
n = 500
t = pd.DataFrame({c: r.normal(size=n) for c in rt.COLS})
t["size"], t["lake"], t["dam"], t["elev"] = r.uniform(0, 3.5, n), 0.0, 0.0, r.uniform(0, 500, n)
truth = 18 + 1.5 * t.air + 2.0 * (t.wet > 0)
t = t.assign(map=np.where(np.arange(n) % 2, "right", "wrong"), wn=truth + r.normal(0, 0.3, n), n=60, sigma_n2=1.0, hand=False, may_mark=True, judge=True, in_lake=False, lat=41.0, lon=-73.0,
             x=r.uniform(0, 4e5, n), y=r.uniform(0, 4e5, n), path=r.integers(1, 150, n).astype(float), sid=None, water=None, da_km2=10 ** t["size"], own_river=18 + 1.5 * t.air + 1.0, own_square=18 + 1.5 * t.air + 1.0)
there = t[[*rt.COLS, "x", "y"]].set_axis(rt.AT, axis=1)
there["at_wet"] = np.where(t["map"] == "wrong", -there.at_wet, there.at_wet)          # (its cards read another stream's wetness)
t = pd.concat([t, there], axis=1)
rt.TREES, rt.SAME_M, settings_ = 120, 1.0, rt.settings
rt.settings = lambda a, P, y, q: settings_(a, P, y, q, sample=250, steps=8)
rec = json.loads(rt.learn(t, write=False, log=lambda *a: None)["record"])
assert rec["share"] == {"wrong": 0.0, "right": 1.0}, (rec["share"], rec["test"])
try:
    rt.learn(t.drop(columns=rt.AT), write=False, log=lambda *a: None)
    raise AssertionError("learned from places without their stretches")
except SystemExit as e:
    assert "drawn stretches" in str(e)
A, P, y, g = t[rt.COLS].to_numpy("f4") / 3, np.c_[r.uniform(0, 50, (n, 2)), r.uniform(0, 3, n), r.uniform(0, 1, n)].astype("f4"), r.normal(size=n), r.integers(0, 60, n)
h = dict(s=np.full(A.shape[1], 0.3), l=np.full(A.shape[1], 0.2), rbf=2.0, sp=1.0, spl=9.0, sps=1.0, spe=1.0, wide=1.0, wl=300.0)
K = sum(rt._parts(h, A, P, A, P)).astype(float) + np.eye(n)
Ki = np.linalg.inv(K)
some = np.arange(n) % 3 == 0
got = rt.hold_at(h, Ki, y, g, A, P, A, P, some)
assert np.allclose(got[some], (y - rt.hold(Ki, y, g)[0])[some], atol=1e-3) and np.isnan(got[~some]).all()
tmp.cleanup()
print("test_water_stretches: ok")
