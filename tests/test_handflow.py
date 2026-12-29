"""The low flow a card shows, corrected by what USGS measured (handflow.py; Laurelly Fork read 2.39 cfs where eight summer
visits found 0.12 to 1.5, 2026-12-29). On a made-up map here: forty creeks the flow model reads three times too high, most
measured by hand, and a river with a gauge. The cards of the creeks nobody measured come down too, the river's follow its
gauge, a flood isn't taken for a low flow, a record from before a dam says nothing below it, a creek is never shown dry,
a map whose hidden places don't gain keeps its figures, and the class and the score's own flow never change."""
import ast, contextlib, io, os, re, sys, tempfile, types
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import LineString, Point

os.environ.setdefault("AREA", "ne_ct")
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, f"{HERE}/../scripts")
import handflow as H, measuredwords as measured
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
assert low7.low_note is None and low7.low_cfs == low7.dry_cfs, (low7.low_note, low7.low_cfs, low7.dry_cfs)
print("a record from before a dam says nothing below it: OK")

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
p = lambda **k: types.SimpleNamespace(**{**dict(kind="hand", y0=1975, y1=2001, days=8, lo=0.1, hi=1.5, est=np.log(0.5)), **k})
assert H.words(p()) == "measured by USGS on 8 summer visits, 1975–2001: 0.1 to 1.5 cfs", H.words(p())
assert H.words(p(days=1, y1=1975, hi=0.1), 0.8, False) == "measured by USGS 0.8 mi up this creek on one summer visit, 1975: 0.1 cfs"
assert H.words(p(lo=0, hi=0)).endswith(": no flow") and H.words(p(lo=0)).endswith(": 0 to 1.5 cfs")
assert "most July–October days" in H.words(p(kind="short"))
S = open(f"{HERE}/../scripts/06_map.py").read()
page = {"pd": pd, "re": re, "THIS_YEAR": 2026, "FLOW_DRIES": False, "LBL": {"flow": "NHDPlus flow model"},
        "statehydro": types.SimpleNamespace(label=lambda b: b), "measured": measured}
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
assert est.startswith("estimated from rainfall, this area's gauges and flows USGS measured on creeks around here · "), est
old = card(low_from=None, low_note=None, low_cfs=2.39, low_cfs_dry=1.4)
assert "low flow about 2.4 cfs" in old and "measured" not in old and old.startswith("estimated from "), old
assert card(low_from=None, low_note=H.words(p()), low_cfs=2.39).count("low flow about") == 1
print("the card says measured or estimated, and one low flow only: OK")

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
