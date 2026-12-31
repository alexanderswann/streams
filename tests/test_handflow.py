"""The low flow a card shows, corrected by what USGS measured (handflow.py; Laurelly Fork read 2.39 cfs where eight summer
visits found 0.12 to 1.5, 2026-12-29). On a made-up map here: forty creeks the flow model reads three times too high, most
measured by hand, and a river with a gauge. The cards of the creeks nobody measured come down too, the river's follow its
gauge, a flood isn't taken for a low flow, a record from before a dam says nothing below it, a creek is never shown dry,
a map whose hidden places don't gain keeps its figures, and the class and the score's own flow never change. A figure is
held to what was measured on its own stretch, limestone or not; an empty limestone share is none; and every gauge
downloaded is read, or named with its reason."""
import ast, contextlib, io, os, re, shutil, sys, tempfile, types
import numpy as np, pandas as pd, geopandas as gpd, shapely.affinity
from shapely.geometry import LineString, Point

os.environ.setdefault("AREA", "ne_ct")
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, f"{HERE}/../scripts")
import handflow as H, measuredwords
from config import CRS

rng = np.random.default_rng(3)
X0, Y0, KM = 700000.0, 4600000.0, 1000.0


def made(high=3.0, scatter=0.0, flood=False):
    """A flow folder and its reaches: creek i (6 km2, its own river line) at (3 i km, 10 (i % 4) km); the model reads them
    `high` times too high; the creeks differ from it by `scatter` (ln), by chance. The river (path 1) has two reaches and a gauge 1.2 times its model figure."""
    d = tempfile.mkdtemp()
    days = pd.date_range("2008-01-01", "2024-12-31")
    season = 1 + 0.8 * np.cos((days.day_of_year.to_numpy() - 60) / 365 * 2 * np.pi)           # low in early September
    year = np.exp(0.25 * rng.standard_normal(30))[days.year - 2008]
    river = [LineString([(X0 - 5000, Y0 + 5 * KM * i), (X0 - 5000, Y0 + 5 * KM * (i + 1))]) for i in range(2)]
    creeks = [LineString([(X0 + 3 * KM * i, Y0 + 10 * KM * (i % 4)), (X0 + 3 * KM * i, Y0 + 10 * KM * (i % 4) + 2 * KM)])
              for i in range(40)]
    low = 0.5 * np.exp(0.2 * rng.standard_normal(40))                                       # their real usual low, cfs
    model, low = low * high, low * np.exp(scatter * rng.standard_normal(40))
    mids = [ln.interpolate(0.5, normalized=True) for ln in river + creeks]
    s = gpd.GeoDataFrame({
        "sid": [f"a:r{i}" for i in range(2)] + [f"a:c{i}" for i in range(40)], "comid": np.arange(1.0, 43.0),
        "area_full_km2": [200.0, 210.0] + [6.0] * 40, "area_km2": [200.0, 210.0] + [6.0] * 40, "flow_src": "model",
        "dry_cfs": [15.0, 15.7, *np.round(model, 2)], "dry_cfs_drought": [9.0, 9.4, *np.round(model * .6, 2)],
        "below_dam": None, "below_div": None, "carb_ws": 0.0, "water_class": "year-round", "flow_from": None,
        "fish_score": 50.0}, geometry=river + creeks, crs=CRS)
    s["low_cfs"], s["low_cfs_dry"] = s.dry_cfs, s.dry_cfs_drought
    v2 = gpd.GeoDataFrame({"comid": s.comid.astype(int), "totdasqkm": s.area_km2, "ftype": "StreamRiver", "divergence": 0,
                           "streamcalc": 1, "streamorde": 1, "dnminorhyd": 0, "hydroseq": s.comid, "dnhydroseq": 0, "qe_ma": 1.0}, geometry=s.geometry, crs=CRS)
    v2.to_file(f"{d}/nhdplus_v2.gpkg")
    pd.DataFrame({"comid": v2.comid, "levelpathi": [1, 1, *range(3, 43)]}).to_csv(f"{d}/nhdplus_v2_paths.csv", index=False)
    # three index gauges: the river's own, and two outside the drawn creeks
    at = [mids[1], Point(X0 + 30 * KM, Y0 + 60 * KM), Point(X0 + 60 * KM, Y0 - 20 * KM)]
    base = {"01000001": 210.0, "01000002": 90.0, "01000003": 150.0}
    dv = pd.concat([pd.DataFrame({"site_no": k, "date": days.strftime("%Y-%m-%d"),
                                  "cfs": np.round(a * 0.45 * season * year * np.exp(0.05 * rng.standard_normal(len(days))), 2)})
                    for k, a in base.items()])
    dv.to_csv(f"{d}/gauges_daily.csv.gz", index=False)
    gpd.GeoDataFrame({"site_no": list(base), "station_nm": ["BIG R AT TOWN", "OTHER R", "THIRD R"],
                      "drain_area_va": [f"{a / 2.58999:.2f}" for a in base.values()], "begin_date": "1931-10-01",
                      "end_date": "2024-12-31"}, geometry=at, crs=CRS).to_file(f"{d}/gauge_sites.gpkg")
    # visits on 30 of the creeks, on days the gauges ran near their usual low
    f = pd.Series(season * year, index=days)
    usual = f[(f.index.month >= 7) & (f.index.month <= 10)].resample("MS").mean().dropna()
    usual = usual[usual > 0].groupby(lambda t: t.year).min().median()
    near = f[(f.index.month.isin([8, 9])) & (abs(np.log(f / usual)) < 0.3)].index
    rows, sites = [], []
    for i in range(30):
        p = gpd.GeoSeries([mids[i + 2]], crs=CRS).to_crs(4326)[0]
        sites.append(dict(site_no=f"02{i:06d}", name=f"CREEK {i} NEAR TOWN", lat=p.y, lon=p.x, area_km2=6.0))
        for t in rng.choice(near, 4, replace=False):
            t = pd.Timestamp(t)
            rows.append(dict(site_no=f"02{i:06d}", date=f"{t:%Y-%m-%d}", cfs=round(low[i] * f[t] / usual, 3)))
        if flood and i == 0:
            rows.append(dict(site_no="02000000", date=f"{near[0]:%Y-%m-%d}", cfs=900.0))
    pd.DataFrame(rows).to_csv(f"{d}/{H.HAND}", index=False)
    pd.DataFrame(sites).to_csv(f"{d}/{H.SITES}", index=False)
    pd.DataFrame(columns=["site_no", "date", "cfs"]).to_csv(f"{d}/{H.SHORT}", index=False)
    return d, s, low


def cards(s, d):
    with contextlib.redirect_stdout(io.StringIO()) as said:
        return H.on_cards(s, d), said.getvalue()


# ---- the creeks nobody measured come down with the measured ones; the river goes by its gauge
d, s, low = made(flood=True)
z, said = cards(s, d)
creek, seen = z.sid.str.contains(":c"), z.sid.isin([f"a:c{i}" for i in range(30)])
off = np.log(z.low_cfs[creek] / low)
assert abs(off[seen]).median() < np.log(1.25), f"measured creeks are off by x{np.exp(abs(off[seen]).median()):.2f}"
assert abs(off[~seen]).median() < np.log(1.5), f"creeks nobody measured are off by x{np.exp(abs(off[~seen]).median()):.2f} (x3 before)"
assert set(z.low_from[seen]) == {"hand"} and set(z.low_from[creek & ~seen]) == {"map"}, z.low_from.value_counts()
assert z.low_note[creek & ~seen].isna().all(), "a creek nobody measured has words for a measurement"
river = z[z.sid.eq("a:r1")].iloc[0]
D = pd.read_csv(f"{d}/gauges_daily.csv.gz", dtype={"site_no": str}, parse_dates=["date"])
g = H.usual_lows(H.yearly_lows(D))["01000001"]
assert river.low_from == "gauge" and abs(np.log(river.low_cfs / g)) < 0.05, f"the river reads {river.low_cfs}, its gauge {g:.1f}"
assert "(1931–2024)" in river.low_note, river.low_note
print("a map the model reads high: measured creeks, creeks nobody measured and a gauged river: OK")

