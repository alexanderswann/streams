"""The one map (2026-12-29; the user: "i want to not use leaflet at all, i want it all to be map libre, the zooming into a
region is clunky and i want to fix that"): the front page (frontmap.py, front.html) and what publishes it, the pages'
shared map (lib/streams/onemap.js), and no Leaflet anywhere. In a browser: tools/test_site/onemap_check.py.
    .venv/bin/python tests/test_one_map.py
"""
import gzip, json, os, re, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/scripts")
import frontmap, weblib
read = lambda f: open(f"{ROOT}/{f}", encoding="utf-8").read()


def region(key, x, y):
    """A small made-up region: one drainage, a creek in two pieces, a small creek and a trail."""
    line = lambda *c: dict(type="LineString", coordinates=[list(p) for p in c])
    feat = lambda g, **p: dict(type="Feature", geometry=g, properties=p)
    fc = lambda *f: dict(type="FeatureCollection", features=list(f))
    st = lambda o, a, b: feat(line((x + a, y + a), (x + b, y + b)), name="Big Creek", drainage="Big Creek", c="#1c7ed6", strahler=o)
    ring = [[x, y], [x + 1, y], [x + 1, y + 1], [x, y + 1], [x, y]]
    return dict(key=key, label=f"{key} </script> hills", bounds=[[y, x], [y + 1, x + 1]], home=dict(lon=x + .5, lat=y + .5, label="Home, VA"),
                reaches=1234, drains=[dict(name="Big Creek", color="#1c7ed6", km2=300, lab=[y + .5, x + .5])], built="2026-12-29",
                streams=fc(st(5, 0, .3), st(5, .3, .6), st(4, .6, .8)), basins=fc(feat(dict(type="Polygon", coordinates=[ring]), drainage="Big Creek", km2=300, c="#1c7ed6")),
                trail=fc(feat(line((x, y + .5), (x + 1, y + .5)))), trail_name="Long Path", core=dict(tiles=dict(view=[x, y, x + 1, y + 1]), lbl=dict(credits="Some agency")))


def test_front():
    with tempfile.TemporaryDirectory() as d:
        A = [region("aa", -80, 37), region("bb", -78, 38)]
        n = frontmap.tiles(A, f"{d}/{frontmap.TILES}")
        assert n == dict(basins=2, rivers=4, trail=2, names=2), n             # the creek's two pieces of one order are one river
        assert open(f"{d}/{frontmap.TILES}", "rb").read(7) == b"PMTiles"
        t = weblib.localize(frontmap.page([frontmap.listed(a) for a in A], weblib.head(""), "7", " Copernicus"), "")
        assert not re.search(r"__[A-Z_]+__", t) and "for two mountain areas" in t
        J = json.loads(re.search(r'<script type="application/json" id="om-areas">(.*?)</script>', t, re.S).group(1))    # (a "</script>" in a name stays inside)
        assert [a["k"] for a in J["areas"]] == ["aa", "bb"] and J["areas"][0]["t"] == "aa </script> hills" and J["areas"][0]["v"] == [-80, 37, -79, 38]
        assert J["zw"] == frontmap.widths() and all(len(s) == 5 for s in J["zw"])
        for k in ("aa", "bb"):                                                  # the list is links, there with no script
            assert f'<a class="om-a" data-k="{k}" href="{k}/stream_map.html">' in t
        body = t[t.index('id="om-side"'):]                                      # a phone opens on the list: the way to the map stands over it
        assert body.count('class="om-tomap"') == 1 and body.index('class="om-tomap"') < body.index('class="om-near"') < body.index('class="om-a"')
        assert len(t) < 40e3, len(t)                                            # it was 21 MB with every region's rivers inside
    try:
        frontmap.widths("const NONE = 1;")
        raise AssertionError("no widths, and no word")
    except SystemExit as e:
        assert "ZW" in str(e)


def test_page_takes_part():
    """map3d.html's own script tag says it opens in the one map, with the number onemap.js looks for."""
    one = re.search(r'ONE = "?(\d+)"?', read("scripts/web/lib/streams/onemap.js")).group(1)
    page = read("scripts/map3d.html")
    assert f'lib/streams/onemap.js" data-one="{one}"' in page and "StreamsOne.regionMap(D)" in page
    assert "new maplibregl.Map(" not in page                                     # no map of its own
    assert page.index('lib/streams/onemap.js" data-one') < page.index('lib/streams/load.js"></script>')


