"""The rivers' part of the fish score (scoring.RIVER_SCORE), "ab" since the user chose both changes, 2026-12-30: off, no score and no page changes; "a",
shade and the valley's side give way to the water's temperature on a wide river; "ab", the state's class of trout water that is the reach's own
(classscope.own_class) closes a part of what is left to 100. The cards say both, and come to the score (06_map.py's fs_parts, map_score.js, and
audit/scripts/fish_breakdown_check.py)."""
import ast, html, json, os, re, subprocess, sys, tempfile
os.environ.setdefault("AREA", "la")
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path[:0] = [R, f"{R}/../audit/scripts"]
import geopandas as gpd, numpy as np, pandas as pd
from shapely.geometry import LineString
import classscope as C, fish_breakdown_check as B, pages, scoring, streamtype, troutdata as T
from config import CRS

assert scoring.RIVER_SCORE == "ab"           # (the user, 2026-12-30: "Yes, both changes")
scoring.watertemp.area_mean = lambda *a_, **k_: 17.0                  # cold water, whatever temperatures of a map lie on this disk: deep water counts as cover only where it is cold
sq = 2.589988
assert scoring.shade_counts([1, 10 * sq, 100 * sq, 2707 * sq]).round(3).tolist() == [1, 1, 0, 0]
assert abs(float(scoring.shade_counts(np.sqrt(1000) * sq)) - 0.5) < 1e-3          # half way by the log

# ---- the classes ----
for label, key in (("Wyoming trout stream, blue ribbon: brook trout, brown trout (WGFD): Snake River", "blue"), ("Wyoming trout stream, green ribbon: brook trout (WGFD)", "green"),
                   ("Blue Ribbon trout stream: 600 lb or more of trout a mile (WGFD): SNAKE RIVER", "blue"), ("Red Ribbon trout stream: 300-599 lb of trout a mile (WGFD)", "red"),
                   ("Class A wild trout stream (brown trout) (PFBC): Penns Creek", "A"), ("Wild trout stream, class I (brook trout) (VA DWR)", "I"),
                   ("Wild trout stream, class II (brown, rainbow trout) (VA DWR)", "II"), ("Wild trout stream, class IV (brook trout) (VA DWR)", "IV"),
                   ("Natural trout water, class VI (VA DEQ): South River", None), ("Wild trout stream: natural reproduction (PFBC)", None), (None, None), (np.nan, None)):
    assert T.trout_class(label) == key, label
by = {k: v for k, (v, _) in T.CLASSES.items()}
assert {k: scoring.CLASS_LIFT.get(k, 0) for k in by} == {k: {3: .5, 2: .25}.get(v, 0) for k, v in by.items()}         # the two best classes alone; none takes anything off
assert B.CLASS_LIFT == scoring.CLASS_LIFT

# ---- whose class it is ----
drawn = lambda *p: LineString(p).buffer(25)
BLUE, GREEN, CLASS_A, VA2 = "Blue Ribbon trout stream (WGFD)", "Green Ribbon trout stream (WGFD)", "Class A wild trout stream (PFBC)", "Wild trout stream, class II (brook trout) (VA DWR)"


def own(reaches, waters):
    """{sid: the key of its own class}, of reaches (sid, name, km2, points drawn downstream) and waters (Designation, Name, geometry), as attrs reads them."""
    s = gpd.GeoDataFrame(dict(sid=[r[0] for r in reaches], name=[r[1] for r in reaches], area_km2=[r[2] for r in reaches]), geometry=[LineString(r[3]) for r in reaches], crs=CRS)
    w = gpd.GeoDataFrame(dict(Designation=[x[0] for x in waters], Name=[x[1] for x in waters], broad=False), geometry=[x[2] for x in waters], crs=CRS)
    near = gpd.sjoin(s[["sid", "geometry"]].assign(geometry=s.buffer(90)), w, predicate="intersects")
    named = np.array([C.names_it(dict(zip(s.sid, s["name"]))[k], n) for k, n in zip(near.sid, near.Name)], bool)
    close = s.set_index("sid").geometry.reindex(near.sid).reset_index(drop=True).distance(w.geometry.reindex(near.index_right).reset_index(drop=True)).to_numpy() <= 30
    t = near[named | close]
    t = C.fill(t[C.speaks(t, s, "sid", 30, w, s.sid)], s, "sid", 30, w, s.sid)
    return C.own_class(t, s, "sid", 30, 90, w, s.sid, s.area_km2, T.trout_class, lambda k: T.CLASSES[k][0])


