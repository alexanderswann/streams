"""scripts/flowest.py: one stretch, one day, the live gauges -> cfs with a range. On a small made-up map: what is measured is
said as measured, nothing is estimated where the water is a man's choice, the neighbours' news moves the estimate, and an
estimate never says a creek is dry."""
import base64, gzip, json, os, sys
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import flowest

LIKE = dict(miles=60.0, size=13.8, warmth=3.1, rain=.36, noise=.08, mean=4.0, reach=60.0, river=.25, river_size=3.0)
ROWS = """sid,l,s,k,x,y,o,a,t,p,v,w,f
m:s0,300,0,0,0,38.00,-79.00,400,100,700,1,,0
m:s1,300,0,1,0,38.01,-79.01,400,100,700,0,,0
m:s2,300,0,0,1,38.02,-79.02,600,100,700,0,d,0
m:s3,-900,0,1,0,38.03,-79.03,0,100,700,0,,0
m:s4,0,0,1,0,38.04,-79.04,200,100,700,0,,250
m:s5,300,0,1,0,38.05,-79.05,450,100,700,2,,0
"""


def made(tmp, **more):
    year = [int(100 * np.log(20))] * 24
    gauge = lambda lat, lon, sid="", river=0, warm=10.0, rain=7.0: [lat, lon, 4.0, warm, rain, sid, year, river]
    cell = [[[.5, 1.8], [.6, 1.6], [.5, 2.]]] * 2
    j = dict(shapes=[[0] * 24], range=[[cell] * 4] * 2, still=[[[[[.2, 5.]] * 3] * 2] * 4] * 2, sq_mi=[5, 15, 100], water=[-.25, .25], like=LIKE,
             share=dict(range=[[[[[.7, 1.4]] * 3] * 3] * 2] * 3, sq_mi=[15, 100], water=[-.25, .25], third=[25, 50]), test=dict(gauges=12, within50=70), gauges={"01": gauge(38.0, -79.0, "m:s0", 1), "02": gauge(38.1, -79.1, "", 2), "03": gauge(38.2, -79.0), "04": gauge(37.9, -79.1)}, **more)
    json.dump(j, open(tmp / "made_flow.json", "w"))
    (tmp / "made_flow.csv.gz.b64").write_text(base64.b64encode(gzip.compress(ROWS.encode())).decode())
    return flowest.Flow(str(tmp), "made")


LIVE = {"01": 20.0, "02": 20.0, "03": 20.0, "04": 20.0}


def test_a_live_gauge_on_the_stretch_is_measured(tmp_path):
    v = made(tmp_path).at("m:s0", "2026-08-14", LIVE)
    assert v["how"] == "measured" and v["cfs"] == v["low"] == v["high"] == 20.0


def test_an_estimate_has_a_range_around_it(tmp_path):
    v = made(tmp_path).at("m:s1", "2026-08-14", LIVE)
    assert v["how"] == "estimated" and v["low"] < v["cfs"] < v["high"]
    assert abs(v["cfs"] - np.exp(3)) < .5                      # the gauges stand at their usual: so does the creek


def test_the_neighbours_news_moves_it(tmp_path):
    f = made(tmp_path)
    dry, wet = ({k: q for k in LIVE} for q in (5.0, 80.0))
    a, b, c = (f.at("m:s1", "2026-08-14", v)["cfs"] for v in (dry, LIVE, wet))
    assert a < .4 * b and c > 2.5 * b


def test_a_gauge_on_its_own_river_weighs_more(tmp_path):
    f = made(tmp_path)
    loud = lambda s: f.at("m:s5", "2026-08-14", dict(LIVE, **{s: 80.0}))["cfs"]
    assert loud("02") > 1.1 * loud("03")


def test_none_below_a_dam_and_it_says_why(tmp_path):
    v = made(tmp_path).at("m:s2", "2026-08-14", LIVE)
    assert v["cfs"] is None and v["how"] == "none" and "dam" in v["why"]


