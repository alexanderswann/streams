"""audit/scripts/label_glyphs.py: a label with a character whose glyph file the site lacks is found, a card's word isn't a label, and
every label layer of the pages is known to it.
    .venv/bin/python tests/test_label_glyphs.py
"""
import json, os, re, sys, tempfile
import numpy as np, shapely
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [f"{ROOT}/scripts", f"{ROOT}/audit/scripts"]
import label_glyphs as g, tilelib

# the pages' label layers (map_facts.js, map_public.js and one in map3d.html come with the live score): a new one goes into LABELS (or of_map) and USES
has = {f: open(f"{ROOT}/scripts/{f}", encoding="utf-8").read().count('"text-field"') for f in g.USES if os.path.exists(f"{ROOT}/scripts/{f}")}
assert all(n <= g.USES[f] for f, n in has.items()), f"label layers changed: {has}: add the new one to label_glyphs.py"
others = [f for d in ("", "web/lib/streams/") for f in os.listdir(f"{ROOT}/scripts/{d}") if re.search(r"\.(js|html)$", f) and d + f not in g.USES
          and f != "portable.html" and '"text-field"' in open(f"{ROOT}/scripts/{d}{f}", encoding="utf-8").read()]
assert not others, others

G = g.ranges(f"{ROOT}/scripts/web/lib/glyphs")
assert all({0, 256, 768, 8192} <= v for v in G.values()), G
# (the Shoshone names around Jackson: a and i with a line below, U+0331)
assert all(g.lacking("Tupateheya Naokwa\u0331i\u0331de", G[f]) == set() for f in (g.MEDIUM, g.ITALIC))
assert g.lacking("Smith’s Run\nabout 38 ft drop – Ōkami, ÿ", G[g.MEDIUM]) == set() and g.lacking("≈38 ft", G[g.MEDIUM]) == {"≈"}

with tempfile.TemporaryDirectory() as d:
    os.makedirs(f"{d}/aa")
    ts = tilelib.TileSet(maxzoom=13, minzoom=5)
    at = lambda n: np.array([shapely.Point(-79.4 + i / 100, 37.8) for i in range(n)], dtype=object)
    ts.add_layer("drops", at(2), [dict(lb="Step ≈12 ft", s="step"), dict(lb="Step 9 ft", s="≈ only on the card")], minzoom=10)
    ts.add_layer("streams", at(1), [dict(n="Smith’s Run", no="≈ 3 cfs")], minzoom=10)
    ts.write_pmtiles(f"{d}/aa/map.pmtiles")
    open(f"{d}/aa/map3d_core.js", "w", encoding="utf-8").write("window.MAP3D=" + json.dumps(dict(
        towns=[["Łódź", 0, 0, 5, 1]], trail_labels=[dict(t="Trail ☃")], pct_labels=[], lbl=dict(long_trail="Appalachian Trail"),
        drains=[dict(name="James River", forks=[dict(name="Волга Fork")])]), ensure_ascii=False) + ";\n")
    r = g.of_map(f"{d}/aa", G)
    assert {(c, w) for c, w, _ in r} == {("≈", "map.pmtiles drops"), ("☃", "trails' names")} | {(c, "drainages and forks") for c in set("Волга" + "ВОЛГА")}, r
    assert {s for c, w, s in r if c == "≈"} == {"Step ≈12 ft"}
    assert g.main(d, []) == 1
    # a map from before the change alone: told, not judged
    open(f"{d}/aa/map3d_core.js", "w", encoding="utf-8").write('window.MAP3D={"towns":[]};\n')
    assert g.main(d, []) == 0 and g.OLD("≈", "map.pmtiles falls") and not g.OLD("≈", "towns")

# the heights on the map are written with what the font has
s = open(f"{ROOT}/scripts/06_map.py", encoding="utf-8").read()
fn = {"ft": lambda m: f"{m * 3.28084:.0f} ft"}
exec(s[s.index("def height_text("):s.index("_kf_reach = near_reach")], fn)
assert [fn["height_text"](*a) for a in ((None, "t"), (10, "l"), (10, "t"))] == ["", "33 ft", "about 33 ft drop"]
print("ok")