# ---- a flood is no low flow, in the figure or the words
one = z[z.sid.eq("a:c0")].iloc[0]
assert "900" not in one.low_note and "4 summer visits" in one.low_note and one.low_cfs < 1.5, (one.low_note, one.low_cfs)
print("a flood isn't taken for a low flow: OK")

# ---- nothing the score reads changes, and dry years stay under the usual low
same = [c for c in s.columns if c not in ("low_cfs", "low_cfs_dry")]
pd.testing.assert_frame_equal(pd.DataFrame(z[same].drop(columns="geometry")), pd.DataFrame(s[same].drop(columns="geometry")))
assert (z.low_cfs_dry <= z.low_cfs + 1e-9).all()
print("dry_cfs, the class and the score stay: OK")

# ---- a map the model has right, but for chance, keeps its figures off the places measured
d1, s1, low1 = made(high=1.0, scatter=0.5)
z1, said1 = cards(s1, d1)
k = z1.sid.isin([f"a:c{i}" for i in range(30, 40)])
assert np.allclose(z1.low_cfs[k], s1.dry_cfs[k]) and z1.low_from[k].isna().all(), "a map with nothing to gain was changed"
assert "not used" in said1, said1
print("a map whose hidden places don't gain keeps its figures: OK")

# ---- never shown dry: USGS found no flow, the model has some
q = pd.read_csv(f"{d}/{H.HAND}", dtype={"site_no": str})
q.loc[q.site_no.eq("02000005"), "cfs"] = 0.0
q.to_csv(f"{d}/{H.HAND}", index=False)
z2, _ = cards(s, d)
dry = z2[z2.sid.eq("a:c5")].iloc[0]
assert dry.low_cfs >= H.LEAST and dry.low_note.endswith("no flow") and dry.water_class == "year-round", (dry.low_cfs, dry.low_note)
print("a creek found dry on its visits keeps its class and is never shown with nothing: OK")

# ---- below a dam only the records since the dams count
s3 = s.copy()
s3.loc[s3.sid.eq("a:c7"), "below_dam"] = "at High Lake"
q = pd.read_csv(f"{d}/{H.HAND}", dtype={"site_no": str})
q.loc[q.site_no.eq("02000007"), "date"] = "1925" + q.date.str[4:]
q.to_csv(f"{d}/{H.HAND}", index=False)
z3, _ = cards(s3, d)
low7 = z3[z3.sid.eq("a:c7")].iloc[0]
assert low7.low_note is None and low7.low_from == "map", (low7.low_note, low7.low_from)
print("a record from before a dam says nothing below it, and the creeks around still do: OK")

# ---- a figure never contradicts what was measured on its own stretch (Duncan Creek, 2026-12-29: 0.4 cfs beside "5 summer
# visits, 1947: 3.3 to 4.2 cfs", its watershed on limestone, where the trend stands back)
def told(lines, sid, **reach):
    """The card of the creek `sid` on limestone, its visits these (date, cfs) alone."""
    x, dd = s.copy(), tempfile.mkdtemp()
    for n in os.listdir(d):
        shutil.copy(f"{d}/{n}", dd)
    x.loc[x.sid.eq(sid), ["carb_ws", *reach]] = [0.9, *reach.values()]
    v = pd.read_csv(f"{dd}/{H.HAND}", dtype={"site_no": str})
    site = f"02{int(sid[3:]):06d}"
    v = pd.concat([v[v.site_no.ne(site)], pd.DataFrame([dict(site_no=site, date=t, cfs=c) for t, c in lines])])
    v.to_csv(f"{dd}/{H.HAND}", index=False)
    y, _ = cards(x, dd)
    return y[y.sid.eq(sid)].iloc[0], dd


V = pd.read_csv(f"{d}/{H.HAND}", dtype={"site_no": str})
V = V[V.site_no.eq("02000009")]
c9 = s[s.sid.eq("a:c9")].iloc[0]
free, _ = told([], "a:c9")
assert free.low_note is None and free.low_cfs == c9.dry_cfs, "the trend moves a creek on limestone"
one, _ = told([(V.date.iloc[0], V.cfs.iloc[0])], "a:c9")
assert one.low_from == "hand" and one.low_note.startswith("measured by USGS on one summer visit") and "ran" not in one.low_note
assert V.cfs.iloc[0] / 1.75 < one.low_cfs < V.cfs.iloc[0] * 1.75 and one.low_cfs < 0.7 * c9.dry_cfs, (one.low_cfs, V.cfs.iloc[0])
old = [(f"1927-08-{t:02d}", c) for t, c in ((3, 8.1), (9, 7.4), (20, 6.9))]      # (no gauge ran then)
up, _ = told(old, "a:c9")
assert 6.9 / 2 - .01 <= up.low_cfs <= 8.1 * 1.25 and up.low_from == "hand" and up.dry_cfs == c9.dry_cfs, (up.low_cfs, up.dry_cfs)
two, _ = told(old[:2], "a:c9")
assert two.low_cfs == c9.dry_cfs and pd.isna(two.low_from) and "2 summer visits, 1927" in two.low_note, "two visits of a summer nobody knows moved it"
G = gpd.read_file(f"{d}/gauge_sites.gpkg").to_crs(4326).assign(lat=lambda g: g.geometry.y, lon=lambda g: g.geometry.x)
july = pd.date_range("2009-07-01", "2024-07-01", freq="YS-JUL")
wet = july[np.argmax(H.Index(D, G).at(G.lat.mean(), G.lon.mean(), july))]
top, _ = told([(f"{wet:%Y-%m-%d}", 0.2)], "a:c9")
assert 0.25 <= top.low_cfs <= 0.28 and "when creeks here ran above their usual low" in top.low_note, (top.low_cfs, top.low_note)
print("a figure holds to what was measured on its own stretch, on limestone too: OK")

# ---- an empty limestone share is the trend without limestone: as a share of 0
x = s.copy()
x.loc[x.sid.isin(["a:c3", "a:c33", "a:c38"]), "carb_ws"] = np.nan
z0 = cards(s, d)[0]
pd.testing.assert_series_equal(cards(x, d)[0].low_cfs, z0.low_cfs)
print("an empty limestone share counts as none: OK")

# ---- the gauges whose record ended before 1950, or nearly: 02b's daily table begins in 1950, its whole records don't
d6 = tempfile.mkdtemp()
for n in os.listdir(d):
    shutil.copy(f"{d}/{n}", d6)
days0 = pd.date_range("1921-01-01", "1949-12-31")
wave = (1 + 0.8 * np.cos((days0.day_of_year.to_numpy() - 60) / 365 * 2 * np.pi)) * np.exp(0.25 * rng.standard_normal(30))[days0.year - 1921]
sites = gpd.read_file(f"{d}/gauge_sites.gpkg")
km2 = pd.to_numeric(sites.drain_area_va).to_numpy(float) * 2.58999
write = lambda k, v, upto="1949-12-31": pd.DataFrame({"date": days0.strftime("%Y-%m-%d"), "cfs": np.round(v, 3)})[
    days0 <= upto].to_csv(f"{d6}/daily_{k}.csv", index=False)
for k, a in zip(sites.site_no, km2):
    write(k, a * 0.45 * wave)
