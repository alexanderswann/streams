"""A score for one kind of trout alone (troutkinds.kind_score; Brook, Brown, Rainbow, Cutthroat): the same number in the tiles, the index, the card's row
and the badge; how sure stands beside it in words; a creek nobody can judge gets no number, not a low one; and each creek is read at its own latitude.
    .venv/bin/python tests/test_species_scores.py
"""
import importlib.util, json, os, re, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/scripts")
os.environ.setdefault("AREA", "lexington_va")
import geopandas as gpd, numpy as np, pandas as pd, shapely
import tiles, troutkinds as K

model = json.load(open(K.MODEL))
r = pd.DataFrame({"sid": list("abcd"), "water_aug": [17.0, 17.0, 17.0, 24.0], "area_km2": [60.0] * 4, "area_full_km2": [60.0] * 4, "gradient_pct": [1.0] * 4, "q_ann_cfs": [30.0] * 4,
                  "water_term": [1.0] * 4})
one = lambda k, p, w, reg="East", nat=("brook",): K.kind_score(r, k, np.array(p, float), reg, nat, None, model, np.array(list(w), object))

# ---- browns and rainbows: the word decides how high it can go, the water and the size the rest ----
v = one("brown", [0.95, 0.75, 0.4, 0.95], "vlpv")
assert v[0] > v[1] > v[2] and v[2] <= 25 and v[3] < 0.6 * v[0], v                          # (75 °F water: far fewer of them)
assert one("brown", [0.05] * 4, "uuuu").max() <= 5
# ---- brook trout: the native score itself, wherever they live; and a kind native to the region the same way ----
p = np.array([0.9, 0.6, 0.3, 0.1])
assert np.allclose(one("brook", p, "vlpu"), K.native_score(r, p, "East", None, model)) and np.allclose(one("rainbow", p, "vlpu", "Pacific", ("rainbow",)), K.native_score(r, p, "Pacific", None, model))

# ---- the maps where a kind's score did not order creeks better than the fish score don't offer it; without that list, none is offered ----
assert "jackson" in model["kind_off"]["b"] and "jackson" in model["kind_off"]["c"] and "lexington_va" not in sum(model["kind_off"].values(), [])
src = open(f"{ROOT}/scripts/troutkinds.py").read()
assert 'for k in (P if "kind_off" in model else ()):' in src and 'np.where(w_ == "x", np.nan' in src, "not known gets no number"

# ---- the reaches come to the model with their own latitude ----
g = gpd.GeoDataFrame({"sid": ["a", "b"], "name": ["X", "Y"], "drainage": ["D", "D"], "area_km2": [5.0, 5.0]}, geometry=[shapely.LineString([(-72.9, y), (-72.89, y)]) for y in (44.2, 36.9)], crs=4326)
got = {}
with tempfile.TemporaryDirectory() as d:
    for n, c in zip(K.PARTS, (["c", "e", "sid", "who", "year", "x", "y", "comid", "creek"], ["e", "k", "v"], ["sid", "e"], ["e", "k"], ["sid", "e"])):
        pd.DataFrame(columns=c).to_csv(f"{d}/kinds_{n}.csv.gz", index=False)
    keep = K.for_map, K.place, K.add_samples, K.state_at
    K.place, K.add_samples, K.state_at = lambda V, s: np.array([], object), lambda V, T, H, *a: (V, T, H), lambda m: np.array(["VT"] * len(m), object)
    K.for_map = lambda r, *a, **k: got.update(r=r) or pd.DataFrame({"ns": [1, 1], "bs": [1, 1], "kb": [1, 1], "kn": [1, 1]})
    try:
        _, lbl = K.on_map(g, d, ["VT"], "central_vt")
    finally:
        K.for_map, K.place, K.add_samples, K.state_at = keep
assert np.allclose(got["r"].lat, [44.2, 36.9], atol=1e-3) and np.allclose(got["r"].lon, -72.895, atol=1e-3), got["r"]
assert lbl["one"] == "bn" and lbl["native"] == "brook trout", lbl
assert K.water(got["r"])["north"].tolist() == [1, 0]

# ---- the list's words: a survey that found it here reads "known" ----
assert K.short("n;l;w;9;;;;60;s2018:4|r;v;;;;;;80;a:3|b;p;n;;;;;9;lw:VA DWR") == "nLw18 rv- bPn"

