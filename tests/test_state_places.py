"""The low flows other agencies' crews measured (data/state_flows.csv.gz) as places of handflow.py: each on the creek its
station's name gives, or nowhere; none where USGS has one; no copy of USGS's own figure, no flood, no "0" of an agency that
writes whole cfs; below a dam for its own stretch only; one day alone dries no creek; and nothing the score reads changes."""
import contextlib, io, os, sys, tempfile
import numpy as np, pandas as pd, geopandas as gpd

os.environ.setdefault("AREA", "ne_ct")
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, f"{HERE}/../scripts")
src = open(f"{HERE}/test_handflow.py").read()
ns = {"__file__": f"{HERE}/test_handflow.py"}
exec(src[:src.index("def made(")] + src[src.index("def made("):].split("\n\n\n")[0], ns)
H, made, CRS = ns["H"], ns["made"], ns["CRS"]

# ---- the creek a station's name gives
gives = lambda station, reach: (lambda k, w: bool(k) and (H._of(w, H.creek(reach)) or H._spelled(w, H.creek(reach)) if k == "creek" else H._coded(w, H.creek(reach))))(*H.its_creek(station))
for station, reach in (("Fishing Creek Lower", "Fishing Creek"), ("Nans Branch Site 1", "Nans Branch"), ("White Oak Run (lower)", "Whiteoak Run"),
                       ("MILL LANE BRIDGE OVER VALLEY CREEK", "Valley Creek"), ("CLOV15.7", "Clover Creek"), ("KTTL 23.5", "Kettle Creek"),
                       ("MRW23 - GREYS RIVER", "Greys River"), ("Lower Pacific Creek at Bridge", "Pacific Creek"), ("S TOE RIV AT SR 1168", "South Toe River"),
                       ("East Fork Sinnemahoning", "East Fork Sinnemahoning Creek"), ("CARTOOGACHAYE CRK AT US 441", "Cartoogechaye Creek"),
                       ("BUTTE CR", "Butte Creek"), ("N FK DEEP CR AT CR 12", "North Fork Deep Creek")):
    assert gives(station, reach), (station, reach, H.its_creek(station))
for station, reach in (("Little Fishing Creek", "Fishing Creek"), ("Fishing Creek Left Branch", "Fishing Creek"), ("UNT Lick Run", "Lick Run"),
                       ("Trib Naaman Creek @ Foulk Rd.", "Naaman Creek"), ("Rt. 701 Br. at Cooks Creek Park", "Cooks Creek"), ("ROUTE 11 BRIDGE", "Cooks Creek"), ("BUTTE CR 12", "Butte Creek"),
                       ("RT. 60 AT BENT CREEK", "Bent Creek"), ("Darby Creek", "Dick Creek"), ("North Fork Potts Creek", "South Fork Potts Creek"),
                       ("Mill Run", "Hill Run"), ("MILL 2.6", "Moosic Lake Creek"), ("ABOVE ALL MINES", "Contrary Creek"), ("", "Fishing Creek"), (np.nan, "Fishing Creek")):
    assert not gives(station, reach), (station, reach, H.its_creek(station))
print("a station stands on the creek its name gives: OK")

# ---- a made-up map (test_handflow.py's), its creeks named, and a table of the states' days
d, s, low = made()
s["name"] = ["Big River"] * 2 + [f"{a}{b}er Run" for a in ("Al", "Bo", "Ced", "Dra", "El") for b in ("d", "f", "g", "k", "l", "m", "n", "p")]
s["q_ann_cfs"] = s.dry_cfs * 8.0
hand = pd.read_csv(f"{d}/{H.HAND}", dtype={"site_no": str})
hand = hand[~hand.site_no.isin([f"02{i:06d}" for i in range(17, 27)])]           # (creeks 17 to 26: USGS was never there)
hand.to_csv(f"{d}/{H.HAND}", index=False)
_g = gpd.read_file(f"{d}/gauge_sites.gpkg").to_crs(4326).assign(lat=lambda x: x.geometry.y, lon=lambda x: x.geometry.x)
_ran = H.Index(pd.read_csv(f"{d}/gauges_daily.csv.gz", dtype={"site_no": str}, parse_dates=["date"]), _g).at(_g.lat.mean(), _g.lon.mean(), pd.to_datetime(hand.date))
days = sorted(hand.date[np.abs(_ran) < 0.25].unique())[:12]              # (days the gauges ran near their usual low)
assert len(days) == 12
at = lambda i, off=0: gpd.GeoSeries([s.geometry[i + 2].interpolate(1000 + off)], crs=CRS).to_crs(4326)[0]


