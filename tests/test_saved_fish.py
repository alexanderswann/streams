"""Fish records that were saved and read by no map (2026-12-29): USGS's list of fish outside their native water, Pennsylvania's fish
occurrence database of 1975-95, Vermont's own records as GBIF serves them; and a creek the map draws under the start of its long name.
.venv/bin/python tests/test_saved_fish.py"""
import ast, difflib, functools, json, os, re, sys, tempfile, zipfile
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, R)
os.environ.setdefault("AREA", "la")
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import LineString, Point
import finds, nasfish, nhdline, surveyfiles, troutspecies, waternames, troutdata as T

# ---- USGS's records: which say a creek, a year, a wild fish ----
def nas(name="Rainbow Trout", locality="Jacob Fork, at SR 1924", year=1999, status="established", lat=35.61234, lon=-81.51234, how="Accurate", ref="Database", title="collection data", author="Tracy, B.H."):
    return dict(commonName=name, locality=locality, year=year, status=status, decimalLatitude=lat, decimalLongitude=lon, latLongAccuracy=how,
                references=[dict(refType=ref, title=title, author=author)])
r = nasfish.rows([nas(), nas("Brown Trout", status="stocked"), nas(status="failed"), nas(how="Centroid"), nas(lat=35.61, lon=-81.51), nas(title="Multi State Aquatic Resources Information System (MARIS) Master Database"),
                  nas(author="iNaturalist"), nas(ref="Book", year=2000, locality="Dog River near Montpelier"), nas(status="", locality="[No locality description]")])
assert r.species.tolist() == ["Rainbow Trout", "stocked Brown Trout", "Rainbow Trout", "Rainbow Trout"] and r.water.tolist() == ["Jacob Fork", "Jacob Fork", "Dog River", ""]
assert r.year.tolist()[:2] == [1999, 1999] and pd.isna(r.year[2]) and r.year[3] == 1999, r          # (an atlas gives the year it was printed)
for text, name in {"N. Toe River at Spear, Across from Henson Creek": "N. Toe River", "Winooski River: Chittenden Co. VT": "Winooski River", "Bear Creek- Central Point": "Bear Creek",
                   "Creek on St Rte 1445": "", "river or creek that come eastward to state line": "", "North Fork Coweeta Creek, at SR 1114": "North Fork Coweeta Creek",
                   "Unnamed tributary of the Saluda River, north of Caesars Head": "Unnamed tributary of the Saluda River", "Lake Jocassee": "Lake Jocassee", "Bridgewater Tailrace": "", None: ""}.items():
    assert nasfish.water(text) == name, (text, nasfish.water(text))
assert not len(nasfish.rows([]))

# ---- the specs: read as every other source's, from files of their own form ----
specs = {s["key"]: s for s in json.load(open(f"{R}/../data/survey_sources.json"))}
cached = surveyfiles._cached
with tempfile.TemporaryDirectory() as d:
    json.dump(dict(results=[nas(), nas("Brown Trout", status="stocked")]), open(f"{d}/nas.json", "w"))
    surveyfiles._cached = lambda key, ext, fetch, what: f"{d}/nas.json"
    s = surveyfiles.samples(specs["usgs_nas_nc"], (-84, 34, -80, 37))
    assert len(s) == 1 and s.year[0] == 1999 and s.water[0] == "Jacob Fork" and set(s.species[0].split(", ")) == {"rainbow trout", "stocked brown trout"}, s
    pa = specs["pfbc_pafish_1975_95"]
    g = gpd.GeoDataFrame(dict(SITE_ID=[1.1, 20.5]), geometry=[Point(0, 200000), Point(900000, 0)], crs=pa["site_table"]["crs"])
    g.to_file(f"{d}/pafish.shp")
    open(f"{d}/pafbcoccur.txt", "w").write('"Gear","Species","Site-id"\n5,131,"1.1"\n5,122,"1.1"\n5,2,"1.1"\n5,121,"20.5"\n')      # (2: a threatened species its owner took out)
    with zipfile.ZipFile(f"{d}/pa.zip", "w") as z:
        [z.write(f"{d}/{f}", f) for f in os.listdir(d) if f.startswith("paf")]
    surveyfiles._cached = lambda key, ext, fetch, what: f"{d}/pa.zip"
    s = surveyfiles.samples(pa, (-79, 40, -77, 42))
    assert len(s) == 1 and pd.isna(s.year[0]) and set(s.species[0].split(", ")) == {"brook trout", "brown trout"} and abs(s.lon[0] + 78) < .001 and 40.7 < s.lat[0] < 40.9, s
surveyfiles._cached = cached
assert all(surveyfiles.record_is(k)["is"] == "find" for k in specs if k.startswith(("usgs_nas", "pfbc_pafish")))

