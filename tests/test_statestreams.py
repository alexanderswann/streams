"""Creeks' names from the states' own stream lines (statestreams.py): what a label says, whose name it is where a list writes a creek's
name on its tributaries too, and the reading along a reach: a map's name is never replaced, a hollow is no creek's name."""
import gzip, json, os, sys, tempfile
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import numpy as np, shapely
from shapely.geometry import LineString as L
import statestreams as T

# --- the labels
for label, want in {
        "Alarka Creek (2-69-(2.5))": ("is", "Alarka Creek"), "Kirkland (East Fork Kirkland) Creek": ("is", "Kirkland Creek"),
        "LITTLE TENNESSEE RIVER (Including the backwaters of Fontana": ("is", "Little Tennessee River"), "Grandmother Creek [Lake Kawahna": ("is", "Grandmother Creek"),
        "UT 22 to Raven Fork (2-79-55-17-(13.5))": None, "UT TUCKASEGEE R": None, "Unnamed Tributary": None, "Trib 26976 To Chest Creek": None, "UNT Mill Creek (RM 2.0)": None,
        "Salmon River Trib": None, "Union Branch": ("is", "Union Branch"), "Triple Creek": ("is", "Triple Creek"),
        '"Dry Hollow"': ("in", "Dry Hollow"), "Dry Hollow Run": ("is", "Dry Hollow Run"), "VOLCANO CANYON": ("in", "Volcano Canyon"), "Eller Cove": ("in", "Eller Cove"),
        "Mill Creek - hillsgrove": ("is", "Mill Creek"), "Buffalo Creek, NF": ("is", "North Fork Buffalo Creek"), "Alamos Creek, Los": ("is", "Los Alamos Creek"),
        "Posas, Arroyo Las": ("is", "Arroyo Las Posas"), "Tuckasegee River Arm of Fontana Lake, Little Tennessee River, below": None,
        "Driftwood Branch Sinnemahoning Cr.": ("is", "Driftwood Branch Sinnemahoning Creek"), "S Fork Deer Creek": ("is", "South Fork Deer Creek"), "E Gaddis Creek": ("is", "East Gaddis Creek"), "South Branch Bennett Branch": ("is", "South Branch Bennett Branch"), "SOUTH BRANCH": None, "Big Branch": ("is", "Big Branch"),
        "Owl Creek/Ditch": None, "Forest Lake": None, "Slide Creek #2": None, "Lateral": None, "Squaw Creek": None, "": None, None: None}.items():
    assert T.clean(label) == want, (label, T.clean(label))

# --- whose name it is. A river of three reaches (0, 1, 2 downstream), what joins it, and what the list says
def settle(said, names, down, area):
    return T.settle(said, names, down, area)
D = "Doyles River"
# a tributary the list calls by the river's name: the river has it above the mouth already, so the tributary stays unnamed, all the way up
assert settle([None, None, D, D], [D, D, None, None], [1, -1, 1, 2], [50, 60, 5, 3]) == [None] * 4
# the river's own way on above the last reach with its name
assert settle([None, D, D], [D, None, None], [-1, 0, 1], [60, 50, 40]) == [None, D, D]
# two ways up, both called so: the bigger; and none where the list writes it on a bigger creek we know by another name
assert settle([None, D, D], [D, None, None], [-1, 0, 0], [60, 50, 8]) == [None, D, None]
assert settle([None, D, D], [D, "Jones Run", None], [-1, 0, 0], [60, 50, 8]) == [None, None, None]
# a feeder of another water that joins the creek further down is not the creek ...
assert settle([None, None, D], [D, "Jones Run", None], [-1, 0, 1], [60, 9, 5]) == [None, None, D]
assert settle([None, None, D, None], [D, "Jones Run", None, D], [-1, 0, 1, 0], [60, 9, 5, 50]) == [None] * 4
# ... (above: "Jones Run" is a stray name on a piece of it, the only way there)
# the head of a creek that the list calls so over a longer stretch and our map by another name; not over a short bit at the mouth
L_ = "Ludington Run"
assert T.settle([L_, L_, L_, L_], ["Middle Branch"] * 2 + [None] * 2, [-1, 0, 1, 2], [60, 50, 5, 3], [5000, 4000, 100, 800]) == [None] * 4
assert T.settle([L_, L_, L_, L_], ["Middle Branch"] * 2 + [None] * 2, [-1, 0, 1, 2], [60, 50, 5, 3], [100, 100, 100, 800]) == [None, None, L_, L_]
# a creek our map names above or below keeps our spelling
assert settle(["Dutch Hollow Run"] * 3, [None, "Dutch Hollow", None], [-1, 0, 1], [7, 6, 3]) == ["Dutch Hollow", None, "Dutch Hollow"]
assert settle(["Right Branch Bark Shanty Run", None], [None, "Left Branch Bark Shanty Run"], [1, -1], [3, 9]) == ["Right Branch Bark Shanty Run", None]     # no spelling of ours
# a feeder that the list calls by the river's name, short: the river is the other way
assert settle(["St. Marys River"] * 3, ["Saint Marys River", "Saint Marys River", None], [-1, 0, 0], [31, 28, 2.4])[2] is None
assert settle(["Green Leaf Creek"] * 4, [None, None, "Greenleaf Creek", None], [-1, 0, 1, 2], [9, 8, 7, 3]) == ["Greenleaf Creek"] * 2 + [None, "Greenleaf Creek"]
# a new creek: its main stem and not its feeders, also over a reach the list says nothing of
assert settle([None, "Otts Creek", None, "Otts Creek", "Otts Creek"], ["James River"] + [None] * 4, [-1, 0, 1, 2, 2], [900, 20, 19, 12, 6]) == [None, "Otts Creek", None, "Otts Creek", None]
# never over a name the map has
assert settle(["B Creek"], ["A Creek"], [-1], [5]) == [None]
assert settle(["A Creek", "A Creek"], [None, None], [1, 0], [5, 5]).count("A Creek") >= 1          # a loop ends