mid = {i: s.geometry[i + 2].interpolate(0.5, normalized=True) for i in (31, 32, 33)}
low0 = 0.9                                          # the old gauges' creek: its real usual low, cfs (the model: about 1.5)
write("01000031", low0 * wave / 0.2, "1932-12-31")
write("01000032", low0 * wave / 0.2, "1932-12-31")
write("01000033", low0 * wave / 0.2, "1932-12-31")
open(f"{d6}/daily_01000034.csv", "w").write("date,cfs\n")
extra = gpd.GeoDataFrame({"site_no": ["01000031", "01000032", "01000033"],
                          "station_nm": ["CREEK 31 NEAR TOWN", "TOWN CANAL NEAR TOWN", "CREEK 33 NEAR TOWN"],
                          "drain_area_va": [f"{6 / 2.58999:.3f}"] * 3, "begin_date": "1921-01-01", "end_date": "1932-12-31"},
                         geometry=[mid[31], mid[32], mid[33]], crs=CRS)
pd.concat([sites, extra]).to_file(f"{d6}/gauge_sites.gpkg")
x = s.copy()
x.loc[x.sid.eq("a:c33"), "below_dam"] = "at High Lake"
y, said = cards(x, d6)
got = y[y.sid.eq("a:c31")].iloc[0]
assert got.low_from == "short" and got.low_note.startswith("measured by a USGS gauge here, 1921–1932"), (got.low_from, got.low_note)
assert abs(np.log(got.low_cfs / low0)) < np.log(1.3), f"the old gauge's stretch reads {got.low_cfs}, its usual low is {low0}"
dam = y[y.sid.eq("a:c33")].iloc[0]
assert dam.low_note is None and dam.low_from in ("map", None), "a gauge from before the dam speaks for the creek below it"
others = ~y.sid.isin(["a:c31", "a:c33", "a:c7"])       # (c7: its visits of 1925 have gauges around them now)
assert np.allclose(y.low_cfs[others], z0.low_cfs[others], rtol=0, atol=.021), "old gauges move creeks they never measured"
v2 = gpd.read_file(f"{d6}/nhdplus_v2.gpkg").to_crs(CRS)
P = H.places(d6, v2, CRS)
have = {n[6:-4] for n in os.listdir(d6) if n.startswith("daily_")}
unread = P.attrs["unread"]
assert have == {"01000001", "01000002", "01000003", "01000031", "01000032", "01000033", "01000034"}
assert have == (have & set(P.site)) | set(unread) and not set(unread) & set(P.site), "a gauge downloaded is read by nobody"
assert unread == {"01000032": "it measures a canal, a dam, an outfall or a spring", "01000034": "USGS has no daily value of it"}, unread
assert "gauges downloaded and not read: 1 (it measures a canal" in said, said
print("a gauge that ended before 1950 speaks for its own stretch, and every gauge downloaded is read or named: OK")

# ---- the creek in a station's name
for given, want in {"BULLPASTURE RIVER AT WILLIAMSVILLE, VA": "BULLPASTURE RIVER", "BEAR C NR DANA CA": "BEAR CREEK",
                    "DONNER C A DONNER LK NR TRUCKEE CA": "DONNER CREEK", "NF OF MF TULE R NR SPRINGVILLE CA": "NORTH FORK MIDDLE FORK TULE RIVER",
                    "FALLS C NR WHITE WATER CA": "FALL CREEK", "Fall Creek": "FALL CREEK", "JOHNS CREEK AT NEW CASTLE, VA": "JOHN CREEK",
                    "Blockhouse Creek Tributary at Liberty, PA": None, "": None, np.nan: None}.items():
    assert H.creek(given) == want, (given, H.creek(given))
print("the creek is read out of a station's name: OK")

# ---- a creek fed from beyond its drainage teaches no other
xs = s.assign(q_ann_cfs=s.dry_cfs * 4)
xs.loc[xs.sid.eq("a:c12"), "q_ann_cfs"] = 0.01          # (what its drainage yields in a year: its water comes from elsewhere)
ys = cards(xs, d)[0].set_index("sid")
was = cards(s.assign(q_ann_cfs=s.dry_cfs * 4), d)[0].set_index("sid")
assert ys.low_from["a:c12"] == "hand" and abs(ys.low_cfs["a:c12"] / was.low_cfs["a:c12"] - 1) < 0.2
Q = H.on_reaches(H.places(d, gpd.read_file(f"{d}/nhdplus_v2.gpkg").to_crs(CRS), CRS), H.features(xs, pd.Series([1, 1, *range(3, 43)], index=np.arange(1.0, 43.0)), pd.DataFrame(dict(path=[], ka=[]))), xs.geometry.values)
assert Q.site[Q.fed].tolist() == ["02000012"] and not Q.free[Q.fed].any() and Q.free[~Q.fed].all()
assert H.spring_fed(H.features(xs, pd.Series([1, 1, *range(3, 43)], index=np.arange(1.0, 43.0)), pd.DataFrame(dict(path=[], ka=[]))), Q).nonzero()[0].tolist() == [14]
print("spring creeks keep to themselves: OK")

# ---- a gauge whose map point lies up to FAR_M off its creek (Teton Creek near Driggs, 730 ft): there by its name and its drainage together
r8 = pd.DataFrame(dict(ka=[88.0, 88.0, 200.0], creek=[H.creek("Teton Creek"), H.creek("Darby Creek"), H.creek("Teton Creek")]))
g8 = [LineString([(0, y), (1000, y)]) for y in (0, 450, -50)]
at8 = lambda name, ka, y: H.on_reaches(pd.DataFrame(dict(geometry=[Point(500, y)], ka=[ka], kind=["gauge"], site=["1"], est=[0.0], n=[9], path=[np.nan], y0=[2000], y1=[2015],
                                                         old=[False])).assign(name=name).pipe(gpd.GeoDataFrame, crs=CRS), pd.DataFrame(dict(
    r8, carb=0.0, dam="|", keep=0.0, sid=["a", "b", "c"], free=True, ok=True, path=np.nan, ln_ka=np.log(r8.ka), ours=0.0, mean=np.nan)), np.array(g8, object)).sid.tolist()
assert at8("TETON CREEK NEAR DRIGGS ID", 87.5, 220) == ["a"] and at8("FOX CREEK NEAR DRIGGS ID", 87.5, 220) == []          # (no creek of the name: nowhere)
assert at8("TETON CREEK NEAR DRIGGS ID", 130.0, 220) == [] and at8("TETON CREEK NEAR DRIGGS ID", 87.5, 700) == []          # (another drainage; too far)
print("a gauge whose map point is off its creek is read there: OK")

# ---- a gauge on its own creek whose drainage ours doesn't follow (Bear Creek, Shasta: 57 cfs where its gauge found it dry
# in September): what it measured stands, for the low flow and the yearly mean, and nothing else moves
d7 = tempfile.mkdtemp()
for n in os.listdir(d6):
    shutil.copy(f"{d6}/{n}", d7)
write7 = lambda k, v: pd.DataFrame({"date": days0.strftime("%Y-%m-%d"), "cfs": np.round(v, 3)})[days0 <= "1932-12-31"].to_csv(
    f"{d7}/daily_{k}.csv", index=False)
write7("01000035", low0 * wave / 0.2)
here = s.geometry[36 + 2].interpolate(0.5, normalized=True)
g7 = gpd.read_file(f"{d7}/gauge_sites.gpkg").to_crs(CRS)
g7 = pd.concat([g7, gpd.GeoDataFrame({"site_no": ["01000035"], "station_nm": ["LAVA C NR TOWN"], "drain_area_va": [f"{6 / 2.58999:.3f}"],
                                      "begin_date": "1921-01-01", "end_date": "1932-12-31"}, geometry=[here], crs=CRS)])
