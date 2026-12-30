"""Where a water goes on by NHD's own network (nhdnet.py): the next different name, the creek's own line before a side line, never by a
ditch or a pipe while there is another way; and which line of NHD a reach lies on."""
import os, sys
os.environ.setdefault("AREA", "w_nc")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import numpy as np, shapely
from shapely.geometry import LineString as L
import nhdnet

def net(*lines):
    """lines: (name, the lines below, a ditch or pipe, geometry)."""
    n = nhdnet.Network.__new__(nhdnet.Network)
    n.name, n.down = [q[0] for q in lines], {i: list(q[1]) for i, q in enumerate(lines) if q[1]}
    n.built, n._memo = np.array([bool(q[2]) for q in lines]), {}
    n.geom = np.array([q[3] if len(q) > 3 else L([(i, 0), (i, 1)]) for i, q in enumerate(lines)], dtype=object)
    n.tree = shapely.STRtree(n.geom)
    return n

# a creek of two lines over an unnamed one into a river; the river ends unnamed
n = net(("Mill Creek", [1], 0), ("Mill Creek", [2], 0), (None, [3], 0), ("Big River", [4], 0), (None, [], 0))
assert n.onward(0)[0] == "Big River" and n.onward(0)[1].equals(shapely.Point(3, 0)) and n.onward(3) == (None, None)
# the creek's own line goes on beside a side line of another name
n = net(("Little River", [1, 2], 0), ("Ellejoy Creek", [], 0), ("Little River", [3], 0), ("Tennessee River", [], 0))
assert n.onward(0)[0] == "Tennessee River"
# "Big Rock Wash" is Big Rock Creek; a canal that takes water off is passed over, but followed where it is the only way
n = net(("Big Rock Creek", [1], 0), ("Big Rock Wash", [2, 3], 0), ("North Canal", [], 1), (None, [4], 0), ("Salt River", [], 0))
assert n.onward(0)[0] == "Salt River"
n = net(("Dry Creek", [1], 0), (None, [2], 1), ("Bear River", [], 0))
assert n.onward(0)[0] == "Bear River"
assert net(("Dry Creek", [1], 0), ("Los Angeles Aqueduct", [2], 0), ("Bear River", [], 0)).onward(0, lambda q: "Aqueduct" in q)[0] == "Bear River"
# a loop ends
assert net(("A Creek", [1], 0), (None, [2], 0), (None, [1], 0)).onward(0) == (None, None)
# the line of a reach: of its own name, near its middle
n = net(("Mill Creek", [], 0, L([(0, 0), (1000, 0)])), (None, [], 0, L([(0, 20), (1000, 20)])), ("Big River", [], 0, L([(0, 500), (1000, 500)])))
at = L([(100, 15), (900, 15)])
assert n.line(at, "Mill Creek") == 0 and n.line(at, None) == 1 and n.line(at, "Big River") == -1 and n.line(L([(0, 300), (1000, 300)]), None) == -1
print("nhdnet: ok")
