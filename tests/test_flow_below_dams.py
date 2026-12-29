"""The flow a creek's card shows below a dam (the Yuba below Englebright Dam read 1.3 cfs where its gauge measures 850;
2026-12-29). The flow model is for natural flow, so 05b_flow.py leaves the water from above a dam out of a reach below it:
right for the score, no figure for a card. On a made-up river here: a dam with a lake, a gauge 1 km below it, a diversion
dam 3 km below, and beside it a creek below a lake with no dam. The card shows the gauge's measured flow, down to the
next dam; below that it says that the dam sets the flow, with no figure; the lake's creek gets the whole drainage's
estimate; an ordinary creek and a map whose flow model has the dams in it keep what they had; the class, the score and
the score's own flow never change."""
import ast, json, os, re, subprocess, sys, tempfile, types
import numpy as np, pandas as pd, geopandas as gpd, shapely
from shapely.geometry import LineString, Point, box

HERE = os.path.dirname(os.path.realpath(__file__))
S = f"{HERE}/../scripts"
sys.path.insert(0, S)
import measuredwords as measured

# ---- the card's words, as 06_map.py makes them (its functions alone: the step itself builds a map)
src = open(f"{S}/06_map.py").read()
WANT = {"cfs", "gauge_label", "water_word", "peers", "peers_of", "trout_why", "flow_who", "nhd_tag", "summer_flow", "model_flow", "low_line",
        "gauge_words", "dam_words", "card_flow"}
page = {"pd": pd, "re": re, "THIS_YEAR": 2026, "FLOW_DRIES": True, "LBL": {"flow": "TNC Natural Flows model"},
        "statehydro": types.SimpleNamespace(label=lambda b: b), "measured": measured}
for n in ast.parse(src).body:
    if (isinstance(n, ast.FunctionDef) and n.name in WANT) or (isinstance(n, ast.Assign) and
                                                              getattr(n.targets[0], "id", "") == "_GAUGE_WORDS"):
        exec(ast.get_source_segment(src, n), page)


def reach(**k):
    r = dict(water_class="year-round", water_rule="NHD class", model_class="mostly dry", water_floor="dam", flow="perennial",
             flow_src="model", flow_years=0.07, dry_cfs=0.01, dry_cfs_drought=0.0, below_dam=None, below_div=None,
             div_share=np.nan, div_years=None, water_by_gauge=False, gauge_name="BIG R BL HIGH DAM NR TOWN CA", gauge_share=1.0,
             gauge_years="2011–2024", water_term=1.0, trout_water=None, flow_from=None, flow_dam=None, low_cfs=np.nan,
             low_cfs_dry=np.nan, q_ann_cfs=np.nan, mean_from=None, flow_years_at=None)
    return types.SimpleNamespace(**{**r, **k})


below = dict(flow_dam="High Lake")
said = page["summer_flow"](reach(flow_from="gauge", low_cfs=850.1, low_cfs_dry=600.0, q_ann_cfs=2320.0, mean_from="gauge",
                                 flow_years_at="2011–2024", **below))
assert "0.01 cfs" not in said and "7%" not in said, f"the ground below the dam alone, as the river's flow: {said}"
assert "measured low flow 850 cfs in a typical July–October, 600 cfs in a drought year, and 2320 cfs on average" in said, said
assert "2011–2024, the USGS gauge on this creek (Big River below High Dam near Town, CA)" in said, said
assert said.startswith("year-round · ") and said.endswith(" · NHD: perennial"), said
said = page["summer_flow"](reach(flow_from="dam", mean_from="dam", gauge_name=None, **below))
assert "the dam at High Lake upstream sets the flow; no gauge measures this stretch" in said and not re.search(r"\d cfs", said), said
said = page["summer_flow"](reach(flow_from="dam", mean_from="dam", below_div="the diversions on Big River", div_share=1.0,
                                 div_years="2011–2024", **below))
