# water a canal brings in below the place where the creek was measured: that place no longer speaks for the creek there, neither for the card's
# low flow nor for today's score, and the words of wading count the canal's own record (West Fork Granite Creek, Jackson, 2026-12-31: "measured
# here, low flow about 9.3 cfs", with up to 396 cfs of the Snake coming in below the gauge)
import os, re, shutil, subprocess, sys, tempfile, numpy as np, pandas as pd, geopandas as gpd
from types import SimpleNamespace
from shapely.geometry import LineString
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import canalwater as cw, measuredwords

x0, y0, d = -110.8, 43.6, 0.01                                       # a creek running south, 0.01 deg = 0.69 mi a stretch, and a river beside it
P = [[x0, y0 - k * d] for k in range(7)]
lines = [[P[k], P[k + 1]] for k in range(6)] + [[[x0 + 2 * d, y0 + d], [x0 + 2 * d, y0 - 6 * d]]]
km2, lake = np.array([40, 42, 45, 59, 70, 71, 900.]), np.zeros(7, bool)
GAUGE, NEXT = (0, x0, y0 - 0.2 * d), (3, x0, y0 - 3.5 * d)

def run(at, record=True, turned=False, km2=km2, lake=lake, places=(GAUGE,), head=2 * d, cfs=(100., 200.), back=None, what=None):
    """led_in() with a canal from the river (head: how far east it starts; back: at which latitude, on the creek itself) to the creek at `at`"""
    with tempfile.TemporaryDirectory() as t:
        os.makedirs(f"{t}/_shared/flow"); os.makedirs(f"{t}/a")
        a = [x0 + head, at] if back is None else [x0, back]
        c = [LineString([a, [x0 + d, at]]), LineString([[x0 + d, at], [x0, at]])]
        c = [LineString(q.coords[::-1]) for q in c] if turned else c                 # (turned: a canal that takes water out)
        gpd.GeoDataFrame({"ftype": [336, 336, 460]}, geometry=c + [LineString(P)], crs=4326).to_file(f"{t}/a/nhd_flowlines.gpkg")
        if record:
            pd.DataFrame(dict(site_no=["9"], name=["c"], lat=[at], lon=[x0 + d / 2], area_km2=[np.nan])).to_csv(f"{t}/_shared/flow/hand_sites.csv", index=False)
            day = pd.date_range("2001-07-01", "2001-08-25"); pd.DataFrame(dict(date=day.astype(str), cfs=[cfs[0]] * 31 + [cfs[1]] * 25)).to_csv(f"{t}/_shared/flow/daily_9.csv", index=False)
        return (what or cw.led_in)(f"{t}/_shared", lines, km2, lake, list(places)) if what is None else what(f"{t}/_shared")

r = run(y0 - 0.7 * d)                                                 # into the place's own stretch, below it
assert sorted(r) == [0, 1, 2, 3], sorted(r)                           # down to 1.5 times its drainage
v = r[0]["cfs"]
assert v[12] == 100 and v[14] == 200 and np.isnan(v[15]) and np.isnan(v[0]) and r[0]["years"] == (2001, 2001), r[0]     # ten days are too few, winter isn't known
assert sorted(run(y0 - 1.5 * d)) == [1, 2, 3]                         # into the next stretch: the place keeps its own
assert sorted(run(y0 - 1.5 * d, places=[GAUGE, NEXT])) == [1, 2]      # the next measured place has the canal's water in it
OFF = (3, x0 + d, y0 - 3.5 * d)                                       # ... also one mapped half a mile off its creek, which starts no search itself
assert sorted(run(y0 - 1.5 * d, places=[GAUGE, OFF])) == [1, 2] and run(y0 - 3.7 * d, places=[OFF]) == {}
assert run(y0 - 1.01 * d, places=[(0, x0, y0 - 0.99 * d)]) == {}      # 24 yards apart, the place at the end of one stretch, the mouth at the start of the next
assert sorted(run(y0 - 1.06 * d, places=[(0, x0, y0 - 0.99 * d)])) == [1, 2, 3]   # 85 yards apart: below it
assert run(y0 - 0.1 * d) == {}                                        # above the place: so has this one
assert run(y0 - 0.7 * d, turned=True) == {}                           # a canal that takes water out
assert run(y0 - 0.7 * d, places=[]) == {}
assert sorted(run(y0 - 0.7 * d, lake=np.arange(7) == 2)) == [0, 1]
assert run(y0 - 0.7 * d, cfs=(.1, .3)) == {}                          # a record of next to nothing
r = run(y0 - 0.7 * d, record=False)                                   # no record, but it starts at the river
assert sorted(r) == [0, 1, 2, 3] and all(q == {"by": {0}, "own": False} for q in r.values()), r
assert run(y0 - 0.7 * d, record=False, head=1.4 * d) == {}            # a field's drain
assert run(y0 - 0.7 * d, record=False, back=y0 - 0.4 * d) == {}       # the creek's own water, taken below the place and brought back
r = run(y0 - 0.7 * d, record=False, back=y0 - 0.05 * d)               # ... taken above it, and so past it
assert sorted(r) == [0, 1, 2, 3] and all(q["own"] for q in r.values()), r
r = run(y0 - 1.7 * d, record=False, back=y0 - 0.3 * d, places=[(1, x0, y0 - 1.2 * d)])   # ... on the stretch above the place's
assert sorted(r) == [1, 2, 3] and all(q["own"] for q in r.values()), r

