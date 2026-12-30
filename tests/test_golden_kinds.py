"""The golden places' newer kinds (audit/scripts/golden_kinds.py, closed_fishing.py): each holds on a map that says it and breaks on one that doesn't;
a row whose source is due to be asked again, and a creek closed to fishing that isn't shown yet, are no failures. A made-up map, no network."""
import atexit, datetime, json, os, re, shutil, sys, tempfile
D = tempfile.mkdtemp()
atexit.register(shutil.rmtree, D, True)
os.environ.update(SITE_DIR=D, AUDIT_TABLES=f"{D}/tables", TABLES_DIR=D, SITE_NAME="test")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{HERE}/../audit/scripts")
import closed_fishing as F, drawnmap, golden_check as G, golden_kinds as K

LA, LO = 40.0, -75.0
pt = lambda dx=0: {"type": "Point", "coordinates": [LO + dx, LA]}
ln = lambda dx=0: {"type": "LineString", "coordinates": [[LO + dx, LA - .001], [LO + dx, LA + .001]]}
layer = lambda *f: {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": p, "geometry": g} for p, g in f]}


def enc(ring):
    out, a0, o0 = [], 0, 0
    for lo, la in ring:
        a1, o1 = round(la * 1e5), round(lo * 1e5)
        for v in (a1 - a0, o1 - o0):
            v = ~(v << 1) if v < 0 else v << 1
            while v >= 0x20:
                out.append(chr((0x20 | (v & 0x1F)) + 63)); v >>= 5
            out.append(chr(v + 63))
        a0, o0 = a1, o1
    return "".join(out)


BOX = [[enc([(LO - .1, LA - .1), (LO + .1, LA - .1), (LO + .1, LA + .1), (LO - .1, LA + .1)])]]


def made(creek={}, site={}, road={}, shut=None, trail={}, fall={}, land={}, page="", lbl={}, start=(), parcels=()):
    d = f"{D}/se_pa"
    os.makedirs(d, exist_ok=True)
    data = dict(streams=layer(({"n": "Bull Run", "fs": 60, **creek}, ln())), streams_lake=layer(), parking=layer(({"n": "Mossy Creek", **site}, pt())), roads=layer(({"n": "Forest Road 10", "c": "bike", **road}, ln())),
                trails=layer(({"n": "Horse-Shoe Trail", **trail}, ln()), ({"n": "Another", "b": "yes"}, ln())), lbl=lbl)
    lay = dict(falls=layer(({"name": "Laurel Falls", "ic": "fall", **fall}, pt())), closures=layer(*([(shut, pt())] if shut else [])), trailheads=layer(*[({"tip": "P"}, pt(x)) for x in start]), lakes=layer())
    for n, x in (("map3d_data", data), ("map3d_layers", lay)):
        with open(f"{d}/{n}.js", "w") as f:
            f.write(f"window.MAP3D{'_LAYERS' if n.endswith('layers') else ''}=" + json.dumps(x) + ";")
    with open(f"{d}/land_data.js", "w") as f:
        f.write("window.LAND=" + json.dumps(dict(f=[{"a": "OA", "c": 0, "n": 0, "r": BOX, **land}], s=["Beale Air Force Base"], g=[["No Public Access", 0, 0]], o=[], y=[], ru=[["The tribe's permit is needed", "", "", ""]])) + ";")
    with open(f"{d}/parcels_data.js", "w") as f:
        f.write("window.PARCELS=" + json.dumps(dict(f=[[BOX, 0, 0, -1, 0, 0, *x] for x in parcels])) + ";")
    open(f"{d}/stream_map.html", "w").write(page)
    open(f"{d}/stream_reaches_ranked.csv", "w").write("x\n")
    return drawnmap.Map("se_pa")


row = lambda check, value="", name="", near="": dict(id="t", area="se_pa", lat=str(LA), lon=str(LO), name=name, near_m=near, check=check, value=value, ask_by="", must="")
holds = lambda check, m, value="", **k: K.KINDS[check](m, row(check, value, **k))[1]

# nobody may go in: said, and no directions
R = {"shut": [{"t": "Portland's drinking water: no entry", "s": "", "u": ""}]}
assert holds("closed_card", made({"shut": 0}, lbl=R), "drinking water", name="Bull Run")
assert not holds("closed_card", made({"shut": 0, "th": [LA, LO]}, lbl=R), "drinking water", name="Bull Run") and not holds("closed_card", made(), "drinking water", name="Bull Run")
# land: a flag, the military, a tribe, a code
for land, opened in (({}, True), ({"a": "UK"}, False), ({"g": [0]}, False), ({"x": 1}, False), ({"a": "RA"}, True), ({"a": "RA", "c": 1}, False), ({"a": "XA"}, False)):
    m = made(land=land)
    assert holds("land_lacks", m, "open to the public|open on foot") is not opened, (land, K.KINDS["land_lacks"](m, row("land_lacks", "x")))
    assert drawnmap.reads_open(m.land, m.land["f"][0]) is opened, land
assert holds("land_has", made(land={"ru": [0], "c": 2, "a": "T"}), "permit") and not holds("land_has", made(), "permit")
# an access site's rule, or its own line
P = {"place_rules": [{"t": "Closed until further notice: flooding", "k": "in"}]}
assert holds("site_has", made(site={"ru": 0}, lbl=P), r"\bclosed\b", name="Mossy") and holds("site_has", made(site={"pm": "A permit is needed"}), "permit") and not holds("site_has", made(), "permit")
# a road's class; a closure in force, over, or of another road
assert holds("road_is", made(road={"c": "closed"}), "^closed$", name="^Forest Road 10$") and not holds("road_is", made(), "^closed$", name="10")
C = dict(road="I40", severity="full closure", source="NBI", end="indefinite")
assert holds("road_shut", made(shut=C), name="I-?40") and not holds("road_not_shut", made(shut=C), name="I-?40") and holds("road_not_shut", made(shut=C), name="I-?81")
assert holds("road_not_shut", made(shut={**C, "end": "2020-01-01"}), name="I-?40") and holds("road_not_shut", made(shut={**C, "severity": "lane closure"}), name="I-?40") and not holds("road_shut", made())
W = r"all (north|south|east|west)?(bound)? ?lanes are closed.*detour"
assert holds("road_not_shut", made(shut={**C, "reason": "All west lanes are closed. Follow posted detour."}), W, name="I-?40")
assert not holds("road_not_shut", made(shut={**C, "reason": "The south right shoulder is closed."}), W, name="I-?40") and not holds("road_not_shut", made(shut=C), W, name="I-?40")
assert not K.in_force({**C, "start": "2030-01-01"}, "2026-12-30") and K.in_force({**C, "end": "2026-12-30 17:00"}, "2026-12-30")
# no way in from a place
assert holds("no_start", made(start=[.01]), f"{LA} {LO}", near="60") and not holds("no_start", made(start=[.0001]), f"{LA} {LO}; 41 -75", near="60")
# trails: the one named, not its neighbour
assert holds("trail_lacks", made(trail={"b": "no"}), "b=^(yes|likely)$", name="Horse-?Shoe") and not holds("trail_lacks", made(trail={"b": "yes"}), "b=^(yes|likely)$", name="Horse-?Shoe")
assert holds("trail_has", made(trail={"b": "no", "bw": "not on its list"}), "bw=list", name="Horse") and not holds("trail_has", made(), "bw=list")
# waterfalls: the kind of rule, the icon, the way in
Q = {"fall_rules": [{"k": "in", "t": "private"}, {"k": "swim", "t": "no swimming"}]}
assert holds("fall_warned", made(fall={"ru": 0}, lbl=Q), "in", name="Laurel") and holds("fall_warned", made(fall={"ru": 1, "th": 3}, lbl=Q), "in|swim")
for bad in ({"ru": 1}, {"ru": 0, "th": 3}, {"ru": 0, "ic": "swim"}, {"ru": 0, "ic": "likely"}, {}):
    assert not holds("fall_warned", made(fall=bad, lbl=Q), "in"), bad
assert holds("fall_warned", made(fall={"shut": 0}, lbl={"shut": R["shut"]}), "in")
# parcels titled publicly owned (1 a town, 2 the military, 3 a tribe); the page's own text
assert holds("public_parcels", made(parcels=[(1,), (), (3,)]), "2") and not holds("public_parcels", made(parcels=[(), ()]), "1")
assert holds("page_lacks", made(page="nearest 3 mi"), "found in") and not holds("page_lacks", made(page="found in 9"), "found in")
# a place that isn't on the map is not found, never held
for c in K.KINDS:
    if c not in ("road_shut", "road_not_shut", "no_start", "public_parcels", "page_lacks"):
        got, ok, _ = K.KINDS[c](made(), {**row(c, "x=y"), "lat": "10", "lon": "10"})
        assert got is None and not ok, c

# closed to fishing: tracked until the switch is on; said once the card says it
assert not holds("no_fishing", made(), name="Bull") and holds("no_fishing", made({"flags": "Closed to all fishing all year (7.50)"}), name="Bull")
assert F.says(made(lbl={"orders": [{"t": "The river is closed to fishing"}]}), {"oc": "0"}) and not F.says(made(), {"flags": "closed to vehicles; fishing pier"})
D0 = datetime.date(2026, 12, 30)
F.FAILS = False
assert G.status(row("no_fishing"), False, "not said yet", D0) == "tracked" and G.status(row("no_fishing"), True, "closed to fishing", D0) == "holds"
F.FAILS = True
assert G.status(row("no_fishing"), False, "not said yet", D0) == "broken"
F.FAILS = False
# asked again by a day: until then it holds or is broken, after it it is due, whatever the map shows
late = {**row("road_shut"), "ask_by": "2026-12-29"}
assert G.status(late, True, "x", D0) == G.status(late, False, "x", D0) == "due" and G.status({**late, "ask_by": "2026-12-30"}, False, "x", D0) == "broken" and G.status({**late, "ask_by": ""}, False, None, D0) == "not found"
# run_all.sh leaves the same statuses out of what the publish gate refuses
want = re.search(r'not in \(([^)]*)\)\],   # \(golden_check.FINE\)', open(f"{HERE}/../audit/scripts/run_all.sh").read())
assert want and tuple(re.findall(r'"(\w+)"', want[1])) == G.FINE
# the file's own rows: every kind is known, every one that must be asked again says where, no two of one name
rows = G.read_rows([])
OLD = set(re.findall(r'chk == "(\w+)"', open(G.__file__).read())) | {"text_has", "text_lacks", "fish_min", "cfs_min", "name_is", "drainage_is", "area_sqmi"}
assert len({r["id"] for r in rows}) == len(rows) and not [r["id"] for r in rows if r["check"] not in OLD and r["check"] not in K.KINDS]
assert all(datetime.date.fromisoformat(r["ask_by"]) and r["ask_at"].startswith("https://") for r in rows if r["ask_by"]) and all(r["must"] for r in rows)

# a water by its agency's line, by its area, by its name round a point
with open(f"{D}/list.geojson", "w") as f:
    json.dump({"features": [{"properties": dict(map="se_pa", rule=str(i), water="w", closed="closed", url="u", read="2026-12-30", **k), "geometry": g} for i, (k, g) in enumerate((
        ({}, ln(.0002)), ({}, ln(.003)), ({}, {"type": "Polygon", "coordinates": [[[LO - .01, LA - .01], [LO + .01, LA - .01], [LO, LA + .01], [LO - .01, LA - .01]]]}),
        ({"name": "^Bull Run", "within_m": 3000}, pt(.01)), ({"name": "^Other", "within_m": 3000}, pt(.01))))]}, f)
m = made()
assert [len(F.reaches(m, p, g)) for p, g in F.waters("se_pa", f"{D}/list.geojson")] == [1, 0, 1, 1, 0]
print("ok")
