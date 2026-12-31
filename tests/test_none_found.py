"""A survey that took every fish and found no trout, on a creek with no trout on record: x0.7 on the fish score, in the East, up to 50 sq mi
(the user, 2026-12-29). Each condition alone; the bonus for known trout as it was; the popup's breakdown adds up and says why.
.venv/bin/python tests/test_none_found.py"""
import ast, difflib, functools, json, os, re, subprocess, sys, tempfile
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, R)
os.environ["AREA"] = "ne_ct"
# (the map's own fit file, of whichever summers it was made with: a map not built since config.WATER_SUMMERS changed is no fault here)
_fit = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../data/raw/ne_ct/_shared/water_temp_fit.json")
os.environ.update(WATER_REGIONAL="off", WATER_SUMMERS="recent_mark_normal" if os.path.exists(_fit) and '"summers"' in open(_fit).read() else "off")
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import LineString, Point
import derive, finds, nhdline, scoring, spread, stocked, troutspecies, waternames, troutdata as T
from config import CRS

# ---- 11_context.py: which pieces have such a survey and no trout on record (none_alone, none_state) ----
names = {"norm", "cut_lines", "alike", "record_hits", "stock_hits", "STOCKED_KIND", "trout_attrs", "whole_area", "kept_finds", "state_of", "GENERIC", "SEEN", "DOC_NONE", "DNA_NONE", "NOT_EXACT"}
body = [n for n in ast.parse(open(f"{R}/11_context.py").read()).body if getattr(n, "name", None) in names or isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) in names]
ns = dict(stocked=stocked, same_water=waternames.same_water, pd=pd, np=np, re=re, os=os, gpd=gpd, difflib=difflib, functools=functools, troutspecies=troutspecies, nhdline=nhdline, statestreams=__import__("statestreams"), finds=finds, troutdata=T, spread=spread, derive=derive, CRS=CRS,
          side_stream=waternames.side_stream, long_name=waternames.long_name, short_name=waternames.short_name, CA=False, MAP_OUT="/nowhere", trout_ev=None, dna_ev=pd.DataFrame(), fish_ev=None)
exec(compile(ast.Module(body, []), "11_context", "exec"), ns)
# (two square states, for the outlines the census file gives)
x0, y0 = T._area_u.representative_point().coords[0]
at = lambda x, y=0: Point(x0 + x, y0 + y)
halves = gpd.GeoDataFrame(dict(STUSPS=["CT", "XX"]), geometry=[at(0).buffer(20000, cap_style="square"), at(40000).buffer(20000, cap_style="square")], crs=CRS).to_crs(derive.EQUAL_AREA)
derive._state_outlines = lambda: halves
s = gpd.GeoDataFrame(dict(sid=list("abcd") + ["o"], name=["Mill Brook"] * 4 + ["Oak Brook"], area_km2=5.0),
                     geometry=[LineString([at(k * 1000), at(k * 1000 + 1000)]) for k in range(4)] + [LineString([at(500, 3000), at(1500, 3000)])], crs=CRS)
def rec(water, x, y, year, trout=True, kind="CT DEEP survey", lake=False):
    return dict(kind=kind, water=water, year=year, trout=trout, lake=lake, wild_brook=False, comid=np.nan, label=f"{kind} {year}", geometry=at(x, y))
def kept(*rows):
    return gpd.GeoDataFrame([dict(kind=k, water=w, year=y, species=sp, full=False, label=k, geometry=at(x)) for k, w, x, y, sp in rows], geometry="geometry", crs=CRS)
def alone(*rows, fish=None):
    e = gpd.GeoDataFrame(list(rows), geometry="geometry", crs=CRS)
    ns["trout_ev"], ns["fish_ev"] = e, fish
    t = ns["trout_attrs"](s).set_index("sid")
    return {k: int(v) for k, v in t.none_alone.dropna().items()}, set(t.none_state.dropna())