def table(*places):
    """places: (id, creek i, station's name or None for the creek's own, flows, more) -> the file's rows"""
    rows = []
    for k, i, name, flows, *more in places:
        p, m = at(i), more[0] if more else {}
        for day, v in zip(m.get("days", days), flows):
            rows.append(dict(place=k, map="x", name=name or s["name"][i + 2], lat=p.y, lon=p.x, date=day, cfs=v,
                             how=m.get("how", "measured"), source=m.get("source", "Some State Water Board  (State)"), drainage_sqmi=np.nan))
    f = f"{tempfile.mkdtemp()}/state_flows.csv.gz"
    pd.DataFrame(rows).to_csv(f, index=False)
    who = sorted({H.program(k) for k, *_ in places})
    pd.DataFrame(dict(program=who, counts=[{"BAD": "no", "OWN": H.OWN}.get(w, "yes") for w in who])).to_csv(f.replace("state_flows.csv.gz", "state_flow_programs.csv"), index=False)
    return f


def cards(f, s=s, d=d):
    was = H.states.__defaults__
    H.states.__defaults__ = (f, None)
    try:
        with contextlib.redirect_stdout(io.StringIO()) as said:
            return H.on_cards(s, d).set_index("sid"), said.getvalue()
    finally:
        H.states.__defaults__ = was


none, _ = cards("/no/such/file")
z, said = cards(table(("A", 20, None, [low[20]] * 5), ("B", 21, "Trib of " + s["name"][23], [9, 9, 9]), ("C", 3, None, [low[3] * 4] * 5),
                      ("D", 22, None, [60.0] * 4), ("E", 23, None, [low[23]] * 4, dict(how="estimated")), ("F", 24, "Route 9 Bridge", [low[24]] * 4)))
a = z.loc["a:c20"]
assert a.low_from == "state" and abs(np.log(a.low_cfs / low[20])) < np.log(1.5), (a.low_from, a.low_cfs, low[20])        # (the days ran up to x1.22 off the usual)
assert a.low_note.startswith("measured by the Some State Water Board on 5 summer days, ") and "(" not in a.low_note, a.low_note
for k in ("a:c21", "a:c3", "a:c22", "a:c23", "a:c24"):
    assert z.low_from[k] != "state" and "Water Board" not in str(z.low_note[k]), (k, z.loc[k])
assert "1 other agencies' crews did" in said and "2 (their names don't say which creek, or not where on it)" in said and "1 (measured only while it ran over its yearly mean)" in said and "1 (USGS measured there)" in said, said
same = [c for c in s.columns if c not in ("sid", "low_cfs", "low_cfs_dry", "geometry")]
pd.testing.assert_frame_equal(pd.DataFrame(z[same]), pd.DataFrame(s.set_index("sid")[same]), check_like=True)
print("a state's place speaks for its creek; a tributary, a road, a flood, a guess and USGS's own place don't: OK")

# ---- a station known to a quarter mile only: within that of its creek, and not where a side creek comes in; its own drainage decides
import geopandas as _g
from shapely.geometry import LineString as _L, Point as _P
three = np.array([_L([(0, 0), (1000, 0)]), _L([(1000, 0), (2000, 0)]), _L([(1000, 0), (1000, 900)])], object)
own, ka3 = np.array(["MILL CREEK", "MILL CREEK", "SIDE CREEK"], object), np.array([10.0, 20.0, 10.0])
st = lambda x, y, off, sq=np.nan: H.on_the_map(_g.GeoDataFrame(dict(name=["MILL CR"], off_m=[off], drainage_sqmi=[sq]), geometry=[_P(x, y)], crs=CRS), own, three, ka3)[0]
assert st(300, 100, np.nan) == 0 and st(300, 250, np.nan) == -1 and st(300, 250, 285) == 0 and st(300, 400, 285) == -1
assert st(990, 200, 285) == -1 and st(990, 100, np.nan) == 0 and st(990, 200, 285, 20 / 2.58999) == 1 and st(300, 100, np.nan, 90) == -1
print("a station known to a quarter mile stands on its creek, or nowhere: OK")

