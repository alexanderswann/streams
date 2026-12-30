"""inventory_claims.py: a row of the data inventory that says what our own files contradict is found, and put right.

Rows made up for each kind, on two made-up maps: `east` in Virginia and `west` in California. Asks no server.
    .venv/bin/python tests/test_inventory_claims.py
"""
import csv, glob, os, re, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/audit/scripts")
import coverage_matrix as cm
import inventory_claims as ic
from shapely.geometry import box

OUT = {"east": box(-80, 37, -78, 39), "west": box(-120, 37, -118, 39)}
COLS = ["id", "state", "county", "agency", "kind", "group", "product", "url", "format", "holds", "covers", "automatable", "read_by_pipeline", "status",
        "evidence", "gap_size", "maps", "effort", "owner", "checked"]
S = "https://gis.example.gov/arcgis/rest/services"
cm.new_areas = lambda: None
cm.cell_index = lambda areas: (dict(OUT), [dict(map=a, state=st, county="", kind=k, km2=1.0, edge=False)
                                           for a, st in (("east", "VA"), ("west", "CA")) for k in cm.KINDS])
cm.state_names = lambda: [("VA", "Virginia"), ("CA", "California"), ("NV", "Nevada")]
STORED = "read and stored by store.py: features east 5; read 2026-12-25"


def row(n, state="VA", status="read", rd=None, **k):
    """Row number n of the list."""
    r = dict.fromkeys(COLS, "")
    r.update(id=f"{state}-{n:08x}", state=state, kind="flow", product=f"Gauges number {n}", status=status, read_by_pipeline=rd or ("yes" if status == "read" else "no"))
    r.update(k)
    return r


def world(d, rows, places=None, scripts=None):
    """An inventory of these rows, with these lines of places.csv ({id: (on, none, whole)}) and these steps."""
    for old in glob.glob(f"{d}/scripts/*"):
        os.remove(old)
    os.makedirs(f"{d}/scripts", exist_ok=True)
    for n, t in (scripts or {"troutdata.py": "X = 1\n"}).items():
        with open(f"{d}/scripts/{n}", "w") as f:
            f.write(t)
    with open(f"{d}/inv.csv", "w", newline="") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(rows)
    pl = {i: dict(id=i, on=on, none=none, unknown="", by="store.py", day="2026-12-25", whole=whole) for i, (on, none, whole) in (places or {}).items()}
    return ic.Inventory(f"{d}/inv.csv", pl, ic.Code(f"{d}/scripts", f"{d}/data"), list(OUT))


def found(inv, kind):
    return [i[3:].lstrip("0") for i, _why, _new in ic.run(inv, [kind])[kind]]


def fixed(inv):
    """The rows after --fix, which leaves nothing to find."""
    for _ in range(3):
        ic.run(inv, fix=True)
    left = {k: v for k, v in ic.run(inv).items() if v}
    assert not left, left
    return {int(i[3:], 16): r for i, r in inv.by.items()}


def test_state(d):
    inv = world(d, [row(1, "VI", "catalogued", agency="Virginia DEQ", evidence="no map covers VI flow yet; read when one does"), row(2, "VI", "open", agency="Virginia DCR"),
                    row(3, "NV", "catalogued", agency="Nevada DWR", evidence="no map covers NV flow yet")])
    assert found(inv, "state") == ["1", "2"]
    r = fixed(inv)
    assert r[1]["state"] == "VA" and r[1]["status"] == "open" and r[3]["state"] == "NV" and r[3]["status"] == "catalogued"
    assert "was catalogued" in r[1]["checked"]


def test_nothing_on_a_map(d):
    far, near = ("dataset extent lon -100 to -99, lat 30 to 31", "dataset extent lon -79.5 to -79, lat 38 to 38.5")
    inv = world(d, [row(1, status="superseded", evidence=f"outside every map box: {far}"), row(2, status="superseded", evidence=f"an older edition: {near}; 2 of 2 layers"),
                    row(3, evidence="read and stored by store.py: features east 0"), row(4, evidence="read and stored by store.py: features east 5"), row(5, status="open")],
                {ic_id(3): ("", "east", "yes"), ic_id(4): ("east 5", "", "yes")})
    assert found(inv, "outside") == ["1"] and found(inv, "nothing") == ["3"]
    r = fixed(inv)
    assert [r[i]["status"] for i in (1, 2, 3, 4, 5)] == ["catalogued", "superseded", "catalogued", "read", "open"]
    # the gate takes a covered row as settled by "catalogued" only while that proof stands
    assert cm.nothing_there(r[3], {"east"}, inv.places, list(OUT), OUT) and not cm.nothing_there(r[3], {"east", "new"}, inv.places, list(OUT), OUT)


