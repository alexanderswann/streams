"""What the flow model knows of small creeks beside the national descriptions: measured visits (visits.py), shale and the springs on
record (rocks.py, flowlearn.py)."""
import os
import sys
import numpy as np
sys.path.insert(0, f"{os.path.dirname(os.path.dirname(os.path.abspath(__file__)))}/tools/flow_model")
import flowlearn as FL
import lows
import rocks
import visits


def test_visits_of_a_creek_that_behaves_like_its_like():
    x = np.array([0.0, .5, 1.0, 1.5, 2.0, .2])
    low, sd, swing = visits.low(np.log(2.0) + x, x, .5 * x)
    assert abs(np.exp(low) - 2.0) < .15 and sd < .3 and abs(swing) < .15


def test_a_spring_creek_is_not_told_too_low():
    # it hardly moves while its neighbours stand e, e2 times their low: the visits in spring must not be cut by all of that
    x = np.array([0.2, 1.0, 1.5, 2.0, .1, 1.8])
    low, _, swing = visits.low(np.log(5.0) + .1 * x, x, .4 * x)
    assert 4 < np.exp(low) < 6 and swing < -.6


def test_a_wet_creek_is_never_told_dry_by_one_odd_visit():
    x = np.array([.1, .2, 0, .3, .1])
    q = np.log([1.1, 1.2, 1.0, 1.3, .01])
    assert np.exp(visits.low(q, x, 0 * x)[0]) > .7


def test_dry_beds_count():
    x = np.zeros(6)
    assert np.exp(visits.low(np.log([.01] * 6), x, x)[0]) <= .0101
    low, sd, _ = visits.low(np.log([.01, .01, .01, .01, .2, .01]), x, x)
    assert np.exp(low) < .1


def test_a_flood_is_no_low_and_a_big_spring_is_no_flood():
    year = np.log(3.0)
    assert visits.flood(np.log([200.0]), [2.5], year)[0]
    assert not visits.flood(np.log([20.0]), [.1], year)[0]
    assert visits.elsewhere(np.log(20.0), year) and not visits.elsewhere(np.log(4.0), year)


def test_shale_takes_from_small_eastern_creeks_only():
    y = FL.shale([1, 1, 1, 0, .5], np.array([5, 60, 5, 5, 5]) * 2.59, [-79, -79, -110, -79, -79])
    assert y.shape == (5, 24)
    assert abs(np.exp(y[0, FL.SUMMER].min()) - .48) < .01          # half in late summer
    assert abs(y[0, 0]) < abs(y[0, 15])                             # little in winter
    assert np.allclose(y[1:4], 0) and np.allclose(y[4], y[0] / 2)


def test_a_springs_water_is_the_same_all_year_and_never_over_a_third_of_the_low():
    y = np.log(np.linspace(1.0, .2, 24))[None].repeat(3, 0)
    km2 = np.array([10.0, 10.0, 10.0])
    more = (np.exp(y + FL.fed(y, [0, 1.0, 1000.0], km2)) - np.exp(y)) * km2[:, None]
    low = np.exp(y[0, FL.SUMMER].min()) * 10
    assert np.allclose(more[0], 0) and np.allclose(more[1], .35) and np.allclose(more[2], .35 * low)


def test_rocks_of_a_unit():
    assert rocks.of_unit("shale, sandstone", "") == (1 / 1.5, 1.0)
    assert rocks.of_unit("limestone", "") == (0.0, 1.0)
    assert rocks.of_unit("water", "") == (0.0, 0.0)
    assert rocks.of_unit("", "Martinsburg Formation - black slate") [0] == 1.0


def test_shale_and_springs_run_down_the_creek(tmp_path):
    import geopandas as gpd
    from shapely.geometry import LineString, box
    line = [LineString([(-79.0, 38.0), (-79.0, 37.99)]), LineString([(-79.01, 38.0), (-79.0, 37.99)]), LineString([(-79.0, 37.99), (-79.0, 37.98)])]
    down, km2 = np.array([2, 2, -1]), np.array([1.0, 1.0, 2.5])
    f = str(tmp_path / "bedrock.gpkg")
    gpd.GeoDataFrame(dict(rocks=["shale", "sandstone"], unit=["a", "b"]), geometry=[box(-79.003, 37.99, -78.9, 38.1), box(-79.2, 37.9, -78.9, 37.99)], crs=4326).to_file(f)
    v = rocks.shale(line, down, km2, f)
    assert v[0] == 1 and 0 < v[2] < 1
    assert (rocks.shale(line, down, km2, str(tmp_path / "none.gpkg")) == 0).all()
    g = str(tmp_path / "springs.csv")
    open(g, "w").write("lat,lon,cfs,how,source\n37.995,-79.0005,2.0,measured,x\n38.5,-79.0,9.0,measured,x\n")
    q = rocks.fed_by(line, down, km2, g)
    assert q.tolist() == [2.0, 0.0, 2.0]
    assert (rocks.fed_by(line, down, km2, None) == 0).all()


def test_the_cards_step_gets_the_cards_quantity():
    """the driest month's mean has its storms in it: over the model's own low in the East, the same in the West; never under it"""
    a = np.exp(lows.as_card([-78.5, -72.7, -110.7, -121.0]))
    assert np.allclose(a, [1.16, 1.16, 1, 1])
    P = np.load(os.path.join(os.path.dirname(lows.__file__), "places.npz"))
    H = np.load(os.path.join(os.path.dirname(lows.__file__), "hidden_lows.npz"))
    assert np.isfinite(H["river"]).all() and np.isfinite(H["square"]).all() and len(H["river"]) <= len(P["low"])


def _places(n, miss):
    import pandas as pd
    return pd.DataFrame(dict(x=np.arange(n) * 5000.0, y=0.0, ln_ka=np.log(26.0), carb=0.0, group=np.arange(n))), np.full(n, miss)


def test_what_is_missed_around_moves_the_low():
    """thirty places that all read a third less move a creek among them by that; a creek 1,000 miles off hears next to nothing of them"""
    by, miss = _places(30, np.log(2 / 3))
    at = by.iloc[[15, 15]].assign(x=[75000.0, 1.7e6])
    a = lows.lean(at, by, miss)
    assert np.isclose(a[0], np.log(2 / 3)) and a[1] == 0


def test_a_place_never_hears_its_own_river():
    by, miss = _places(30, 0.0)
    miss = miss.copy()
    by.loc[:9, "group"] = 0
    miss[:10] = 1.0
    own = by.group.to_numpy()[:, None] == by.group.to_numpy()[None]
    assert lows.lean(by, by, miss, own)[0] == 0


def test_few_places_or_no_common_miss_change_nothing():
    by, miss = _places(9, 1.0)
    assert (lows.lean(by, by, miss) == 0).all()
    by, miss = _places(40, 0.0)
    assert (lows.lean(by, by, np.where(np.arange(40) % 2, 0.5, -0.5)) == 0).sum() > 30