g7.to_file(f"{d7}/gauge_sites.gpkg")
x7 = s.copy()
x7["name"] = [f"Creek {i}" for i in range(len(s))]
k7 = x7.sid.eq("a:c36")
x7["q_ann_cfs"], x7["mean_from"] = 40.0, pd.Series([None] * len(s), dtype=object)
x7.loc[k7, ["area_full_km2", "area_km2", "dry_cfs", "low_cfs"]] = [24.0, 24.0, 30.0, 30.0]
before = cards(x7, d7)[0]                                       # (the reach has another creek's name: the gauge isn't its own)
assert before.low_note[k7].isna().all() and (before.q_ann_cfs == 40).all(), before[k7].T
x7.loc[k7, "name"] = "Lava Creek"
y7, said7 = cards(x7, d7)
lava = y7[k7].iloc[0]
P7 = H.places(d7, gpd.read_file(f"{d7}/nhdplus_v2.gpkg").to_crs(CRS), CRS).set_index("site").est
assert lava.low_from == "short" and abs(lava.low_cfs - np.exp(P7["01000035"])) < 0.02, f"{lava.low_cfs} cfs, its gauge {np.exp(P7['01000035'])}"
assert abs(lava.q_ann_cfs / (low0 / 0.2) - 1) < 0.25 and lava.mean_from == "gauge" and lava.dry_cfs == 30, lava
assert "1 on a creek whose drainage is off" in said7, said7
rest = ~k7
assert np.allclose(y7.low_cfs[rest], before.low_cfs[rest]) and (y7.q_ann_cfs[rest] == 40).all(), "a gauge off its drainage moves other creeks"
# ... and on the same river line (NHDPlus's) it stays on its own creek, and on what has no name
two_ = pd.concat([x7, *[x7[k7].assign(sid=f"a:l{i}", name=n, area_full_km2=24.5, area_km2=24.5) for i, n in enumerate(["Lava Creek", "Big River", None])]],
                 ignore_index=True)
two_["geometry"] = [g_ if not k_.startswith("a:l") else shapely.affinity.translate(g_, 0, 3000 * (int(k_[3:]) + 1)) for g_, k_ in zip(two_.geometry, two_.sid)]
y8 = cards(two_, d7)[0].set_index("sid")
assert y8.low_from[["a:l0", "a:l2"]].eq("short").all() and pd.isna(y8.low_note["a:l1"]) and y8.low_from["a:l1"] != "short" and y8.q_ann_cfs["a:l1"] == 40, y8.loc[["a:l0", "a:l1", "a:l2"]].T
# ... not where another reach near by has the gauge's drainage: the gauge stands on that one, or on a piece the map lacks
near = x7[k7].assign(sid="a:near", name="Side Creek", area_full_km2=6.1, area_km2=6.1, comid=99.0)
near["geometry"] = near.geometry.translate(300)
y8 = cards(pd.concat([x7, near], ignore_index=True), d7)[0]
assert y8.low_note[y8.sid.eq("a:c36")].isna().all() and (y8.q_ann_cfs == 40).all()
print("a gauge speaks for its own creek where our drainage is off: OK")

# ---- below a lake no dam holds (cardflow.py's "lake") a gauge from before 1950 stands, below a dam it doesn't; where nobody
# measured, cardflow.py's figure stays
for kind_, want_ in (("lake", "short"), ("dam", None)):
    x9 = x7.copy()
    lk_ = x9.sid.isin(["a:c36", "a:c37"])
    x9.loc[lk_, ["below_dam", "flow_from", "flow_dam"]] = ["Spring Lake", kind_, "Spring Lake"]
    x9.loc[lk_, ["low_cfs", "low_cfs_dry"]] = [2.0, 1.0]
    y9 = cards(x9, d7)[0].set_index("sid").loc[["a:c36", "a:c37"]]
    assert (y9.low_from.iloc[0] == want_) if want_ else pd.isna(y9.low_from.iloc[0]), y9.T
    assert (abs(y9.low_cfs.iloc[0] - np.exp(P7["01000035"])) < 0.02 and pd.isna(y9.flow_from.iloc[0])) if want_ else y9.flow_from.iloc[0] == "dam"
    assert y9.flow_from.iloc[1] == kind_ and y9.low_cfs.iloc[1] == 2 and pd.isna(y9.low_from.iloc[1]) and (y9.dry_cfs == x9.dry_cfs[lk_].to_numpy()).all()
print("a measurement stands below a lake without a dam, not below a dam: OK")

# ---- USGS's published low flows: at a station nobody else speaks for, on its own stretch alone
d9 = tempfile.mkdtemp()
for n in os.listdir(d):
    shutil.copy(f"{d}/{n}", d9)
os.makedirs(f"{d9}/stats")
at = [gpd.GeoSeries([mid_], crs=CRS).to_crs(4326)[0] for mid_ in (s.geometry[37 + 2].interpolate(1000), s.geometry[3 + 2].interpolate(1000))]
pd.DataFrame({"station_id": [1, 2], "code": ["02990037", "02000003"], "name": ["CREEK 37 AT ROAD", "CREEK 3 NEAR TOWN"],
              "lon": [p_.x for p_ in at], "lat": [p_.y for p_ in at], "agency_id": 1, "is_regulated": False,
              "drainage_sqmi": 6 / 2.58999}).to_csv(f"{d9}/stats/gagestats_sites.csv.gz", index=False)
v9 = pd.DataFrame({"station_id": [1, 1, 2], "code": ["02990037", "02990037", "02000003"], "stat": ["M7D10Y", "M30D2Y", "M30D2Y"],
                   "unit": "ft^3/s", "value": [0.1, 0.2, 9.0], "preferred": True, "years_of_record": [np.nan, 30, 30]})
v9.to_csv(f"{d9}/stats/gagestats_stats.csv.gz", index=False)
y9 = cards(s, d9)[0]
z0 = cards(s, d)[0]
one = y9[y9.sid.eq("a:c37")].iloc[0]
want = 0.2 * np.exp(H.STATS["M30D2Y"])
assert one.low_from == "stat" and one.low_note.startswith("USGS's published low-flow statistics") and one.dry_cfs == s.dry_cfs[39], one
assert abs(np.log(one.low_cfs / want)) < abs(np.log(z0.low_cfs[39] / want)) / 3, (one.low_cfs, want, z0.low_cfs[39])
rest = ~y9.sid.eq("a:c37")
assert np.allclose(y9.low_cfs[rest], z0.low_cfs[rest]), "a published figure moves creeks it wasn't measured on, or a visited one"
for bad_ in (dict(years_of_record=1), dict(value=0.0)):               # (one year of record; none in a creek the model runs)
    v9.assign(**bad_).to_csv(f"{d9}/stats/gagestats_stats.csv.gz", index=False)
    s9 = s.assign(dry_cfs=s.dry_cfs.where(~s.sid.eq("a:c37"), 9.0), low_cfs=s.low_cfs.where(~s.sid.eq("a:c37"), 9.0))
    assert cards(s9, d9)[0].low_from[39] != "stat", bad_
v9.assign(stat=np.nan).to_csv(f"{d9}/stats/gagestats_stats.csv.gz", index=False)
y9, said9 = cards(s, d9)
assert "no names here" in said9 and np.allclose(y9.low_cfs, z0.low_cfs)
print("a published low flow stands on its own stretch, and nameless ones are not used: OK")

