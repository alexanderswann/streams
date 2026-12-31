"""A survey known only by its water's name (troutdata._place_by_name): looked up in its own county, else its own state's part of
the map, and not at all where the source itself knows waters of that name in several counties (2026-12-29: one county had been kept a
name for a whole table, and the state never asked: Shasta County's Bear Creek salmon stood on the San Bernardinos' Bear Creek,
Washington's Grays River on Oregon's Grays Creek). On made-up counties and creeks."""
import os, sys, tempfile
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geopandas as gpd, pandas as pd
from shapely.geometry import LineString, Point, box
import config, fishdocs, surveyfiles, troutdata as T

X, Y = (T._area_u.bounds[0] + T._area_u.bounds[2]) / 2, (T._area_u.bounds[1] + T._area_u.bounds[3]) / 2
B = lambda a, b: box(X + a, Y - 5000, X + b, Y + 5000)
T._CTY_GEOM = gpd.GeoDataFrame(dict(NAME=["Pine", "Oak", "Elm", "Ash"], STUSPS=["CA", "CA", "CA", "NV"], STATEFP=["06"] * 3 + ["32"]),
                               geometry=[B(0, 10000), B(10000, 20000), B(-90000, -80000), B(20000, 30000)], crs=T.CRS)
getattr(T, "_STATE_GEOM", {}).clear()
line = lambda a, b, y=0: LineString([(X + a, Y + y), (X + b, Y + y)])
nl = gpd.GeoDataFrame(dict(gnis_name=["Bear Creek", "Bear Creek", "Deer Creek", "Grays Creek", "Long Creek", "Mill Creek", "Mill Creek"],
                           kind="line"), geometry=[line(1000, 3000), line(12000, 14000), line(2000, 4000, 1000), line(5000, 6000, 1000), line(2000, 19000, 2000),
                                                   line(1000, 2000, 3000), line(12000, 13000, 3000)], crs=T.CRS)
T._NAMES = {T._wname(n): g.reset_index(drop=True) for n, g in nl.groupby("gnis_name")}

def rows(*r):
    return pd.DataFrame([dict(zip(("water", "state", "county", "year"), x)) | dict(species="brown trout", lake=0) for x in r])
def where(r, known=None):
    g, bad = T._place_by_name(r, known)
    assert len(g) + len(bad) == len(r)
    return {(w, c, y): round(p.x - X) for w, c, y, p in zip(g.water, g.county, g.year, g.geometry)}, dict(zip(zip(bad.water, bad.county, bad.year), bad.why))
# one name in two counties: each row on its own county's creek, a third county's nowhere here; one with no county not placed, whatever the order
r = rows(("Bear Creek", "CA", "Elm", 2002), ("Bear Creek", "CA", "Pine", 2010), ("Bear Creek", "CA", "Oak", 2011), ("Bear Creek", "CA", "", 2012))
for x in (r, r[::-1]):
    at, no = where(x)
    assert at == {("Bear Creek", "Pine", 2010): 2000, ("Bear Creek", "Oak", 2011): 13000}, at
    assert set(no) == {("Bear Creek", "Elm", 2002), ("Bear Creek", "", 2012)} and "several counties" in no["Bear Creek", "", 2012], no
# ... the source's other rows, placed or of another year, know the name too
at, no = where(rows(("Deer Creek", "CA", "", 2001)), rows(("Deer Creek", "CA", "Elm", 1980), ("Deer Creek", "CA", "Pine", 1980)))
assert not at and "several counties" in no["Deer Creek", "", 2001]
assert where(rows(("Deer Creek", "CA", "", 2001)), rows(("Deer Creek", "CA", "Elm", 1980)))[0] == {("Deer Creek", "", 2001): 3000}
assert where(rows(("Deer Creek", "CA", "Pine National Park", 2001), ("Deer Creek", "CA", "Pine", 2002)))[0] == {("Deer Creek", "Pine National Park", 2001): 3000, ("Deer Creek", "Pine", 2002): 3000}
assert where(rows(("Deer Creek", "CA", "Elm", 2001)))[0] == {}                          # Elm County's, not this one
# a name is looked up in its own state's part of the map; a county we can't read is no county
assert where(rows(("Grays River", "NV", "", 2003), ("Bear Creek", "NV", "", 2003)))[0] == {}
assert where(rows(("Grays Creek", "NV/CA", "", 2003), ("Grays Creek", "CA", "the hills", 2004)))[0] == {("Grays Creek", "", 2003): 5500, ("Grays Creek", "the hills", 2004): 5500}
# ... and by the kind of stream it is: Grays River is no Grays Creek ("Grays Ck" is)
assert where(rows(("Grays River", "CA", "", 2003), ("Grays Ck", "CA", "", 2003)))[0] == {("Grays Ck", "", 2003): 5500}
# a river along the state line is one water, though its line leaves the state here and there
T._NAMES[T._wname("Line River")] = gpd.GeoDataFrame(dict(gnis_name="Line River", kind="line"), index=range(3), crs=T.CRS,
    geometry=[LineString([(X + x, Y + y) for x, y in p]) for p in (((19000, 0), (19900, 100)), ((19900, 100), (20100, 200), (20100, 900), (19990, 1000)), ((19990, 1000), (19000, 1100)))])
