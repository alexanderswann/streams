"""Which road a spot closure (a bridge, a gate) closes, and which forest roads no car may use in July (roadclosures.py): each rule and its opposite."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
os.environ.setdefault("AREA", "smokies")
import numpy as np, geopandas as gpd, shapely
from shapely.geometry import LineString, MultiLineString, Point
import roadclosures as rc

ring = lambda x, y: LineString(Point(x, y).buffer(60).exterior.coords)
P = [("MLK Jr. Drive", "secondary", LineString([(0, 0), (500, 0)])), ("Schuylkill Expressway", "motorway", LineString([(0, 50), (500, 50)])),
     (None, "service", LineString([(250, -40), (250, -300)])), ("Creps Road", "unclassified", LineString([(1000, 0), (1500, 0)])), ("Main Street", "residential", LineString([(1250, 20), (1250, 400)])),
     ("Vermont Route 12", "primary", LineString([(2000, 0), (2500, 0)])), ("Bridge Lane", "residential", LineString([(2250, 30), (2250, 400)])), ("Bridge Lane", "residential", LineString([(2250, 30), (2250, 10)])),
     ("Valley Road", "tertiary", LineString([(3000, 0), (3500, 0)]))]
names, classes, lines = [p[0] for p in P], [p[1] for p in P], np.array([p[2] for p in P], dtype=object)
shut = lambda road, x, y, gate=False, refs=None: sorted(i for i, js in enumerate(rc.closing(lines, [ring(x, y)], (names, classes), ([road], [gate]), refs)) if js)
# the road it names, not the expressway beside it nor the ramp
assert shut("MLK Jr. Drive", 250, 0) == [0]
assert shut("T-328 CREPS ROAD", 1250, 0) == [3]
# no road of its name: the nearest small one without a number, all its pieces; never the highway it lies at
assert shut("C3061", 2250, 20) == [6, 7]
assert shut("I40", 2050, 0) == [] and shut("Harlow Pike", 100, 0) == []
# by its number, where 02e's roads carry it; an interstate of the same number isn't the state's road
refs = gpd.GeoDataFrame({"name": ["Vermont Route 12"], "ref": ["VT 12"], "highway": "primary"}, geometry=[lines[5]], crs=26917)
assert shut("VT 12", 2050, 0, refs=refs) == [5] and shut("SR 12", 2050, 0, refs=refs.assign(ref="I 12")) == []
refs3 = gpd.GeoDataFrame({"name": ["Valley Road"], "ref": ["PA 28"], "highway": "tertiary"}, geometry=[lines[8]], crs=26917)
assert shut("Old Mill Bridge", 3250, 0) == [8] and shut("Old Mill Bridge", 3250, 0, refs=refs3) == []        # (a numbered road isn't guessed)
# an agency's gate: its service road; no street and no named public road beside it
assert shut("State Game Land 75 gate", 250, -45, True) == [2]
assert shut("State Game Land 75 gate", 1250, 60, True) == [] and shut("State Game Land 75 gate", 1050, 0, True) == []
# the closed bridge takes the whole ring out of its road, also when the file gives the ring back as a multi-line of one part; the others stay whole
for g in (ring(250, 0), MultiLineString([ring(250, 0)])):
    assert rc.is_spot(g)
    out = rc.cut(lines, [g], (names, classes), (["MLK Jr. Drive"], [False]))
    assert abs(out[0].length - (500 - 170)) < 2 and all(out[i].equals(lines[i]) for i in range(1, len(lines)))
assert not rc.is_spot(MultiLineString([[(0, 0), (1, 1)], [(5, 5), (6, 6)]])) and not rc.is_spot(None)
# a line closure as before: the road it runs along, not the one it meets
assert [bool(x) for x in rc.closing(lines[[3, 4]], [LineString([(1000, 2), (1500, 2)])])] == [True, False]

# ---- the Forest Service's vehicle map in mid-July ----
assert rc.open_on("cars 01/01-12/31") and rc.open_on("cars 04/01-12/15") and rc.open_on("cars 06/01-07/15,11/15-12/31") and rc.open_on("cars 04/01-01/10")
assert rc.open_on("cars 09/01-02/29") is False and rc.open_on("cars 01/01-01/15,04/01-05/16,10/01-12/31") is False and rc.open_on("cars 10/01-01/10") is False
assert rc.open_on("cars 01/01-01/02") is None and rc.open_on(None) is None and rc.open_on("high-clearance 09/01-12/31") is None
ar = gpd.GeoDataFrame({"name": list("abcdef"), "fs_id": ["1", "2", "3", None, "5", "6"], "cls": ["bike", "graded", "graded", "bike", "bike", "graded"], "highway": ["track", "unclassified", "unclassified", "track", "secondary", None],
                       "open_dates": [None, "cars 09/01-02/29", "cars 04/01-12/15", None, None, "cars 01/01-01/02"]}, geometry=[LineString([(0, k), (9, k)]) for k in range(6)], crs=26917)
assert rc.fs_shut(ar).name.tolist() == ["a", "b"], rc.fs_shut(ar).name.tolist()
import pandas as pd
r_ = pd.DataFrame({"highway": ["service", "service", "unclassified", "track", "residential", "service"], "access": [None, "private", "yes", None, None, "permit"]})
assert rc.fs_ridden(r_).tolist() == [True, False, True, False, False, True]          # (a private road isn't ridden because a record closes it to cars)
print("ok")