# ---- a program's places count only where its readings stood the test against the gauges, all programs' alike
ok = table(("GOOD-1", 20, None, [low[20]] * 5), ("BAD-1", 21, None, [low[21]] * 5), ("BAD-2", 22, None, [low[22]] * 5))
z, said = cards(ok)
assert z.low_from["a:c20"] == "state" and not z.low_from[["a:c21", "a:c22"]].eq("state").any() and "2 (their program's readings failed the test" in said, said
os.remove(ok.replace("state_flows.csv.gz", "state_flow_programs.csv"))
z, said = cards(ok)
assert not z.low_from.eq("state").any() and "3 (their program's readings failed" in said, "a program nobody tested counts"
have = pd.read_csv(f"{HERE}/../data/state_flow_programs.csv")
assert set(have.program) & {H.program(k) for k in pd.read_csv(H.STATES, dtype={'place': str}).place} and have.counts.isin(["yes", "no", H.OWN]).all() and "WVDEP_WIB_WQX" not in H.sound(H.STATES)
sys.path.insert(0, f"{HERE}/../tools")
import stateflow_programs as T
g = pd.DataFrame(dict(x=[0.0, 5e4, 100.0], y=0.0, km2=[100.0, 100.0, 10.0]), index=["near", "far", "same"])
dv = pd.DataFrame(dict(near=[10.0, np.nan], far=[30.0, 20.0], same=[5.0, 5.0]), index=["2020-08-01", "2020-08-02"])
t = pd.DataFrame(dict(x=100.0, y=0.0, km2=10.0, date=["2020-08-01", "2020-08-02", "2020-08-03"], cfs=[1.0, 20.0, 1.0]))
off, _ = T.against(t, dv, g)            # (the nearest gauge with a value that day; not the one on the same spot)
near_ = T.against(t.assign(x=1000.0), dv.drop(columns="same"), g.drop("same"))[0]
assert np.allclose(near_[:2], [0.0, np.log(10)]) and np.isnan(near_[2]) and np.isnan(off[2]), (off, near_)
n = 100
a = pd.concat([pd.DataFrame(dict(who=w, place=[f"{w}-{i}" for i in range(n)], date="2020-08-01", off=[3.0] * k + [0.1] * (n - k), area="x", reading=0.0, gauge=0.0))
               for w, k in (("USGS", 6), ("staff", 8), ("volunteers", 25))] + [pd.DataFrame(dict(who="few", place=list("abc"), date="2020-08-01", off=0.0, area="x", reading=0.0, gauge=0.0))])
assert T.judge(a).set_index("program").counts.to_dict() == dict(USGS="yes", staff="yes", volunteers="no", few="no")
# (one that fails with days as steady as USGS's own, at places enough, counts on its own stretches: its creeks are unlike the gauged ones)
def days_at(who, places, step, off):
    return pd.concat([pd.DataFrame(dict(who=who, place=f"{who}-{i}", date=["2020-08-01", "2020-08-09", "2020-09-01"], off=[off, off + step, off - step], area="x", reading=0.0, gauge=0.0)) for i in range(places)])
a = pd.concat([days_at("USGS", 60, 0.5, 0.0), days_at("steady", 25, 0.3, -3.0), days_at("wild", 25, 1.5, -4.0), days_at("few places", 10, 0.3, -3.0)])
assert T.judge(a).set_index("program").counts.to_dict() == {"USGS": "yes", "steady": H.OWN, "wild": "no", "few places": "no"}
print("a program that fails the test against the gauges has no place, or its own stretch: OK")

# ---- a copy of USGS's figure of the day is no measurement: a gauge's own flow, read off for a water sample
g = pd.read_csv(f"{d}/gauges_daily.csv.gz", dtype={"site_no": str})
g = g[g.site_no.eq("01000001")].set_index("date").cfs
p = gpd.GeoSeries([s.geometry[1].interpolate(500)], crs=CRS).to_crs(4326)[0]
f = table(("G", 20, "Big River above Town", [g[x] for x in days[:4]]))
t = pd.read_csv(f).assign(lat=p.y, lon=p.x)
t.to_csv(f, index=False)
z, said = cards(f)
assert "1 (every day of it is USGS's own figure)" in said and not z.low_from.eq("state").any(), said
t.assign(cfs=t.cfs * 1.2).to_csv(f, index=False)
assert "own figure" not in cards(f)[1]
print("a copy of USGS's figure is left out: OK")

