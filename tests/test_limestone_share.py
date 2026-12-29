"""A watershed's limestone share (scripts/bedrock.py, geomaps.py): the water from outside the map brings the rock of the
watershed it comes from, a share nobody can know is empty and not 0, a thermometer beside its creek reads the creek's own
watershed, and a state's own limestone map says where its limestone is and where it isn't (2026-12-29: 4,644 mi of creeks
whose watersheds lie mostly outside their map were shown without limestone)."""
import os, sys, tempfile
import numpy as np, geopandas as gpd, rasterio
from rasterio.transform import from_origin
from shapely.geometry import box

os.environ.setdefault("AREA", "la")
sys.path.insert(0, f"{os.path.dirname(os.path.realpath(__file__))}/../scripts")
import bedrock, geomaps

# ---- known and unknown
S = bedrock.known_share
assert S(0.05, 0.95) == 0.05 and S(0.0, 0.80) == 0.0 and S(1.2, 1.0) == 1.0
assert np.isnan(S(0.0, 0.79)) and np.isnan(S(0.099, 0.3))       # not seen is not "no limestone"
assert S(0.30, 0.6) == 0.30                                     # a floor of a tenth and more is true whatever the rest is

# ---- the water put in where it comes in from outside: it drains on down with its rock
fd = np.array([[1, 1, 1, 4], [0, 0, 0, 4], [0, 0, 0, 4]], np.uint8)       # east along the top, then south
wt, one = np.zeros(fd.shape, np.float32), np.ones(fd.shape, np.float32)
wt[0, 1] += 30; one[0, 1] += 40
acc, accw = bedrock._accumulate(fd, wt, one, bedrock._DR, bedrock._DC)
assert acc[0].tolist() == [1, 42, 43, 44] and acc[2, 3] == 46 and accw[2, 3] == 30 and accw[0, 0] == 0

# ---- which watershed units stand for the water
up = bedrock._units_above({"c", "b"}, {"a": "b", "b": "c", "x": "c", "y": "z"})
assert up == {"c": {"a", "b", "c", "x"}, "b": {"a", "b"}}
area = {"a": 100.0, "b": 50.0, "c": 50.0, "x": 100.0}; carb = {"a": 50.0, "b": 0.0, "c": 50.0, "x": 0.0}
out = ({"a": 100.0, "b": 0.0, "c": 0.0, "x": 0.0}, {"a": 50.0})
U = bedrock.unit_share
assert U("c", 300.0, up, [(area, carb)]) == 100 / 300              # the units above it add up to it
assert U("c", 90.0, up, [out, (area, carb)]) == 0.5                # their parts outside the map first
assert U("c", 40.0, up, [(area, carb)]) == 1.0                     # a side creek: its own unit's rock
assert U("c", 5000.0, up, [(area, carb)]) is None and U("c", 120.0, up, [(area, carb)]) is None    # neither: unknown

# ---- a thermometer beside its creek
with tempfile.TemporaryDirectory() as d:
    a = np.full((60, 60), 0.001, np.float32); a[:, 30] = 12.0; a[:, 26] = 3.0         # its river 100 m east, a side creek 60 m
    with rasterio.open(f"{d}/area_km2.tif", "w", driver="GTiff", height=60, width=60, count=1, dtype="float32",
                       crs=bedrock.CRS, transform=from_origin(0, 600, 10, 10)) as dst:
        dst.write(a, 1)
    keep, bedrock.derived_dir = bedrock.derived_dir, lambda r: d
    got = bedrock._place("x", np.array([[205.0, 305.0], [205.0, 305.0], [205.0, 305.0], [205.0, 305.0]]), [11.0, 3.2, 400.0, np.nan])
    bedrock.derived_dir = keep
assert got == [(29, 30), (29, 26), None, None], got