# ---- at a junction no creek takes the other one's gauge (the Bullpasture's spoke for the Cowpasture, Johns Creek's for Craig
# Creek); a river that changes its name keeps its own
import flowlib
J = Point(X0, Y0)
line_ = lambda dx, dy, far, to=0: LineString([(X0 + dx * far, Y0 + dy * far), (X0 + dx * to, Y0 + dy * to)])
geo = np.array([line_(0, 1, 2000, 60), line_(0, 1, 60), line_(1, 0, 300, 80), line_(1, 0, 80), line_(0, -1, 0, 900)], object)
nm_ = np.array([H.creek(n) for n in ["Bullpasture River", "Bullpasture River", "Cowpasture River", None, "Cowpasture River"]], object)
km_ = np.array([284.0, 285.0, 260.0, 270.0, 400.0])
G1 = gpd.GeoDataFrame({"site_no": ["1", "2"], "station_nm": ["BULLPASTURE RIVER AT WILLIAMSVILLE, VA", "COWPASTURE R NR HEAD, VA"],
                       "area_km2": [285.0, 262.0], "comid": [7.0, 8.0], "div_share": [1.0, 0.4], "div_summers": 10, "div_years": "2011-2024"},
                      geometry=[Point(X0 + 20, Y0 + 90), Point(X0 + 2900, Y0)], crs=CRS)
mids_ = np.array([g_.interpolate(0.5, normalized=True) for g_ in geo], object)
rec = lambda i, g_: flowlib.gauge_record(mids_[i], km_[i], np.array([7.0, 7, 7, 7, 7])[i], np.array(["model"] * 5, object)[i], np.zeros(len(i), bool), g_)
loose = rec(np.arange(5), G1[:1])
assert loose.gauge_site.tolist() == ["1"] * 5, "the tie this test is about is gone"
own_, other_ = H.other_creeks(nm_, geo, km_, G1)
assert own_[0] in (0, 1) and own_[1] == -1 and other_[:, 0].tolist() == [False, False, True, False, True] and not other_[:, 1].any()
tied = H.on_own_creeks(rec, nm_, geo, km_, G1[:1])
assert tied.gauge_site.tolist() == ["1", "1", None, "1", None] and tied.gauge_share.isna().tolist() == [False, False, True, False, True], tied
two = H.on_own_creeks(rec, nm_, geo, km_, G1.assign(comid=7.0))
assert two.gauge_site.tolist()[:3] == ["1", "1", "2"] and two.gauge_share[2] == 0.4, two
same = H.on_own_creeks(rec, np.array(["TOCCOA RIVER"] * 5, object), geo, km_, G1[:1].assign(station_nm="OCOEE R AT COPPERHILL, TN"))
pd.testing.assert_frame_equal(same.drop(columns="gauge_name"), loose.drop(columns="gauge_name"))
print("no creek takes another one's gauge at a junction: OK")

# ---- no files (a build before the download ran): as it was
z4, said4 = cards(s, tempfile.mkdtemp())
assert "NOTE" in said4 and z4.low_from.isna().all() and np.allclose(z4.low_cfs, s.dry_cfs)
print("no hand-measured flows on disk: the model's figures, with a note: OK")

# ---- the drops on a corrected creek
kp = gpd.GeoDataFrame({"flow_from": [None, None], "dry_cfs": [s.dry_cfs[36], np.nan], "low_cfs": [s.dry_cfs[36], np.nan]},
                      geometry=[z.geometry[36].interpolate(500), Point(X0 + 500 * KM, Y0)], crs=CRS)
kp = H.on_drops(kp, z)
assert abs(kp.low_cfs[0] - z.low_cfs[36]) < 0.02 and np.isnan(kp.low_cfs[1]), kp.low_cfs.tolist()
print("a drop reads its creek's figure: OK")

# ---- the words
p = lambda **k: types.SimpleNamespace(**{**dict(kind="hand", y0=1975, y1=2001, days=8, lo=0.1, hi=1.5, est=np.log(0.5), ran=0.1), **k})
assert H.words(p()) == "measured by USGS on 8 summer visits, 1975–2001: 0.1 to 1.5 cfs", H.words(p())
assert H.words(p(days=1, y1=1975, hi=0.1), 0.8, False) == "measured by USGS 0.8 mi up this creek on one summer visit, 1975: 0.1 cfs"
assert H.words(p(lo=0, hi=0)).endswith(": no flow") and H.words(p(lo=0)).endswith(": 0 to 1.5 cfs")
assert "most July–October days" in H.words(p(kind="short"))
assert H.words(p(ran=-0.7, days=1, y1=1975, hi=0.1)).endswith("one summer visit, 1975, when creeks here ran below their usual low: 0.1 cfs")
S = open(f"{HERE}/../scripts/06_map.py").read()
page = {"pd": pd, "re": re, "THIS_YEAR": 2026, "FLOW_DRIES": False, "LBL": {"flow": "NHDPlus flow model"},
        "statehydro": types.SimpleNamespace(label=lambda b: b), "measuredwords": measuredwords}
for n in ast.parse(S).body:
    if isinstance(n, ast.FunctionDef) and n.name in {"cfs", "low_line", "model_flow", "summer_flow", "nhd_tag", "flow_who", "flow_row", "gauge_words"}:
        exec(ast.get_source_segment(S, n), page)
r = dict(water_class="year-round", water_rule=None, model_class="year-round", water_floor=None, flow="perennial", flow_src="model",
         flow_years=1.0, dry_cfs=2.39, dry_cfs_drought=1.4, below_dam=None, below_div=None, div_share=np.nan, water_by_gauge=False,
         gauge_share=np.nan, flow_from=None, low_cfs=0.55, low_cfs_dry=0.32, low_from="hand", low_note=H.words(p()), flow_by=None)
card = lambda **k: page["flow_row"](types.SimpleNamespace(**{**r, **k}))
said = card()
assert "2.4 cfs" not in said and "low flow about 0.55 cfs" in said and "measured by USGS on 8 summer visits" in said, said
assert said.startswith("measured here · low flow about 0.55 cfs") and " · year-round · " in said and "kept flowing 100% of summers" in said, said
est = card(low_from="map", low_note=None, low_cfs=0.8)
assert "low flow about 0.80 cfs" in est and "2.4 cfs" not in est, est
assert est.startswith("estimated from rainfall, this area's gauges and flows measured on creeks around here · "), est
like = card(low_from="like", low_note=None, low_cfs=0.8)               # (half by what all maps' places taught: learnedlow.py)
assert like.startswith("estimated from rainfall, this area's gauges and flows measured on creeks like it") and "around here" not in like, like
old = card(low_from=None, low_note=None, low_cfs=2.39, low_cfs_dry=1.4)
assert "low flow about 2.4 cfs" in old and "measured" not in old and old.startswith("estimated from "), old
assert card(low_from=None, low_note=H.words(p()), low_cfs=2.39).count("low flow about") == 1
print("the card says measured or estimated, and one low flow only: OK")

# ---- no mean flow beside a measured late-summer low above it; an estimated low, and a measured mean, stay
x = pd.DataFrame(dict(low_cfs=[988.0, 988.0, 5.0, 988.0, 988.0], q_ann_cfs=[398.0, 398.0, 20.0, np.nan, 398.0],
                      low_from=["hand", "map", "hand", "gauge", "gauge"], mean_from=[None, None, None, None, "gauge"]))
assert H.mean_told(x).q_ann_cfs.fillna(-1).tolist() == [-1, 398, 20, -1, 398]
assert H.mean_told(x.drop(columns="q_ann_cfs")).equals(x.drop(columns="q_ann_cfs"))
print("a measured low flow stands over an estimated mean: OK")

