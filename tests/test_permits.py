"""The permit, pass or fee public land asks for (the user, 2026-12-30: "yes, all three"): each in the agency's own words with its page and the day it
was read, on the land's card, its creeks' and its places'; no seasons or limits of fishing; a place without a word says nothing, never "none needed".
    .venv/bin/python tests/test_permits.py
"""
import json, os, re, shutil, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/scripts")
os.environ.setdefault("AREA", "lexington_va")
import numpy as np, shapely
from pyproj import Transformer
import accesswords as W, creekfacts as C

T = W.table()
per = [r for r in T if r["kind"] == "permit"]

# ---- the table: whose words, no prices, nothing of seasons and limits, no "none needed" but the agency's own ----
assert len(per) > 25 and all(r["land"] and r["url"].startswith("https://") and re.fullmatch(r"20\d\d-\d\d-\d\d", r["read"]) and r["src"] and int(r["ask_days"]) for r in per)
for r in per:
    assert not re.search(r"\$|\bper day\b|\blimit\b|\binch|\bseason\b|catch", r["words"]), r["words"]
    assert len(r["words"]) < 330 and not re.search(r"<|\bw(?:e|ill)\b", r["words"]), r["words"]
none = [r for r in T if re.search(r"(?i)^no (?:entrance )?(?:pass|permit)", r["words"])]
assert none and all(r["kind"] == "land" and "nps.gov" in r["url"] for r in none), "said only where the park itself says it, and on the land's card alone"
for r in T:
    assert not r["state"] or re.fullmatch("[A-Z]{2}", r["state"])
    assert not r["land"] or not re.search(r["land"], " @ ") and not re.search(r["land"], "somewhere @ somebody"), "a pattern that fits any land"


def of(name, owner):
    return [r["name"] for r in W.of_land(name, owner, T)]


# ---- which land (public holdings, as the land layer names them) ----
assert of("George Washington National Forest", "USDA Forest Service") == ["Virginia's national forests", "West Virginia's national forests"]
assert of("Monongahela National Forest", "USDA Forest Service") == ["West Virginia's national forests"] and of("Pisgah National Forest", "USDA Forest Service") == []
assert of("Goshen Wildlife Management Area", "Virginia Department of Wildlife Resources") == ["Virginia's wildlife management areas and public fishing lakes"]
assert of("Douthat State Park", "Virginia Department of Conservation and Recreation") == ["Virginia's state parks"]
assert of("Natural Bridge State Park", "Virginia Department of Conservation and Recreation") == [] and of("Goshen Pass State Natural Area Preserve", "Virginia Department of Conservation and Recreation") == []
assert of("Camels Hump State Park", "Vermont Department of Forests, Parks and Recreation") == [] and of("Elmore State Park", "Vermont Department of Forests, Parks and Recreation") == ["Vermont's day-use state parks"]
assert of("Grand Teton National Park", "National Park Service") == ["Grand Teton National Park"] and len(of("Yellowstone National Park", "National Park Service")) == 2
assert of("Eastern Cherokee Reservation", "") == ["Cherokee tribal waters"] and of("Warm Springs Mountain", "The Nature Conservancy") == [] and of("Warm Springs Off-Reservation Trust Land", None) == []
assert of(None, None) == [] and of("Appalachian National Scenic Trail", "National Park Service") == []

# ---- the creeks: a tenth of the banks in the land; a private parcel inside it isn't; a row of one state, a creek the agency leaves out ----
tr = Transformer.from_crs(4326, "+proj=laea +lat_0=38 +lon_0=-79.7 +units=m", always_xy=True)
ll = lambda *p: shapely.LineString(np.column_stack(tr.transform(*np.array(p, float).T, direction="INVERSE")))


def enc(box):
    """A ring as 11c_land.py writes it."""
    out, la0, lo0 = [], 0, 0
    for lo, la in np.column_stack(tr.transform(*np.array(shapely.box(*box).exterior.coords)[:-1].T, direction="INVERSE")):
        la1, lo1 = round(la * 1e5), round(lo * 1e5)
        for d in (la1 - la0, lo1 - lo0):
            v = ~(d << 1) if d < 0 else d << 1
            while v >= 0x20:
                out.append(chr((0x20 | (v & 0x1F)) + 63)); v >>= 5
            out.append(chr(v + 63))
        la0, lo0 = la1, lo1
    return "".join(out)


