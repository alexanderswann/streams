"""A row of the inventory whose features were counted in the box round a map only (places.csv, "(box)") may still say in its own words
that none lies on the map itself (coverage_matrix.nothing_there); one counted on the map may not, and no words means open."""
import os, sys
os.environ.setdefault("AREA", "la")
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(R, "audit", "scripts"), os.path.join(R, "scripts")]
import coverage_matrix as cm

place = lambda on, none="": {"X": dict(id="X", on=on, none=none, by="counted")}
row = lambda ev: dict(id="X", evidence=ev)
said = "of fish it counts 0 features on each of central_vt"
says = lambda ev, p, maps=("central_vt",): cm.nothing_there(row(ev), list(maps), p, list(cm.NAMES), {})
assert says(said, place("central_vt 7 (box)")) and not says(said, place("central_vt 7")) and not says("7 interviews", place("central_vt 7 (box)"))
assert not says(said, place("central_vt 7 (box); central_pa 3"), ("central_vt", "central_pa")) and says("", place("", "central_vt")) and says(said, {})
print("test_box_is_not_the_map: ok")