def ic_id(n, state="VA"):
    return f"{state}-{n:08x}"


def test_false_zero(d):
    inv = world(d, [row(1, evidence="read and stored by store.py: features east 0; read 2026-12-25"),
                    row(2, evidence="read and stored by 11g_stored.py (key va_2): features east 0; read 2026-12-25; the same address")], {ic_id(1): ("east 72", "", "yes")})
    r = fixed(inv)
    assert "features east 72" in r[1]["evidence"] and r[1]["maps"] == "east"
    assert r[2]["status"] == "open" and r[2]["evidence"].startswith("NOT READ") and "0 on" not in r[2]["maps"], r[2]


def test_pointers(d):
    """A row named by its place in the list (from 0) is named by its id; a copy of a copy names the row that is kept."""
    u, fill = f"{S}/Flow/FeatureServer/0", [row(n, "NV", "catalogued") for n in range(10)]
    inv = world(d, fill + [row(10, status="needs_user", url="https://example.gov/a.zip", evidence="asked for"), row(11, status="duplicate", evidence="same source as row 10 (3 of 3 fields)"),
                           row(12, status="duplicate", evidence=f"same as row {ic_id(11)}, 3 of 3 fields"),
                           row(13, status="duplicate", url=u, evidence="same address as row 14"), row(14, status="duplicate", url=u, evidence="same address as row 13"),
                           row(15, status="superseded", evidence=f"identical URL as row {ic_id(10)} (1 of 1 address)"),
                           row(16, status="duplicate", evidence=f"identical address as {ic_id(10)}, 1 of 1; note: {ic_id(10)} is itself marked duplicate/superseded and no kept row has this address")])
    assert (found(inv, "nobody"), found(inv, "superseded")) == (["d", "e"], ["f"])
    r = fixed(inv)
    assert ic_id(10) in r[11]["evidence"] and "row 10" not in r[11]["evidence"]
    assert r[12]["evidence"].startswith(f"kept as {ic_id(10)}")
    assert sorted(r[i]["status"] for i in (13, 14)) == ["duplicate", "open"]
    assert r[15]["status"] == "duplicate" and "no kept row" not in r[16]["evidence"]


def test_twins(d):
    u = f"{S}/Flow/FeatureServer/0"
    r = fixed(world(d, [row(1, url=u, product="Stream gauges"), row(2, url=u + "?f=json", product="Stream gauges of the state, daily"), row(3, url=f"{S}/Flow/FeatureServer/1", product="Stream gauges")]))
    assert [r[i]["status"] for i in (1, 2, 3)] == ["duplicate", "read", "read"] and ic_id(2) in r[1]["evidence"]


def test_who_must_fetch_it(d):
    ask = "Open it in a browser and save in /Users/mac/fishing-inbox/user-fetched/VA/x/. Adds: gauges"
    inv = world(d, [row(1, status="needs_user", url="https://a.gov/x", evidence=f"https://a.gov/x : not readable (network down: 5 requests in a row). {ask}"),
                    row(2, status="needs_user", rd="in-progress", url="https://www.fish.org/", evidence=f"https://www.fish.org/ : answers 403, not gone around. {ask}"),
                    row(3, status="needs_user", url="https://b.gov/x", evidence=f"https://b.gov/x : a free account. {ask}"),
                    row(4, status="open", url="https://doi.org/10.5066/P9XXXX")], scripts={"gbiffish.py": 'API = "https://api.fish.org/v1"\n'})
    r = fixed(inv)
    assert [r[i]["status"] for i in (1, 2, 3, 4)] == ["open", "read", "needs_user", "needs_user"]
    assert "gbiffish.py" in r[2]["evidence"] and cm.INBOX in r[4]["evidence"]