# ---- Vermont's own records, which GBIF alone serves: finds by the table, the museums' not ----
x0, y0 = T._area_u.representative_point().coords[0]
at = lambda x, y=0: Point(x0 + x, y0 + y)
gb = gpd.GeoDataFrame([dict(kind=k, water=w, year=y, species=sp, full=False, label=f"{t} {y}", geometry=at(x)) for k, t, w, x, y, sp in (
    ("GBIF record", "Fishes of Vermont", "Dog River", 0, 1996, "brook trout, longnose dace"), ("GBIF record", "Fishes of Vermont", "Dog River", 0, 1991, "brown trout"),
    ("GBIF record", "Fishes of Vermont", "Baker Pond", 900, 1996, "brook trout"), ("GBIF record (square)", "Fishes of Vermont", "Dog River", 1800, 1996, "brook trout"),
    ("GBIF record", "NCSM Ichthyology Collection", "Dog River", 2700, 1996, "brook trout"))], geometry="geometry", crs=T.CRS)
g, f = T.gbif_surveys(gb)
assert g.kind.tolist() == ["Vermont Fish & Wildlife and DEC survey record"] * 3 + ["GBIF record (square)", "GBIF record"] and len(f) == 1
assert list(zip(f[0].kind, f[0].label, f[0].wild_brook)) == [("Vermont Fish & Wildlife and DEC survey", "Vermont Fish & Wildlife and DEC fish record 1991: brown trout", False),
                                                          ("Vermont Fish & Wildlife and DEC survey", "Vermont Fish & Wildlife and DEC fish record 1996: brook trout", True)]

# ---- a creek our map draws under the start of its long name ----
for a, b, want in (("Soda Fork", "Soda Fork South Santiam River", True), ("Elk Creek", "Elk Creek below the falls", True), ("Rock Creek", "Rock Creek West Fork", False), ("Rock Creek", "Rock Creek Pond", False),
                   ("Back Creek", "Back Creek, SF", False), ("Elk Creek", "Elk Creek", False), ("South Santiam River", "Soda Fork South Santiam River", False), ("Bear Creek", "Bear Creek tributary to Elk Creek", False), (None, "Elk Creek", False)):
    assert waternames.short_name(a, b) == want, (a, b)
names = {"norm", "cut_lines", "alike", "record_hits", "stock_hits", "STOCKED_KIND", "trout_attrs", "whole_area", "GENERIC", "SEEN", "DOC_NONE", "DNA_NONE", "NOT_EXACT"}
body = [n for n in ast.parse(open(f"{R}/11_context.py").read()).body if getattr(n, "name", None) in names or isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) in names]
ns = dict(gpd=gpd, stocked=__import__("stocked"), same_water=waternames.same_water, CRS=T.CRS, pd=pd, np=np, re=re, os=os, difflib=difflib, functools=functools, troutspecies=troutspecies, nhdline=nhdline, statestreams=__import__("statestreams"), finds=finds, troutdata=T, side_stream=waternames.side_stream,
          long_name=waternames.long_name, short_name=waternames.short_name, CA=False, MAP_OUT="/nowhere", trout_ev=None, dna_ev=pd.DataFrame())
exec(compile(ast.Module(body, []), "11_context", "exec"), ns)
line = lambda *p: LineString([(x0 + x, y0 + y) for x, y in p])
def reaches(**k):
    return gpd.GeoDataFrame(dict(sid=list(k), name=[v[0] for v in k.values()], area_km2=5.0), geometry=[v[1] for v in k.values()], crs=T.CRS)
def hears(s, water, x, y):
    e = gpd.GeoDataFrame([dict(kind="ODFW survey", water=water, year=2020, trout=True, lake=False, wild_brook=False, comid=np.nan, label="x", geometry=at(x, y))], geometry="geometry", crs=T.CRS)
    h = ns["record_hits"](s, e)
    return "" if h is None else "".join(sorted(set(h.sid)))
s = reaches(r=("South Santiam River", line((0, 0), (4000, 0))), f=("Soda Fork", line((1000, 0), (1000, 2000))), g=("Soda Fork", line((1000, 2000), (1000, 4000))))
assert hears(s, "Soda Fork South Santiam River", 1010, 700) == "fg" and hears(s, "South Santiam River", 1010, 700) == "r"
assert hears(s, "Soda Fork South Santiam River", 3000, 5) == "fgr"            # (far from Soda Fork: by the names alone, as before)
o = pd.concat([s, reaches(o=("Soda Fork South Santiam River", line((1000, 500), (1900, 500))))], ignore_index=True)
assert hears(o, "Soda Fork South Santiam River", 1200, 510) == "o"             # its own name first, where it is drawn
print("test_saved_fish: ok")