S = ["Fernvale Forest", "Fernland Forestry", "Fernvale Base"]
L = {"s": S, "ru": [], "f": [{"c": 0, "a": "OA", "n": 0, "o": 1, "r": [[enc((0, -500, 5000, 500))]]}, {"c": 3, "a": "M", "x": 1, "n": 2, "o": 1, "r": [[enc((9000, -500, 12000, 500))]]}]}
P = {"f": [[[[enc((3000, -500, 5000, 500))]], 0, 0, 0, 0, 0]]}
land = C.Land(L, P, tr)
row = lambda words, land="^fernvale", state=None, not_creek=None: dict(name="x", land=land, kind="permit", words=words, src="Fernland Forestry, its page", url="https://example.org/" + words, read="2026-12-30", state=state, not_creek=not_creek)
lines = np.array([ll((100, 0), (2900, 0)), ll((-20000, 0), (1000, 0)), ll((-3000, 0), (1000, 0)), ll((3100, 0), (4900, 0)), ll((9100, 0), (11000, 0)), ll((30000, 0), (31000, 0))], object)
names = ["Fern Run", "Moss Run", "Oak Run", "Elm Run", "Base Run", None]
at = C.banks(lines, [1.0] * 6, tr)
rows = [row("A"), row("B", state="VA"), row("C", state="WV"), row("D", not_creek="^fern run$"), row("E", land="^nowhere")]
seen = []
pm, said = C.permits(names, at, land, tr, rows, lambda q: seen.append(len(q[0])) or np.array(["VA"] * len(q[0]), object))
assert [w[0] for w in said] == ["A", "B", "D"] and said[0] == ["A", "Fernland Forestry, its page", "https://example.org/A", "2026-12-30"], said
assert pm == ["0,1", None, "0,1,2", None, None, None], pm          # (Moss Run: a twentieth of it; Elm Run: a county's private parcel; Base Run: a military base)
assert C.reaches(lines, [1.0] * 6, land, tr) == C.reaches(lines, None, land, tr, at) and C.reaches(lines, None, land, tr, at)[0] == "o"
assert C.permits(names, at, land, tr, [], None) == ([None] * 6, [])

# ---- the land's cards on a finished map: the table as it is today, an order that closes the piece kept, twice the same ----
A = {"s": S, "ru": [["old words", "x", "https://example.org/A", "2026-01-01"], ["Closed by order", "y", "https://example.org/order", "2026-12-01"]],
     "f": [{"n": 0, "o": 1, "ru": [0, 1]}, {"n": 2, "o": 1, "x": 1, "ru": [0]}, {"o": 1}, {}]}
assert W.rules_again(A, rows[:1] + [{**row("F"), "kind": "land"}]) == 1
assert [[A["ru"][i][0] for i in p.get("ru", [])] for p in A["f"]] == [["A", "F", "Closed by order"], [], [], []], A
B = json.loads(json.dumps(A)); W.rules_again(B, rows[:1] + [{**row("F"), "kind": "land"}]); assert A == B
assert "accesswords.rules_again(L)" in open(f"{ROOT}/scripts/tiles.py").read() and "accesswords.of_land(" in open(f"{ROOT}/scripts/11c_land.py").read()

# ---- the card's line ----
if not shutil.which("osascript"):
    print("   skipped the page's words (no JavaScript here)")
else:
    js = "var window = {}; " + open(f"{ROOT}/scripts/map_places.js").read() + """
      const D = {lbl: {permits: [["A permit is needed", "Fernland Forestry, its page", "https://example.org/p", "2026-12-30"], ["An <entrance> pass.", "Fernland Parks", "https://example.org/q", ""]]}};
      JSON.stringify([{}, {pm: "0"}, {pm: "0,1"}, {pm: "7"}, {pm: 0}].map(p => window.placeSay.permits(p, D)).concat(window.placeSay.permits({pm: "0"}, {})))"""
    r = subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    a = json.loads(r.stdout)
    assert a[0] == a[3] == a[5] == "" and a[1] == a[4], "without a row nothing is said"
    assert "Permit or pass" in a[1] and "A permit is needed. <a href=\"https://example.org/p\"" in a[1] and "Fernland Forestry, read Dec 30, 2026 ↗" in a[1], a[1]
    long = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", js.split("const D")[0] + "JSON.stringify(" + json.dumps([[r["words"], r["src"], r["url"], r["read"]] for r in per]) + ".map(r => window.placeSay.permits({pm: 0}, {lbl: {permits: [r]}})))"], capture_output=True, text=True, check=True).stdout)
    vis = [re.sub(r"<[^>]+>", "", re.sub(r"<details>.*?</details>", "", x)) for x in long]
    assert all(len(v) < 230 for v in vis) and "<summary>Exceptions</summary>Children under 16" in "".join(long), "a phone's card has little room: " + max(vis, key=len)
    va = next(r for r in per if r["state"] == "VA")
    nm = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", js.split("const D")[0] + "JSON.stringify(['Jackson River', 'Fern Run', null].map(n => window.placeSay.permits({pm: 0, n}, {lbl: {permits: [" + json.dumps([va["words"], va["src"], va["url"], va["read"]]) + "]}}).includes('<details open>')))"], capture_output=True, text=True, check=True).stdout)
    assert nm == [True, False, False], "a river the agency exempts in part says so at once"
    assert "An &lt;entrance&gt; pass. <a" in a[2] and a[2].count("<div>") == 2 and "Fernland Parks ↗" in a[2], a[2]
assert 'placeSay.permits(p, O.D)' in open(f"{ROOT}/scripts/map_shell.js").read()
print(f"test_permits: ok ({len(per)} rows)")
