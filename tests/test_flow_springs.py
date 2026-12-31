"""tools/flow_model: what a creek's own cold says of its springs. A creek measured colder than its like carries more late-summer
water, more so on limestone and little of it in winter; without a thermometer on its own river line nothing changes."""
import os, sys
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "flow_model"))
import flowlearn as FL
import stretches as S

PATHS = pd.Series({1: 100, 2: 100, 3: 200})             # segments 1 and 2 on one river line, 3 on another


def near(*rows):
    return pd.DataFrame(rows, columns=["comid", "miss", "rel", "da_km2"])


def test_no_thermometer_changes_nothing():
    assert (S.cold(PATHS, near((3, -3., .8, 10.)), np.array([100., np.nan]), np.array([10., 10.])) == 0).all()
    assert (FL.springs([0, 0], [0, 1]) == 0).all()


def test_only_the_same_line_and_size_count():
    t = near((1, -2., .8, 10.))
    a = S.cold(PATHS, t, np.array([100., 100., 200.]), np.array([12., 40., 12.]))
    assert a[0] < -1 and a[1] == 0 and a[2] == 0


def test_few_thermometers_count_less_and_wild_ones_are_held():
    one, many = near((1, -2., .3, 10.)), near(*[(1, -2., .9, 10.)] * 5)
    at = (np.array([100.]), np.array([10.]))
    assert abs(S.cold(PATHS, one, *at)[0]) < abs(S.cold(PATHS, many, *at)[0]) <= 2
    assert S.cold(PATHS, near(*[(1, -15., 1., 10.)] * 9), *at)[0] >= -4


def test_colder_means_more_late_summer_water_most_on_limestone():
    y = FL.springs([-2, -2, 2], [1, 0, 1])
    late, winter = y[:, 16], y[:, 2]
    assert 1.2 < np.exp(late[0]) < 1.4 and 1.05 < np.exp(late[1]) < 1.2 and late[2] == -late[0]
    assert 0 < winter[0] < late[0] / 2