assert "the gauge on this creek does not measure this stretch" in said and "the USGS gauge there kept flowing 100%" in said, said
assert page["dam_words"]("unnamed reservoir") == "a dam upstream sets the flow"
assert "dam upstream" not in page["dam_words"](None), "only that a lake or dam lies above is known there"
said = page["summer_flow"](reach(flow_from="lake", low_cfs=7.0, low_cfs_dry=3.2, flow_dam="Clear Lake"))
assert "low flow about 7.0 cfs" in said and "for its whole watershed, Clear Lake above it included" in said, said
plain = reach(water_rule=None, water_floor=None, model_class="year-round", dry_cfs=2.0, dry_cfs_drought=1.0, flow_years=1.0)
assert page["summer_flow"](plain) == ("year-round · low flow about 2.0 cfs in a typical July–October, 1.0 cfs in a drought year · "
                                      "kept flowing 100% of summers since 2011 (TNC Natural Flows model) · NHD: perennial")

# ---- which reaches get which figure (cardflow.py)
import cardflow as cf
CRS = 32610
km = lambda *p: LineString([(x * 1000, y * 1000) for x, y in p])
# the river runs south down x = 0: above the lake, in it (y 10-12), below its dam (y 10); a gauge at y 9, a diversion dam
# at y 7. A creek beside it at x = 5 leaves a lake with no dam (y 10-12); another at x = 9 meets no lake
rows = [("r:1", 0, 14, 12, 500, 500, 500), ("r:2", 0, 12, 10, 505, 505, 505), ("r:3", 0, 10, 8.5, 5, 5, 510), ("r:4", 0, 8.5, 7.5, 8, 8, 513),
        ("r:5", 0, 7.5, 6, 10, 10, 515), ("r:6", 5, 10, 8, 2, 2, 40), ("r:7", 9, 10, 8, 30, 30, 30), ("r:8", 0.3, 9.6, 8.6, 1, 1, 1)]
s = gpd.GeoDataFrame([dict(sid=a, area_km2=e, area_edge_km2=e, area_full_km2=f, q_ann_cfs=20.0, water_class="year-round",
                           gauge_site=None, gauge_area_km2=np.nan, geometry=km((x, y0), (x, y1))) for a, x, y0, y1, _, e, f in rows], crs=CRS)
s.loc[s.sid.isin(["r:3", "r:4", "r:5"]), ["gauge_site", "gauge_area_km2"]] = ["01234567", 511.0]
s.loc[1, "water_class"] = "reservoir"
s["side_sid"], s["cut_sid"] = None, None
s.loc[7, "side_sid"] = "r:3"                                    # a side channel of the river below its dam
v2 = gpd.GeoDataFrame([dict(comid=c, hydroseq=h, dnhydroseq=d, totdasqkm=a, geometry=km((x, y0), (x, y1))) for c, h, d, a, x, y0, y1 in (
    (1, 40, 30, 500., 0, 14, 12), (2, 30, 20, 509., 0, 12, 10), (3, 20, 0, 515., 0, 10, 6),
    (4, 50, 45, 36., 5, 12, 10), (5, 45, 0, 40., 5, 10, 8), (6, 60, 0, 30., 9, 10, 8))], crs=CRS)
lakes = gpd.GeoDataFrame(dict(gnis_name=["High Lake", "Clear Lake"], dammed=[True, False]),
                         geometry=[box(-500, 10000, 500, 12000), box(4500, 10000, 5500, 12000)], crs=CRS)
line = np.array([1, 2, 3, 3, 3, 5, 6, 3.0])
natural = pd.DataFrame(dict(low=[60, 61, 62, 62, 62, 7, 3, 1.0], low_dry=[30, 30, 31, 31, 31, 3, 1, 0.5]))
day = pd.date_range("2011-01-01", "2020-12-31")
wet = np.where(day.month.isin([7, 8, 9, 10]), 850.0, 2500.0) + np.where(day.month == 1, (day.year - 2010) * 1000.0, 0)
flows = cf.gauge_flows(pd.DataFrame(dict(site_no="01234567", date=day, cfs=wet)))
dams, gauges = shapely.points([(0, 9990), (0, 7000)]), {"01234567": Point(0, 9000)}
shares = cf.lake_shares(v2, lakes)
assert shares.dam[3] > 0.9 and shares.dam_name[3] == "High Lake" and shares.dam[5] == 0 and shares["lake"][5] == 0.9, shares
got = cf.figures(s, line, shares, natural, np.full(8, 55.0), lakes, dams, gauges, flows).set_index(s.sid)
assert list(got.flow_from.where(got.flow_from.notna(), "-")) == ["-", "-", "gauge", "gauge", "dam", "lake", "-", "gauge"], got
assert got.low_cfs["r:3"] == 850 and got.mean_cfs["r:4"] > 1900 and got.mean_from["r:3"] == "gauge", got
assert np.isnan(got.low_cfs["r:5"]) and np.isnan(got.mean_cfs["r:5"]) and got.flow_dam["r:5"] == "High Lake", got  # past the diversion
assert got.low_cfs["r:6"] == 7 and got.mean_cfs["r:6"] == 55 and got.flow_dam["r:6"] == "Clear Lake", got
assert got.low_cfs["r:8"] == 850 and np.isnan(got.mean_cfs["r:8"]), got                     # the side channel: not the river's mean

