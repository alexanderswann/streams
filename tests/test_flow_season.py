"""Water that is taken out in summer is missing in summer only (tools/flow_model/steps/season.py; the overview, Dec 31, 2026: the
lower Gros Ventre stood at 50 cfs all winter, where the page had 264, because its late-summer low is what the fields leave)."""
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "flow_model")
was = os.getcwd()
os.makedirs(os.path.join(ROOT, "steps"), exist_ok=True)
sys.path[:0] = [ROOT, os.path.join(ROOT, "steps")]


def load(tmp):
    """season.py stands in the work folder, where the list of closed gauges is prod/closed.py"""
    os.makedirs(tmp / "prod", exist_ok=True)
    for f in ("closed.py", "closed.csv"):
        open(tmp / "prod" / f, "w").write(open(os.path.join(ROOT, f)).read())
    os.chdir(tmp)
    try:
        sys.modules.pop("season", None)
        import season
        return season
    finally:
        os.chdir(was)


def river():
    """four stretches of one river: 200 cfs in late summer above, then the ditches: 30"""
    return pd.DataFrame(dict(sid=list("abcd"), name="Test Creek", low_cfs=[190., 200., 30., 32.], km2=[500., 520., 540., 560.], down=[1, 2, 3, -1], len_m=1609., lat=43.5, lon=-110.7))


def flows(s):
    year = np.log(np.r_[np.full(8, 240.), 600., 900., 1100., 950., 580., 390., 300., 260., 240., 240., 240., np.full(5, 240.)])
    old = np.tile(year, (4, 1))
    cut = np.log(np.maximum(np.exp(old) - (240 - s.low_cfs.values[:, None]), s.low_cfs.values[:, None]))
    return old, cut


def test_only_what_loses_its_water_on_the_way_down(tmp_path):
    assert load(tmp_path).loses(river()).tolist() == [False, False, True, True]


def test_the_lower_flow_counts_in_the_season_alone(tmp_path):
    z, s = load(tmp_path), river()
    old, cut = flows(s)
    Q, own = z.keep(s, cut, old, z.loses(s), "")
    out = np.setdiff1d(np.arange(24), z.TAKEN)
    assert own.tolist() == [2, 3]
    assert np.allclose(Q[2:][:, out], old[2:][:, out])                       # winter and snowmelt as the page has them
    assert np.allclose(np.exp(Q[2:][:, z.TAKEN]).min(1), s.low_cfs[2:])      # and late summer on the card
    assert np.allclose(Q[:2], cut[:2])                                       # the others untouched


def records(tmp, site, cfs, months):
    raw = tmp / "raw_"
    os.makedirs(raw, exist_ok=True)
    os.makedirs(tmp / "raw", exist_ok=True)
    d = pd.DataFrame([dict(site_no=site, date=f"{y}-{m:02d}-10", cfs=cfs) for y in (1995, 1996) for m in months])
    d.to_csv(raw / "hand_flows.csv.gz", index=False)
    d.head(0).to_csv(raw / "gauges_daily.csv.gz", index=False)
    p = dict(name="TEST CREEK NEAR TOWN, WY", lat=43.5, lon=-110.7)
    pd.DataFrame([dict(p, site_no=site, area_km2=545.)]).to_csv(raw / "hand_sites.csv", index=False)
    pd.DataFrame([dict(p, site=site, km2=545.)]).to_csv(tmp / "raw" / "gauges.csv", index=False)
    return str(raw)


def test_measurements_in_winter_say_otherwise(tmp_path):
    z, s = load(tmp_path), river()
    old, cut = flows(s)
    raw = records(tmp_path, "01234567", 25., (1, 2, 3))
    os.chdir(tmp_path)
    try:
        Q, own = z.keep(s, cut, old, z.loses(s), raw)
    finally:
        os.chdir(was)
    assert np.allclose(Q[2:][:, z.PARTS["winter"]], cut[2:][:, z.PARTS["winter"]])      # measured low in winter: it stays low
    assert np.allclose(Q[2:][:, z.PARTS["spring"]], old[2:][:, z.PARTS["spring"]])      # nothing measured in spring: the page's


def test_a_closed_gauge_is_never_read(tmp_path):
    z, s = load(tmp_path), river()
    shut = sorted(z.closed.still())
    if not shut:
        return
    old, cut = flows(s)
    raw = records(tmp_path, shut[-1], 25., (1, 2, 3))
    os.chdir(tmp_path)
    try:
        Q, own = z.keep(s, cut, old, z.loses(s), raw)
    finally:
        os.chdir(was)
    assert np.allclose(Q[2:][:, z.PARTS["winter"]], old[2:][:, z.PARTS["winter"]])