river = [("r1", "Snake River", 4000, [(-3000, 0), (0, 0)]), ("r2", "Snake River", 4100, [(0, 0), (3000, 0)])]
line = drawn((-3000, 0), (3000, 0))
assert own(river, [(BLUE, "SNAKE RIVER", line)]) == {"r1": "blue", "r2": "blue"}
# a side creek has none from the river it joins: not at its mouth, nor where its last stretch runs beside it, named or not
side = [("s1", "Hoback River", 1400, [(0, 1000), (0, 60)]), ("s2", "Hoback River", 1400, [(0, 60), (0, 0)]), ("s3", "Cottonwood Creek", 190, [(1500, 400), (1000, 20), (600, 20), (500, 0)]),
        ("s4", None, 3, [(-1500, 45), (-1100, 45), (-1000, 0)])]
assert own(river + side, [(BLUE, "SNAKE RIVER", line)]) == {"r1": "blue", "r2": "blue"}
assert own(river + side, [(BLUE, "SNAKE RIVER", line), (GREEN, "Hoback River", drawn((0, 1000), (0, 0)))]) == {"r1": "blue", "r2": "blue", "s1": "green", "s2": "green"}
# ... and a river none from a creek whose line lies along a piece of it (the West Branch Susquehanna and Aughanbaugh Run)
assert own([("w", "West Branch Susquehanna River", 13000, [(0, 0), (400, 0)])], [(CLASS_A, "Aughanbaugh Run", drawn((0, 0), (400, 0)))]) == {}
# a class on under half of a long reach is not the reach's, though it is the creek's own; on over half it is; of two, the one along more of it
penn = [("p", "Penns Creek", 200, [(0, 0), (3000, 0)])]
assert own(penn, [(CLASS_A, "Penns Creek", drawn((0, 0), (1000, 0)))]) == {}
assert own(penn, [(CLASS_A, "Penns Creek", drawn((0, 0), (1800, 0)))]) == {"p": "A"}
assert own(river[:1], [(BLUE, "Snake River", drawn((-3000, 0), (-1600, 0))), (GREEN, "Snake River", drawn((-1600, 0), (0, 0)))]) == {"r1": "green"}
# the class drawn along a small creek under another name is its own, unless the creek of that name is what it joins, ten times its size, and the name is not a side creek's
small = [("v", "Christian Run", 1.5, [(0, 2000), (0, 0)])]
assert own(small, [(VA2, "Laurel Fork, 07LAR-01T", drawn((0, 2000), (0, 0)))]) == {"v": "II"}
fork = [("f", "Laurel Fork", 40, [(-900, 0), (900, 0)])]
assert own(small + fork, [(VA2, "Laurel Fork, 07LAR-01T", drawn((0, 2000), (0, 0)))]) == {"v": "II"}         # (Virginia's code for a side creek)
assert own(small + fork, [(VA2, "Laurel Fork, 07LAR-01", drawn((0, 2000), (0, 0)))]) == {}
# the gap of a braided river, whose line lies well off ours, is closed; an unnamed creek has the class drawn along it
braid = [("b1", "Snake River", 4000, [(0, 3000), (0, 2000)]), ("b2", "Snake River", 4001, [(0, 2000), (0, 1000)]), ("b3", "Snake River", 4002, [(0, 1000), (0, 0)])]
assert own(braid, [(BLUE, "Snake River", drawn((0, 3000), (0, 2000), (400, 1900), (400, 1100), (0, 1000), (0, 0)))]) == {"b1": "blue", "b2": "blue", "b3": "blue"}
assert own([("u", None, 4, [(0, 2000), (0, 0)])], [(CLASS_A, "UNT to Spruce Run (RM 4.09)", drawn((0, 2000), (0, 0)))]) == {"u": "A"}