# the card: no figure, not measured, and why
assert cw.words(dict(cfs=np.where(np.arange(24) < 16, 183., 88.), years=(1995, 2010))) == (
    "a canal brings more water into this creek (about 140 cfs from July to October when it was measured, 1995 to 2010), and no gauge says how "
    "much today, so no low flow is given"), cw.words(dict(cfs=np.where(np.arange(24) < 16, 183., 88.), years=(1995, 2010)))
assert cw.words({"by": {0}, "own": False}) == cw.words(dict(cfs=np.full(24, np.nan), years=(1995, 2010))) == "a canal brings more water into this creek, and no gauge says how much, so no low flow is given"
n = len(lines)
s = gpd.GeoDataFrame(dict(sid=[f"a:s{i}" for i in range(n)], area_full_km2=km2, area_km2=km2, water_class="year-round", low_cfs=9.3, low_cfs_dry=7.9, q_ann_cfs=34., flow_from=[None, None, "dam"] + [None] * 4,
                          low_from="gauge", low_note="the USGS gauge here puts the low flow at 9.1 cfs", mean_from="gauge", flow_years_at=None, gauge_name="G", gauge_share=1.0),
                     geometry=[LineString(q) for q in lines], crs=4326)
o = run(y0 - 1.5 * d, what=lambda shared: cw.on_cards(s, shared, [GAUGE], [0, 0, 0, -1, 0, 0, 0]))
assert o.flow_from.fillna("").tolist() == ["", "canal", "dam", "canal", "", "", ""] and s.low_cfs.eq(9.3).all(), o.flow_from.tolist()
assert o.low_cfs.isna().tolist() == o.low_cfs_dry.isna().tolist() == o.q_ann_cfs.isna().tolist() == [False, True, False, True, False, False, False]
assert o.canal_note[1].startswith("a canal brings more water") and pd.isna(o.canal_note[0]) and pd.isna(o.low_note[1]) and o.mean_from[1] == "canal"
assert run(y0 - 1.5 * d, what=lambda shared: cw.on_cards(s, shared, [GAUGE, NEXT], [0, 1, 0, 1, 1, 1, 0])).flow_from.fillna("").tolist() == ["", "", "dam"] + [""] * 4     # measured further down
b = run(y0 - 0.7 * d, record=False, back=y0 - 0.05 * d, what=lambda shared: cw.on_cards(s, shared, [GAUGE], [0, 0, 0, -1, 0, 0, 0]))     # its own water: the figure stays
assert b.low_cfs.eq(9.3).all() and [str(v).endswith(cw.BACK) for v in b.low_note] == [True, True, True, False, False, False, False], b.low_note.tolist()
kind = [measuredwords.flow(r) for r in o.itertuples()]
assert kind[0] == measuredwords.HERE and kind[1] == kind[3] == measuredwords.NONE, kind

# the page says it too
js = open(os.path.join(HERE, "..", "scripts", "map_today.js"), encoding="utf-8").read()
assert "k === 7 ? `A canal may bring more water into this ${w}, and no gauge says how much.`" in js
m = open(os.path.join(HERE, "..", "scripts", "06_map.py"), encoding="utf-8").read()
assert m.index("s_ll = handflow.on_cards(") < m.index("s_ll = canalwater.on_cards(") < m.index("kp_ll = handflow.on_drops("), "the drops go by the corrected cards"
assert 'f_ != "canal"' in m, "no live gauge's reading on such a card"
assert "canalwater.led_in(" in open(os.path.join(HERE, "..", "scripts", "todaylive.py"), encoding="utf-8").read()
if shutil.which("osascript"):
    sp = open(os.path.join(HERE, "..", "scripts", "map_specs.js"), encoding="utf-8").read()
    line = re.search(r"\} else out\.push\((has\(p\.q\).*?)\);", sp).group(1)
    got = subprocess.run(["osascript", "-l", "JavaScript", "-e", f"const has = v => v !== undefined && v !== null, NB = ' '; const f = p => {line}; [f({{qs: 'c'}}), f({{qs: 'd'}}), f({{}})].join('|')"], capture_output=True, text=True, check=True, timeout=60).stdout.strip()
    assert got == "a canal adds water, no flow figure|flow set by a dam upstream|no flow estimate", got
print("ok")
