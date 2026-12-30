"""What was measured in the creeks: the stream types that a measurement decides (measured.py, streamtype.classify; 2026-12-28)."""
import os, sys
os.environ.setdefault("AREA", "ne_ct")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import LineString
import measured, streamtype



def river(n, step=1000.0, y=0.0):
    return [LineString([(i * step, y), ((i + 1) * step, y)]) for i in range(n)]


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
    o = streamtype.classify(reaches(tail=["Lake"] * 5, cold=[True, True, False, True, False]), NONE)        # (cold: tailwaters.temper's word)
    assert list(o.type) == ["T", "T", "?", "T", "?"] and list(o.why[[2, 4]]) == ["warm", "warm"]


def test_without_measurements_the_types_stand():
    a, b = streamtype.classify(reaches(), NONE), streamtype.classify(reaches(swing=[N] * 5, alk=[N] * 5, cold=[False] * 5), NONE)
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