# ---- scoring.score(), each switch ----
at = lambda x: (500000.0 + x, 4800000.0)
BASE = dict(sid="t:1", name="Snake River", flow="perennial", water_class="year-round", water=1.0, area_km2=7000.0, area_full_km2=7000.0, stream_km2=7000.0, shade_pct=5.0, canopy_pct=10.0, northness=-0.2,
            gradient_pct=0.2, approach_med_min=5.0, bike_med_min=0.0, air_aug=16.0, elev_m=1800.0, trout_found=scoring.THIS_YEAR - 2.0, trout_absent=np.nan, trout_water="Blue Ribbon trout stream (WGFD): SNAKE RIVER", trout_class="blue", len_m=900.0)


def score(switch="off", **k):
    scoring.RIVER_SCORE = switch
    try:
        return scoring.score(gpd.GeoDataFrame({c: [v] for c, v in {**BASE, **k}.items()}, geometry=[LineString([at(0), at(900)])], crs=CRS)).iloc[0]
    finally:
        scoring.RIVER_SCORE = "ab"


off, a, ab = score(), score("a"), score("ab")
assert not {"t_shade", "class_lift"} & set(off.index) and "class_lift" not in a.index                # off, the table is as it was
assert a.t_shade == 0 and ab.class_lift == 0.5 and off.fish_score < a.fish_score < ab.fish_score, (off.fish_score, a.fish_score, ab.fish_score)
assert abs(ab.fish_score - (a.fish_score + 100) / 2) <= 1                                           # half of the way
creek = dict(area_km2=20.0, area_full_km2=20.0, stream_km2=20.0)
assert score("a", **creek).fish_score == score(**creek).fish_score                                  # under 10 sq mi nothing changes
assert score("a", area_km2=5.0, area_full_km2=5.0).t_big == 7000                                    # a river's arm is the river
assert score("ab", trout_class="green").fish_score == score("ab", trout_class=None).fish_score == a.fish_score
assert score("ab", trout_class="red").class_lift == .25 and score("ab", water=0.4, trout_found=np.nan, trout_water=None, flow="intermittent").class_lift < .5     # less where the water is not always there
assert abs(score("ab", burn_year=float(scoring.THIS_YEAR), burn_sev=1.0).class_lift - .5 * .4) < 1e-9 and score("ab", nat_c=1, nat_found=1, n_norec=0, spp_found="cutthroat 2024").class_lift <= .5
try:
    score("on")
    raise AssertionError("any word turned it on")
except SystemExit:
    pass

# ---- the cards ----
src = ast.parse(open(f"{R}/06_map.py").read()).body
m = dict(np=np, pd=pd, streamtype=streamtype, CLASS_LIFT=scoring.CLASS_LIFT)
exec(compile(ast.Module([n for n in src if getattr(n, "name", None) in ("_fs_dec", "_fs_page", "fs_parts")], []), "06_map", "exec"), m)
mid = dict(area_km2=120.0, area_full_km2=120.0, stream_km2=120.0, trout_class="A")
rows = [off, a, ab, score("a", **mid), score("ab", **mid), score("ab", trout_class="red", water=0.4, trout_found=np.nan, trout_water=None, flow="intermittent"), score("ab", trout_class="II", approach_med_min=200.0, canopy_pct=70.0, northness=.3),
        score("ab", **{**creek, "trout_class": "I"}), score("ab", **mid, dry_cfs=300.0), score("ab", **{**creek, "trout_class": None}, dry_cfs=300.0)]
# deep water stands in for shade (deep_cover) as far as shade counts: the whole of it on a creek, a part on a stream of 46 sq mi, nothing on a wide river
deep_ab, deep_mid, deep_creek = score("ab", dry_cfs=5000.0), rows[8], rows[9]
assert deep_ab.fish_score == ab.fish_score and np.isnan(deep_ab.t_deep) and score("off", dry_cfs=5000.0).fish_score > off.fish_score
assert deep_mid.t_deep == 1 and 0 < deep_mid.t_shade < 1 and deep_mid.fish_score > rows[4].fish_score and deep_creek.t_shade == 1
for q, plain in ((deep_mid, rows[4]), (deep_creek, score("ab", **{**creek, "trout_class": None}))):
    v, sh = q.t_shade, float(np.clip((1 - .95 * .92) / .45, 0, 1))
    assert abs(q.thermal - ((1 - .5 * v) * q.t_cool + v * .35 + v * .15 * 0)) < .0051 and abs(q.thermal - plain.thermal - v * .35 * (1 - sh)) < .0101, (q.thermal, plain.thermal, v, sh)