# ---- the download: stream places on the map only, discharge in cfs, each visit once, the short gauges' days
def items(coll, **k):
    v = lambda i, t, c, u="ft^3/s": {"properties": dict(monitoring_location_id=i, time=t, value=c, unit_of_measure=u)}
    if coll == "field-measurements":
        return [v("USGS-1", "1980-08-01T10:00:00", "0.5"), v("USGS-2", "1980-08-01", "7"), v("USGS-3", "1980-08-01", "9"),
                v("USGS-1", "1980-09-01", "14", "ft"), v("NJ-1", "1980-08-01", "3"), v("USGS-1", "1980-10-01", "-2")]
    if coll == "monitoring-locations":
        kind = {"USGS-1": "ST", "USGS-2": "ST-CA", "USGS-3": "ST", "USGS-4": "ST"}
        lon = {"USGS-3": 50.0}
        return [{"id": i, "geometry": {"coordinates": [lon.get(i, -72.0), 41.8]},
                 "properties": dict(monitoring_location_name=f"creek {i}", site_type_code=kind[i], drainage_area="2.0")}
                for i in k["id"].split(",")]
    return [{"properties": dict(monitoring_location_id="USGS-4", time="1970-08-01", value="1.5", time_series_id="a")}]


d5 = tempfile.mkdtemp()
with contextlib.redirect_stdout(io.StringIO()):
    H.fetch(items, [(-73, 41, -71, 42), (-73, 41, -71, 42)], lambda x, y: x < 0,
            pd.DataFrame({"monitoring_location_id": ["USGS-4", "USGS-9"]}), ["9"], d5)
got, at, days = (pd.read_csv(f"{d5}/{n}", dtype={"site_no": str}) for n in (H.HAND, H.SITES, H.SHORT))
assert got.values.tolist() == [["1", "1980-08-01", 0.5]] and at.site_no.tolist() == ["1", "4"] and at.area_km2[0] == 5.18
assert days.values.tolist() == [["4", "1970-08-01", 1.5]], days
print("the download keeps stream places on the map, once each: OK")

# ---- a USGS gauge another agency keeps going under USGS's number (Teton Creek near Driggs: Wyoming, 2012 to today): its days go on where
# USGS's end, never over them, and only where the days both have show it is the same water
d9 = tempfile.mkdtemp()
os.makedirs(f"{d9}/flow"), os.makedirs(f"{d9}/models")
u9 = pd.concat([pd.DataFrame(dict(site_no=k, date=pd.date_range("2013-07-01", "2013-10-31"), cfs=20.0)) for k in ("11", "12", "13")], ignore_index=True)
t9 = [("11", 1.02, "2013-07-01", "2015-10-31"), ("12", 1.5, "2013-07-01", "2015-10-31"), ("13", 1.0, "2014-07-01", "2015-10-31"), ("99", 1.0, "2013-07-01", "2015-10-31")]
pd.concat([pd.DataFrame(dict(date=pd.date_range(a, b).strftime("%Y-%m-%d"), cfs=20.0 * x, site=f"Discharge.Daily Mean@{k}")) for k, x, a, b in t9]
          + [pd.DataFrame(dict(date=["2016-07-01"], cfs=[5.0], site=["Discharge.Field Visits@11"]))]).to_csv(f"{d9}/models/wy_seo_daily.csv.gz", index=False)
y9, who9 = H.carried_on(f"{d9}/flow", u9, ["11", "12", "13"])
assert who9 == {"11": ("the Wyoming State Engineer's Office", 2014)}        # (12: other water; 13: no day together; 99: no gauge of ours)
z9 = y9[y9.site_no.eq("11")]
assert not z9.date.duplicated().any() and (z9.cfs[z9.date < "2014"] == 20.0).all() and z9.date.max() == pd.Timestamp("2015-10-31") and len(y9) - len(u9) == 246
same9, none9 = H.carried_on(f"{d9}/elsewhere/flow", u9, ["11"])
assert same9 is u9 and none9 == {}
q9 = pd.Series(dict(kind="gauge", y0=1946, y1=2026, est=np.log(21.0), ran=0.0, kept=("the Wyoming State Engineer's Office", 2016)))
assert H.words(q9) == "the USGS gauge here (1946\u20132026, since 2016 kept by the Wyoming State Engineer's Office) puts the low flow of a typical July\u2013October at 21 cfs"
q9["kept"] = np.nan
assert "kept" not in H.words(q9)
print("a gauge another agency carries on is one record: OK")

# ---- along one creek of one drainage the figure steps only where something real is (Pacific Creek: 52, 161, 52 cfs, 2026-12-30)
def creek_of(*rows, gauges=dict(path=[], ka=[]), **more):
    """features() of reaches end to end down one creek, a km each; a row: drainage (km2), model flow, NHDPlus line, how 05b_flow.py matched it, dam"""
    t = pd.DataFrame(rows, columns=["area_full_km2", "dry_cfs", "comid", "flow_src", "below_dam"][:len(rows[0])])
    t = t.assign(sid=[f"r{i}" for i in range(len(t))], area_km2=t.area_full_km2, water_class="year-round", name="Pacific Creek", q_ann_cfs=9e9, **more)
    s = gpd.GeoDataFrame(t, geometry=[LineString([(1000 * i, 0), (1000 * i + 1000, 0)]) for i in range(len(t))], crs=CRS)
    return s, H.features(s, pd.Series({1.0: 10, 2.0: 10, 3.0: 99, 4.0: 10}), pd.DataFrame(gauges))


def place(r, row, cfs, n=99, kind="gauge", **more):
    k = r.iloc[row]
    return dict(dict(site=f"g{row}", kind=kind, n=n, days=n, est=np.log(cfs), least=np.log(cfs / 1.25), most=np.log(cfs * 1.25), ka=k.ka, ln_ka=k.ln_ka, ln_at=k.ln_ka,
                     path=k.path, dam=k.dam, sid=k.sid, ours=k.ours, ok=True, use=True, aside=False, off=False, old=False, fed=False, x=k.x, y=k.y,
                     keep=k.keep, free=k.free, open=k.free, carb=0.0), **more)


low = lambda r, *p: H.correct(r.assign(springs=0.0, open=r.free), pd.DataFrame(list(p)), dict(trend=False, line=False))
s_, r = creek_of((420, 162, 1, "model"), (422, 161, 3, "scaled"), (424, 162, 2, "model"), (1500, 485, 3, "model"))
assert r.down.tolist() == [1, 2, 3, -1] and r.up.tolist() == [-1, 0, 1, 2] and r.path.tolist() == [10, 10, 10, 99], r
f = low(r, place(r, 0, 52))
assert np.allclose(f.low[:3], 52, rtol=0.03) and f.low_from.tolist()[:3] == ["gauge"] * 3 and np.isclose(f.low[3], 485) and pd.isna(f.low_from[3]), f
print("a stretch 05b_flow.py found no line for goes by its own creek's gauge: OK")

s_, r = creek_of((420, 24, 1, "model"), (422, 0.06, 3, "model"), (424, 0.3, 3, "model"), (430, 26, 2, "model"))
assert r.path.tolist() == [10] * 4 and (r.cfs > 23).all(), "the dry arm of a split keeps its trickle under the whole creek's name"
s_, r = creek_of((50, 6, 1, "model"), (51, 40, 3, "scaled"), (900, 700, 3, "model"))
assert np.isclose(r.cfs[1], 6 * 51 / 50, rtol=0.03) and r.path[1] == 10, "a creek's last stretch has the yield of the river it runs into"
s_, r = creek_of((50, 6, 1, "model"), (51, 700, 3, "model"), line_km2=[50.0, 900.0])
assert r.ka[1] == 900 and np.isclose(r.cfs[1], 700), "a piece in the river has the side creek's drainage"
print("a dry arm, a creek's mouth and a piece in the river below it: OK")

