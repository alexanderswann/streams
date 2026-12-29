"""West Virginia's old stream ratings, Idaho DEQ's spawning streams and Vermont's Master Angler catches (troutdata._rated,
_id_spawning, _vt_catches; 2026-12-29), on made-up creeks: a rating and a spawning stream are words on the card, no
designation and no survey; a catch is a sighting on the creek's stretch in its town, never on another creek of the name,
and carries no angler's name."""
import contextlib, io, os, sys
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geopandas as gpd
import pandas as pd
from shapely.geometry import LineString, box
import troutdata as T, vtcatches, nhdline

def quiet(f, *a):
    with contextlib.redirect_stdout(io.StringIO()):
        return f(*a)
X, Y = (T._area_u.bounds[0] + T._area_u.bounds[2]) / 2, (T._area_u.bounds[1] + T._area_u.bounds[3]) / 2
L = lambda *p: LineString([(X + a, Y + b) for a, b in p])
nl = gpd.GeoDataFrame(dict(gnis_id=["1", "2", "3", "4", "5"], gnis_name=["Alder Creek", "Bear Creek", "Bear Creek", "Knapp Creek", "North Fork South Branch Potomac River"]),
                      geometry=[L((0, 0), (9000, 0)), L((0, 2000), (3000, 2000)), L((20000, 2000), (23000, 2000)), L((0, 4000), (2000, 4000)), L((0, 5000), (2000, 5000))], crs=T.CRS)
nl["key"] = nl.gnis_name.map(T._wkey)
T._named_lines = lambda: nl
T._names = lambda: {T._wname(n): g.assign(kind="line") for n, g in nl.groupby("gnis_name")} | {
    T._wname("Clear Pond"): gpd.GeoDataFrame(dict(kind=["lake"]), geometry=[box(X, Y + 7000, X + 300, Y + 7300)], crs=T.CRS)}
west, east = box(X - 100, Y - 100, X + 5000, Y + 9000), box(X + 15000, Y - 100, X + 30000, Y + 9000)
def area(towns, county, state):
    hit = [{"Westton": west, "Eastton": east}[t] for t in towns if t in ("Westton", "Eastton")]
    if hit:
        return hit[0]
    c = [county] if isinstance(county, str) else county or []
    return {"both": west.union(east).envelope, "far": None}.get(c[0]) if c else None
T._place_area = area
T._former_county = lambda *a: None          # (no USGS names file read here, wherever one is kept)

# ---- catches
P = """<html><select><option>|Catch| Waterbody: No</option></select><table><tr><td>Catch</td><td>Angler: <b>Pat Example</b></td>
<td>Species: Trout, Brown</td><td>Date of catch: Jul 04, 2024, 07:00 AM</td><td>Waterbody: Alder Creek</td><td>Location: Westton in both County</td>
<td>Length: 22.5 inches, Weight: 4 lbs</td></tr></table></html>"""
assert vtcatches.parse(P) == [["Jul 04, 2024, 07:00 AM", "Alder Creek", "Westton in both County", "22.5 inches, Weight: 4 lbs"]], vtcatches.parse(P)
C = pd.DataFrame([["brown trout", 2019, "Alder Creek", "Westton", "both", 21.0], ["brown trout", 2024, "Alder Creek", "Westton", "both", 22.5],
                  ["brook trout", 2020, "Bear Creek", "Eastton", "both", 14.0],            # the eastern one
                  ["brook trout", 2021, "Bear Creek", "Nowhere", "both", 14.0],            # two in the county: not told apart
                  ["brown trout", 2021, "Knapp Creek", "Nowhere", "both", 20.0],           # the county's one, short
                  ["brown trout", 2021, "Knapp Creek", "Elsewhere", "far", 20.0],          # a creek of the name off the map
                  ["landlocked Atlantic salmon", 2022, "Alder Creek", "Westton", "both", 24.0], ["brook trout", 2022, "Clear Pond", "Westton", "both", 15.0]],
                 columns=vtcatches.COLS)
