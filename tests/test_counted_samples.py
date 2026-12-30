"""The samples that number their trout: MARIS, the states' surveys to 2014 with their own places and creeks (marisfish.py), and the
Chesapeake Bay's compilation, which names brook trout by its numbers alone (cbayfish.py). A creek's trout go to that creek and no
other of nearly its name, a sample is told once, and neither says of a creek that it holds no trout unless the sample shows it.
.venv/bin/python tests/test_counted_samples.py"""
import os, sys, tempfile, zipfile
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, R)
os.environ.setdefault("AREA", "la")
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import LineString, Point
import cbayfish, marisfish, surveyfiles, troutdata as T, waternames

# ---- 1. Pennsylvania writes the size and the branch behind the name ----
for a, b in {"Pine Ck Ltl": "Little Pine Creek", "Aughwick Ck Ltl S Br": "South Branch Little Aughwick Creek", "Buffalo Ck N Br": "North Branch Buffalo Creek",
             "Conemaugh R Ltl Nb": "North Branch Little Conemaugh River", "Cedar Rn Bg": "Big Cedar Run", "Elk Ck, Ltl": "Little Elk Creek",
             "Young Womans Ck Lf": "Left Branch Young Womans Creek", "Juniata R Raystn Br": "Raystown Branch Juniata River", "Stony Fk W Br": "West Branch Stony Fork",
             "Sinn Ck Fst Fk": "First Fork Sinnemahoning Creek", "Aughwick Ltl N Br": "North Branch Little Aughwick", "Big Run": "Big Run", "West Branch": "West Branch",
             "Juniata R": "Juniata River", "Fall Bk": "Fall Brook", "Ltl Bear Ck": "Little Bear Creek"}.items():
    assert marisfish.pfbc_name(a) == b, (a, marisfish.pfbc_name(a))
assert not waternames.same_water(marisfish.pfbc_name("Pine Ck Ltl"), "Pine Creek")
assert marisfish.water_name("WV", "38.51-79.60", "Long Run at Mile Point 1.8 from mouth") == "Long Run" and marisfish.water_name("NC", "nan", "x") == ""

# ---- 2. a species as the maps write it, the exact place only inside its square ----
assert marisfish.name("Brook trout (domestic)", True) == "stocked brook trout" and marisfish.name("Brook trout (domestic)", False) == "brook trout"
assert marisfish.name("Rainbow trout (strain 2)", False) == "rainbow trout" and marisfish.name("Snake River Cutthroat", False) == "snake river cutthroat trout"
assert marisfish.name("Unresolved MARIS species ID assignment", False) is None and marisfish.name("Trouts", False) == "trout species"
assert marisfish.place("40.344444_-77.642778", "x", 40.34, -77.64) == (40.344444, -77.642778)
assert marisfish.place("7", "38.5133-79.6042", 38.51, -79.60) == (38.5133, -79.6042)
assert np.isnan(marisfish.place("41.344444_-77.642778", "x", 40.34, -77.64)).all() and np.isnan(marisfish.place("12", "Mill Creek", 40.34, -77.64)).all()

# ---- 3. the Chesapeake numbers: the native one of the salmon family is the brook trout ----
n = float("nan")
assert cbayfish.trout(0, 0, 0, 0, 200, 150) == {}
assert cbayfish.trout(2, 25, 1, 20, 200, 150) == {"brook trout": 30, "other trout": 20}
assert cbayfish.trout(1, n, 1, n, n, n) == {"brook trout": None} and cbayfish.trout(1, 10, 0, 0, 50, 40) == {"other trout": 5}
assert cbayfish.water_name("UNT  TO BEAR'S RUN") == "UNT To Bear's Run"

# ---- a small MARIS file and a small Chesapeake file on the map ----
x0, y0 = T._area_u.representative_point().coords[0]
c = gpd.GeoSeries([Point(x0, y0)], crs=T.CRS).to_crs(4326).iloc[0]
LAT, LON = np.floor(c.y * 100) / 100, np.ceil(c.x * 100) / 100              # the square's printed corner
ll = lambda lat, lon: gpd.GeoSeries([Point(lon, lat)], crs=4326).to_crs(T.CRS).iloc[0]
way = lambda dlat: LineString([ll(LAT + dlat, LON - 0.03), ll(LAT + dlat, LON + 0.03)])
T._named_lines.cache_clear() if hasattr(T._named_lines, "cache_clear") else None
lines = gpd.GeoDataFrame(dict(gnis_name=["Pine Creek", "Little Pine Creek", "Mill Creek"]), geometry=[way(0.002), way(0.005), way(0.008)], crs=T.CRS)
T._named_lines, T._one_creek = lambda: lines, lambda x: (x.geometry.union_all(), None) if len(x) and x.gnis_name.nunique() == 1 else (None, "two")
T._in_square.cache_clear() if hasattr(T._in_square, "cache_clear") else None