# ---- a state's own limestone map
g = gpd.GeoDataFrame({"UNIT_LINK": ["VAl;0", "VAm;0", "VAs;0", "VAw;0", "WVl;0"], "UNIT_NAME": list("lmswv"),
                      "MAJOR1": ["Limestone", "Sandstone", "Shale", "Water", "Limestone"], "MAJOR2": [None, "Limestone", None, None, None],
                      "MAJOR3": None, "GENERALIZED_LITH": ["Sedimentary, carbonate", "Sedimentary, clastic", "Sedimentary, clastic", "Water", "Sedimentary, carbonate"],
                      "cls": ["carb", "mix", "sed", "wat", "carb"], "rocks": ["limestone", "sandstone, limestone", "shale", "", "limestone"]},
                     geometry=[box(i, 0, i + 1, 2) for i in range(5)], crs=bedrock.CRS)
d = gpd.GeoDataFrame({"cls": ["carb", "mix"]}, geometry=[box(0, 0, 5, 1), box(0, 0.5, 1, 1.5)], crs=bedrock.CRS)
n = geomaps.lay_classes(g, d, "the state's map", "VA")
A = n.assign(a=n.area).groupby(["UNIT_LINK", "cls"]).a.sum().round(6).to_dict()
assert A == {("VAl;0", "carb"): 1.0, ("VAl;0", "mix"): 0.5, ("VAl;0", "sed"): 0.5, ("VAm;0", "carb"): 1.0, ("VAm;0", "sed"): 1.0,
             ("VAs;0", "carb"): 1.0, ("VAs;0", "sed"): 1.0, ("VAw;0", "wat"): 2.0, ("WVl;0", "carb"): 2.0}, A
assert set(n[(n.UNIT_LINK == "VAs;0") & (n.cls == "carb")].UNIT_NAME) == {"the state's map"}      # a shale isn't called limestone
assert set(n[(n.UNIT_LINK == "VAl;0") & (n.cls == "carb")].UNIT_NAME) == {"l"}
c = gpd.GeoDataFrame({"cls": [None, "mix"]}, geometry=[box(0, 0, 0.5, 2), box(4, 0, 5, 1)], crs=bedrock.CRS)   # a part of a state
n = geomaps.lay_classes(g, c, "a park's map")
A = n.assign(a=n.area).groupby(["UNIT_LINK", "cls"]).a.sum().round(6).to_dict()
assert A == {("VAl;0", "carb"): 1.0, ("VAl;0", "sed"): 1.0, ("VAm;0", "mix"): 2.0, ("VAs;0", "sed"): 2.0, ("VAw;0", "wat"): 2.0,
             ("WVl;0", "carb"): 1.0, ("WVl;0", "mix"): 1.0}, A
import geomatch
whole = gpd.GeoDataFrame({"OBJECTID": [1, 2, 3], "MapUnit": ["Carbonate", "Mixed carbonate and non-carbonate", "Minor carbonate"]},
                         geometry=[box(-80, 37, -79, 38)] * 3, crs=4326)
asked = []
geomatch.esri = lambda url, bbox, fields: asked.append(bbox) or whole
assert geomaps.read("va_carbonate", (0, 0, 1, 1)).cls.tolist() == ["carb", "mix"] and asked == [geomaps.STATES_LL]
whole.loc[0, "MapUnit"] = "Limestone"
try:
    geomaps.read("va_carbonate", (0, 0, 1, 1))
except ValueError:
    pass
else:
    raise AssertionError("renamed classes read as a state without limestone")

# ---- the test a finer map has to pass (audit/scripts/limestone_check.py): the better share misses less, creeks left out
sys.path.insert(0, f"{os.path.dirname(os.path.realpath(__file__))}/../audit/scripts")
import limestone_check as L
r = np.random.default_rng(1)
true, creek = r.random(300), np.repeat(np.arange(100), 3)
alk = 10 + 200 * true
a, b = L.miss(true, alk, creek), L.miss(np.clip(true + r.normal(0, 0.3, 300), 0, 1), alk, creek)
assert a.mean() < 0.01 and b.mean() > 0.15
m, lo, hi = L.difference(b, a, creek)
assert lo < m < hi < 0 and abs(L.difference(b, b, creek)[0]) < 1e-12
print("the limestone share of a watershed: OK")
