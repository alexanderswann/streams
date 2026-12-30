"""With WATER_SUMMERS off, the stretch a logger stands on shows what the logger measured, and nothing else changes. Made-up map, no network:
  - without a table (watertemp.LOGGERS), or with WATER_MEASURED off, every column of the score is as before
  - with one: its own stretch reads what its summers come to in a normal one; not the neighbour up or down the creek, not the small
    creek beside it, not a stretch of another drainage, nor of another name
  - the 74 F mark goes by the same figure: taken off where the logger reads less, put on where it reads more
  - the card says that it is measured, what was read, in which years, by whom, and whether it was one summer only or long ago
  - loggers(): readings by hand, a record whose owner gives no licence and one its own name contradicts are not in the table; the rivers'
    own table (watertemp.RIVERS, for tailwaters.py) has the readings by hand
AREA is ne_ct; reads the area's config only."""
import json, os, subprocess, sys, tempfile
SCR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
sys.path.insert(0, SCR)
on = len(sys.argv) > 1                  # (loggers() runs with SUMMERS on, in a process of its own, as the step does)
os.environ.update(AREA="ne_ct", WATER_SUMMERS="normal" if on else "off", WATER_REGIONAL="off", WATER_MEASURED="on", BUILD_STAMP="off", NET_FAIL="1")
import geopandas as gpd, numpy as np, pandas as pd
from shapely.geometry import LineString
import scoring, watertemp as wt
from config import CRS
nan = np.nan
tmp = tempfile.TemporaryDirectory()
wt.LOGGERS, wt.RIVERS, wt.FIT, wt.NEAR = (f"{tmp.name}/{x}" for x in ("loggers.csv", "rivers.csv", "fit.json", "near.csv"))
f = lambda c: c * 9 / 5 + 32
c = lambda x: (x - 32) * 5 / 9

if on:      # ---- which records are in the table
    import summerair                    # (each summer as warm as the normal one: the map's own file isn't read, nor asked for)
    y = np.arange(1981, 2027)
    summerair._kept = dict(year=y, dep=np.zeros((len(y), 1, 1)), lon=np.array([-72.0]), lat=np.array([41.8]), day=np.array([20150701]), day_dep=np.zeros(1))
    n = 40
    d = pd.DataFrame(dict(name=[f"Creek {i}" for i in range(n)], lat=41.8, lon=-72.2 + np.arange(n) / 100, w=17.0, wn=17.0, n=62, air=20.0, elev=100.0, da_km2=10.0, lake=0.0, carb=0.0, water=None,
                          source="usgs", yrs="2015:62:17.0 2016:62:19.0", daily=None, printed=nan, drawn=True, older=False, in_lake=False, dam=False, sigma_n2=1.0, sigma_w2=1.0, area="ne_ct", comid=nan,
                          wet=1.0, bfi=40.0, lava=0.0))
    d.loc[1, "source"], d.loc[2, "source"], d.loc[3, "name"], d.loc[3, "water"] = "wqp", "added", "Mill Brook at Main Street", "Stony River"
    d.loc[4, "in_lake"], d.loc[5, "drawn"] = True, False
    d.loc[6, ["source", "daily"]] = "wqp", "2015:62:17.0"                        # (a provider's daily means are a logger's)
    d.loc[[0, 1, 2, 4], "da_km2"] = 300.0                                       # (rivers)
    wt._sites_on, wt._by, wt._bad_record = lambda more: d, lambda q: [None if s == "added" else "USGS" for s in q.source], lambda q, miss, left=(): (np.zeros(len(q), bool), np.zeros(len(q), bool), np.full(len(q), "", object))
    wt._logger_near = lambda q, shown: (np.full(len(q), -1), np.full(len(q), nan))
    wt._fit_sites, wt._estimate, wt.SLOPE = lambda q: (dict(ok=True), q.assign(wt=0.5), q.iloc[:0]), lambda *a: np.full(len(a[1]), 17.0), (0.8, 0, 0, 0.0)
    own = wt.loggers()
    kept = pd.read_csv(wt.LOGGERS)
    assert set(d.name) - set(kept.name) == {"Creek 1", "Creek 2", "Mill Brook at Main Street", "Creek 4", "Creek 5"}, set(d.name) - set(kept.name)
    assert kept.logger.all() and kept.use.all() and kept.mark.all() and kept.set_index("name")["read"].loc[["Creek 0", "Creek 6"]].tolist() == [18.0, 17.0]
    assert np.allclose(kept.rel, wt._logger_weight(kept.summers, kept.y1), atol=1e-4)
    rivers = pd.read_csv(wt.RIVERS).set_index("name")                            # (what tailwaters.py reads: the readings by hand too, on rivers)
    assert rivers.logger.to_dict() == {"Creek 0": True, "Creek 1": False}, rivers
    raise SystemExit

# ---- five stretches: a creek in two, the small brook beside it, a warm river, a creek whose logger stood there in hot summers
line = lambda x, y, n=900: LineString([(300000 + x, 4600000 + y), (300000 + x + n, 4600000 + y)])
s = gpd.GeoDataFrame(dict(sid=list("abcde"), name=["Mill Brook", "Mill Brook", None, "Stony River", "Hot Run"], flow="perennial", len_m=900.0, area_km2=[20.0, 21.0, 0.8, 600.0, 20.0], area_full_km2=[20.0, 21.0, 0.8, 600.0, 20.0],
                          elev_m=[200.0, 190.0, 200.0, 20.0, 20.0], gradient_pct=2.0, shade_pct=60.0, canopy_pct=70, northness=0.05, approach_med_min=30.0, bike_med_min=0, trout_water=None, trout_found=nan, trout_stocked=nan,
                          trout_absent=nan, trout_survey=nan, brook_found=nan, air_aug=[22.0, 22.0, 22.0, 24.0, 22.9], below_dam="", burn_year=nan),
                     geometry=[line(0, 0), line(900, 0), line(0, 60), line(0, 5000), line(0, 9000)], crs=CRS)