# ---- carried by the tiles and the index; a map without them has no empty column ----
assert set(tiles.SCORES) == {"fs", "ss", "ns", "bs", "kb", "kn", "kr", "kc"} and set(tiles.SCORES) <= set(tiles.TILE_KEYS) & set(tiles.LO_KEYS) & set(tiles.IDX)

# ---- the tile step by itself (06t_tiles.py): a stretch takes the row of its own line, never a neighbour's ----
spec = importlib.util.spec_from_file_location("t06", f"{ROOT}/scripts/06t_tiles.py")
T = importlib.util.module_from_spec(spec); spec.loader.exec_module(T)
s = gpd.GeoDataFrame({"sid": ["a", "b"], "area_km2": [10.0, 200.0], "area_full_km2": [np.nan, 200.0], "gradient_pct": [2.0, 2.0], "elev_m": [300.0, 300.0], "fish_score": [50.0, 50.0]},
                     geometry=[shapely.LineString([(-79.4, y), (-79.39, y)]) for y in (37.8, 37.8001)], crs=4326)
P = [dict(x=-79.395, y=37.80009, a=10.0, gr=2.0, el=300, fs=50, tk="b;l;n;;;;;40;|s;;s;10;8;12;;93;f2026;Oct 1"), dict(x=-79.395, y=37.8, a=10.0, gr=2.0, el=300, fs=80)]
at = T.match(P, s)
assert at.tolist() == [0, -1], at                                                             # (nearer to the big creek, but it is the small one's; another fish score: none)
assert T.fed(P, at, s) == {"a": ("Oct 1", 2026.0, 93.0)}

# ---- the page ----
if not shutil.which("osascript"):
    print("   skipped the page's words (no JavaScript here)")
else:
    kinds = open(f"{ROOT}/scripts/map_kinds.js").read()
    js = """var window = {}, document = {createElement: () => ({}), head: {appendChild: () => 0}}, streamFilter = {score: () => ""}; window.streamFilter = streamFilter;
    """ + kinds.replace("window.troutKinds =", "var K = window.troutKinds =") + """
    const init = kinds => K.init({D: {lbl: {kinds}}, col: () => "#000"}), out = {};
    init({one: "bnr", native: "brook trout", big: "nr"});
    out.rows = [K.choices().map(c => c[0]), K.ones()];
    out.badge = [K.badge({kn: 62}, "kn"), K.badge({fs: 90}, "kn"), K.blank({fs: 90}, "kn"), K.blank({kn: 0}, "kn"), K.badge({kn: 0}, "kn"), K.blank({fs: 90}, "n")];
    out.line = ["nLw18", "nvw18", "nl-", "np-", "nPu"].map(t => K.line(t, "kn"));
    out.fits = [K.fits("bvn12", "kn"), K.fits("bvn12 np-", "kn"), K.fits("bvn12", "")];
    out.about = [K.about("kb"), K.about("kn"), K.title("kn")];
    init({one: "nr", off: {n: 1}, native: "cutthroat trout", big: "nrc"});
    out.wy = [K.ones(), K.has("kc"), K.has("kn")];
    init({native: "brook trout", big: "nr"});
    out.old = K.ones();
    JSON.stringify(out)"""
    x = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert x["rows"] == [["", "n", "g", "s", "b"], [["kb", "Brook"], ["kn", "Brown"], ["kr", "Rainbow"]]], x["rows"]
    assert x["badge"] == [[62, "BROWN"], None, ["?", "BROWN"], None, [0, "BROWN"], None], x["badge"]
    assert x["line"] == ["Known here, wild", "Very likely, wild", "Likely", "Possible", "Possible, on record here, wild or stocked"], x["line"]
    assert x["fits"] == [False, True, True] and "same as Native" in x["about"][0] and "same as Native" not in x["about"][1] and x["about"][2] == "brown trout score", x
    assert x["wy"] == [[["kn", "Brown"], ["kr", "Rainbow"]], False, True] and x["old"] == [], x
f, m = open(f"{ROOT}/scripts/map_filter.js").read(), open(f"{ROOT}/scripts/map_kinds.js").read()
for k, w in (("kb", "brook"), ("kn", "brown"), ("kr", "rainbow"), ("kc", "cutthroat")):
    assert f'{w}: "{k}"' in f and f'{k}: "{w}"' in m and f'{k}: "{w} trout score"' in f, w           # (the link goes out and comes back)
print("test_species_scores: ok")