def test_without_live_gauges_the_usual_with_a_wider_range(tmp_path):
    f = made(tmp_path)
    a, b = f.at("m:s1", "2026-08-14", {}), f.at("m:s1", "2026-08-14", LIVE)
    assert a["how"] == "estimated" and "no live gauges" in a["why"]
    assert a["high"] / a["low"] > b["high"] / b["low"]


def test_an_estimate_never_says_dry(tmp_path):
    v = made(tmp_path).at("m:s3", "2026-08-14", LIVE)
    assert v["cfs"] > 0 and v["high"] > 0 and v["how"] == "estimated" and "dry" not in v["why"]


def test_never_under_what_the_springs_give(tmp_path):
    v = made(tmp_path).at("m:s4", "2026-08-14", {k: 2.0 for k in LIVE})
    assert v["low"] >= 2.5 and v["cfs"] >= 2.5


def test_no_figure_on_a_small_creek_or_an_untested_map(tmp_path):
    f = made(tmp_path)
    assert f.at("m:s1", "2026-08-14", LIVE)["figure"] is True          # 21 sq mi
    assert f.at("m:s3", "2026-08-14", LIVE)["figure"] is False         # under 1
    f.j["test"]["small"] = dict(gauges=8, within50=60)
    assert f.at("m:s3", "2026-08-14", LIVE)["figure"] is True          # small creeks that stood their own test
    f.j["test"] = dict(gauges=12, within50=59)
    assert f.at("m:s1", "2026-08-14", LIVE)["figure"] is False


def test_a_hidden_gauge_is_not_heard(tmp_path):
    f = made(tmp_path)
    loud = dict(LIVE, **{"01": 500.0})
    assert f.at("m:s0", "2026-08-14", loud, hide=("01",))["how"] == "estimated"
    assert abs(f.at("m:s0", "2026-08-14", loud, hide=("01",))["cfs"] - f.at("m:s0", "2026-08-14", LIVE, hide=("01",))["cfs"]) < 1e-9


def test_the_share_of_the_usual_and_whether_it_rises(tmp_path):
    f = made(tmp_path)
    v = f.at("m:s1", "2026-08-14", {k: 40.0 for k in LIVE}, before=LIVE)
    assert 1.8 < v["share"] < 2.1 and v["share_low"] < v["share"] < v["share_high"] and v["rise"] > 1.8
    assert abs(v["cfs"] / v["usual"] - v["share"]) < 1e-6
    assert abs(f.at("m:s0", "2026-08-14", {k: 40.0 for k in LIVE})["share"] - 2) < .05          # its own gauge


def test_not_known_is_none(tmp_path):
    f = made(tmp_path)
    for v in (f.at("m:s2", "2026-08-14", LIVE), f.at("m:s1", "2026-08-14", {})):                 # below a dam; no live gauge answers
        assert v["share"] is None and v["share_low"] is None and v["rise"] is None
    assert f.at("m:s1", "2026-08-14", {})["usual"] > 0


def test_one_open_gauge_is_enough_for_the_share(tmp_path):
    f = made(tmp_path)
    one = dict(list(LIVE.items())[:1])
    v = f.at("m:s1", "2026-01-14", {k: 40.0 for k in one})
    assert v["share"] > 1 and v["share_low"] < v["share"] < v["share_high"] and "1 live gauge," in v["why"]
    w = f.at("m:s1", "2026-01-14", {k: 40.0 for k in LIVE})
    assert v["high"] / v["low"] >= w["high"] / w["low"]


def test_small_creeks_get_a_range_alone_until_their_own_test_is_good(tmp_path):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "flow_model"))
    import train
    assert train.alone(dict(small=dict(gauges=5, within50=90), least=3.8)) == dict(alone=15, untested=3.8)     # too few gauges
    assert train.alone(dict(small=dict(gauges=9, within50=59))) == dict(alone=15)
    assert train.alone(dict(small=dict(gauges=8, within50=60), least=1.5)) == dict(untested=1.5)
    assert train.alone(None) == dict(alone=15)                 # a map without a test of its own


