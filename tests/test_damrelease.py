"""The warning below a dam that people work (damrelease.py): which dams, how far down, and its words; and that the card shows it.
    .venv/bin/python tests/test_damrelease.py"""
import os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/scripts")
os.environ.setdefault("AREA", "central_vt")
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import LineString, Point
import damrelease as D

GOOD = dict(NIDID="VA00001", NAME="GATHRIGHT DAM", NID_HEIGHT=257, MAX_STORAGE=125000, DRAINAGE_AREA=345, PURPOSES="Flood Risk Reduction",
            OUTLET_GATES="Slide (sluice gate) - 4", HAZARD_POTENTIAL="High", BUILT_UNDER_SEC_OF_AG_AUTH="No")


def dams(*changes, at=(0, 0)):
    return gpd.GeoDataFrame([dict(GOOD, **c) for c in changes], geometry=[Point(*at)] * len(changes), crs=32617)


def test_worked():
    d = dams({}, dict(OUTLET_GATES=None, PURPOSES="Hydroelectric, Recreation"),                     # gates, or a powerhouse
             dict(OUTLET_GATES=None), dict(OUTLET_GATES="Uncontrolled", PURPOSES=None),              # nobody opens it, or nobody says
             dict(HAZARD_POTENTIAL="Significant"), dict(NID_HEIGHT=24), dict(MAX_STORAGE=425), dict(DRAINAGE_AREA=2.4),
             dict(BUILT_UNDER_SEC_OF_AG_AUTH="Yes"), dict(DRAINAGE_AREA=None), dict(NID_HEIGHT="257"))
    assert D.worked(d).tolist() == [True, True] + [False] * 8 + [True], D.worked(d).tolist()


def chain(lens, km2, lake=()):
    """Reaches one below the other along the x axis, in miles."""
    x, geo = 0, []
    for m in lens:
        geo.append(LineString([(x * D.MI, 0), ((x + m) * D.MI, 0)])); x += m
    s = gpd.GeoDataFrame(dict(area_full_km2=[a * D.SQMI for a in km2], in_lake=[i in lake for i in range(len(lens))]), geometry=geo, crs=32617)
    return s, np.array(list(range(1, len(lens))) + [-1]), np.zeros(len(lens))


def mark(*a, d=None, **k):
    s, into, at = chain(*a, **k)
    return [None if t is None else t.split(" (")[0].split(": ")[0] for t in D.lines(dams({}) if d is None else d, s, into, at)]


def test_below():
    # down the creek, each reach by its middle; not where another river brings more than half the water
    assert mark([1, 4, 4, 4], [345, 350, 400, 700]) == ["Dam 0.5 mi upstream", "Dam 3 mi upstream", "Dam 7 mi upstream", None]
    # 25 mi, no further
    assert mark([10, 10, 10, 10], [345] * 4) == ["Dam 5 mi upstream", "Dam 15 mi upstream", "Dam 25 mi upstream", None]
    # a long lake takes the rise in, a short one doesn't; no line on the lake itself
    assert mark([1, 1, 1], [345] * 3, lake=(1,)) == ["Dam 0.5 mi upstream", None, None]
    assert mark([1, 0.3, 1], [345] * 3, lake=(1,)) == ["Dam 0.5 mi upstream", None, "Dam 1.8 mi upstream"]
    # the creek beside the dam that drains something else is not the dam's: a side creek, or the river it stands beside
    assert mark([1, 1], [40, 40]) == [None, None] and mark([1, 1], [900, 900]) == [None, None]
    # above the dam: nothing. The dam stands at the end of the first reach
    assert mark([1, 1], [340, 345], d=dams({}, at=(0.99 * D.MI, 0))) == [None, "Dam 0.5 mi upstream"]
    # two dams: the nearest is named, whichever comes first in the list
    two = pd.concat([dams({}), dams(dict(NAME="Lower Dam", NID_HEIGHT=40), at=(2.01 * D.MI, 0))], ignore_index=True)
    s, into, at = chain([2, 2, 2], [345] * 3)
    for d in (two, two.iloc[::-1].reset_index(drop=True)):
        got = D.lines(d, s, into, at)
        assert got[0].startswith("Dam 1.0 mi upstream (Gathright Dam, 257 ft)") and "Lower Dam, 40 ft" in got[1] and "Lower Dam" in got[2], got
    # a ring in the lines doesn't hang it; no dams, no lines
    s, _, at = chain([1, 1], [345] * 2)
    assert len(D.lines(dams({}), s, np.array([1, 0]), at)) == 2
    assert D.lines(dams({}).iloc[:0], s, np.array([1, -1]), at) == [None, None]


def test_words():
    assert D.words("GATHRIGHT  DAM", 257.0, 5.2) == "Dam 5 mi upstream (Gathright Dam, 257 ft): the water can rise quickly"
    assert D.words("Wrightsville", 115, 0.05) == "Dam just upstream (Wrightsville, 115 ft): the water can rise quickly"
    assert D.words(None, 40, 1.24) == "Dam 1.2 mi upstream (40 ft): the water can rise quickly"


def test_on_cards():
    with tempfile.TemporaryDirectory() as t:
        os.makedirs(f"{t}/a"), os.makedirs(f"{t}/b"), os.makedirs(f"{t}/c")
        pd.DataFrame(dict(sid=["a:1", "a:2"], du=["Dam", None])).to_csv(f"{t}/a/barriers_streams.csv", index=False)
        pd.DataFrame(dict(sid=["b:1"], bd=["x"])).to_csv(f"{t}/b/barriers_streams.csv", index=False)          # made before the warning
        assert D.on_cards([f"{t}/a", f"{t}/b", f"{t}/c"], ["b:1", "a:2", "a:1", "z"]) == [None, None, "Dam", None]
    src = open(f"{ROOT}/scripts/06_map.py").read()                       # first among the notes, which the phone card shows at its top
    i = src.index('"flags": [')
    assert src.index('f"⚠ {du}"', i) < src.index('f"⚠ {wrl}"', i) and "damrelease.on_cards(dirs, s_show.sid.values)" in src[i:i + 3000]


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
    print("test_damrelease: ok")