none = rec("Mill Brook", 500, 5, 2012, trout=False)
assert alone(none) == ({"a": 2012, "b": 2012}, {"CT"}), alone(none)                       # (outside California a none speaks for 0.93 mi)
assert alone(none, rec("Mill Brook", 600, 5, 2015, trout=False))[0]["a"] == 2015          # the latest
assert alone(rec("Mill Brook", 500, 5, 1985, trout=False))[0] == {}                       # before 1990: no record
assert alone(rec("Mill Brook", 500, 5, 2012, trout=False, kind="PFBC survey, none found"))[0] == {"a": 2012, "b": 2012}       # a document's
assert alone(rec("Mill Brook", 500, 5, 2012, trout=False, lake=True), rec("Oak Brook", 1000, 3005, 2001))[0] == {}          # a lake's is no creek's
assert alone(none, rec("Oak Brook", 1000, 3005, 2010))[0] == {"a": 2012, "b": 2012}         # another creek's trout
for kind in ("CT DEEP survey", "CT DEEP stocking", "iNaturalist", "USFS eDNAtlas", "stocking (fish in a CT DEEP survey)"):         # any record of trout, newer or older
    for year in (1996, 2020):
        got = alone(none, rec("Mill Brook", 520, 5, year, kind=kind))[0]
        assert got == {}, (kind, year, got)
# a creek stocked on another stretch: its record's line marks c alone, the creek has trout on record for a and b too (2026-12-29)
fed = {**rec("Mill Brook", 2500, 0, 2020, kind="CT DEEP stocking"), "extent": LineString([at(2100), at(2900)]), "somewhere": False}
assert alone(none, fed)[0] == {}, alone(none, fed)
# a find a later survey answered: on record within a mile of it, though no card names it there
far = alone(rec("Mill Brook", 3900, 5, 2008), rec("Mill Brook", 500, 5, 2012, trout=False))[0]
assert "a" in far and "c" not in far and "b" not in far, far                                 # (b ends 1.18 mi off; c, d within the mile or with the find)
assert finds.ALONE_M == 1609
# a stored sample that is on the species line alone is a record too, of whatever year and with none; not one good to half a mile, no other fish, no lake's
for row, out in ((("PFBC survey record", "Mill Brook", 900, np.nan, "brook trout, white sucker"), {}), (("GBIF record", "Mill Brook", 900, 1994, "brown trout"), {}),
                 (("GBIF record", "Mill Brook", 900, 1994, "stocked brown trout"), {}), (("iNaturalist (GBIF)", None, 900, 2016, "brook trout"), {}),
                 ((spread.SQUARE, "Mill Brook", 900, 1994, "brown trout"), {"a": 2012, "b": 2012}), (("GBIF record", "Mill Brook", 900, 1994, "white sucker"), {"a": 2012, "b": 2012}),
                 (("GBIF record", "Mill Pond", 900, 1994, "brown trout"), {"a": 2012, "b": 2012}), (("GBIF record", "Oak Brook", 900, 1994, "brown trout"), {"a": 2012, "b": 2012})):
    assert alone(none, fish=kept(row))[0] == out, (row, alone(none, fish=kept(row))[0])
s2, s = s, s.assign(geometry=s.translate(40000))
assert alone(rec("Mill Brook", 40500, 5, 2012, trout=False))[1] == {"XX"}
s = s2

# ---- the states: from what the later surveys of a region found, no list of maps ----
E = scoring.none_states()
assert {"CT", "VT", "PA", "NC", "TN", "GA", "VA"} <= E and not E & {"CA", "OR", "WA", "WY", "ID", "AK"}
r = pd.read_csv(f"{R}/../data/none_found_regions.csv")
for _, q in r.iterrows():
    assert (q.states.split()[0] in E) == (q.creeks >= scoring.NONE_CREEKS and q.high95 < 1)
assert not re.search(r"ne_ct|central_vt|smokies|n_georgia", open(f"{R}/scoring.py").read().split("def none_states")[1].split("def trout_factor")[0])