def test_the_wading_words_take_the_wider_top(tmp_path):
    high = {k: 80.0 for k in LIVE}
    v = made(tmp_path).at("m:s1", "2026-08-14", high)
    assert v["wade"] == v["high"]                              # a table without wading tops: the range's own
    top = lambda t: dict(sq_mi=[5, 25, 100], top=[[[[t] * 3] * 2] * 4] * 2)
    w = made(tmp_path, wade=top(6.0)).at("m:s1", "2026-08-14", high)
    assert abs(w["wade"] - 6 * w["cfs"]) < 1e-6 and w["high"] == v["high"]      # the card's range stays as it was
    assert made(tmp_path, wade=top(1.0)).at("m:s1", "2026-08-14", high)["wade"] == v["high"]      # never milder than the range


def test_a_table_goes_to_a_new_build_by_place_never_by_number(tmp_path):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "flow_model"))
    import carry
    import shapely
    line = lambda x, y, n=1000: shapely.LineString([(x, y), (x + n, y)])
    table = lambda rows: pd.DataFrame(rows, columns=["sid", "name", "area_full_km2", "len_m"])
    old = table([("m:s0", "Mill Creek", 10., 1000), ("m:s1", "Big River", 900., 1000), ("m:s2", None, 2., 1000), ("m:s3", "Long Run", 30., 1000), ("m:s4", "Long Run", 31., 1000)])
    ga = np.array([line(0, 0), line(0, 2000), line(0, 40), line(0, 5000), line(1000, 5000)])
    new = table([("m:s0", "Big River", 902., 1000), ("m:s1", "Mill Creek", 10.1, 1000), ("m:s2", "Long Run", 30.5, 1000), ("m:s3", "Far Creek", 10., 1000), ("m:s4", "Mill Creek", 60., 1000)])
    gb = np.array([line(0, 2600), line(0, 10), line(500, 5000), line(0, 9000), line(0, 5)])
    m = carry.match((old, ga), (new, gb))
    assert m[0] == 1                       # a big river drawn 2,000 ft beside its old line, the drainage the same
    assert m[1] == 0                       # not the small creek 100 ft away, though that is near enough too
    assert m[2] in (3, 4)                  # only the cut between two stretches moved
    assert m[3] == m[4] == -1              # a creek nobody had; the same place but another size


def test_the_range_stays_with_the_usual_flow_it_was_told_for():
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "flow_model"))
    import train
    R = dict(range=["new"] * 4, still=["a", "b", "c", "widest"], sq_mi=[5, 15, 100], inside=.8, water=[-.25, .25])
    old = dict(range=["plain", "limestone"], sq_mi=[5, 25, 100], inside=.76)
    a, t, yes = train.kept(R, old, dict(usual="before", wide=1.4))
    assert yes and a["range"] == old["range"] and a["sq_mi"] == [5, 25, 100] and a["still"] == ["widest"] * 2 and t["wide"] == 1.0 and a["water"] == R["water"]
    for usual in ("new", "half"):
        a, t, yes = train.kept(R, old, dict(usual=usual, wide=1.4))
        assert not yes and a is R and t["wide"] == 1.4


def test_the_cards_low_stands():
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "flow_model"))
    import train
    Q = np.log(np.full((4, 24), 5.0))
    Q[:, 16] = np.log(1.0)
    n = train.on_cards(Q, np.array([2.0, .4, np.nan, 3.0]), np.array([False, False, False, True]))
    assert n == 2 and np.allclose(np.exp(Q[:, 12:20].min(1)), [2.0, .4, 1.0, 1.0]) and np.isclose(np.exp(Q[0, 0]), 6.0)


def test_place_is_whole_at_the_middle_of_each_half_month():
    assert flowest.place("2026-01-08") == 0 and flowest.place("2026-01-23") == 1 and flowest.place("2026-08-08") == 14


if __name__ == "__main__":
    import inspect, pathlib, tempfile
    for name, t in sorted((k, v) for k, v in globals().items() if k.startswith("test_")):
        t(*([pathlib.Path(tempfile.mkdtemp())] if inspect.signature(t).parameters else []))
        print("ok ", name)
