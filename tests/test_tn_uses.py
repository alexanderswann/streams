"""Tennessee's trout streams by its water use rule (tnuses.py): the table's marks, the miles, and a creek's own stretch. No network."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import shapely
from shapely.geometry import LineString, MultiLineString
import tnuses as T

head = "".join(f"<th>{c}</th>" for c in T.HEAD)
row = lambda *c: "<tr>" + "".join(f"<td>{x}</td>" for x in c) + "</tr>"
page = (f"<p>x</p><table><tr>{head}</tr>" + row("Citico Creek", "Mile 0.0 to&nbsp;4.3", "", "", "X", "X", "X", "X", "", "X", "") +
        row("Citico Creek", "Mile 4.3 to Origin", "", "", "X", "X", "X", "X", "", "", "<b>X</b>") + row("Baker Creek", "Mile 0.0 to Origin", *["X"] * 6, "", "", "") + "</table>")
assert T.rows(page) == [("Citico Creek", "Mile 0.0 to 4.3", "TS"), ("Citico Creek", "Mile 4.3 to Origin", "NRTS")], T.rows(page)
for bad in ("<p>moved</p>", page.replace("NRTS", "OTHER")):
    try:
        T.rows(bad)
        raise SystemExit("another table was read as the rule's")
    except ValueError:
        pass
said = {"Mile 0.0 to Origin": (0, None), "Mile 0 0 to Ongin": (0, None), "Mile 4.5 to 7.9": (4.5, 7.9), "Upper 7 miles": (-7, None), "Tennessee portion": (0, None),
        "Mile 0.0 to N. Carolina Line": (0, None), "Mile 34.4 to 64.9 (North Carolina Line)": (34.4, 64.9), "Mile 0.0 to Great Smoky Mtns Pk Boundary (Mile 5.8)": (0, 5.8),
        "At Clinch River (Mile 75.0); Mile 0.0 to 3.1": (0, 3.1), "Mile 0.0 to Benton Station Bridge": None, "Stateline to Origin": None, "Upstream of Erwin": None}
assert {k: T.miles(k) for k in said} == said, {k: T.miles(k) for k in said}
assert T.into("At Clinch River (Mile 75.0); Mile 0.0 to 3.1") == "Clinch River" and T.into("Mile 0.0 to 3.1") == ""
# ten miles of creek, its head at x = 0: the miles are counted from the mouth
M = T.MILE
c = LineString([(0, 0), (10 * M, 0)])
span = lambda g: (round(g.bounds[0] / M, 3), round(g.bounds[2] / M, 3))
assert span(T.piece(c, (0, 4), True)) == (6, 10) and span(T.piece(c, (4, None), True)) == (0, 6) and span(T.piece(c, (-3, None), False)) == (0, 3)
assert T.piece(c, (0, 4), False) is None and T.piece(c, (0, None), False) is c and T.piece(c, (12, None), True) is None
# in two lines that touch, whichever comes first; with a gap no mile is counted
two = MultiLineString([[(6 * M, 0), (10 * M, 0)], [(0, 0), (6 * M, 0)]])
assert span(T.piece(two, (1, 5), True)) == (5, 9)
assert T.piece(MultiLineString([[(6 * M, 0), (10 * M, 0)], [(0, 0), (5 * M, 0)]]), (1, 5), True) is None
print("test_tn_uses: ok")