assert set(where(rows(("Line River", "CA", "Oak", 2003), ("Line River", "NV", "", 2003)))[0]) == {("Line River", "Oak", 2003), ("Line River", "", 2003)}
assert where(rows(("Mill Creek", "CA", "", 2003)))[1]["Mill Creek", "", 2003].startswith("the name is 2")
# ... unless the same document gives exact places on one of them (another document's Mill Creek stays unplaced)
docs = rows(("Mill Creek", "CA", "", 2003), ("Mill Creek", "CA", "", 2003)).assign(source_id=["a report", "another"])
g, bad = T._place_by_name(docs, None, {("a report", "Mill Creek"): [Point(X + 12400, Y + 3010)]})
assert [round(p.x - X) for p in g.geometry] == [12500] and g.source_id.tolist() == ["a report"] and bad.source_id.tolist() == ["another"], (g, bad)
assert not len(T._place_by_name(docs, None, {("a report", "Mill Creek"): [Point(X + 12400, Y + 3010), Point(X + 1400, Y + 3010)]})[0])       # (on both)
# the place itself lies in the row's county, on a creek that runs through two
assert where(rows(("Long Creek", "CA", "Pine", 2003), ("Long Creek", "CA", "Oak", 2003)))[0] == {("Long Creek", "Pine", 2003): 6000, ("Long Creek", "Oak", 2003): 14500}
# a creek's place is never in a lake it runs through, however long its line is there (the Smith River's stood in Philpott Lake, 0.8 mi from any drawn creek)
T._NAMES[T._wname("Smith River")] = gpd.GeoDataFrame(dict(gnis_name="Smith River", kind="line"), index=range(2), geometry=[line(1000, 2000, 4000), line(2000, 9000, 4000)], crs=T.CRS)
T._NAMED_LAKES = gpd.GeoDataFrame(geometry=[line(2000, 9000, 4000).buffer(300)], crs=T.CRS)
assert where(rows(("Smith River", "CA", "Pine", 2003)))[0] == {("Smith River", "Pine", 2003): 1350}
T._NAMED_LAKES = gpd.GeoDataFrame(geometry=[], crs=T.CRS)

# a county the census file no longer has (Connecticut's, planning regions there since 2022) is its towns, by the USGS names file
with tempfile.TemporaryDirectory() as d:
    os.makedirs(f"{d}/gnis")
    pd.DataFrame([("Town of Ashton", "Civil", "CA", "Old Shire"), ("City of Birch", "Civil", "CA", "Old Shire"), ("Town of Cove", "Civil", "CA", "New Shire"), ("Town of Dale", "Civil", "CA", "Far Shire"),
                  ("Bear Creek", "Stream", "CA", "Old Shire")], columns=["FEATURE_NAME", "FEATURE_CLASS", "STATE_ALPHA", "COUNTY_NAME"]).to_csv(f"{d}/gnis/CA_Features_1.txt", sep="|", index=False)
    was, T.NATIONAL = T.NATIONAL, d
    T._FORMER.clear()
    T._tw["06"] = gpd.GeoDataFrame(dict(key=["ashton", "birch", "cove"], kind="town", fips=None), geometry=[B(0, 5000), B(5000, 10000), B(10000, 20000)], crs=T.CRS)
    r = rows(("Bear Creek", "CA", "Old Shire", 1932), ("Bear Creek", "CA", "New Shire", 1933), ("Bear Creek", "CA", "Far Shire", 1934), ("Bear Creek", "CA", "", 1935))
    at, no = where(r)
    assert at == {("Bear Creek", "Old Shire", 1932): 2000, ("Bear Creek", "New Shire", 1933): 13000}, at
    assert "several counties" in no["Bear Creek", "", 1935] and "several" not in no["Bear Creek", "Far Shire", 1934], no
    T.NATIONAL = was
    T._FORMER.clear()
    T._tw.clear()

