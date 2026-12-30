"""The cards' names, stream type and fish history (streamnames.py, streamtype.py, fishhistory.py, 12b_facts.py), on made-up
reaches: no network, no map. Run: python tests/test_facts.py"""
import importlib, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
os.environ.setdefault("AREA", "lexington_va")
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import LineString, Point
import fishhistory as fh, streamnames as sn, streamtype as st

bad = []


def check(what, got, want):
    if got != want:
        bad.append(what)
        print(f"FAIL {what}: {got!r}, not {want!r}")


# ---- the agency's words for a stretch
check("down to", sn.ends("That portion of stream from the base of Elkhorn Dam downstream 1.5 miles to a sign posted at the head of the reservoir."),
      ("base of Elkhorn Dam", "a sign posted at the head of the reservoir", "1.5 miles"))
check("upstream from", sn.ends("That portion of stream and its tributaries upstream from a sign at the North Creek Campground. The stream runs from A to B.")[:2],
      ("a sign at the North Creek Campground", "upstream"))
check("between", sn.ends("The stream between the third foot bridge upstream of the furnace and the county line.")[:2], ("third foot bridge upstream of the furnace", "county line"))
check("within", sn.ends("That portion of stream within the Rapidan Wildlife Management Area.")[0], "inside Rapidan Wildlife Management Area")
check("a sighting is no survey", [bool(fh.NO_SURVEY.search(k)) for k in ("fish seen (document)", "VA DWR survey", "USGS survey, none found", "iNaturalist")], [True, False, False, True])
check("nothing said", sn.ends("Stocked in the vicinity of the town."), None)
check("a section", sn.part_of("Jackson River (Hidden Valley)"), ("Jackson River", "Hidden Valley"))
check("a tailwater", sn.part_of("Jackson River Tailwater"), ("Jackson River", "Tailwater"))
check("no section", sn.part_of("Mossy Creek"), ("Mossy Creek", ""))

# ---- a stretch that ends 600 m into a reach of 1 km: the reach is in it, and marked as only partly in it
rs = gpd.GeoDataFrame(dict(id=[7, 8, 9], name="Test River", fs=50, a=[9.0, 10.0, 11.0], k=""), crs=5070,
                      geometry=[LineString([(1.5e6 + x, 1.8e6), (1.5e6 + x + 1000, 1.8e6)]) for x in (0, 1000, 2000)])
sn.READERS, sn._counties = {"VA": lambda: gpd.GeoDataFrame([dict(name="Test River (Mill Bridge)", county="Bath", cls="SR", extent=None, url="", state="VA",
    who="x", geometry=LineString([(1.5e6, 1.8e6), (1.5e6 + 1600, 1.8e6)]))], crs=5070)}, lambda geo, st: []
got = sn.read(rs, ["VA"])[0]
check("the stretch's reaches", [(r["name"], r["ids"]) for r in got], [("Test River (Mill Bridge)", [7, 8])])
check("partly in it", [(i, round(a, -2), b) for i, (a, b) in got[0]["partly"].items()], [(8, 700.0, 1000.0)])      # (75 m past its end)

# ---- the stream type: five reaches one below the other, 1 km each, and creeks of their own
line = lambda x, y: LineString([(x, y), (x + 1000, y)])


def one(**kw):
    d = dict(area=20.0, seen=1.0, grad=2.0, carb=0.0, on=0.0, rock="sed", dry=2.0, tail=None, dam=None, len_m=1000.0)
    d.update(kw)
    return d


rows = [one(), one(carb=0.6, on=1.0, rock="carb", grad=0.5), one(carb=0.6, on=1.0, rock="carb", grad=0.5), one(tail="Lake Moomaw"), one(dam="Lake Moomaw"),
        one(carb=0.25), one(grad=0.1), one(seen=0.5), one(carb=np.nan, on=np.nan, rock=None), one(carb=0.396, grad=0.5)]