# ---- two stations of one spot are one place, by both names
z, said = cards(table(("A", 20, None, [low[20]] * 3), ("A2", 20, None, [low[20]] * 2, dict(days=days[3:5], source="River Commission"))))
assert "1 other agencies' crews did" in said and "the Some State Water Board and the River Commission on 5 summer days" in z.low_note["a:c20"], z.low_note["a:c20"]
print("stations of one spot are one place: OK")

# ---- an agency that writes whole cfs: its 0 is no dry creek, its 40 is a flow
z, said = cards(table(("W", 20, None, [0, 0, 1, 0, 0, 1]), ("W2", 1, "Big River", [3, 4])))
assert "1 (too little water for flows written in whole cfs)" in said and z.low_from["a:c20"] != "state" and z.low_note.isna()["a:c20"], said
print("whole cfs say nothing of a small creek: OK")

# ---- one day alone never brings a card under 0.1 cfs; days enough may
one = cards(table(("Z", 20, None, [0.0]), ("Q", 21, None, [0.123])))[0].loc["a:c20"]
assert one.low_cfs >= H.DRY - 0.005 and "on one summer day" in one.low_note and one.low_note.endswith("no flow"), (one.low_cfs, one.low_note)
more = cards(table(("Z", 20, None, [0.0] * 5), ("Q", 21, None, [0.123])))[0].loc["a:c20"]
assert H.LEAST <= more.low_cfs < H.DRY and more.water_class == "year-round", more.low_cfs
print("one day alone dries no creek: OK")

# ---- nor do the places around: the trend and the learned figure stop at 0.1 cfs where the model has more; its own river line's places don't
n = 12
Q = pd.DataFrame(dict(kind="hand", free=True, est=-2.0, ours=0.0, ln_ka=np.log(np.linspace(5, 40, n)), carb=0.0, path=np.arange(1.0, n + 1), x=np.arange(n) * 3e4, y=0.0, n=9, keep=0.0, dam="|"))
R = pd.DataFrame(dict(ok=True, free=True, ours=np.log([5.0, 0.3, 0.3, 0.08]), ln_ka=np.log([20.0, 1.0, 5.0, 1.0]), carb=0.0, path=[np.nan, np.nan, 1.0, np.nan], x=0.0, y=0.0, keep=0.0, dam="|"))
c, least = H.around(R, Q, dict(trend=True, line=True))
free_ = H.predict(H.fit(Q, True, True), R)
f_ = np.exp(R.ours + c)
assert np.isclose(f_[0], np.exp(free_[0]) * 5) and np.exp(R.ours + free_)[1] < 0.1 and np.isclose(f_[1], 0.1) and f_[3] < 0.08, (f_, np.exp(R.ours + free_))
by_line = np.exp(R.ours + H.around(R, Q, dict(trend=False, line=True))[0])
assert by_line[2] < 0.1 and np.allclose(by_line[[0, 1, 3]], np.exp(R.ours[[0, 1, 3]])), by_line
print("the places around dry no creek: OK")

# ---- where our own marks call a creek spring-fed, USGS's places alone speak as they did before the states' came
g = f"{tempfile.mkdtemp()}/springs.csv"
pd.DataFrame(dict(lat=[at(5).y, at(9).y], lon=[at(5).x, at(9).x], cfs=[2.0, 0.02])).to_csv(g, index=False)
m = s.to_crs(CRS).assign(carb_ws=[0.0] * (len(s) - 1) + [0.5])
down = np.where(np.arange(len(s)) == 7, 8, -1)               # (its creek runs on into the next one)
flow = np.where(np.arange(len(s)) == 8, 40.0, 4.0)
k = H.springs(m, flow, down, g)
assert k[7] == 1 and np.isclose(k[8], 2.0 / 40 / H.FED) and k[-1] == 1 and not np.delete(k, [7, 8, len(s) - 1]).any(), k.nonzero()
assert np.allclose(H.springs(m.assign(carb_ws=0.3), flow, down, g + "x"), 0.5), "limestone counts by its share"
f, was = table(*[(f"A{i}", i, None, [low[i] / 4] * 6) for i in range(19, 25)]), H.springs
try:
    H.springs = lambda s, *_: (np.arange(len(s)) == 30).astype(float)
    z = cards(f)[0]