SP = {1: "Brook trout", 2: "Brown trout", 3: "Brook trout (domestic)", 4: "Creek chub", 5: "Slimy sculpin"}
site = lambda jid, state, ds, station, water, lat=LAT, lon=LON, typ="STREAM": [jid, state, ds, station, water, "", typ, f"{lat:.2f}", f"{lon:.2f}"]
exact = f"{LAT + 0.0051:.6f}_{LON - 0.004:.6f}"
SITES = [site("a", "PA", "1", exact, "Pine Ck Ltl"), site("b", "GA", "5", "77", "Pine Creek"), site("c", "GA", "5", "78", "UT Pine Creek"),
         site("d", "GA", "5", "79", "Unknown Branch"), site("e", "PA", "1", exact, "Pine Ck Ltl", typ="LAKE"), site("f", "PA", "1", exact, "Pine Ck Ltl"),
         site("g", "GA", "5", "80", "Mill Creek")]
def fish(jid, state, ds, date, sp, num, target="ALL", gear="Backpack Shocker"):
    r = dict.fromkeys(marisfish.FISH, "") | dict(id="1", jid=jid, state=state, dataset=ds, begin=f"{date} 0:00:00", target_std=target, species_id=str(sp), gear_desc=gear, catch=str(num))
    return [r[k] for k in marisfish.FISH] + [""] * 5
FISH = [fish("a", "PA", "1", "7/1/2005", 1, 12), fish("a", "PA", "1", "7/1/2005", 2, 3), fish("a", "PA", "1", "7/1/2005", 3, 2), fish("a", "PA", "1", "7/1/2005", 4, 40),
        fish("f", "PA", "1", "7/1/1996", 4, 9), fish("f", "PA", "1", "7/1/1996", 5, 9), fish("a", "PA", "1", "7/1/1985", 1, 5),
        fish("b", "GA", "5", "6/1/2003", 2, 4), fish("c", "GA", "5", "6/1/2003", 2, 7), fish("d", "GA", "5", "6/1/2003", 2, 7), fish("e", "PA", "1", "7/1/2006", 2, 8),
        fish("g", "GA", "5", "6/1/2004", 4, 30), fish("g", "GA", "5", "6/1/2004", 5, 30), fish("b", "GA", "5", "6/1/2009", 2, 4, gear="Hand-Dead or Dying")]
box_ = tempfile.TemporaryDirectory()
surveyfiles.INBOX = box_.name
d = f"{box_.name}/sciencebase/{marisfish.ITEM}"
os.makedirs(d)
psv = lambda head, rows: "\n".join("|".join(map(str, r)) for r in ([head] if head else []) + rows)
with zipfile.ZipFile(f"{d}/maris.zip", "w") as z:
    z.writestr(marisfish.TABLE.format("location"), psv(["maris_join_id", "state", "dataset_id", "originator_station_id", "water_name", "station_name", "water_type", "lat", "lon"], SITES))
    z.writestr(marisfish.TABLE.format("fish_info"), psv(None, FISH))
    z.writestr(marisfish.TABLE.format("fish_species_lookup"), psv(["maris_fishspecies_id", "comm_name"], [[k, v] for k, v in SP.items()]))
os.makedirs(f"{box_.name}/sciencebase/{cbayfish.ITEM}")
CB = [["PAFBC", "2014-07-01", "LITTLE PINE CREEK", LON - 0.004, LAT + 0.0051, 5, 2, 25, 1, 20, 200, 150], ["SRBC", "2013-07-01", "PINE CREEK", LON - 0.004, LAT + 0.002, 9, 0, 0, 0, 0, 300, 250],
      ["PAFBC", "2015-07-01", "MILL CREEK", LON - 0.004, LAT + 0.008, 3, 1, "", 0, 0, "", ""]]
pd.DataFrame(CB, columns=["COLL_GROUP", "SAMP_DATE", "WATER_NAME", "pt_X", "pt_Y", "RICHNESS", "SALMNTAX", "SALMPIND", "NAT_SALMNTAX", "NAT_SALMPIND", "ABUNDANCE", "NAT_ABUNDANCE"]).to_csv(
    f"{box_.name}/sciencebase/{cbayfish.ITEM}/CBay_Fish_CommunityMetrics_data.csv", index=False)

# ---- 4. MARIS: the exact place, else the one creek of the name in the square; no tributary's, no unknown creek's, no lake's, no dead fish ----
T._fish.clear()
e = pd.concat(T._maris()[0], ignore_index=True)
got = sorted(zip(e.kind, e.water, e.year, e.trout, e.label))
assert got == [("GA DNR survey", "Pine Creek", 2003, True, "GA DNR fish sample 2003: brown trout (4)"),
               ("PFBC survey", "Little Pine Creek", 1996, False, "PFBC fish sample 1996: no trout (2 other species)"),
               ("PFBC survey", "Little Pine Creek", 2005, True, "PFBC fish sample 2005: brook trout (12), brown trout (3), stocked brook trout (2)")], got
