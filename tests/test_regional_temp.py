"""regionaltemp.py, one water temperature model for all maps (config.WATER_REGIONAL), on made-up places, no network:
  - the trees learn a step and a missing value; a group's hidden misses from one inverse are those of a fit without it
  - one river for the test: the same main line, name, stretch or spot
  - a map takes the model only where its hidden rivers and squares gain; nothing it is asked strays past FENCE from the trees
  - watertemp.estimate: the share taken, the summers' shift, the mark without what doubtful readings add; off, the map's own fit
  AREA is ne_ct; reads the area's config only."""
import json, os, sys, tempfile
SCR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
sys.path.insert(0, SCR)
os.environ.update(AREA="ne_ct", WATER_SUMMERS="recent_mark_normal", WATER_REGIONAL="on", BUILD_STAMP="off", NET_FAIL="1")
import numpy as np, pandas as pd
import regionaltemp as rt
nan, r = np.nan, np.random.default_rng(3)

# ---- trees
X = r.uniform(-1, 1, (900, 3))
X[::9, 1] = nan
y = np.where(X[:, 0] > 0.2, 3.0, 0.0) + np.where(np.isnan(X[:, 1]), 2.0, 0.0) + r.normal(0, 0.1, 900)
m = rt.boost(X, y, np.ones(900))
got = rt.boosted(m, np.array([[0.9, 0.0, 0.0], [-0.9, 0.0, 0.0], [-0.9, nan, 0.0]]))
assert np.allclose(got, [3, 0, 2], atol=0.4), got

# ---- a group hidden, from one inverse and by fitting without it
n = 60
A = r.normal(size=(n, 4))
K = A @ A.T + np.exp(-rt._sq(A, A) / 2) + 0.5 * np.eye(n)
v, g = r.normal(size=n), np.repeat(np.arange(15), 4)[r.permutation(n)]
e, var = rt.hold(np.linalg.inv(K), v, g)
for k in (0, 7):
    te, tr = np.flatnonzero(g == k), np.flatnonzero(g != k)
    C = K[np.ix_(te, tr)] @ np.linalg.inv(K[np.ix_(tr, tr)])
    assert np.allclose(e[te], v[te] - C @ v[tr]) and np.allclose(var[te], np.diag(K[np.ix_(te, te)] - C @ K[np.ix_(tr, te)]))

big = np.exp(-np.abs(np.arange(700)[:, None] - np.arange(700)[None]) / 5.0)
assert np.allclose(rt._inverse(big.astype("f4"), np.full(700, 0.5)), np.linalg.inv(big + 0.5 * np.eye(700)), atol=1e-5)

# ---- rivers
t = pd.DataFrame(dict(map=["a", "a", "b", "b", "b", "b"], path=[1.0, 1.0, nan, nan, nan, nan], sid=[nan, nan, "s1", "s1", nan, nan],
                      water=["Mill Creek", None, "Mill Creek", None, "Mill Creek", "Dry Run"], x=[0.0, 90000.0, 5000.0, 60000.0, 200000.0, 200100.0], y=0.0))
z = rt.rivers(t)
assert z[0] == z[1] == z[2] == z[3] and z[4] == z[5] and z[0] != z[4], z       # (the line, the name 5 km off, the stretch; one spot)

# ---- learning: map "far" has an own fit that knows nothing, map "good" one that knows the truth
n = 700
t = pd.DataFrame({c: r.normal(size=n) for c in rt.COLS})
t["size"], t["lake"], t["canopy"], t["bfi"], t["dam"], t["elev"] = r.uniform(0, 3.5, n), 0.0, r.uniform(0, 100, n), 0.4, 0.0, r.uniform(0, 500, n)
truth = 18 + 1.5 * t.air + 2.0 * (t.canopy < 40) - 1.0 * t["size"].lt(1)
t = t.assign(map=np.where(np.arange(n) % 2, "far", "good"), wn=truth + r.normal(0, 0.4, n), n=60, sigma_n2=1.0, hand=False, may_mark=np.arange(n) % 5 > 0, judge=True, in_lake=False,
             lat=41.0, lon=-73.0, x=r.uniform(0, 4e5, n), y=r.uniform(0, 4e5, n), path=r.integers(1, 200, n).astype(float), sid=None, water=None, da_km2=10 ** t["size"])
