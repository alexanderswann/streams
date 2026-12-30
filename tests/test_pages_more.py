"""An ArcGIS layer is read to its end in every step that pages one: a page that comes short though the server says "more
follow" (it cuts the page first and leaves out what isn't in the box after) is not the last, whether the server says so at
the top of its answer or in its properties, and a feature that comes twice is kept once (2026-12-25).
Run: python tests/test_pages_more.py"""
import ast, os, re, sys, time
os.environ.setdefault("AREA", "la")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/scripts")
os.chdir(f"{ROOT}/scripts")
import geopandas as gpd, requests
from config import CRS, EPSG
import netfetch, geomatch, waterlists

# ---- the rule ----
assert netfetch.more({"exceededTransferLimit": True}, 971, 1000) and netfetch.more({"properties": {"exceededTransferLimit": True}}, 971, 1000)
assert netfetch.more({}, 1000, 1000) and not netfetch.more({}, 971, 1000)
assert not netfetch.more({"exceededTransferLimit": False}, 1000, 1000) and not netfetch.more({"properties": None}, 3, 1000)
assert not netfetch.more({"exceededTransferLimit": True}, 0, 1000)             # (never the same empty page for ever)
assert [f["id"] for f in netfetch.once([{"id": 1}, {"id": 2}, {"id": 1}])] == [1, 2] and len(netfetch.once([{"a": 1}, {"a": 1}])) == 1

# ---- each reader against a server of 2,500 features whose pages come 29 short ----
N, asked = 2500, []


class Answer:
    ok, status_code, headers = True, 200, {}

    def __init__(self, js):
        self.js = js

    def json(self):
        return self.js


def server(where):
    def get(url, params=None, **kw):
        off, size = int(params["resultOffset"]), int(params.get("resultRecordCount", 1000))
        asked.append(off)
        last = off + size >= N
        ids = range(off, N) if last else range(off, off + size - 29)
        js = {"type": "FeatureCollection", "features": [
            {"type": "Feature", "id": i, "properties": {"n": i}, "geometry": {"type": "Point", "coordinates": [XY[0], XY[1]]}} for i in ids]}
        if not last:
            js.update({"exceededTransferLimit": True} if where == "top" else {"properties": {"exceededTransferLimit": True}})
        return Answer(js)
    return get


def function(step, name, **ns):
    """One function of a step that can't be imported (it would run), in a namespace of its own."""
    src = open(f"{step}.py").read()
    node = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name == name)
    space = dict(re=re, os=os, time=time, gpd=gpd, requests=requests, netfetch=netfetch, CRS=CRS, EPSG=EPSG, W=0, S=0, E=1, N=1,
                 W_=0, S_=0, E_=1, N_=1, UA={}, ESRI_BUDGET=60, valid_polygons=lambda g: g, **ns)
    exec(ast.get_source_segment(src, node), space)
    return space[name]



import shapely
everywhere = shapely.box(-1e9, -1e9, 1e9, 1e9)
netfetch.last_good = lambda name, fetch, what, also=(): fetch()
netfetch.fresh_copy = lambda *a, **k: None
netfetch.wait = lambda *a, **k: None
XY = (0.5, 0.5)
for where in ("top", "props"):
    get = server(where)
    netfetch.get = get
    netfetch.fetch = lambda method, url, ok=None, **kw: get(url, **kw)
    got = {
        "11_context": lambda: function("11_context", "esri", area_u=everywhere)("http://x/MapServer/0"),
        "11c_land": lambda: function("11c_land", "arcgis")("http://x/MapServer/0", "*", "x"),
        "02d_trails": lambda: function("02d_trails", "esri_lines")("http://x/MapServer/0", (0, 0, 1, 1), "*"),
        "07_road_closures": lambda: function("07_road_closures", "arc_all", area=everywhere, get_json=lambda url, p, what: get(url, p).json())(
            "http://x/MapServer/0", "1=1", "*", "x"),
        "geomatch": lambda: geomatch.esri("http://x/MapServer/0", (0, 0, 1, 1), "n")}
    for step, read in got.items():
        asked.clear()
        n = len(read())
        assert n == N, f"{step} kept {n} of {N} features ({where})"
        assert len(asked) == 3, (step, asked)
    asked.clear()
    assert len(waterlists._page("http://x/services/a/FeatureServer/0", "1=1", ["n"], (0, 0, 1, 1), size=1000)) == N, "waterlists"
print("ok: six readers take every page to the server's end")
