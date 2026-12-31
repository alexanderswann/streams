"""The late-summer flow on the cards doesn't jump from one stretch of a creek to the next with nothing real between
(audit/scripts/flow_steps.py; Pacific Creek on the Jackson map read 52, 161 and 52 cfs, 2026-12-30)."""
import json, os, sys
import numpy as np, pandas as pd
from shapely.geometry import LineString

sys.path.insert(0, f"{os.path.dirname(os.path.realpath(__file__))}/../audit/scripts")
import flow_steps as F


def table(*rows, line=None):
    """reaches end to end down one creek, a km each; a row: low flow, then what is different from a plain reach"""
    t = pd.DataFrame([dict(dict(sid=f"r{i}", name="Pacific Creek", area_full_km2=420.0 + i, low_cfs=low, low_from=None, low_note=None, below_dam=None,
                                below_div=None, in_lake=False, water_class="year-round", lat=43.9, lon=-110.5), **more) for i, (low, more) in enumerate(rows)])
    return F.steps(t, [LineString([(1000 * i, 0), (1000 * i + 1000, 0)]) for i in range(len(t))], line)


g = dict(low_from="gauge", low_note="the USGS gauge 2.1 mi down this creek (1917\u20131975) puts the low flow at 49 cfs")
d, n = table((52, g), (161, {}), (52, g))
assert n == 2 and d.kind.tolist() == ["unexplained"] * 2, d
assert not len(table((52, g), (60, {}), (95, {}))[0]), "under 2 times is no step"
assert not len(table((0.4, {}), (0.1, {}))[0]), "a trickle is no step"
assert not len(table((52, {}), (161, dict(in_lake=True)), (52, {}))[0]) and not len(table((52, {}), (0, dict(water_class="reservoir")))[0]), "a lake is no creek"
assert not len(table((52, {}), (161, dict(area_full_km2=440.0)))[0]), "a creek comes in between"
print("a stretch left out of the correction is a step, and what is no step is none: OK")

assert table((5, {}), (0.5, dict(below_dam="Elkhorn Lake")))[0].kind.tolist() == ["dam"]
assert table((5, {}), (0.5, dict(below_div="the City Creek canal")))[0].kind.tolist() == ["dam"]
h = dict(low_from="hand", low_note="measured by USGS here on 6 summer visits, 1953\u20132002: 0.2 cfs")
assert table((52, g), (0.2, h))[0].kind.tolist() == ["measured"], "a creek that sinks between two measured places"
assert table((52, g), (9, dict(g, low_note=g["low_note"].replace("2.1 mi down", "1.4 mi up"))))[0].kind.tolist() == ["unexplained"], "one place gives one figure"
assert table((0.6, {}), (1190, dict(name="James River")), line=[420.0, 10800.0])[0].kind.tolist() == ["in a river"]
print("a dam, a canal, two measured places and a creek's mouth are told apart: OK")

at = dict(low_from="gauge", low_note="the USGS gauge here (1960\u20132025) puts the low flow of a typical July\u2013October at 6.6 cfs")
assert table((15.9, {}), (6.6, at))[0].kind.tolist() == ["at a gauge"], "a gauge below a diversion nobody mapped"
off = dict(at, low_note=at["low_note"].replace("here", "0.4 mi up this creek"))
assert table((6.6, at), (15.9, off))[0].kind.tolist() == ["unexplained"] and table((15.9, {}), (6.6, off))[0].kind.tolist() == ["unexplained"]
print("a step at a gauge that holds one way only is told, one further along is not excused: OK")

# a step settled by name counts no more; another creek, another place or a steeper step there does
pit = [dict(name="Pacific Creek", lat=43.9, lon=-110.5, cfs=[52, 161], why="no line above")]
d = table((52, g), (161, {}))[0]
why, left = F.named(d, pit)
assert why.tolist() == ["no line above"] and not left
for other in (dict(name="Pilgrim Creek"), dict(lat=43.91), dict(cfs=[80, 161])):
    why, left = F.named(d, [dict(pit[0], **other)])
    assert why.tolist() == [None] and len(left) == 1, other
two, _ = F.named(pd.concat([d, d], ignore_index=True), pit)
assert two.tolist().count(None) == 1, "one name stands for two steps"
known = json.load(open(F.KNOWN))
assert all(set(v) <= {"most", "places"} and all(p["why"] and len(p["cfs"]) == 2 for p in v.get("places", [])) for v in known.values())
print("a step settled by name, with its reason, hides no other: OK")
