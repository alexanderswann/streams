"""Streets, road names and road numbers (streetnames.py, 11i_streets.py, map_streets.js): what a road number is, which roads are drawn, that
the tiles hold them, and that the pages, the drivers and the publish lists know the file.
    .venv/bin/python tests/test_streets.py
"""
import gzip, os, re, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [f"{ROOT}/scripts", f"{ROOT}/audit/scripts"]
import shapely, streetnames as s
read = lambda f: open(f"{ROOT}/{f}", encoding="utf-8").read()

# ---- road numbers: Interstate, US route, a state's own, forest road, any other; what is no number is none ----
want = {"I 64": ["i", "64"], "US 220": ["u", "220"], "US-26": ["u", "26"], "VA 39": ["s", "39"], "WY 22": ["s", "22"], "SR 629": ["c", "629"], "CR 12A": ["c", "12A"],
        "FR 30450": ["f", "30450"], "NFSR 81": ["f", "81"], "US 60 Business": ["u", "60 Bus"], "Old Mill Rd": None, "": None, None: None, "64": None}
got = {k: s.kind(k) for k in want}
assert got == want, {k: (got[k], v) for k, v in want.items() if got[k] != v}

# ---- the drawn roads ----
def way(i, hw, x, name=None, ref=None):
    t = {"highway": hw, **({"name": name} if name else {}), **({"ref": ref} if ref else {})}
    return {"type": "way", "id": i, "tags": t, "geometry": [{"lon": -79.4 + x, "lat": 37.78}, {"lon": -79.39 + x, "lat": 37.79}]}
W = [way(1, "motorway", 0, None, "I 64;I 81"), way(2, "trunk", .001, "Lee Highway", "US 11;US 11;VA 39"), way(3, "residential", .002, "Main Street"), way(4, "residential", .003),
     way(5, "motorway_link", .004, "Exit 188", "US 60"), way(6, "tertiary_link", .005), way(7, "unclassified", .006, None, "FR 72"), way(8, "footway", .007, "Woods Creek Trail"),
     way(3, "residential", .002, "Main Street"), {"type": "node", "id": 9, "tags": {"highway": "residential"}}, dict(way(10, "secondary", .008, "Short"), geometry=[{"lon": 0, "lat": 0}])]
G, P, SG, SP = s.lines(W)
assert P == [{"c": 1}, {"c": 2, "n": "Lee Highway"}, {"c": 6, "n": "Main Street"}, {"c": 7}, {"c": 6}], P           # no nameless town street, no small ramp, no path, each way once
assert [(p["s"], p["r"]) for p in SP] == [("i", "64"), ("i", "81"), ("u", "11"), ("s", "39"), ("f", "72")], SP       # each number of a road once, none on a ramp
assert set(s.CLASS.values()) | {7} == set(s.MINZ) and set("iusfc") == set(s.SIGN_MINZ)

# ---- the tiles: names and signs in them, nothing from outside the map ----
import label_glyphs as g
with tempfile.TemporaryDirectory() as d:
    r = s.write(f"{d}/streets.pmtiles", W, shapely.box(-79.45, 37.7, -79.3805, 37.9))
    assert r == {"roads": 5, "named": 2, "signs": {"i": 2, "u": 1, "s": 1, "f": 1}}, r
    seen = {t for lay, t in ((k[1], k[2]) for k in g.of_tiles(f"{d}/streets.pmtiles", [("st", "n", [g.MEDIUM]), ("sh", "r", [g.MEDIUM])], {g.MEDIUM: {0}}))}
    assert not seen, seen                                                                                            # (every letter in the font's first file)
    try:
        s.write(f"{d}/none.pmtiles", W, shapely.box(10, 10, 11, 11)); raise AssertionError("a map without a road wrote a file")
    except ValueError:
        pass
    assert not os.path.exists(f"{d}/none.pmtiles")

# ---- a failed run leaves no old file; the page's part is there only with the file, and is in every list the map's files are in ----
step = read("scripts/11i_streets.py")
assert step.index("os.remove(path)") < step.index("netfetch.overpass") < step.index("os.replace(")
os.environ.setdefault("AREA", "lexington_va")
try:
    import pages
except (SystemExit, FileNotFoundError, OSError, AssertionError) as e:
    print("   (pages not built here:", str(e)[:80] + ")")
else:
    with tempfile.TemporaryDirectory() as d:
        n = lambda: [open(p).read().count("window.streetsMaplibre = function") for p in pages.write(d, "Test streams")]
        assert n() == [0, 0]
        open(f"{d}/streets.pmtiles", "w").close()
        assert n() == [1, 1]
for f in ("scripts/publish_site.sh", "scripts/phone_sync.sh", "tools/test_site/deploy.sh", "scripts/build_stamp.py", "scripts/promote.py"):
    assert "streets.pmtiles" in read(f), f
late = read("scripts/run_late.sh")
assert late.index('"" 06_map') < late.index('"" 11i_streets') < late.index('"" 06p_pages') and "11i_streets" in read("scripts/promote.py")
M3, JS = read("scripts/map3d.html"), read("scripts/map_streets.js")
assert M3.index("streets.roads();") < M3.index('id: "streams-lo"') < M3.index("streets.names();") < M3.index('id: "creek-names"'), "lines under the creeks, names under the creeks' names"
assert "window.streetTiles" in read("scripts/web/lib/streams/map_tiles.js") and set(re.findall(r"^\s*(?:const SIGN = \{)?([iusfc]): \[", JS, re.M)) | set(re.findall(r"([iusfc]): \[\"#", JS)) == set("iusfc")

# ---- each name once: Esri's street names are in its gray picture (from its level 15, zoom 13.5), so a strip in its ground colour takes them off the roads
# we draw: as wide as the letters at every zoom, under the shading, only over that picture. Esri's town names end where ours begin ----
stops = [float(v) for v in re.search(r"UNDER = \[([^\]]+)\]", JS)[1].split(",")]; stops = list(zip(stops[::2], stops[1::2]))
def strip(z):
    for (a, v), (b, w) in zip(stops, stops[1:]):
        if a <= z <= b:
            return v + (w - v) * (2 ** (z - a) - 1) / (2 ** (b - a) - 1)
for i in range(135, 190):
    z = i / 10; letters = 10 * 2 ** (z + 1 - min(16, int(z + 1.5)))                  # (10 px high with their halo in a tile; MapLibre rounds a picture's level)
    assert 0.95 * letters <= strip(z) <= 1.4 * letters, (z, letters, strip(z))
assert 'below("hillshade")' in JS and JS.index('id: "streets-under"') < JS.index('line("streets-edge"') and 'below("labels-ref")' in JS
assert '"streets-under", ' in re.search(r"ids = \[([^\]]+)\]", JS)[1] and 'l !== "streets-under" || !r || r.value === "gray"' in M3
ends = float(re.search(r"window\.streetsMaplibre \? \[13\.98, 1, ([\d.]+), 0\]", M3)[1])
assert ends == float(re.search(r'id: "towns-near"[^}]*?minzoom: ([\d.]+)', M3)[1]), ends
print("test_streets: ok")