P = []
for q in rows:
    F = pd.DataFrame([q]).reset_index(drop=True)
    fx, bad = m["fs_parts"](F)
    assert bad == 0 and fx[0], (bad, fx)
    P.append(dict(fx=fx[0], gr=round(float(q.gradient_pct), 1), fs=int(q.fish_score), a=float(q.area_full_km2), fl="summer: year-round"))
flags = [p["fx"].split()[8:] for p in P]
assert not [f for f in flags[0] if f[0] in "SL"] and "S0" in flags[1] and {"S0", "Lblue"} <= set(flags[2]) and any(re.fullmatch(r"S\.\d+", f) for f in flags[3]) and "LA" in flags[4]
assert "P1" in flags[8] and any(f[0] == "S" for f in flags[8]) and "LA" in flags[8] and "P1" in flags[9] and not [f for p in flags[:8] for f in p if f[0] in "PD"]
assert "LI" in flags[7] and not [f for f in flags[7] if f[0] == "S"]
assert [round(B.rebuilt(p)) for p in P] == [p["fs"] for p in P]
if os.path.exists(B.JSC):
    with tempfile.TemporaryDirectory() as d:
        open(f"{d}/pre.js", "w").write("var window = this;\n")
        open(f"{d}/off.js", "w").write(pages.score_js(False))
        open(f"{d}/run.js", "w").write(f"var P = {json.dumps(P)};\nprint(JSON.stringify(P.map(function (p) {{ return [fsParts(p).score, fsRow(p)]; }})));\n")
        run = lambda js: json.loads(subprocess.run([B.JSC, f"{d}/pre.js", js, f"{d}/run.js"], capture_output=True, text=True, check=True).stdout)
        out, plain = run(f"{R}/map_score.js"), run(f"{d}/off.js")
    assert [s for s, _ in out] == [p["fs"] for p in P]
    assert plain[0] == out[0]                                                                          # a reach without the flags reads the same with and without the lines
    text = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", h)).replace("\u00a0", " ")) for _, h in out]
    assert "wide river" not in text[0] and "wide river: shade not counted" in text[1] and "of the way" not in text[1]
    assert "Wyoming's blue ribbon water: half of the way to 100" in text[2] and "wide river: shade not counted" in text[2], text[2]
    assert re.search(r"counts \d+% as much on a stream this big", text[3]) and "Pennsylvania's Class A wild trout water: half of the way to 100" in text[4], text[3]
    assert re.search(r"Wyoming's red ribbon water: \d+% of the way to 100", text[5]), text[5]
    assert "Virginia's class I wild trout stream: half" in text[7]
    assert re.search(r"Cover deep water, about 1\.7 ft on average in late summer \(\d+% shade\) \(counts \d+% as much on a stream this big\)", text[8]) and "Cover deep water" in text[9] and "as much" not in text[9], text[8]
    for t, p in zip(text, P):                    # the lines add up to the habitat, their fulls to 100, and the last line to the score
        got = [(float(x), float(y)) for x, y in re.findall(r"([\d.]+) of ([\d.]+)(?= |$)", t.split("is made", 1)[1].split("Summer flow")[0])]
        assert abs(sum(x for x, _ in got[:-1]) - got[-1][0]) < .05 and abs(sum(y for _, y in got[:-1]) - 100) < .16 and got[-1][1] == 100, (got, t)
        if "of the way to 100" in t:
            raw, up, end = map(float, re.search(r"= ([\d.]+), \+ ([\d.]+) = ([\d.]+)", t).groups())
            assert abs(raw + up - end) < .11 and round(end) - p["fs"] in (0, 1, -1), t
    js = open(f"{R}/map_score.js").read()
    said = {k: (float(v), w) for k, v, w in re.findall(r'(\w+): \[(0\.\d+), "([^"]+)"\]', js)}
    assert said == {k: (v, T.CLASSES[k][1]) for k, v in scoring.CLASS_LIFT.items()}, said
# on, the pages carry it whole; off, nothing of it
assert pages.score_js() == pages.score_js(True) == open(f"{R}/map_score.js").read()
assert "ivers" not in pages.score_js(False) and "CLASSES" not in pages.score_js(False)
assert pages._page_file("map_score.js") == pages.score_js()
print("test_river_score: ok")