# a lake only OpenStreetMap or an agency names stands under that name too (05d_lakes.py's lakes), where NHD has no lake of the name in that place
pond = lambda a, y=0: box(X + a, Y + y, X + a + 200, Y + y + 200)
T._NAMES[T._wname("Blue Lake")] = gpd.GeoDataFrame(dict(gnis_name=["Blue Lake", "Blue Creek"], kind=["lake", "line"]), geometry=[pond(3000), line(14000, 15000)], crs=T.CRS)
with tempfile.TemporaryDirectory() as d:
    was, T.SHARED_DERIVED, T._LAKE_NAMES = T.SHARED_DERIVED, d, None
    assert T._lakes_of("ashe park".__eq__, B(0, 10000)) == []                  # (no lakes made yet: NHD's alone)
    gpd.GeoDataFrame(dict(name=["Ashe Park Pond", "Blue Lake", "Blue Lake", "<Null>", None, "Twin Pond", "Twin Pond"], name_src=["OpenStreetMap", "GNIS", "OpenStreetMap", "agency", None, "OpenStreetMap", "OpenStreetMap"], agency_name=[None, None, None, None, "Upper Fawn Lake", None, "Twin Pond"]),
                     geometry=[pond(5000), pond(7000), pond(12000), pond(6000), pond(8000), pond(1000, 4000), pond(6000, -4000)], crs=T.CRS).to_file(f"{d}/lakes.gpkg")
    T._LAKE_NAMES = None
    at, no = where(rows(("Ashe Park Pond", "CA", "Pine", 2020), ("Upper Fawn Lake", "CA", "Pine", 2020), ("Blue Lake", "CA", "Pine", 2020), ("Blue Lake", "CA", "Oak", 2020),
                        ("Twin Pond", "CA", "Pine", 2020), ("Ashe Park Creek", "CA", "Pine", 2020), ("Null Lake", "CA", "Pine", 2020), ("Ashe Park Pond", "CA", "Oak", 2021)))
    assert at == {("Ashe Park Pond", "Pine", 2020): 5100, ("Upper Fawn Lake", "Pine", 2020): 8100, ("Blue Lake", "Pine", 2020): 3100, ("Blue Lake", "Oak", 2020): 12100}, at
    assert no["Twin Pond", "Pine", 2020].startswith("the name is 2") and no["Ashe Park Creek", "Pine", 2020] == no["Null Lake", "Pine", 2020] == no["Ashe Park Pond", "Oak", 2021] == T.NO_WATER_HERE, no
    # a row that names no county: on an agency's lake of the name, on none that only OpenStreetMap names
    at, no = where(rows(("Ashe Park Pond", "CA", "", 2020), ("Upper Fawn Lake", "CA", "", 2020)))
    assert at == {("Upper Fawn Lake", "", 2020): 8100} and no == {("Ashe Park Pond", "", 2020): T.NO_WATER_HERE}
    assert len(T._lakes_of("twin".__eq__, B(0, 10000))) == 2                      # (one lake under two of its names is one)
    T._place_area, place = (lambda towns, cs, st: B(0, 10000)), T._place_area
    assert round(T._catch_place("Ashe Park Pond", "Ashton", "Pine", "CA")[0].x - X) == 5100
    T._place_area, T.SHARED_DERIVED, T._LAKE_NAMES = place, was, None

# the readers ask it so: the documents' table and a survey file whose rows name a water and a county
config.AREA_STATES = ("CA", "NV")
base = dict.fromkeys(fishdocs.COLS, "") | dict(source_id="CA-1", state="CA", landmarks="the creek", species="brown trout", found="yes", method="electrofishing",
                                               surveyor="CDFW", title="A report", link="https://example.org/a")
t = pd.DataFrame([base | dict(water="Bear Creek", county=c, year=y) for c, y in (("Elm", 2002), ("Pine", 2010), ("", 2012))] + [base | dict(water="Grays River", state="NV", year=2011)])
t = t.assign(**{c: pd.to_numeric(t[c].replace("", None), errors="coerce") for c in fishdocs.NUMBERS})
fishdocs.read = lambda: t
def got():
    f = pd.concat([x[x.kind.isin(["report table (placed by water name)", "CDFW survey"])] for x in T._fish] or [pd.DataFrame(dict(kind=[]))])
    return {(w, y): round(p.x - X) for w, y, p in zip(f.water, f.year, f.geometry)} if len(f) else {}
T._fish.clear()
off = []
T._documents(off)
assert got() == {("Bear Creek", 2010): 2000} and sum(map(len, off)) == 3, (got(), off)
fishdocs.read = lambda: t[:0]
T._fish.clear()
survey = rows(("Mill Creek", "CA", "Elm", 1995), ("Mill Creek", "CA", "Pine", 1996), ("Mill Creek", "CA", None, 1997), ("Mill Creek", "CA", "Oak", 1995))
surveyfiles.specs, surveyfiles.samples = lambda: [dict(key="x", agency="X")], lambda sp, b: pd.DataFrame()
surveyfiles.unplaced, surveyfiles.pdf_samples, surveyfiles.pdf_unplaced = lambda sp, b: survey, lambda b: {}, lambda: {}
T.UNPLACED = os.devnull
T._survey_files()
assert got() == {("Mill Creek", 1996): 1500, ("Mill Creek", 1995): 12500}, got()
print("test_names_in_their_county: ok")
