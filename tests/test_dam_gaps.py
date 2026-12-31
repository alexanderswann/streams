"""No hole in what the live score knows as below a dam (2026-12-30: on 23 miles of the Snake the map's line lies 195 m off the national one; the page took them for an ordinary creek and
gave them a number from creeks near). Run: python tests/test_dam_gaps.py"""
import base64, gzip, os, sys, tempfile
S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, S)
os.environ.setdefault("AREA", "lexington_va")
import todaylive as t

def river(n, areas=None):                                                     # n stretches end to end, flowing south
    areas = areas or [100.0 + i for i in range(n)]
    return [dict(a=a) for a in areas], [[(0, 10 - i), (0, 9 - i)] for i in range(n)]
F, L = river(7)
assert t.dam_gaps(F, L, {0, 4}, set()) == {1, 2, 3}                           # three in a row, between two of the river
assert t.dam_gaps(F, L, {0, 5}, set()) == set()                               # four: too far to say
assert t.dam_gaps(F, L, {0}, set()) == set()                                  # below the last one nobody says it
assert t.dam_gaps(F, L, {0, 4}, {2}) == set()                                 # a natural gauge of its own in between
assert t.dam_gaps(*river(4, [1.0, 100, 101, 102]), {0, 3}, set()) == set()    # a creek that runs into a river isn't the river
assert t.dam_gaps(*river(3, [90.0, 100, 110]), {0, 2}, set()) == {1}

p = tempfile.mkdtemp() + "/f"
open(p, "w").write(base64.b64encode(gzip.compress(b"sid,w\na,d\nb,s\nc,\nd,d\n")).decode())
assert t.below_dam(p, ["d", "c", "x", "a", "b"]) == [0, 3] and t.below_dam(p + "0", ["a"]) == []

s = open(f"{S}/todaylive.py", encoding="utf-8").read()
i = [s.index(q) for q in ("    dam = on_held(rp, km2_, 120)\n", "if km2_[i] >= 130), int)", "told = np.array(sorted(set(below_dam(", "more = dam_gaps(feats, lines, dam,", "    dam |= more\n", "fl[i] = 1 * (\"b\" in t[8:]) + 2 * tw + 4 * (i in dam or tw)")]
assert i == sorted(i), i                                                      # found, joined and closed before the page's marks are set
print("dam gaps: ok")