# a species whose list can't be read, and Idaho DEQ's file: named among the sources not read, like any other
real_, fails = (vtcatches._species, vtcatches.netfetch.fresh_copy, vtcatches.netfetch.last_good), lambda *a, **k: (_ for _ in ()).throw(RuntimeError("the search page changed"))
vtcatches.netfetch.fresh_copy, vtcatches.netfetch.last_good = lambda *a, **k: None, fails
T._missing.clear()
quiet(T._vt_catches)
assert len(T._missing) == len(vtcatches.SPECIES) and {(m["state"], m["reason"]) for m in T._missing} == {("VT", "the search page changed")}, T._missing
T._missing.clear()
vtcatches._species, vtcatches.netfetch.fresh_copy, vtcatches.netfetch.last_good = real_
vtcatches.rows = lambda lost=None: C
del T._sal_ev[:], T._fish[:]
ev = pd.concat(quiet(T._vt_catches)[0]).sort_values(["water", "year"]).reset_index(drop=True)
assert list(zip(ev.water, ev.year, ev.lake)) == [("Alder Creek", 2024, False), ("Bear Creek", 2020, False), ("Clear Pond", 2022, True), ("Knapp Creek", 2021, False)], ev
assert ev.trout.all() and not ev.wild_brook.any() and set(ev.kind) == {T.NOT_EXACT}        # no survey, no wild brook trout
assert ev.geometry[0].distance(L((2500, 0), (2500.1, 0))) < 60 and ev.geometry[1].x > X + 20000 and west.contains(ev.geometry[2])
assert ev.label[0] == "Brown trout caught 2024 (22.5 in), somewhere on this water in Westton; 2 such catches since 2019 (Vermont's Master Angler program)", ev.label[0]
assert "(town given: Nowhere)" in ev.label[3]
assert [list(x.water) for x in T._sal_ev] == [["Alder Creek"]] and len(T._fish[0]) == 5

# ---- ratings
R = pd.DataFrame([["WV-1", "WV", "Alder Creek", "", "both", "19", "II"], ["WV-1", "WV", "Alder Creek", "fly fishing only section", "both", "25", "I"],
                  ["WV-1", "WV", "Bear Creek", "", "both", "24", "I"], ["WV-1", "WV", "Knapps Creek", "", "both", "8", "III"],
                  ["WV-1", "WV", "North Fork South Branch", "", "both", "24", "I"], ["WV-1", "WV", "Alder Creek", "", "far", "5", "IV"]],
                 columns=["source_id", "state", "water", "part", "county", "rating", "rated_class"]).assign(years="1975-80", agency="WV DNR")
T.pd = type("pd", (), {k: getattr(pd, k) for k in dir(pd)})
T.pd.read_csv = staticmethod(lambda p, **k: R)
T._CTY_GEOM = gpd.GeoDataFrame(dict(NAME=["both"], STATEFP=["54"], STUSPS=["WV"]), geometry=[west], crs=T.CRS)
import config
config.AREA_STATES = ["WV"]
del T._classes[:]
assert quiet(T._rated) == ([], [])
c = T._classes[0].set_index("Name").label
assert c["Alder Creek"] == "Class II, trout should last the year; class I (fly fishing only section), in WV DNR's trout stream rating of 1975-80", c["Alder Creek"]
assert set(c.index) == {"Alder Creek", "Knapp Creek", "North Fork South Branch Potomac River"}      # two Bear Creeks: neither
assert T._classes[0].note.all()                # said after the state's own class, and only of the creek it names
T.pd = pd

# ---- spawning streams: by NHDPlus line, in words
v2 = nl.assign(comid=[11, 12, 13, 14, 15])
nhdline.lines = lambda: v2
import tempfile
T.NATIONAL = tempfile.mkdtemp()
pd.DataFrame(dict(SpeciesName=["Yellowstone Cutthroat", "Spring/Summer Chinook", "Redband", "Steelhead"], COMID=[11, 11, 14, 99], SpawnStartDate=["May 01-07 (Week 1)", "Aug 22-31 (Week 4)", "odd", "Feb 01-07 (Week 1)"],
                  EmergenceEndDate=["Oct 22-31 (Week 4)", "Apr 22-30 (Week 4)", "Jul 22-31 (Week 4)", "Jun 01-07 (Week 1)"])).to_csv(T.NATIONAL + "/id_spawning.csv.gz", index=False)
