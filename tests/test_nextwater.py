"""What a card says its creek flows into (nextwater.py): the next different water down the drawn lines, never the creek itself, and
nothing where the lines do not tell. Then the line on the cards of both pages, in the export and in its notes."""
import os, re, sys
os.environ.setdefault("AREA", "w_nc")
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(R, "scripts"))
import geopandas as gpd, numpy as np, pandas as pd, shapely
from shapely.geometry import LineString
import nextwater as nw

def run(*reaches):
    """reaches: (name, index of the reach below, km2, lake). The next waters; one that is reached through an unnamed creek with "~"."""
    t = [r + (None,) * (4 - len(r)) for r in reaches]
    out, through = nw.next_water([r[0] for r in t], [r[1] for r in t], [r[2] for r in t], [1000.0] * len(t), [r[3] for r in t])
    assert not any(b and a is None for a, b in zip(out, through))
    return [f"~{a}" if b else a for a, b in zip(out, through)]

# a creek of three reaches into a river, the river off the map
assert run(("Downie River", 1, 5), ("Downie River", 2, 180), ("North Yuba River", 3, 900), ("North Yuba River", -1, 950)) == ["North Yuba River"] * 2 + [None] * 2
# an unnamed creek; one whose last reach is unnamed; one that ends at the map's edge
assert run((None, 1, 2), ("Bear Creek", -1, 9))[0] == "Bear Creek"
assert run(("Mill Run", 1, 5), (None, 2, 6), ("Bald Eagle Creek", -1, 300))[:2] == ["Bald Eagle Creek"] * 2
assert run(("Mill Run", 1, 5), (None, -1, 6)) == [None, None]
# a borrowed name between two pieces of one creek is passed over; the same name far below is another creek
assert run(("Rock Creek", 1, 5), ("Elk Run", 2, 6), ("Rock Creek", 3, 7), ("James River", -1, 900))[0] == "James River"
far = [("Mill Creek", 1, 5)] + [("James River", k + 2, 900) for k in range(8)] + [("Mill Creek", -1, 2000)]
assert run(*far)[0] == "James River"
# into a bigger water without a name: that water's name where it has one just below, else the next water with a name, through an unnamed creek
assert run(("Mill Run", 1, 5), (None, 2, 500), ("Big River", -1, 505))[0] == "Big River"
assert run(("Mill Run", 1, 5), (None, 2, 50), ("Big River", -1, 505)) == ["~Big River", "Big River", None]
assert run(("Mill Run", 1, 5), (None, 2, 50), (None, 3, 500), ("Big River", -1, 505))[:3] == ["~Big River", "Big River", "Big River"]
assert run((None, 1, 5), (None, 2, 50), (None, 3, 60, "Mill Pond"), ("Big River", -1, 505))[0] == "~Mill Pond"
assert run(("Mill Run", 1, 5), (None, 2, 50), ("Dry Fork", -1, 20))[0] is None                        # a line that can't hold the creek
# lakes: a creek that ends in one flows into it; one that goes on below it doesn't; a lake without a name says nothing by itself
assert run(("Hazel Creek", 1, 5), ("Hazel Creek", 2, 6, "Fontana Lake"), ("Little Tennessee River", -1, 900, "Fontana Lake"))[0] == "Fontana Lake"
assert run((None, 1, 5), ("Little Tennessee River", -1, 900, "Fontana Lake"))[0] == "Fontana Lake"
assert run(("Holiday Creek", 1, 24), ("Holiday Creek", 2, 30, "Holliday Lake"), ("Holiday Creek", 3, 36), ("Appomattox River", -1, 240))[0] == "Appomattox River"
assert run(("Mill Run", 1, 5), (None, 2, 6, ""), ("Big River", -1, 500))[0] == "Big River"
# a wash or channel of the same name, and canals that cross
assert run(("Big Rock Creek", 1, 100), ("Big Rock Wash", -1, 140))[0] is None
assert run((None, 1, 5), ("Canal Creek", 2, 60), ("Quartzville Creek", -1, 300))[:2] == ["Canal Creek", "Quartzville Creek"]          # a creek all the same
assert run(("Eaton Wash", 1, 5), ("Los Angeles Aqueduct", 2, 6), ("Rio Hondo", -1, 300))[0] == "Rio Hondo"
# a loop in the lines ends
assert run(("A Creek", 1, 5), (None, 2, 6), (None, 1, 6)) == [None] * 3