steep = [(400 + 5 * i, 40 if i < 20 else 100, 1, "model") for i in range(40)]
y = lambda r: np.exp(np.abs(np.diff(np.log(r.cfs / r.ka)))).max()
even, fitted = creek_of(*steep)[1], creek_of(*steep, gauges=dict(path=[10], ka=[505.0]))[1]
assert y(even) < 1.2 and 60 < even.cfs[19] < 66 and 60 < even.cfs[20] < 68, (y(even), even.cfs[19:21].tolist())
assert y(fitted) < 1.2 and fitted.cfs[20] > 90 and np.isclose(even.cfs[0], 40, rtol=0.35), fitted.cfs[19:21].tolist()
s_, r = creek_of(*[(*x, "Elkhorn Lake" if i >= 20 else None) for i, x in enumerate(steep)])
assert np.allclose(r.cfs[19:21], [40, 100]), "a step at a dam is smoothed away"
print("the model's own step is evened out, toward its gauge's side; one at a dam stays: OK")

s_, r = creek_of(*[(400 + 5 * i, 100, 1, "model") for i in range(40)])
f = low(r, place(r, 2, 60), place(r, 37, 9))                   # (it sinks on the way: both ends keep what was measured)
z = f.low.to_numpy()
assert np.isclose(z[2], 60, rtol=0.05) and np.isclose(z[37], 9, rtol=0.05) and (z[:-1] / z[1:]).max() < 1.5, z.round(1)
assert f.low_from[2] == f.low_from[37] == "gauge"
f = low(r, place(r, 2, 10, n=3, kind="hand"))
assert f.low_from[2] == "hand" and f.low_from[39] not in ("hand", "gauge") and f.low[39] > 40, "three visits speak for a creek half as big again"
print("a creek that sinks between two gauges stays low at the lower one, and goes over without a jump: OK")

# ---- a gauge says what its own stretch carries, whatever sets it (2026-12-31: the Smith River's below Philpott Dam, 231 cfs, was read by
# nobody, and its card said 123; Lick Run's big spring 5.7 and 1.3; a creek its gauge found dry in seven summers 22)
for n in ("JACKSON RIVER BL GATHRIGHT DAM NR HOT SPGS, VA", "SLATE C BL DIV DAM NR STRAWBERRY CA", "PIT R BL PIT NO 1 PH NR FALL RIVER MILLS CA", "KAWEAH R BL CONDUIT NO. 2 NR HAMMOND CA",
          "RICHLAND CREEK AT SUWANEE DAM ROAD, NEAR BUFORD,GA", "SMITH RIVER AT BASSETT, VA", "Rays Br Juniata R bl Rays Dam nr Huntingdon, PA", "LICK RUN ABOVE PATTON AVENUE AT ROANOKE, VA"):
    assert H.itself(n), n
for n in ("SLATE C TUNNEL NR STRAWBERRY VALLEY CA", "ROCK C FISH REL A DIV NR PLACERVILLE CA", "MILL C NR YUCAIPA CA.+ CANALS CA", "SNOW C AND DIV COMBINED CA", "TOADTOWN CANAL AB BUTTE CANAL NR STIRLING CI CA",
          "NELSON C OVERFLOW WEIR BL PP DIV NR BIG BEND CA", "EASTWOOD PP AB SHAVER LK NR BIG CREEK CA", "BIG SPRING AT RT 731 AT MT SOLON, VA", "LA CHUTE (TAILRACE) AT TICONDEROGA NY", "", None, np.nan):
    assert not H.itself(n), n
assert [H.side(n) for n in ("JACKSON RIVER BL GATHRIGHT DAM NR HOT SPGS, VA", "SMITH CREEK ABOVE OLD DAM NEAR CLIFTON FORGE, VA", "SPREAD CREEK AT DIVERSION DAM, NEAR MORAN, WY",
                            "SMITH RIVER BELOW TOWN CREEK, VA", "SMITH RIVER AT BASSETT, VA", None)] == [1, -1, H.ON_IT, 0, 0, 0]
yr = lambda **k: pd.Series({int(a[1:]): float(b) for a, b in k.items()})
own = lambda **k: tuple(round(float(x), 6) for x in H.own_low(yr(**k)))
assert own(y1950=9, y1951=9, y1952=9, y1985=5, y1986=5, y1987=4, y1988=5, y1989=6) == (5, 1), "a gauge at a dam goes by its summers since the dams"
assert own(y1960=9, y2011=3, y2012=2, y2013=3, y2014=4, y2015=3) == (3, 1) and own(y1950=9, y1951=8, y1952=9) == (9, 0)

d7 = tempfile.mkdtemp()
for n in os.listdir(d):
    shutil.copy(f"{d}/{n}", d7)
days7 = pd.date_range("2008-01-01", "2024-12-31")
at7 = {i: s.geometry[i + 2].interpolate(0.5, normalized=True) for i in (34, 35, 36)}
flows7 = {"01000041": 2.0 * np.exp(0.3 * np.random.default_rng(5).standard_normal(17))[days7.year - 2008], "01000042": np.where(days7.month.isin([7, 8, 9, 10]), 0.0, 3.0),
          "01000043": np.full(len(days7), 40.0)}
old7 = pd.read_csv(f"{d}/gauges_daily.csv.gz", dtype={"site_no": str})
pd.concat([old7, *(pd.DataFrame({"site_no": k, "date": days7.strftime("%Y-%m-%d"), "cfs": np.round(v, 3)}) for k, v in flows7.items())]).to_csv(f"{d7}/gauges_daily.csv.gz", index=False)
own7 = H.own_low(H.yearly_lows(pd.DataFrame({"site_no": "x", "date": days7, "cfs": flows7["01000041"]})).loc["x"])[0]
extra7 = gpd.GeoDataFrame({"site_no": list(flows7), "station_nm": ["CREEK 34 BELOW HIGH DAM", "CREEK 35 NEAR TOWN", "CREEK 36 TUNNEL NEAR TOWN"], "drain_area_va": [f"{6 / 2.58999:.3f}"] * 3,
                           "begin_date": "2008-01-01", "end_date": "2024-12-31"}, geometry=[at7[34], at7[35], at7[36]], crs=CRS)
pd.concat([gpd.read_file(f"{d}/gauge_sites.gpkg"), extra7]).to_file(f"{d7}/gauge_sites.gpkg")
z7, said7 = cards(s, d7)
z7, z_ = z7.set_index("sid"), cards(s, d)[0].set_index("sid")
c34, c35, c36 = (z7.loc[f"a:c{i}"] for i in (34, 35, 36))
assert c34.low_from == "gauge" and abs(c34.low_cfs / own7 - 1) < 0.03 and "the USGS gauge here (2008–2024)" in c34.low_note, (c34.low_cfs, own7, c34.low_note)
assert c35.low_from == "gauge" and c35.low_cfs == H.LEAST and c35.water_class == "year-round" and "under 0.01" in c35.low_note or "at 0.01" in c35.low_note, (c35.low_cfs, c35.low_note)
assert c36.low_note is None and "1 (it measures a canal" in said7, (c36.low_note, said7)
rest = ~z7.index.isin(["a:c34", "a:c35"])
assert np.allclose(z7.low_cfs[rest], z_.low_cfs[rest], rtol=0, atol=.011), "a dam's gauge moves creeks it never measured"
print("a gauge below a dam, at a spring or on a dry creek speaks for its own stretch, and for no other: OK")

s_, r = creek_of(*[(400 + 2 * i, 100, 1, "model") for i in range(40)])
one = lambda name, cfs=20, **k: low(r, place(r, 20, cfs, name=name, alone=True, y1=2024, **k)).low.to_numpy()
z = one("PACIFIC CREEK BL HIGH DAM NR TOWN")
assert np.allclose(z[:20], 100) and np.allclose(z[20:26], 20, rtol=0.1), z.round(1)
z = one("PACIFIC CREEK AB POWERHOUSE NR TOWN")
assert np.allclose(z[21:], 100) and np.allclose(z[15:21], 20, rtol=0.1), z.round(1)
z = one("PACIFIC CREEK AT DIVERSION DAM")
assert np.isclose(z[20], 20, rtol=0.1) and np.allclose(np.delete(z, 20), 100), z.round(1)
z = one("PACIFIC CREEK NEAR TOWN", 0.01)
assert np.allclose(z[:20], 100) and z[20] <= 0.05, "the canyon above a dry gauge reads dry"
z = one("PACIFIC CREEK NEAR TOWN")
assert np.allclose(z[15:26], 20, rtol=0.1), z.round(1)
print("a gauge named for a dam holds on its own side of it, a dry one from there down: OK")