g = gpd.GeoDataFrame(rows, geometry=[line(0, 10000 * i) for i in range(len(rows))], crs=32617)
sp = gpd.GeoDataFrame(dict(q=[1.5, np.nan]), geometry=[Point(500, 20000), Point(500, 0)], crs=32617)      # one measured spring, on the third
o = st.classify(g, sp)
check("types", "".join(o.type), "FLST" + "?" * 5 + "L")
check("why", list(o.why), ["free", "lime", "springs", "dam", "below", "between", "slow", "outside", "norock", "lime"])
check("a spring's share", round(float(o.share[2]), 2), 0.75)
two = st.classify(g, gpd.GeoDataFrame(dict(q=[1.5, 0.5], n=[4, 1], lo=[0.5, 0.5], hi=[3.0, 0.5]), geometry=[Point(500, 20000), Point(700, 20000)], crs=32617))
check("two springs' least and most", (float(two.lo[2]), float(two.hi[2]), int(two.again[2]), int(two.n[2])), (1.0, 3.5, 1, 2))
none = st.classify(g, sp.iloc[:0])
check("no springs measured, no spring creek", "S" in "".join(none.type), False)
dryrun = st.classify(g.assign(dry=0.0), sp.iloc[:0])                  # (a creek with no late-summer flow either: Vermont, 45 miles)
check("no spring and no flow, no spring creek", "S" in "".join(dryrun.type), False)

# ---- the history: a survey goes to the creek it names, never to another of the wrong name
R = gpd.GeoDataFrame(dict(base=["Stony Creek", "Mill Creek", "", "South Fork Moormans River"], creek=[0, 1, -1, 2]),
                     geometry=[line(0, 0), line(0, 150), line(0, 5000), line(0, 9000)], crs=32617)
S = gpd.GeoDataFrame(dict(water=["Stoney Creek", "Mill Creek", "Stony Creek", "Other Run", "", "Other Run", "Mill Creek"]),
                     geometry=[Point(500, 5), Point(500, 20), Point(500, 140), Point(500, 5), Point(500, 5010), Point(500, 5010), Point(500, 3000)], crs=32617)
r, why = fh._place(S, R)
check("surveys placed", list(r), [0, 1, 0, -1, 2, 2, -1])
check("two forks", fh._opposed("Moormans River (N. Fork)", "South Fork Moormans River"), True)
check("one fork", fh._opposed("Moormans River (S. Fork)", "South Fork Moormans River"), False)
check("species", fh._species("brook trout, blacknose dace, brown trout (salmo trutta), spotted seatrout"), {"brook trout", "brown trout"})
check("a hybrid", fh._species("Rainbow Trout,Tiger Trout"), {"rainbow trout", "tiger trout"})
check("no species named", fh._species("wild trout (species not named in table)"), {"trout"})
check("a report's words", fh._water("Jackson River Special Regulation* (Double stocking)"), "Jackson River, special regulation")
check("the agency", [fh.who(k) for k in ("VAFWIS observation", "VA DWR", "USGS NAWQA survey", "CT DEEP")], ["Virginia DWR", "Virginia DWR", "USGS", "CT DEEP"])
h = gpd.GeoDataFrame(dict(state="VA", source="s", who="VA DWR", water="Stony Creek", where=["Stony Creek", "Stony Creek", "Stony Creek *"], place="Giles County", dh=False,
                          date=["2025-03-01", "2025-03-01", "2025-04-02"], species=["Rainbow Trout", "Brown Trout", "Rainbow Trout"], number=np.nan),
                     geometry=[line(0, 0)] * 3, crs=32617)
b = fh.build(R, "/nonexistent", h, (0, 0, 0, 0))
check("a day is one stocking, whatever its species", b["lines"][0]["years"], {2025: (2, 0b1100, ["brown trout", "rainbow trout"], None)})
check("on its creek alone", [c["ids"] for c in b["creeks"]], [[0]])

# ---- the numbers packed a character each
F = importlib.import_module("12b_facts")
s = F.letters([0, 40, 52, 84, 85, 100, np.nan], 100)
num = lambda c: None if c == 126 else c - 107 if c >= 192 else c - 40 - (c > 92)           # map_facts.js num
check("packed numbers read back", [num(ord(c)) for c in s], [0, 40, 52, 84, 85, 100, None])
check("no backslash", "\\" in F.letters(range(101), 100), False)
check("packed ids", F.packed([7, 5, 40, 6]), "5,1,1,33")

print(f"test_facts: {'FAILED: ' + ', '.join(bad) if bad else 'all passed'}")
sys.exit(bool(bad))