# --- what a list's record makes of such names. A creek of three reaches (0, 1 by our map, 2 above them by the state), and another of
# the name 3 km off (3 by the state)
g = np.array([L([(0, 0), (1000, 0)]), L([(1000, 0), (2000, 0)]), L([(2000, 0), (3000, 0)]), L([(0, 3000), (1000, 3000)])], dtype=object)
B = lambda *i: np.isin(np.arange(4), i)
d = lambda x, y: np.array([q.distance(shapely.Point(x, y)) for q in g])
assert T.lands(g, d(500, 10), B(2, 3), B(0, 1), B(0, 1)).tolist() == B(0, 1, 2).tolist()              # it goes on up its creek, not to the other
assert T.lands(g, d(500, 10), B(3), None, B(0)).tolist() == B(0).tolist()                             # on another creek: it stays there
assert T.lands(g, d(500, 2900), B(2, 3), None, None).tolist() == B(3).tolist() == T.lands(g, d(500, 2900), B(2, 3), None, B(0)).tolist()   # on its own
assert T.lands(g, d(500, 2000), B(3), None, None) is None                                                  # half a mile off: its own may lie in the next box
assert T.lands(g, d(500, 10), B(), B(0), B(0)).tolist() == B(0).tolist() and T.lands(g, d(500, 10), B(), None, None) is None
no = [("Left Branch Bark Shanty Hollow Run", "Right Branch Bark Shanty Hollow Run"), ("South Branch Little Portage Creek", "Little Portage Creek"), ("Dark Hollow Run", "Dry Hollow Run")]
assert not any(T.one_creek(a, b) for a, b in no)
assert all(T.one_creek(a, b) for a, b in (("Back Creek, NF", "North Fork Back Creek"), ("Hungry Hollow", "Hungry Hollow Run"), ("Belden Hollow Run", "Beldin Hollow Run"),
                                          ("St. Marys River", "Saint Marys River"), ("Green Leaf Creek", "Greenleaf Creek")))
assert T.given(dict(name_by=__import__("pandas").Series(["state", None]))).tolist() == [True, False]

# --- read along the reaches, from a file as tools/state_streams.py writes it: two lists, the first more trusted
def part(*p):
    q = np.round(np.array(p) * 1e5).astype(int)
    return np.concatenate([q[:1], np.diff(q, axis=0)]).ravel().tolist()
with tempfile.TemporaryDirectory() as d:
    T.ROOT, T.SETS = d, {"xx": (("XX",), [("First", 20.0), ("Second", 30.0)])}
    with gzip.open(f"{d}/state_streams_xx.json.gz", "wt") as f:
        json.dump({"boxes": [[-83.1, 34.9, -82.9, 35.1]], "lines": [["Dry Hollow Run", "is", 0, [part((-83.0, 35.0), (-83.0, 35.02))]], ["Dry Hollow", "in", 1, [part((-83.0, 35.0), (-83.0, 35.02))]],
                   ["Volcano Canyon", "in", 1, [part((-83.02, 35.0), (-83.02, 35.02))]], ["Late Creek", "is", 1, [part((-83.04, 35.0), (-83.04, 35.02))]]]}, f)
    from pyproj import Transformer
    xy = Transformer.from_crs(4326, 26917, always_xy=True).transform
    R = lambda lon, dx=0.0, a=35.019, b=35.001: L([(xy(lon, y)[0] + dx, xy(lon, y)[1]) for y in (a, (a + b) / 2, b)])
    g = np.array([R(-83.0, 10), R(-83.02), R(-83.04, 25), R(-83.0, 60), R(-83.0, 5), R(-83.3)], dtype=object)
    names, valleys = T.read(g, 26917, ("XX", "YY"), [None, None, None, None, "Mill Creek", None], [1.0] * 6)
    assert list(names) == ["Dry Hollow Run", None, "Late Creek", None, None, None], names
    assert list(valleys) == [None, "Volcano Canyon", None, None, None, None], valleys                      # not on a creek with a name
    assert [list(v) for v in T.read(g, 26917, ("YY",))] == [[None] * 6] * 2
print("statestreams: ok")