both = [place(r, 20, 9.2, name="LINVILLE CREEK AT BROADWAY, VA", y1=2026), place(r, 20, 2.7, n=4, kind="stat", name="LINVILLE CREEK AT ROUTE 786", y1=np.nan, least=np.nan, most=np.nan)]
f = low(r, *both)
assert np.isclose(f.low[20], 9.2, rtol=0.03) and f.low_from[20] == "gauge", f"the gauge's own reach reads {f.low[20]:.1f} beside a published 2.7"
both[0].update(y1=1950)
assert low(r, *both).low[20] < 8, "a gauge that ended long ago has the last word over what was measured beside it"
far = [place(r, 20, 233, name="GROS VENTRE RIVER AT KELLY, WY", y1=2026), place(r, 28, 16, n=10, kind="short", name="GROS VENTRE RIVER AT ZENITH, WY", y1=2026)]
f = low(r, *far)
assert np.isclose(f.low[20], 233, rtol=0.1) and f.low[28] < 28, f.low[18:31].round(1).tolist()     # (as far apart as those two lie)
print("a running gauge has the last word on its own reach: OK")

# ---- below a dam a place that was measured before the dams and since goes by the days since (Flat Creek near Jackson, 1933-1993)
s8, d8 = s.copy(), tempfile.mkdtemp()
for n in os.listdir(d):
    shutil.copy(f"{d}/{n}", d8)
s8.loc[s8.sid.eq("a:c8"), "below_dam"] = "at High Lake"
q8 = pd.read_csv(f"{d8}/{H.HAND}", dtype={"site_no": str})
mine = q8[q8.site_no.eq("02000008")]
q8 = pd.concat([q8, mine.assign(date=[f"1960-09-{t:02d}" for t in range(1, len(mine) + 1)], cfs=mine.cfs * 6)])
q8.to_csv(f"{d8}/{H.HAND}", index=False)
c8 = cards(s8, d8)[0].set_index("sid").loc["a:c8"]
low8 = float(z_.low_cfs["a:c8"])                         # (what its days since then alone say)
assert c8.low_from == "hand" and "4 summer visits" in c8.low_note and "1960" not in c8.low_note, c8.low_note
assert abs(np.log(c8.low_cfs / low8)) < np.log(1.4), (c8.low_cfs, low8)
print("below a dam the days since the dams count: OK")

# ---- the driest month's mean has its storms in it: the card tells of both where they lie far apart (Cranberry River: 33 cfs, half the days under 22 or so)
day = pd.date_range("2011-01-01", "2020-12-31")
flash = pd.DataFrame({"site_no": "1", "date": day, "cfs": np.where(day.day <= 3, 200.0, 10.0)})
h = H.half_days(flash)["1"]
assert np.isclose(h, 10 / H.yearly_lows(flash).loc["1"].median()), h
g9 = types.SimpleNamespace(kind="gauge", y0=1944, y1=2026, est=np.log(33.0), ran=0.0, half=0.70)
assert H.words(g9) == ("the USGS gauge here (1944–2026) puts the low flow of a typical July–October at 33 cfs, the average of its driest month; half that "
                       "month's days run under about 23"), H.words(g9)
g9.half = 0.9
assert H.words(g9).endswith("at 33 cfs") and measuredwords.flow(types.SimpleNamespace(low_note=H.words(g9), low_cfs=33.0)) == measuredwords.HERE
print("the driest month's mean and its middle day: OK")

# ---- a gauge that speaks for its own stretch stays on its own creek (the North Fork Tule's, 0.3 cfs, on the river line of the Middle Fork, 11)
s_, r = creek_of(*[(400 + 2 * i, 100, 1, "model") for i in range(40)])
r.loc[r.index[:18], "creek"] = "MIDDLE FORK TULE RIVER"
z = low(r, place(r, 20, 5, name="NF TULE R A SPRINGVILLE CA", alone=True, y1=1960, on="PACIFIC CREEK")).low.to_numpy()
assert np.allclose(z[:18], 100) and np.allclose(z[18:24], 5, rtol=0.15), z.round(1)
print("a gauge at a dam or a spring stays on its own creek: OK")

# ---- an ended gauge that found its creek dry sets no figure: the estimate stands, and the card says what the gauge found (the user: never
# show a wet creek as dry; Indian Creek near Alpine, dry in the seven summers 1954 to 1960, the model 22 cfs)
def with_old(cfs, first, last, name="CREEK 35 NEAR TOWN"):
    e_, days_ = tempfile.mkdtemp(), pd.date_range(f"{first}-01-01", f"{last}-12-31")
    for n in os.listdir(d):
        shutil.copy(f"{d}/{n}", e_)
    pd.concat([old7, pd.DataFrame({"site_no": "01000042", "date": days_.strftime("%Y-%m-%d"), "cfs": np.where(days_.month.isin([7, 8, 9, 10]), cfs, 3.0)})]
              ).to_csv(f"{e_}/gauges_daily.csv.gz", index=False)
    pd.concat([gpd.read_file(f"{d}/gauge_sites.gpkg"), extra7.iloc[1:2].assign(begin_date=f"{first}-01-01", end_date=f"{last}-12-31", station_nm=name)]).to_file(f"{e_}/gauge_sites.gpkg")
    z, said = cards(s, e_)
    return z.set_index("sid"), said
for first, last in ((1990, 2002), (1990, 1992)):                # (seven summers and more, and a record of three: "short")
    z9, said9 = with_old(0.0, first, last)
    c9_, w9 = z9.loc["a:c35"], f"a gauge here measured almost no water in late summer, {first} to {last}"
    assert np.isclose(c9_.low_cfs, z_.low_cfs["a:c35"], atol=.011) and c9_.low_cfs > H.DRY, ("a gauge of long ago shows a wet creek dry", c9_.low_cfs, z_.low_cfs["a:c35"])
    assert c9_.low_note == f"{w9}; today's creek may be far smaller than this estimate", c9_.low_note
    assert c9_.low_from not in measuredwords.GAUGED and measuredwords.flow(c9_) == measuredwords.GUESS and measuredwords.may_be_less(c9_.low_note)
    assert np.allclose(z9.low_cfs, z_.low_cfs, rtol=0, atol=.011) and "ended before 2011: 1, told of beside the estimate on" in said9, said9
assert with_old(0.0, 2004, 2016)[0].low_cfs["a:c35"] == H.LEAST, "a dry gauge with summers since 2011 speaks as any other"
z9 = with_old(0.06, 1990, 2002)[0].loc["a:c35"]
assert z9.low_from == "gauge" and z9.low_cfs < 0.1 and z9.low_note.startswith("the USGS gauge here"), "an old gauge over 0.05 cfs counts as it did"
p9 = types.SimpleNamespace(kind="gauge", summers=(1954, 1960), y0=1917, y1=1961)
assert H.once_dry(p9, 1.24, False, 22.0) == ("a gauge 1.2 mi up this creek measured almost no water in late summer, 1954 to 1960; today's creek may be "
                                             "far smaller than this estimate")
assert H.once_dry(p9, low=0.02) == "a gauge here measured almost no water in late summer, 1954 to 1960", "an estimate as small says no more"
print("an ended gauge that found its creek dry leaves the estimate, and the card tells of it: OK")