on = lambda w: e.geometry[e.water.eq(w)].iloc[0].distance(lines.geometry[lines.gnis_name.eq(w)].iloc[0])
assert on("Pine Creek") < 1 and on("Little Pine Creek") < 60
assert e.wild_brook.tolist() == [w == "Little Pine Creek" and bool(t) for w, t in zip(e.water, e.trout)]
f = pd.concat(T._fish)
assert f.full.sum() == 2 and not f[f.water.eq("Pine Creek")].full.any() and "slimy sculpin" in " ".join(f.species)      # (Mill Creek's chub and sculpin: stored, no "none")
assert not (e.water.eq("Mill Creek")).any()

# ---- 5. GBIF's copy of the same samples says less: left out where the sample itself stands on its creek ----
half = lambda la, lo: ll(la + 0.005, lo - 0.005)
gb = gpd.GeoDataFrame(dict(kind=["GBIF record (square)"] * 3 + ["GBIF record"], year=[2003, 2007, 2003, 2003], label=["MARIS (state agency surveys) 2003", "MARIS (state agency surveys) 2007", "Museum 2003", "MARIS (state agency surveys) 2003"]),
                      geometry=[half(LAT, LON)] * 4, crs=T.CRS)
assert T._told_by_maris(gb).tolist() == [True, False, False, False]

# ---- 6. the Chesapeake samples: finds alone, the brook trout named, another trout as "which kind it does not say" ----
T._fish.clear()
b = pd.concat(T._cbay()[0], ignore_index=True)
assert sorted(b.label) == ["PFBC fish sample 2014: brook trout (30), other trout (20)", "PFBC fish sample 2015: trout; which kind it does not say"], sorted(b.label)
assert b.trout.all() and b.wild_brook.tolist() == [w == "Little Pine Creek" for w in b.water]
assert not pd.concat(T._fish).full.any()

# ---- 7. told once: a sample known by its square gives way to another record of that creek and year within its reach, not to another creek's ----
rec = lambda w, y, sp, geom, **k: gpd.GeoDataFrame(dict(kind=["VA DWR survey"], water=[w], year=[y], trout=[True], lake=[False], label=[f"VA DWR fish sample {y}: {sp}"], wild_brook=[False], **k), geometry=[geom], crs=T.CRS)
sq = e[e.water.eq("Pine Creek")].reset_index(drop=True).assign(aimed=True, near=float(T.NAME_M))
p = sq.geometry.iloc[0]
near = Point(p.x + 700, p.y)
left = lambda other: len(T.told_once([other, sq])[1])
assert left(rec("Pine Creek", 2003, "brown trout (4)", near)) == 0 and left(rec("Little Pine Creek", 2003, "brown trout", near)) == 1
assert left(rec("Pine Creek", 2004, "brown trout", near)) == 1 and left(rec("Pine Creek", 2003, "brown trout", Point(p.x + 3000, p.y))) == 1
assert "near" not in T.told_once([sq])[0]

# ---- 8. a file the user saved from ScienceBase is found by its address ----
url = "https://www.sciencebase.gov/catalog/file/get/abc?f=1"
os.makedirs(f"{box_.name}/sciencebase/abc")
pd.DataFrame(dict(id=["S-1-1994", "S-1-2002", "S-2-2002"], brook=[1.5, 0, 0], rainbow=[0, 2, 0])).to_csv(f"{box_.name}/sciencebase/abc/fish.csv", index=False)
pd.DataFrame(dict(site=["S-1", "S-2"], la=[c.y, c.y], lo=[c.x, c.x + .001], nm=["Bee Creek", "Cub Creek"])).to_csv(f"{box_.name}/sciencebase/abc/sites.csv", index=False)
pd.DataFrame([["abc", "fish.csv", "saved", url], ["abc", "sites.csv", "saved", url + "2"], ["abc", "gone.csv", "404", url + "3"]], columns=["item", "file", "result", "url"]).to_csv(f"{box_.name}/sciencebase/files.csv", index=False)
surveyfiles._bases = None
assert surveyfiles.user_copy(url).endswith("abc/fish.csv") and surveyfiles.user_copy(url + "3") is None and surveyfiles.user_copy(None) is None
sp = dict(key="x_test", type="csv", file_url=url, needs_user="the user saves it", species_columns=dict(brook="brook trout", rainbow="rainbow trout"), year_in="id",
          site_table=dict(file_url=url + "2", key="site", lat_field="la", lon_field="lo", water_field="nm"), join_field="id", water_names={"Bee Creek": "Big Bee Creek"})
s = surveyfiles.samples(sp, (-180, -90, 180, 90))
assert set(zip(s.water, s.year, s.species)) == {("Big Bee Creek", 1994, "brook trout"), ("Big Bee Creek", 2002, "rainbow trout"), ("Cub Creek", 2002, "")}, s
assert len(surveyfiles.samples(dict(sp, file_url=url + "3"), (-180, -90, 180, 90))) == 0

# ---- 9. every source's species columns are columns, not a sentence about them (two such stopped North Georgia once the user's file was there) ----
bad = [s["key"] for s in surveyfiles.specs() if not isinstance(s.get("species_columns") or {}, dict)]
assert not bad, bad
print("counted samples: ok")
