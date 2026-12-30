"""A creek on land closed to the public (closedwaters.py, p.shut) is never offered: the map step writes the mark into index.js, which the page's
creek list reads, and the search opens a creek at its best open stretch and says in its row what is closed. Lee River, Vermont, 100 points, in
the Ethan Allen Range: first of the list until 2026-12-30, because index.js had no "shut".
    .venv/bin/python tests/test_closed_creeks.py
"""
import contextlib, io, json, os, re, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/scripts")
os.environ.setdefault("AREA", "lexington_va")
import mapsearch, tiles

at = [0]


def reach(n, fs, x, shut=None, **k):
    at[0] += 1
    ll = [[x, 44.4], [round(x + 0.01, 5), 44.4]]
    return {"type": "Feature", "properties": dict({"n": n, "d": "Winooski River", "k": "", "o": 3, "c": "#cc5500", "fs": fs, "a": 10, "x": x, "y": 44.4}, **k, **({} if shut is None else {"shut": shut})),
            "geometry": {"type": "LineString", "coordinates": ll}}


S = [reach("Lee River", 100, -72.90, 0), reach("Lee River", 88, -72.89), reach("Lee River", 95, -72.88, 0), reach("Mill Brook", 92, -72.80, 1), reach("Open Brook", 60, -72.70)]
D = {"streams": {"features": S}}

# ---- the search: the best open stretch, and what is closed; a creek with none open says so and gives no score ----
rows = {r[0]: r for r in mapsearch.streams(D, lambda p: 8)}
assert rows["Lee River"][5] == 1 and "fish score 88 · part of it is closed to the public" in rows["Lee River"][1], rows["Lee River"]
assert "closed to the public" in rows["Mill Brook"][1] and "score" not in rows["Mill Brook"][1] and "part" not in rows["Mill Brook"][1], rows["Mill Brook"]
assert "fish score 60" in rows["Open Brook"][1] and "closed" not in rows["Open Brook"][1], rows["Open Brook"]

# ---- index.js carries the mark (0 is a mark too: its place in lbl.shut) ----
with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
    tiles.build(d, d, {k: v for k, v in D.items()}, {})
    I = tiles.load_js(f"{d}/index.js")
assert I["shut"] == [0, None, 0, 1, None] and I["ld"] == ["c", None, "c", "c", None], (I.get("shut"), I.get("ld"))

# ---- the page's list: rank() itself, over that index ----
src = open(f"{ROOT}/scripts/map_list.js").read()
rank = re.search(r"  function rank\(\) \{.*?\n  \}\n", src, re.S).group(0)
if not shutil.which("osascript"):
    print("   skipped the page's list (no JavaScript here)")
else:
    F = [{"properties": {k: I[k][i] for k in I if k != "mi" and I[k][i] not in (None, "")}} for i in range(len(S))]
    C = [{"e": ["s", n], "r": [{"id": i, "x": f["properties"]["x"], "y": 44.4, "t": ""} for i, f in enumerate(S) if f["properties"]["n"] == n]} for n in ("Lee River", "Mill Brook", "Open Brook")]
    js = ("const window = {}, LEAST = 15, F = %s, C = %s; let live, sort = 'best'; const ground = () => 0, inside = () => true, drive = r => 0;\n" % (json.dumps(F), json.dumps(C)) + rank +
          "JSON.stringify(rank().map(x => [x.c.e[1], x.r.id, x.s]))")
    got = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert got == [["Lee River", 1, 88], ["Open Brook", 4, 60]], got
print("test_closed_creeks: ok")
