"""The Yellowstone cutthroat assessment: a population it marks no longer present is no trout water (2026-12-29: nine lines
had been read as current); its fish a mile and genetics are in the card's words, and the other trout it lists beside the
cutthroat join the species filter alone (troutdata._yct)."""
import os, sys
os.environ.setdefault("AREA", "jackson")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geopandas as gpd, pandas as pd
from shapely.geometry import LineString
import troutdata as T, troutspecies

x0, y0 = T._area_u.representative_point().coords[0]
def lines(n):
    return [LineString([(x0 + 500 * i, y0), (x0 + 500 * i, y0 + 400)]) for i in range(n)]
pop = [("Clear Creek", "Current Population", "50 to 150 fish", "Unaltered (< 1%)"),
       ("Lost Creek", "No Longer Present", "Unknown", "Not Applicable"),
       ("Bear Creek", "Current Population", "Unknown", "Not Tested - Suspected Hybridized"),
       (None, "Current Population", "401 to 1000 fish", "Unknown"), ("Elk Creek", None, None, None)]
others = [("Clear Creek", "Brook Trout"), ("Clear Creek", "Other trout species (specify in comments"),
          ("Bear Creek", "Other cutthroat species (specify in comments)"), ("Bear Creek", "YCTXRB"), ("Elk Creek", "Lake Trout")]
g5 = gpd.GeoDataFrame(pd.DataFrame(pop, columns=["GNIS_NAME", "POPULATION", "POPULATI_1", "GENETICSTA"]), geometry=lines(5), crs=T.CRS)
g8 = gpd.GeoDataFrame(pd.DataFrame(others, columns=["GNIS_NAME", "NNNONNATFISH"]), geometry=lines(5), crs=T.CRS)
asked = {}
def try_(key, url, fields="*", **kw):
    asked[url.rsplit("/", 1)[1]] = fields.split(",")
    return {"5": g5, "8": g8}[url.rsplit("/", 1)[1]][[*fields.split(","), "geometry"]]
T._try = try_
T._sal_wa.clear()
ev, (w,) = T._yct()
assert ev == []
assert not any("UPDATE" in f.upper() for v in asked.values() for f in v)      # (its editors' names are never read)
assert dict(zip(w.Name, w.Designation)) == {
    "Clear Creek": "Yellowstone cutthroat trout population, 50 to 150 fish a mile, genetically pure (under 1 % other trout's genes) "
                   "(range-wide assessment 2025)",
    "Bear Creek": "Yellowstone cutthroat trout population, genes not tested, thought hybridized (range-wide assessment 2025)",
    "": "Yellowstone cutthroat trout population, 401 to 1000 fish a mile (range-wide assessment 2025)",
    "Elk Creek": "Yellowstone cutthroat trout population (range-wide assessment 2025)"}, dict(zip(w.Name, w.Designation))
assert all(troutspecies.named(d) == {"cutthroat"} and T.label_rank(d) == 1 for d in w.Designation)
o = pd.concat(T._sal_wa)
assert [(n, d.split(" beside")[0]) for n, d in zip(o.Name, o.Designation)] == [("Clear Creek", "Brook trout"), ("Elk Creek", "Lake trout")]
assert not o.wild_brook.any() and not w.wild_brook.any()            # no wild brook trout designation: the assessment's word only
print("test_yct_status: ok")
