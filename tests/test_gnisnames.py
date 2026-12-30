"""Today's names on NHD's lines (gnisnames.py): a newer name goes by the stream's number, a missing one by mouth and source and never
by the name alone; what is doubtful is left and told; a struck name never comes back; the records under a stream's old name still
find it."""
import json, os, sys, tempfile
os.environ.setdefault("AREA", "w_nc")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import numpy as np, pandas as pd, shapely
from shapely.geometry import LineString, Point
import config, gnisnames as g, waternames

# --- struck words, and names that only look like them
for n in ("Squaw Creek", "Chesquaw Branch", "Negro Creek", "Chinaman Gulch", "Jap Creek", "Darky Run"):
    assert g.offensive(n), n
for n in ("Japanese Garden Brook", "Coon Creek", "Montenegro Creek", "Darke Run", "Tsi-squa-hi Branch", None, float("nan")):
    assert not g.offensive(n), n

# --- a newer name: by the number, only a stream's, never "historical" or struck
reg = pd.DataFrame([(1, "New Creek", "Stream"), (2, "Old Creek (historical)", "Stream"), (3, "Some Gulch", "Valley"), (4, "Same Creek", "Stream"),
                    (5, "Squaw Creek", "Stream")], columns=["id", "name", "cls"])
assert g.newer([1, 1, 2, 3, 4, 5, 9], ["Old Creek", "Old Creek", "Old Creek", "Some Creek", "Same Creek", "Better Creek", "Gone Creek"], reg) == {1: ("Old Creek", "New Creek")}

# --- a missing name. A river (named) along y = 0; creeks come down to it from the north, drawn downstream
L = lambda *p: LineString(p)
geoms = [L((-5000, 0), (0, 0)), L((0, 0), (3000, 0)), L((3000, 0), (9000, 0)),
         L((0, 1000), (0, 0)), L((0, 3000), (0, 1000)), L((1500, 2500), (0, 1000)),       # 3, 4: a creek; 5: its side branch
         L((3000, 2000), (3000, 0)), L((3100, 5000), (3000, 2000)),                      # 6 unnamed, 7 named
         L((6000, 800), (6000, 0))]                                                      # 8 comes down 6,000 m: ends on no node of the river
named = [True, True, True, False, False, False, False, True, False]
ft = [558, 558, 558, 460, 460, 460, 460, 460, 460]
S = lambda *rows: pd.DataFrame([dict(id=i, name=n, mouth=Point(m), source=None if s is None else Point(s)) for i, n, m, s in rows])
f, why = g.place(geoms, ft, named, S((10, "Creek", (20, 10), (10, 2950))))
assert sorted(f[10]) == [3, 4] and not why                                                # the creek and not its side branch
f, why = g.place(geoms, ft, named, S((11, "Branch", (0, 1000), (1500, 2500))))
assert f == {11: [5]}, f                                                                  # the side branch by its own mouth
f, why = g.place(geoms, ft, named, S((12, "Far", (20000, 9000), (20000, 9900)), (13, "No source", (0, 0), None), (14, "Named above", (3000, 0), (3100, 5000)),
                                     (15, "Into the river", (-3000, 0), (-3000, 2000)), (16, "Off", (0, 0), (-4000, 3000))))
assert not f and set(why) == {12, 13, 14, 15, 16}, (f, why)
assert "far from any line" in why[12] and "no source" in why[13] and "do not reach" in why[14] and "another name" in why[15] and "do not reach" in why[16], why
f, why = g.place(geoms, ft, named, S((17, "One", (0, 0), (0, 3000)), (18, "Two", (10, 0), (0, 2900)), (19, "Third", (6000, 0), (6000, 800))))
assert f == {19: [8]} and "two streams" in why[17] and "two streams" in why[18], (f, why)          # two names on one line: neither
f, why = g.place(geoms, [t if i != 3 else 428 for i, t in enumerate(ft)], named, S((20, "Piped", (0, 0), (0, 3000))))
assert sorted(f[20]) == [3, 4], f                                                          # through a pipe
f, why = g.place(geoms, [t if i != 3 else 336 for i, t in enumerate(ft)], named, S((21, "Ditch", (0, 0), (0, 3000))))
assert not f                                                                               # not through a ditch

# --- the box file's own lines, found by place (another machine's last digits)
a = np.array(geoms, dtype=object)
b = shapely.transform(a[[4, 0]], lambda c: c + 1e-4)
assert list(g.same_line(a, np.append(b, [L((50, 50), (90, 90))]))) == [4, 0, -1]

# --- records under the old name still find the creek (waternames.same_water), only in the area that renamed it
with tempfile.TemporaryDirectory() as d:
    old, config.SHARED_DERIVED = config.SHARED_DERIVED, d
    assert not waternames.same_water("dukMéʔem wáťa", "General Creek")
    with open(f"{d}/former_names.json", "w") as f_:
        json.dump({"dukMéʔem wáťa": "General Creek"}, f_)
    waternames._former.clear()
    assert waternames.same_water("dukMéʔem wáťa", "General Creek") and waternames.same_water("GENERAL CR", "dukMéʔem wáťa")
    assert not waternames.same_water("dukMéʔem wáťa", "Meeks Creek") and waternames.same_water("Suga Creek", "Sugar Creek")
    config.SHARED_DERIVED = old
    waternames._former.clear()
print("gnisnames: ok")