json.dump(dict(ok=True, terms=["air"], intercept=0.0, coef={"air": 1.0}, ranges={"air": [0, 40]}, rmse_loo=1.7), open(wt.FIT, "w"))
s["stream_km2"], s["trout_class"] = s.area_full_km2, None      # (as 11_context.py writes them)
score = lambda: scoring.score(s.copy()).set_index("sid")
before = score()
assert f(before.water_aug["d"]) > 74 and before.warm_factor.tolist() == [1, 1, 1, scoring.WARM_FACTOR, 1] and "meas_c" not in before
at = lambda x, y: gpd.GeoSeries(gpd.points_from_xy([300000 + x], [4600000 + y]), crs=CRS).to_crs(4326).iloc[0]


def table(*rows):
    """rows: (name, water, x, y, km2, F as read, F in a normal summer)"""
    pd.DataFrame([dict(name=n, water=w, lat=at(x, y).y, lon=at(x, y).x, da_km2=a, read=c(r), c=c(q), rel=1.0, n=124, summers=2, y0=2018, y1=2019, by="USGS", logger=True, use=True, mark=True, logger_km=nan,
                       logger_by=None, logger_miss=nan, logger_rel=nan, printed=nan, older=False) for n, w, x, y, a, r, q in rows]).to_csv(wt.LOGGERS, index=False)
    return score()


same = lambda a, k: pd.testing.assert_frame_equal(a.loc[k, before.columns.drop("geometry")], before.loc[k].drop(columns="geometry"))
got = table(("Mill Brook logger", "Mill Brook", 450, 25, 20.0, 57.0, 56.0))
assert abs(f(got.water_aug["a"]) - 56) < .1 and got.fish_score["a"] > before.fish_score["a"] and got.meas_n["a"] == 124 and got.meas_by["a"] == "USGS"
same(got, list("bcde"))                                    # not the next stretch, not the brook 60 m from it
same(table(("no creek of this size here", None, 450, 25, 150.0, 57.0, 57.0)), list("abcde"))
same(table(("another creek", "Trout Run", 450, 25, 20.0, 57.0, 57.0)), list("abde"))
got = table(("river", "Stony River", 450, 5010, 590.0, 70.0, 69.0))
assert got.warm_factor["d"] == 1 and abs(f(got.water_aug["d"]) - 69) < .1 and got.fish_score["d"] > before.fish_score["d"]
got = table(("hot summers", "Hot Run", 450, 9010, 20.0, 76.0, 73.0))
assert abs(f(got.water_aug["e"]) - 73) < .1 and got.warm_factor["e"] == 1 and "water_mark" not in got and got.mark_why.isna().all()
assert table(("cool summers", "Hot Run", 450, 9010, 20.0, 73.0, 75.2)).warm_factor["e"] == scoring.WARM_FACTOR
# (74.5 F where the estimate is 73: no mark, and the card says why; where the estimate is over it too: marked)
just = table(("just over", "Hot Run", 450, 9010, 20.0, 74.0, 74.5))
assert just.warm_factor["e"] == 1 and abs(f(just.water_aug["e"]) - 74.5) < .1 and just.mark_why.notna().tolist() == [False] * 4 + [True]
assert table(("just over", "Stony River", 450, 5010, 600.0, 74.0, 74.5)).warm_factor["d"] == scoring.WARM_FACTOR
w = wt._logger_weight([1, 1, 3, 1], [2026, 2016, 2026, 1996], 2026)
assert abs(w[0] - .97) < .01 and w[1] < .7 and w[3] == w[1] and w[2] > w[0]
import measuredwords
from units import degf, mi
word = lambda r: measuredwords.temperature_words(r, "estimated from elevation, ± 3 °F for about two creeks in three", degf, mi, "an average summer of 1991–2020")
r = next(got.loc[["e"]].reset_index().itertuples())
assert word(r) == "measured here: 76 °F over 124 days, 2 summers, 2018–2019, USGS; put on an average summer of 1991–2020", word(r)
r = next(got.assign(meas_summers=1, meas_y0=1998, meas_y1=1998, meas_n=62).loc[["e"]].reset_index().itertuples())
assert word(r) == "measured here: 76 °F over 62 days, one summer only, 1998, none since, USGS; put on an average summer of 1991–2020", word(r)
r = next(got.assign(meas_rel=.65, water_aug=c(70)).loc[["e"]].reset_index().itertuples())
assert word(r).endswith("1991–2020; the figure is 65% this and 35% the map's estimate, as the record is old"), word(r)
r = next(got.loc[["a"]].reset_index().itertuples())
assert word(r).startswith("estimated from")
wt.OWN = False
same(score(), list("abcde"))
wt.OWN = True
os.remove(wt.LOGGERS)
pd.testing.assert_frame_equal(score(), before)
r = subprocess.run([sys.executable, "-W", "ignore", os.path.abspath(__file__), "loggers"], capture_output=True, text=True)
assert r.returncode == 0, r.stderr[-1500:]
tmp.cleanup()
print("test_water_measured: ok")