def test_kept_is_not_used(d):
    """The user, 2026-12-28: a source is done when a score, a card or a check uses it."""
    code = f'''"""Reads {S}/InDoc/FeatureServer/0."""
BASE = "{S}"
# {S}/InComment/FeatureServer/0
def get(kind):
    for s in ("One", "Two"):
        fetch(f"{{BASE}}/{{s}}/FeatureServer/3")
    fetch(BASE + "/" + ("Now" if kind else "Then") + "/MapServer/0")
    return f"Rules_{{kind}}_2026"
'''
    names = {1: "InDoc/FeatureServer/0", 2: "InComment/FeatureServer/0", 3: "Two/FeatureServer/3", 4: "Two/FeatureServer/4", 5: "Then/FeatureServer/0", 6: "Rules_Streams_2026/FeatureServer/0", 7: "One/FeatureServer"}
    inv = world(d, [row(i, url=f"{S}/{n}", evidence=STORED + "; no map draws it") for i, n in names.items()], {ic_id(i): ("east 5", "", "yes") for i in names}, {"troutdata.py": code})
    r = fixed(inv)
    assert {i: r[i]["read_by_pipeline"] for i in names} == {1: "in-progress", 2: "in-progress", 3: "yes", 4: "in-progress", 5: "yes", 6: "yes", 7: "yes"}
    assert cm.row_state(r[1]) == "stored" and cm.row_state(r[3]) == "read" and "no map draws" not in r[3]["evidence"]


def test_a_check_is_a_use(d):
    """A row held against ours by a check is used by it, where the check itself names the row."""
    os.makedirs(f"{d}/audit/scripts", exist_ok=True)
    with open(f"{d}/audit/scripts/lows.py", "w") as f:
        f.write(f'"""Low flows (inventory row {ic_id(1)}) against ours."""')
    said = "read and stored by 11g_stored.py (key x): features east 5; used by the check audit/scripts/lows.py: x8 too low"
    r = fixed(world(d, [row(i, url=f"{S}/Low{i}/FeatureServer/0", evidence=said, read_by_pipeline="yes") for i in (1, 2)], {ic_id(i): ("east 5", "", "yes") for i in (1, 2)}, {}))
    assert {i: r[i]["read_by_pipeline"] for i in (1, 2)} == {1: "yes", 2: "in-progress"}, r


def test_not_found_is_not_unpublished(d):
    r = fixed(world(d, [row(1, status="none published", product="none found: two portals searched for gauges")]))
    assert r[1]["status"] == cm.NONE and cm.row_state(r[1]) == "reasoned" and r[1]["maps"].startswith("none (a search")


def test_maps(d):
    inv = world(d, [row(1, evidence=STORED), row(2, "CA", maps="west", evidence="read by a step"), row(3, status="open", maps="east"), row(4, status="open", holds="60 gauges (12 in east)"),
                    row(5, status="duplicate", evidence=f"same source as {ic_id(1)}, 1 of 1"), row(6, "NV", "catalogued", evidence="no map covers NV"), row(7, status="open")],
                {ic_id(1): ("east 5", "", "yes"), ic_id(2, "CA"): ("", "west", "yes"), ic_id(3): ("", "", "")})
    r = fixed(inv)
    assert r[1]["maps"] == "east" and r[2]["maps"].startswith("none") and r[4]["maps"] == "east" and r[5]["maps"] == f"east (as {ic_id(1)})"
    assert r[6]["maps"] == "none (no map in the state)" and r[7]["maps"].startswith("not counted (its state or area reaches east")


def test_keepers():
    """What the readers of ic.KEEPERS write is opened by no step that scores, draws or checks. The day one opens it, its
    sources are used: the reader comes off that list, and its rows are read again."""
    for p in sorted(glob.glob(f"{ROOT}/scripts/*.py")):
        b = os.path.basename(p)
        if b[:-3] not in ic.KEEPERS and b not in ic.NOT_USE:
            t = ic.code_only(p)
            for k, rx in ic.KEEPERS.items():
                m = re.search(rx, t)
                assert not m, f"{b} opens what {k}.py keeps ({m and m[0]})"
    for k in ic.KEEPERS:
        assert os.path.exists(f"{ROOT}/scripts/{k}.py"), k


def test_step():
    """The checks before a publish run it."""
    with open(f"{ROOT}/audit/scripts/run_all.sh") as f:
        assert re.search(r"(?m)^\$PY audit/scripts/inventory_claims\.py", f.read())


if __name__ == "__main__":
    for n, t in list(globals().items()):
        if n.startswith("test_"):
            if t.__code__.co_argcount:
                with tempfile.TemporaryDirectory() as d:
                    t(d)
            else:
                t()
            print("ok", n)