# a gauge that doesn't see the high water gives its low flow and no mean: its days over the scale are missing, or cut off
f = lambda q, keep: cf.gauge_flows(pd.DataFrame(dict(site_no="1", date=day, cfs=q))[keep]).loc["1"]
assert f(np.minimum(wet, 1000), np.ones(len(day), bool))["mean"] != f(np.minimum(wet, 1000), np.ones(len(day), bool))["mean"]
gone = f(wet, ~((day.year % 2 == 0) & (day.month == 1)))
assert gone.low == 850 and np.isnan(gone["mean"]), gone

# a map whose flow model counts the whole drainage, dams and all: nothing changes but the names of the columns to show
o = s.assign(dry_cfs=1.5, dry_cfs_drought=0.7, fish_score=50.0)
for natural_ in (False, True):
    if natural_:
        cf.read = lambda r, m: cf.figures(r, line, shares, natural, np.full(8, 55.0), lakes, dams, gauges, flows)
    t = cf.on_cards(o, {k: "01234567" for k in ("r:3", "r:4", "r:5")}, "", natural_)
    for c in ("dry_cfs", "dry_cfs_drought", "water_class", "fish_score"):
        assert t[c].equals(o[c]), f"{c} changed"
    if not natural_:
        assert t.low_cfs.eq(1.5).all() and t.q_ann_cfs.eq(20).all() and t.flow_from.isna().all(), t
assert list(t.low_cfs.fillna(-1)) == [1.5, 1.5, 850, 850, -1, 7, 1.5, 850] and list(t.q_ann_cfs.fillna(-1))[4:7] == [-1, 55, 20], t
drops = gpd.GeoDataFrame(dict(dry_cfs=[0.01, 0.01, 2.0]), geometry=[Point(10, 9500), Point(10, 6500), Point(2000, 2000)], crs=CRS)
d = cf.on_drops(drops, t)
assert list(d.flow_from.where(d.flow_from.notna(), "-")) == ["gauge", "dam", "-"] and list(d.low_cfs.fillna(-1)) == [850, -1, 2], d

# ---- the specs line on the pages (map_specs.js, under macOS's JavaScriptCore where there is one)
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc"
if os.path.exists(JSC):
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as fh:
        p = dict(a=2870, gr=0.6, o=6, le=80)
        fh.write("var window = this, document = {createElement: () => ({}), getElementById: () => ({}), head: {appendChild() {}}, addEventListener() {}, "
                 "querySelectorAll: () => []}, location = {hash: ''}, addEventListener = () => {};\n"
                 + open(f"{S}/map_specs.js").read()
                 + "\n" + "".join(f"print(streamSpecs.row({json.dumps({**p, **k})}, {{like: false}}));\n" for k in (
                     dict(q=2320, qs="g"), dict(qs="d"), {}, dict(q=2320))))
    out = subprocess.run([JSC, fh.name], capture_output=True, text=True)
    os.unlink(fh.name)
    rows_ = out.stdout.replace("\u00a0", " ").strip().split("\n")
    assert out.returncode == 0 and len(rows_) == 4, out
    for has_, r_ in zip((">2,320 cfs mean (measured), about 2.4 ft/s · ", ">flow set by a dam upstream · slope", ">no flow estimate · slope",
                         ">about 2,320 cfs mean, "), rows_):
        assert has_ in r_, (has_, r_)
print("flow below dams: ok")