# ---- scoring.score(): each condition alone ----
def score(**k):
    f = dict(sid=["s"], name=["Mill Brook"], flow="perennial", len_m=900.0, area_km2=20.0, area_full_km2=20.0, elev_m=200.0, gradient_pct=2.0, shade_pct=60.0, canopy_pct=70, northness=0.05, approach_med_min=30.0, bike_med_min=0,
             trout_water=None, trout_found=np.nan, trout_stocked=np.nan, trout_absent=np.nan, trout_survey=np.nan, brook_found=np.nan, air_aug=18.0, below_dam="", burn_year=np.nan, none_alone=np.nan, none_state=None)
    k = {"stream_km2": k.get("area_full_km2", f["area_full_km2"]), "trout_class": None, **k}      # (as 11_context.py writes them)
    return scoring.score(gpd.GeoDataFrame({**f, **k}, geometry=[LineString([at(0), at(900)])], crs=CRS)).iloc[0]
raw = lambda r: 100 * r.t_water * (0.30 * r.t_size + 0.30 * (0.5 * r.t_cool + 0.35 * 1 + 0.15 * min(max((0.05 + .15) / .3, 0), 1)) + 0.15 + 0.25 * 30 / 120)
plain, cut = score(), score(none_alone=2012.0, none_state="CT")
assert plain.none_factor == 1 and cut.none_factor == scoring.NONE_FOUND == 0.7
assert abs(plain.fish_score - raw(plain)) <= .5 and abs(cut.fish_score - .7 * raw(plain)) <= .5, (plain.fish_score, cut.fish_score, raw(plain))
same = lambda **k: score(**k).fish_score == score(**{**k, "none_alone": np.nan}).fish_score
assert same(none_state="CT") and score(none_state="CT").none_factor == 1                    # nobody surveyed
assert same(none_alone=2012.0, none_state="CA") and same(none_alone=2012.0, none_state="WY") and same(none_alone=2012.0, none_state=None)
assert same(none_alone=2012.0, none_state="CT", area_full_km2=130.0) and not same(none_alone=2012.0, none_state="CT", area_full_km2=129.0)
assert score(none_alone=2012.0, none_state="CT", river_km2=500.0, side_of="Big River").none_factor == 1             # a side channel is as big as its river
for c in ("trout_found", "trout_stocked", "trout_survey", "brook_found"):                      # a trout record of any year
    for y in (1995.0, 2024.0):
        assert same(none_alone=2012.0, none_state="CT", **{c: y}), (c, y)
assert same(none_alone=2012.0, none_state="CT", stock_prog="CT") and same(none_alone=2012.0, none_state="CT", stock_until=2019.0)       # stocked by the state, now or once
# on an agency's list of waters where it found wild trout: the creek's own place on it, not its river's nor a class of whole valleys
for w in ("Class A wild trout stream (brown trout) (PFBC): Mill Brook", "Wild trout stream: natural reproduction (PFBC): Mill Brook", "Wild trout stream, class II (VA DWR): Mill Brook",
          "Mixed wild trout water: Vermont Fish & Wildlife, sampled 2010", "Wild brook trout water: Vermont Fish & Wildlife", "Trout stream: rainbow trout (GRSM fish distribution, 2018): Mill Brook",
          "Coldwater fisheries resource: wild coldwater fish reproduce (MassWildlife): Mill Brook"):
    on = dict(none_alone=2012.0, none_state="CT", trout_water=w)
    assert same(**on, trout_water_own=True) and not same(**on, trout_water_own=False), w
for w in ("Wild brook trout patch (EBTJV / Trout Unlimited): brook trout only", "Trout waters, class Tr (NC DEQ): Mill Brook", "Georgia designated trout stream (GA DNR): Mill Brook", "Designated use HQ-CWF: Mill Brook"):
    assert not same(none_alone=2012.0, none_state="CT", trout_water=w, trout_water_own=True), w
assert score(trout_found=2024.0).trout_factor == 1.2 and score(trout_water="Class A").trout_factor == 1.2             # the bonus as it was
both = score(trout_water="Class A", none_alone=2012.0, none_state="CT")
assert both.trout_factor == 1.2 and both.none_factor == .7
assert same(none_alone=2012.0, none_state="CA", below_dam="Some Dam") and score(none_alone=2012.0, none_state="CT", below_dam="Some Dam").none_factor == .7          # no dam in it
old = score().drop(["none_alone", "none_state"])
assert (scoring.none_factor(gpd.GeoDataFrame([old]), np.array([20.0])) == 1).all()             # context files from before

