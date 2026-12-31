"""The zoomed-out small lines below dams carry the number of their gauges' group (tiles.dam_groups), so that the page grays them alone where a gauge is silent, and no ordinary creek that looks alike.
Run: python tests/test_dam_lines_in_tiles.py"""
import os, sys
S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, S)
os.environ.setdefault("AREA", "lexington_va")
try:
    import tiles
except SystemExit:
    print("dam lines in tiles: ok (not checked: no settings of the area here)"); sys.exit(0)
ch = "".join(chr(c) for c in range(35, 126) if c != 92)
#           0 ordinary, 1 own gauge, 2 and 3 by the river's, 4 by one that only warns, 5 no gauge, 6 as 5, 7 by the river's with a second one, 8 ordinary with a brook's mark
f = "".join(ch[v] for v in (0, 4, 4, 12, 4, 4, 6, 4, 1))
T = dict(n=9, cols=dict(f=f), own={"1": "A", "0": "Z"}, rv=[["B", "2,1,4", "123", 0], ["C", "4", "1", 1]], rv2=[["D", "7", "9"]])
assert tiles.dam_groups(T, 9, range(9)) == [[5, 6], [2, 3], [7], [4], [1]], tiles.dam_groups(T, 9, range(9))
assert tiles.dam_groups(T, 9, [0, 3, 6, 8]) == [[6], [3]]                # only the lines that are drawn small
assert tiles.dam_groups(T, 8, range(8)) == [] and tiles.dam_groups(None, 9, range(9)) == []          # another map's file, or none
s, m = (open(f"{S}/{n}", encoding="utf-8").read() for n in ("tiles.py", "06_map.py"))
assert m.index("todaylive.refresh(MAP_OUT, SHARED") < m.index("tiles.build(MAP_OUT)")
assert "dict(lo_props(props[i]), w=w[i]) if i in w else lo_props(props[i])" in s and '"lod": lod' in s and "w" not in tiles.LO_KEYS
print("dam lines in tiles: ok")