finally:
    H.springs = was
w = cards(f)[0]
assert z.low_cfs.iloc[30] == none.low_cfs.iloc[30] != w.low_cfs.iloc[30] and np.allclose(z.low_cfs.drop(z.index[30]), w.low_cfs.drop(z.index[30])), (z.low_cfs.iloc[30], none.low_cfs.iloc[30], w.low_cfs.iloc[30])
print("a spring-fed creek keeps to USGS's places: OK")

# ---- below a dam it speaks for its own stretch and for no other
x = s.copy()
its = [f"a:c{i}" for i in range(19, 25)]
x.loc[x.sid.isin(its), "below_dam"] = "at High Lake"
q = lambda f, s: cards(f, s)[0]
f = table(*[(f"A{i}", i, None, [low[i] / 4] * 6) for i in range(19, 25)])
z, w = q(f, x), q("/no/such/file", x)
assert z.low_from[its].eq("state").all() and np.allclose(z.low_cfs.drop(its), w.low_cfs.drop(its)), "a place below a dam moves other creeks"
z = q(f, s)
assert (z.low_cfs[["a:c17", "a:c18", "a:c25", "a:c26"]] < none.low_cfs[["a:c17", "a:c18", "a:c25", "a:c26"]]).all(), "a free creek's place tells nothing of the others"
z = q(table(*[(f"OWN-{i}", i, None, [low[i] / 4] * 6) for i in range(19, 25)]), s)
assert z.low_from[its].eq("state").all() and (z.low_cfs[its] < none.low_cfs[its] / 2).all() and np.allclose(z.low_cfs.drop(its), none.low_cfs.drop(its)), "a program that counts on its own stretch moves other creeks"
print("a place below a dam, or of a program that counts there only, speaks for its own stretch only: OK")

# ---- the learned flow is judged by places its trees never saw: a state's place they weren't grown with has no say
t = pd.DataFrame(dict(kind=["hand"] * 40 + ["state"] * 5, free=True, learned=[0.0] * 40 + [np.nan] * 5, learned_sq=[0.0] * 40 + [np.nan] * 5, est=0.0, ours=1.0, ln_ka=3.0, carb=0.0,
                      path=np.arange(45.0), x=np.arange(45) * 5e4, y=0.0, ka=20.0, n=5, keep=0.0, dam="|", spread=np.nan))
on, rows = H.gate_learned(t, False, False)
assert on and [r[0] for r in rows] == ["river", "whole square", "alone"] and all(r[1] == 40 for r in rows), rows
far = t.assign(learned_sq=t.learned + 3.0)          # (no gain with the square hidden: not used)
assert not H.gate_learned(far, False, False)[0]
print("the learned flow has to win with whole rivers and whole squares hidden: OK")

# ---- a trend that hangs on places measured on one day only is none
t = pd.DataFrame(dict(kind=["hand"] * 7 + ["state"], free=True, learned=np.nan, learned_sq=np.nan, est=[0.1, -0.1, 0.1, -0.1, 0.1, -0.1, 0.1, 0.0], ours=1.0, ln_ka=3.0, carb=0.0, name="X CREEK",
                      path=np.arange(8.0), x=np.arange(8) * 5e4, y=0.0, ka=20.0, n=5, keep=0.0, dam="|", spread=np.nan, site=list("abcdefgh")))
assert H.gate(t)["trend"] and H.gate(t.assign(n=[5] * 7 + [1]))["trend"] and not H.gate(t.assign(n=[5] * 4 + [1] * 4))["trend"]
print("no map's trend by single visits: OK")

# ---- days that lie far apart weigh less
v = H.per_visit(pd.DataFrame(dict(n=[5, 5, 5, 1], spread=[0.1, 1.5, np.nan, np.nan])))
assert v[0] < H.HP["visit"] < v[1] and v[2] == v[3] == H.HP["visit"]
print("a place whose days agree weighs more: OK")