def test_turns_in_place():
    """2D and 3D are one map: the page's link turns it (onemap.js turn), and nothing of the page is fixed to the one it opened as."""
    one, page, shell = read("scripts/web/lib/streams/onemap.js"), read("scripts/map3d.html"), read("scripts/map_shell.js")
    assert "let PAGE = " in one and "FLAT = PAGE === PAGES.flat;" in one and "turn, " in one and "turned: () => turned()" in read("scripts/web/offline.js")
    assert "let FLAT = !!window.MAP_FLAT;" in page and "StreamsOne.turns(flat => {" in page and "turned(flat) { O.FLAT = flat;" in shell
    fixed = [m for m in re.findall(r"const [^;\n]*?\bFLAT\b", page) if "=>" not in m]
    assert not fixed, fixed                                                      # no constant made from which of the two it is
    # set over itself, MapLibre's terrain leaves its textures behind: only onemap.js's terrain() may set it
    assert len(re.findall(r"\bmap\.setTerrain\(", one)) == 1 and one.count("setTerrain(t) { relief = ") == 1


def test_no_creeks_said():
    """A region whose creeks couldn't be loaded never says it shows them all, and one not saved stays shut with no connection."""
    one, shell = read("scripts/web/lib/streams/onemap.js"), read("scripts/map_shell.js")
    assert "if (!(await inReach(k))) throw" in one and "await O.sure()" in one and "sure: () => checking" in read("scripts/web/offline.js") and 'CustomEvent("creeks-missing")' in one
    assert shell.count("all creeks shown") == 1 and shell.count('addEventListener("creeks-missing"') == 2


def test_published():
    """overview.pmtiles goes wherever index.html goes: the site, the phone copies, a saved map, the gate, the test site."""
    assert "overview.pmtiles" in weblib.ROOT_FILES
    for f in ("scripts/publish_site.sh", "scripts/phone_sync.sh"):
        assert re.search(r"^cp output/index\.html output/overview\.pmtiles ", read(f), re.M), f
    assert '"index.html", "overview.pmtiles", "credits.html"' in read("scripts/build_stamp.py")
    assert "{index.html,overview.pmtiles,credits.html}" in read("tools/test_site/deploy.sh")


def test_no_leaflet():
    """Nothing loads or calls Leaflet, folium or the libraries only they needed (words in a comment may say what was)."""
    use = re.compile(r"leaflet(?:\.min)?\.(?:js|css)|(?-i:\bL\.(?:tileLayer|geoJSON|polyline|marker|popup|control|canvas|svg|layerGroup|DomUtil|Control)\b)"
                     r"|^\s*(?:import|from) (?:folium|branca)\b|\bfolium[=<>]|\.leaflet-|jquery[\w.-]*\.js|bootstrap[\w.-]*\.(?:js|css)|fontawesome|awesome-markers", re.M | re.I)
    bad = []
    for top in ("scripts", "tools", "audit/scripts"):
        for d, ds, fs in os.walk(f"{ROOT}/{top}"):
            ds[:] = [x for x in ds if x not in ("__pycache__", "pmtiles-4.3.0", "plotly-2.35.2", "maplibre-gl-5.24.1")]
            for f in fs:
                if f.endswith((".py", ".js", ".html", ".css", ".sh", ".txt")):
                    p = os.path.join(d, f)
                    m = use.search(open(p, encoding="utf-8", errors="replace").read())
                    if m:
                        bad.append(f"{os.path.relpath(p, ROOT)}: {m.group(0).strip()}")
    assert not bad, bad
    assert not use.search(read("requirements.txt"))
    assert sorted(x for x in os.listdir(f"{ROOT}/scripts/web/lib") if x != "LICENSES.txt") == ["glyphs", "maplibre-gl-5.24.1", "plotly-2.35.2", "pmtiles-4.3.0", "streams"]


def test_portable():
    """The one-file map has its library and its labels' font inside, and only its base map from the network."""
    t, code = read("scripts/portable.html"), read("scripts/14_portable.py")
    marks = set(re.findall(r"__[A-Z][A-Z_]*__", t))
    assert marks and all(m in code for m in marks), marks
    assert not re.search(r"<(?:script|link)\b[^>]*(?:src|href)=[\"']?(?:https?:)?//", t)


def test_worker():
    """sw.js knows a region by its file's folder (the page's address changes with no page load), and the root's tiles."""
    sw = read("scripts/web/sw.js")
    assert '"?one-map"' in sw and 'get("one-map")' in sw and "overview.pmtiles" in sw
    one = read("scripts/web/lib/streams/onemap.js")
    assert '"?one-map"' in one and 'searchParams.set("one-map", k)' in one


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok", n)