# ---- the popup: 06_map.py's string, its own check, map_score.js ----
src = ast.parse(open(f"{R}/06_map.py").read()).body
import streamtype
m = dict(np=np, pd=pd, streamtype=streamtype, CLASS_LIFT=scoring.CLASS_LIFT)
exec(compile(ast.Module([n for n in src if getattr(n, "name", None) in ("_fs_dec", "_fs_page", "fs_parts")], []), "06_map", "exec"), m)
rows = [cut, plain, both, score(none_alone=1998.0, none_state="VT", canopy_pct=20, gradient_pct=6.3, area_full_km2=3.0, area_km2=3.0), score(none_alone=2020.0, none_state="NC", air_aug=26.0),
        score(nat_c=1, nat_found=1, n_norec=0, spp_found="brook 2015", trout_found=2015.0, canopy_pct=20, approach_med_min=5.0, area_full_km2=3.0, area_km2=3.0)]
assert rows[-1].barrier_factor == 1.2 and rows[-1].none_factor == 1              # native trout above a waterfall (scoring.barrier_factor)
scoring.BARRIER_EMPTY_ON = True                                                  # (off; were it on, it and a survey with none are one lowering)
two = score(none_alone=2012.0, none_state="CT", nat_c=1, nat_found=0, n_norec=1)
scoring.BARRIER_EMPTY_ON = False
assert (two.none_factor, two.barrier_factor) == (1, .5) and abs(two.fish_score - .5 * raw(plain)) <= .5
rows.append(two)
F = pd.DataFrame(rows).reset_index(drop=True)
fx, bad = m["fs_parts"](F)
assert bad == 0 and all(fx), (bad, fx)
assert fx[0].split()[-1] == "n2012" or " n2012" in fx[0], fx[0]
assert " n" not in fx[1]
sys.path.insert(0, f"{R}/../audit/scripts")
import fish_breakdown_check as B
P = [dict(fx=x, gr=round(float(q.gradient_pct), 1), fs=int(q.fish_score), a=float(q.area_full_km2), fl="summer: year-round") for x, q in zip(fx, rows)]
assert [round(B.rebuilt(p)) for p in P] == [p["fs"] for p in P]
if os.path.exists(B.JSC):
    with tempfile.TemporaryDirectory() as d:
        open(f"{d}/pre.js", "w").write("var window = this;\n")
        open(f"{d}/run.js", "w").write(f"var P = {json.dumps(P)};\nprint(JSON.stringify(P.map(function (p) {{ return [fsParts(p).score, fsParts(p).raw, fsRow(p)]; }})));\n")
        o = subprocess.run([B.JSC, f"{d}/pre.js", f"{R}/map_score.js", f"{d}/run.js"], capture_output=True, text=True)
    assert o.returncode == 0, o.stderr
    out = json.loads(o.stdout)
    assert [a for a, _, _ in out] == [p["fs"] for p in P]
    text = [re.sub(r"<[^>]*>", " ", h).replace("\u00a0", " ") for _, _, h in out]
    assert "A survey in 2012 took all the fish here and found no trout: 30 % off" in text[0] and "× 0.7" in text[0], text[0]
    assert "Native trout live above a waterfall here" in text[-2] and "× 1.2" in text[-2] and "Waterfall" not in text[0]
    assert "no trout are on record up here" in text[-1] and "took all the fish" not in text[-1] and "× 0.5" in text[-1]
    assert "took all the fish" not in text[1] and "designated trout water" in text[2] and "trout found or trout water" not in text[2]
    for (_, raw_, _), t in zip(out, text):                         # the line that sums it up multiplies to the score
        hab, *f = [float(x) for x in re.findall(r"[\d.]+", re.search(r"Score\s+([\d.]+(?: × [\d.]+)*) = [\d.]+(?:, [a-z0-9 ]+)?\s+\d+\s*$", t.strip()).group(1))]
        assert abs(hab * np.prod(f) - raw_) < .2, t
print("test_none_found: ok")
