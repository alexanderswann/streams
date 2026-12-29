"""What was measured in the creeks: a tailwater's own summer water in the score's place of "cold", and the stream types
that a measurement decides (measured.py, tailwaters.temperature, streamtype.classify; 2026-12-28)."""
import os, sys
os.environ.setdefault("AREA", "ne_ct")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import LineString
import measured, streamtype, tailwaters

F = lambda f: (f - 32) / 1.8


def river(n, step=1000.0, y=0.0):
    return [LineString([(i * step, y), ((i + 1) * step, y)]) for i in range(n)]


def test_tailwater_follows_the_drainage():
    names, area = ["Lake"] * 6 + [""], [100, 101, 102, 150, 151, 152, 300]
    t = tailwaters.temperature(names, area, [0, 2, 4, 6], [F(60), F(62), F(72), F(90)], [30, 30, 30, 30])
    assert abs(t[0] - F(60)) < 0.6 and abs(t[2] - F(62)) < 0.6            # (spots within 2 % of drainage are one place)
    assert t[2] < F(63) and t[3] > F(71)                                   # the step comes with the tributary, 102 -> 150
    assert abs(t[5] - F(72)) < 1e-9 and np.isnan(t[6])                     # past the last spot it holds; off the tailwater none


def test_tailwater_unknown_stays_cold():
    # one or two readings are none, and a spot far down, after the river has grown, says nothing of the water at the dam
    assert np.isnan(tailwaters.temperature(["Lake"] * 2, [100, 101], [0], [F(80)], [2])).all()
    t = tailwaters.temperature(["Lake"] * 3, [100, 140, 141], [2], [F(72)], [10])
    assert np.isnan(t[0]) and abs(t[1] - F(72)) < 1e-9 and abs(t[2] - F(72)) < 1e-9
    assert np.isnan(tailwaters.temperature(["Lake", ""], [100, 5], [-1, 1], [F(80), F(80)], [9, 9])).all()


def reaches(**k):
    n = 5
    g = dict(area=[20.0, 21, 22, 23, 60], seen=1.0, grad=0.8, carb=0.5, on=1.0, rock="carb", dry=5.0, tail=None, dam=None, len_m=1000.0)
    g.update(k)
    return gpd.GeoDataFrame({c: (v if isinstance(v, list) else [v] * n) for c, v in g.items()}, geometry=river(n), crs=32617)


NONE = gpd.GeoDataFrame(dict(q=[]), geometry=[], crs=32617)
N = np.nan


def test_steady_water_is_a_spring_creek():
    o = streamtype.classify(reaches(swing=[N, 0.5, N, N, N]), NONE)
    assert list(o.type[:4]) == ["S"] * 4 and o.why[0] == "steady"
    assert o.type[4] == "L"                                                # the drainage more than doubled
    # no limestone anywhere: a cold mountain brook's small swing is no spring creek's
    o = streamtype.classify(reaches(swing=[N, 0.5, N, N, N], carb=0.0, on=0.0, rock="xtl", grad=3.0), NONE)
    assert "S" not in set(o.type)


def test_chemistry_overrules_the_rock_map():
    o = streamtype.classify(reaches(alk=[N, N, 20.0, N, N]), NONE)
    assert o.type[2] == "?" and o.why[2] == "soft"                         # limestone on the map, soft water in the creek
    o = streamtype.classify(reaches(alk=[N, N, 180.0, N, N], carb=0.12, on=0.0, rock="sed"), NONE)
    assert o.type[2] == "L" and o.why[2] == "hard" and bool(o.sure[2])
    o = streamtype.classify(reaches(alk=[N, N, 180.0, N, N], carb=0.0, on=0.0, rock="xtl", grad=3.0), NONE)
    assert o.type[2] == "F" and not o.sure[2]                              # hard water with no limestone (dry country)


def test_a_warm_river_below_a_dam_is_no_tailwater():
    o = streamtype.classify(reaches(tail=["Lake"] * 5, tail_f=[60.0, 70.3, 71.5, N, 82.0]), NONE)
    assert list(o.type) == ["T", "T", "?", "T", "?"] and list(o.why[[2, 4]]) == ["warm", "warm"]


def test_without_measurements_the_types_stand():
    a, b = streamtype.classify(reaches(), NONE), streamtype.classify(reaches(swing=[N] * 5, alk=[N] * 5, tail_f=[N] * 5), NONE)
    assert a.type.equals(b.type) and a.sure.equals(b.sure) and a.why.equals(b.why)


def test_site_goes_to_the_creek_it_names():
    crs, geom = 32617, [LineString([(500000, 4200000), (501000, 4200000)]), LineString([(500500, 4200050), (500500, 4201000)])]
    p = gpd.GeoSeries(gpd.points_from_xy([500500, 500500, 500500], [4200030, 4200030, 4203000]), crs=crs).to_crs(4326)
    t = pd.DataFrame(dict(name=["MILL CREEK AT RT 5", "Station 7", "Mill Creek"], lat=p.y, lon=p.x))
    assert list(measured.snap(t, geom, ["Big River", "Mill Creek"], [500.0, 10.0], crs)) == [1, -1, -1]
    assert measured.snap(t, geom, ["Big River", None], [12.0, 10.0], crs)[1] == 1       # drainages alike: the nearest


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); print("ok", k)
