"""A survey of a lake or pond says nothing of the creek beside it: neither trout nor none. Whose a survey is goes by what its
source says (a source of lakes) and by its water's name (troutdata.lake_name), for every reader (troutdata.lake_surveys)."""
import os, sys
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import json
import geopandas as gpd, pandas as pd
import surveyfiles, troutdata as T
from config import AREA_STATES

for w, want in (("Iron Lake", 1), ("Cottonwood Lakes", 1), ("Cottonwood Lakes Basin", 1), ("Lake Merritt", 1), ("Mill Pond", 1), ("Silver Fork Reservoir", 0),
                ("Iron Creek", 0), ("Mill Pond Brook", 0), ("Pond Branch", 0), ("Reservoir Hollow", 0), ("Lake Canyon", 0), ("Pond Lick Prong", 0), ("Canyon Lake", 1),
                ("UT Cashiers Lake", 0), ("Unnamed tributary to Mill Pond", 0), ("", 0), (None, 0), ("Lakeside Creek", 0), ("Iron Lake (Lower)", 1), ("Iron Lake outlet", 0)):
    assert T.lake_name(w) == bool(want), w

p = T._area_u.representative_point()
at = [gpd.points_from_xy([p.x + 100 * k], [p.y])[0] for k in range(6)]
e = gpd.GeoDataFrame(dict(kind=["CDFW survey", "CDFW survey", "stocking (fish in a CDFW survey)", "CDFW stocking", "iNaturalist", "CDFW survey"],
                          water=["Cottonwood Lakes", "Cottonwood Creek", "Mill Pond", "Mill Pond", "", ""], lake=[False, False, False, False, False, True]), geometry=at, crs=T.CRS)
assert list(T.lake_surveys(e).lake) == [True, False, True, False, False, True]

# a survey that doesn't say what it found is none ("NA"), one that found no fish is
s_ = pd.DataFrame(dict(sp=["NA", "n/a", "Unknown", "", None, "None", "Rainbow Trout", "Nashua Dace"]))
assert T.told(s_, "sp").index.tolist() == [3, 4, 5, 6, 7]

# a source of lakes read by the shared reader: its samples with no trout are the lakes' too (Iron Creek's "no trout found",
# 2008, was a lake's: 5,393 such records lay on creeks)
ll = gpd.GeoSeries(at, crs=T.CRS).to_crs(4326)
spec = dict(key="lakes_x", agency="CDFW lakes", all_lake=True, full_community=True, absence_species="trout (all)", extent=[-180, -90, 180, 90])
stream = dict(spec, key="streams_x", agency="CDFW streams", all_lake=False)
rows = lambda s: pd.DataFrame([dict(water="", year=2008, species="", lat=ll.y[0], lon=ll.x[0], lake=s["all_lake"], absent=True),
                               dict(water="Iron Lake", year=2008, species="golden trout", lat=ll.y[1], lon=ll.x[1], lake=s["all_lake"], absent=False)])
surveyfiles.specs, surveyfiles.samples = lambda: [spec, stream], lambda s, b: rows(s)
surveyfiles.unplaced, surveyfiles.pdf_samples, surveyfiles.pdf_unplaced = lambda s, b: pd.DataFrame(), lambda b: {}, lambda: {}
T._documents = lambda *a: []
T._fish.clear()
got = pd.concat(T._survey_files()[0])
assert {(k, t, bool(l_)) for k, t, l_ in zip(got.kind, got.trout, got.lake)} == {
    ("CDFW lakes survey", False, True), ("CDFW streams survey", False, False), ("CDFW streams survey", True, True)}, got[["kind", "trout", "lake", "water"]]
f = pd.concat(T._fish)
assert len(f) == 2 and f.species.eq("golden trout").all()       # (every species stored)

# no source is read twice: a layer with a reader of its own in troutdata.py is no survey file besides
own = open(T.__file__).read()
urls = [s.get("layer_url") for s in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "survey_sources.json"))) if s.get("layer_url")]
assert T.CDFW_LAKES not in urls
print("test_lake_surveys: ok")