del T._classes[:]
assert T._id_spawning() == ([], [])
c = T._classes[0]
assert c.note.all() and list(c.comid) == [11, 11] and c.label.iat[0] == "Yellowstone cutthroat trout may spawn here from about May 1, last fry out of the gravel by about Oct 31 (Idaho DEQ, 2014)", c.label.iat[0]
assert c.label.iat[1].startswith("Spring and summer Chinook salmon may spawn here from about Aug 22")

# ---- Georgia's Trout Slam: a county and no town, no names asked for
asked = []
def arc(url, fields="*", **k):
    asked.append(fields)
    return [dict(species="brook", county="both County", waterbody="Knapp Creek", slam_year=2026), dict(species="brown", county="both County", waterbody="Knapp Creek Trib", slam_year=2026),
            dict(species="brown", county="both County", waterbody="Bear Creek", slam_year=2026), dict(species="rainbow", county="both County", waterbody="Knapp Creek", slam_year=1981)]
T._arc_all = arc
e = pd.concat(quiet(T._ga_catches)[0])
assert "name" not in asked[0] and list(e.label) == ["Brook trout caught 2026, somewhere on this water (Georgia DNR's Trout Slam)"], list(e.label)

# ---- BLM's lines: only fish a biologist saw; TWRA's restorations: words on their creek, brook trout of the year they were put back
q = {}
def layer(key, url, where="1=1", fields="*", **k):
    q[key] = where
    if key == "blm_or_4":
        return gpd.GeoDataFrame(dict(SPECIES_CD=["ONCLCL", "COPE", "SAFO", "ONMYJ"]), geometry=list(nl.geometry[:4]), crs=T.CRS)
    if key.startswith("twra"):
        ms = lambda y: pd.Timestamp(f"{y}-01-01").value // 10 ** 6
        return gpd.GeoDataFrame(dict(stream_name=["N. Fork Alder Creek", "Bear Creek", "Knapp Creek"], restoration_type=["Restoration", "Enhancement", "Restoration"], year=[ms(2021), ms(1981), 1],
                                     stream_length_restored_km=[1.8, 2.0, 1.0], barrier_type=["Natural", "Artificial", None], restoration_technique=["Fingerling_Stocking,Removal", "Removal", "Translocation"],
                                     species_removed=["Rainbow_Trout", "Rainbow_Trout,Brown_Trout", "N/A"]), geometry=[g.interpolate(0) for g in nl.geometry[:3]], crs=T.CRS)
    return T._EMPTY
T._try = layer
(w,) = T._blm_or()[1]
assert "PV" in q["blm_or_4"] and "Field Surveyed" in q["blm_or_7"]
assert list(w.Designation) == [x + " water, the fish seen in a field survey (BLM)" for x in ("Coastal cutthroat trout", "Brook trout", "Rainbow or redband trout")] and list(w.wild_brook) == [False, True, False]
del T._classes[:], T._fish[:]
assert T._twra_restored() == ([], [])
c = pd.concat(T._classes)
assert dict(zip(c.Name, c.label)) == {"North Fork Alder Creek": "Brook trout restored here in 2021 along 1.1 mi, rainbow trout taken out, above a natural barrier (TWRA)",
    "Bear Creek": "Brook trout strengthened here in 1981 along 1.2 mi, rainbow trout and brown trout taken out, above an artificial barrier (TWRA)"}, dict(zip(c.Name, c.label))
assert list(T._fish[0].water) == ["North Fork Alder Creek"]              # (1970: a slip; 1981 before RECORDS_SINCE, and nothing moved in)
print("test_ratings_catches: ok")