# the card: not what its name or its drainage says already
for a, want in ((("Downie River", "Downie River", "Downie River", "North Yuba River"), "North Yuba River"), (("Bear Run", "North Yuba River", "Downie River", "Downie River"), None),
                (("Bear Run", "James River", "James River", "James River"), None), (("Trib 00636 To Ridley Creek", "Darby Creek", "Darby Creek", "Ridley Creek"), None),
                ((None, "Darby Creek", "Darby Creek", "Ridley Creek"), "Ridley Creek"), (("X", "Y", "Y", None), None),
                (("Bear Run", "James River", "James River", "Mill Creek", nw.THROUGH), "Mill Creek through an unnamed creek"), (("Bear Run", "Y", "Y", "Y", nw.OFF), None),
                (("Little River", "Little River", "Little River", "Tennessee River", nw.OFF), "Tennessee River, off this map")):
    assert nw.card(*a) == want, a

# the way over the edge two boxes share (the line starts a cell further on in the next box), and onto the side of a reach
L = lambda *p: LineString(p)
s = gpd.GeoDataFrame(dict(sid=["a:s0", "a:s1", "b:s0", "b:s1", "b:s2"], name=["Creek", "Creek", "Creek", "River", "Brook"], in_lake=False,
                          area_km2=[1.0, 2, 3, 90, 1]), crs=32617,
                     geometry=[L((0, 900), (0, 500)), L((0, 500), (0, 5)), L((0, -5), (0, -400)), L((-900, -400), (900, -400)), L((300, 0), (300, -400))])
d = nw.links(s, [q.split(":")[0] for q in s.sid])
assert list(d) == [1, 2, 3, -1, 3], d
got = nw.of_map(s, s.area_km2, [q.split(":")[0] for q in s.sid], "/nowhere/lakes.gpkg")
assert got == {"a:s0": ("River", ""), "a:s1": ("River", ""), "b:s0": ("River", ""), "b:s1": (None, ""), "b:s2": ("River", "")}, got
# where our lines end, NHD's network tells: off this map where the two meet outside; not where it is wrong too often on what both tell
class Net:
    creek = brook = "River"
    def line(self, geom, name):
        return ["Creek", "River", None].index(name)
    def onward(self, i, skip):
        return [self.creek, "Ocean Sound", self.brook][i], shapely.Point(0, -9000 if i == 1 else -400)
q = pd.concat([s.assign(name=["Creek", "Creek", "Creek", "River", None]),
               gpd.GeoDataFrame(dict(sid=["b:s3"], name=[None], in_lake=False, area_km2=[1.0]), crs=32617, geometry=[L((800, 100), (800, 0))])], ignore_index=True)
told = lambda: nw.of_map(q, q.area_km2, [v.split(":")[0] for v in q.sid], "/nowhere/lakes.gpkg", Net(), shapely.box(-900, -500, 900, 900))
got = told()
assert got["b:s1"] == ("Ocean Sound", nw.OFF) and got["b:s2"] == got["b:s3"] == ("River", "") and got["a:s0"] == ("River", ""), got
Net.brook = "Wrong Creek"
got = told()
assert got["b:s1"] == ("Ocean Sound", nw.OFF) and got["b:s2"] == ("River", "") and got["b:s3"] == (None, ""), got

# the line itself: one place makes it (map_specs.js), under the drainage's name on both pages and the phone file; the export keeps the field
text = lambda p: open(os.path.join(R, p), encoding="utf-8").read()
assert "Flows into ${esc(p.nw)}" in text("scripts/map_specs.js") and re.search(r"return \{row, text, vel, into,", text("scripts/map_specs.js"))
for p in ("scripts/map3d.html", "scripts/map_drainages.js", "scripts/14_portable.py"):
    assert text(p).count("streamSpecs.into(p)") == 1, p
import exportdata
assert "nw" in exportdata.REACH and "Flows into ${val(p.nw)}" in text("scripts/web/lib/streams/export.js")
print("nextwater: ok")