t["own_river"] = t["own_square"] = np.where(t["map"] == "good", truth, 18.0)
rt.SAMPLE, rt.STEPS, rt.TREES, rt.SAME_M = 250, 8, 120, 1.0
drawn = lambda q: pd.concat([q, q[[*rt.COLS, "x", "y"]].set_axis(rt.AT, axis=1)], axis=1)        # (each on a stretch that reads as it does: test_water_stretches.py has the others)
settings_ = rt.settings
rt.settings = lambda a, P, y, q: settings_(a, P, y, q, sample=250, steps=8)
with tempfile.TemporaryDirectory() as tmp:
    rt.MODEL = f"{tmp}/m.npz"
    out = rt.learn(drawn(t), log=lambda *a: None)
    rec = json.loads(out["record"])
    assert rec["share"] == {"good": 0.0, "far": 1.0}, rec["share"]
    test = pd.DataFrame(rec["test"]).set_index("map")
    assert test.model_river["far"] < 0.6 * test.own_river["far"] and test.taken_river["good"] == test.own_river["good"]
    assert 70 <= rec["inside"] <= 90, rec["inside"]
    # an estimate at new places: near the truth; one far outside all that was measured stays FENCE from the trees
    q = t.iloc[:40].copy()
    got = rt.estimate(q, "far", q[rt.COLS])
    assert np.abs(got.est - truth[:40]).mean() < 0.5 and (got["mark"] <= got.est + 1e-9).all() and (got.width > 0).all()
    wild = q.assign(air=400.0, elev=9000.0)
    b = rt.boosted({k[5:]: v for k, v in rt.model().items() if k.startswith("tree_")}, wild[rt.COLS].to_numpy(float))
    assert (np.abs(rt.estimate(wild, "far", wild[rt.COLS]).est - b) <= rt.FENCE + 1e-9).all()
    # above the map's highest thermometers it takes what did best with its highest places hidden: here the own fit knows them, the model doesn't
    assert rec["top"] == {"good": 0.0, "far": 0.5} and (got["share"] == 1.0).iloc[:5].any(), rec["top"]        # (no such test in the table: a half)
    hot = t.assign(wn=t.wn + np.where(t.elev > 380, 8.0, 0.0))
    for u, k in rt.HIGH.items():
        hot[k] = np.where(hot.elev > 300, hot.wn, nan)
    rt._kept.clear()
    r2 = json.loads(rt.learn(drawn(hot), log=lambda *a: None)["record"])
    assert r2["share"]["far"] == 1.0 and r2["top"]["far"] == 0.0, r2["top"]
    lo, hi = r2["cover"]["far"]
    top = rt.estimate(q.iloc[:3].assign(elev=[lo - 50, (lo + hi) / 2, hi + 300]), "far", q[rt.COLS].iloc[:3])
    assert np.allclose(top["share"], [1, 0.5, 0], atol=0.01) and top.width[2] >= top.width[0], top
    rt._kept.clear()
    rt.learn(drawn(t), log=lambda *a: None)
    # what isn't held of a stretch costs the estimate nothing but skill; a stretch without a place has none
    few = q.assign(**{c: nan for c in ("canopy", "bfi", "precip")})
    assert np.isfinite(rt.estimate(few, "far", few[rt.COLS]).est).all()
    few["x"] = nan
    assert rt.estimate(few, "far", few[rt.COLS]).est.isna().all()
    # a warm river near by read only by hand long ago warms the estimate, not what the mark reads
    k = q.iloc[:1].reset_index(drop=True)
    near = pd.concat([t, t.iloc[100:103].assign(wn=truth[100:103] + 2, may_mark=False, path=900.0, x=k.x[0] + np.arange(3) * 30.0, y=k.y[0], da_km2=k.da_km2[0], elev=k.elev[0], judge=False)],
                     ignore_index=True)
    rt.settings = lambda a, P, y, q: {**settings_(a, P, y, q, sample=250, steps=8), "sp": 3.0, "spl": 10.0, "sps": 1.0, "spe": 1.0}
    rt._kept.clear()
    rt.learn(drawn(near), log=lambda *a: None)
    rt.FENCE = 9.0
    two = rt.estimate(k, "far", k[rt.COLS])
    assert two.est[0] > got.est[0] + 0.3 and two["mark"][0] < two.est[0] - 0.2, (two, got.est[0])

    # ---- in watertemp.estimate
    import watertemp as wt
    wt._fit = dict(ok=True, terms=["air"], intercept=0.0, coef={"air": 1.0}, ranges={"air": [0, 40]}, summers=dict(slope=0.8, recent_air=1.0, offset=0.2))
    wt.regional = lambda *a: pd.DataFrame(dict(est=[21.0, nan], mark=[20.0, nan], width=[2.0, nan], share=[wt.regional_share(), nan]))
    e = lambda **k: wt.estimate([18.0, 18.0], [100.0, 100.0], ground=pd.DataFrame(index=[0, 1]), **k)
    assert np.allclose(wt.estimate([18.0, 18.0], [100.0, 100.0]), wt._estimate(wt.fit_record(), [18.0, 18.0], [100.0, 100.0], None, None, None, None) + wt.recent_shift(wt.fit_record()))      # (no place: the map's own fit)
    for part, want in ((0.0, 18.6), (0.5, (18.6 + 21.8) / 2), (1.0, 21.8)):
        wt.regional_share = lambda: part
        assert np.allclose(e(), [want, 18.6]), (part, e())
        # (the mark: only where both say so; here the map's own fit, 18, is the colder, below the model)
        assert np.allclose(e(mark=True), [18.0, 18.0]) and np.allclose(e(mark=True, sure=False), [18.0, 18.0]), (part, e(mark=True))
        # a reach near a logger on its river: the map's own fit takes its miss there, the model has it already
        own = pd.DataFrame(dict(use=[False], rel=[nan], c=[nan], logger_rel=[0.9], logger_miss=[1.0]))
        assert np.allclose(wt.own_pull(own, np.array([20.0])), 0.9 * (1.0 + 0.8 - 0.6) * (1 - part))
    wt.regional = lambda *a: pd.DataFrame(dict(est=[17.0, nan], mark=[16.0, nan], width=[2.0, nan], share=[1.0, nan]))
    assert np.allclose(e(mark=True), [16.0, 18.0]) and np.allclose(e(mark=True, sure=False), [17.0, 18.0])

# ---- StreamCat: asked once, what it has no figures for too
import netfetch
asked = []


def answer(method, url, params=None, **k):
    asked.append(params["comid"])
    return type("R", (), {"json": lambda self: {"items": [{"comid": 11, "pctow2019ws": 1.5, "pctconif2019catrp100": 40.0, "pctdecid2019catrp100": 20.0}]}})()


with tempfile.TemporaryDirectory() as tmp:
    rt.STREAMCAT, netfetch.fetch = f"{tmp}/s.csv", answer
    got = rt.streamcat([11, nan, 12, 11])
    assert got.open_water.tolist()[0] == 1.5 and got.bank_forest[3] == 60.0 and got.iloc[1:3].isna().all(axis=None) and len(got) == 4
    assert rt.streamcat([12, 11]).open_water.tolist()[1] == 1.5 and asked == ["11,12"], asked
# both machines read one model
assert "water_temp_regional.npz" in open(os.path.join(os.path.dirname(SCR), "tools/worker/inputs.txt")).read()
print("test_regional_temp: ok")
