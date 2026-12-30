"""An agency's records that go missing between two builds are noticed (audit/scripts/source_counts.py): none left, or over 10 % and over 5 fewer, unless
a line with a reason and a day explains it, down to the count it names. No network."""
import csv, json, os, shutil, sys, tempfile
TMP = tempfile.TemporaryDirectory()
D = TMP.name
os.environ.update(SITE_DIR=D, AUDIT_TABLES=D, TABLES_DIR=D, SITE_NAME="test", AUDIT_BUILD_ROOT=D)
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, f"{ROOT}/audit/scripts")
import source_counts as C

# names: a kept copy's day is no other source, several sources of one place count each, mappers and sightings aren't official
assert C.named("Cherokee NF (USFS) (as of Dec 17)") == ["Cherokee NF (USFS)"] and C.named("OSM, USFS, NPS", ", ") == ["USFS", "NPS"] and C.named("FLTFI (FHWA)") == ["FLTFI (FHWA)"]
assert C.named(None) == C.named(float("nan")) == C.named("iNaturalist") == C.named("OSM") == []

OLD = {("t", "TN", "TWRA"): 40, ("t", "NC", "NCWRC"): 40, ("t", "NC", "NPS"): 5, ("t", "TN", "NPS"): 100, ("t", "TN", "TVA"): 3, ("u", "", "X"): 2}
new = lambda **k: {("t", "TN", "TWRA"): 40, ("t", "NC", "NCWRC"): 40, ("t", "NC", "NPS"): 5, ("t", "TN", "NPS"): 100, ("t", "TN", "TVA"): 3, ("u", "", "X"): 2} | {tuple(a.split("|")): v for a, v in k.items()}
got = lambda n, rows=(), skip=(): [(s, st, what.split(":")[0]) for _, st, s, _, _, what in C.compare("m", OLD, n, rows, skip)]
assert got(new()) == [] and got(new(**{"t|TN|TWRA": 90})) == []
assert got(new(**{"t|TN|TVA": 0})) == [("TVA", "TN", "LOST")] and got(new(**{"t|TN|TVA": 1})) == []                   # few: only none at all
assert got(new(**{"t|NC|NCWRC": 33})) == [("NCWRC", "NC", "FEWER")] and got(new(**{"t|NC|NCWRC": 35, "t|TN|NPS": 91})) == []
assert got(new(**{"t|NC|NPS": 0, "t|TN|NPS": 200})) == [("NPS", "NC", "LOST")]                                       # one state's, though the other gained
assert got(new(**{"u||X": 0}), skip=["u"]) == []
# a builder's own counts know no states: all of them together
assert got({("t", "", "TWRA"): 40, ("t", "", "NCWRC"): 40, ("t", "", "NPS"): 60, ("t", "", "TVA"): 3, ("u", "", "X"): 2}) == [("NPS", "", "FEWER")]
# explained: down to the least it names, for its own map, layer, state and source
line = dict(map="m", layer="t", state="*", source="NCWRC", least="10", why="the commission shut its old list down", date="2026-12-30")
low = new(**{"t|NC|NCWRC": 12})
assert got(low, [line]) == [("NCWRC", "NC", "explained")] and got(new(**{"t|NC|NCWRC": 9}), [line]) == [("NCWRC", "NC", "FEWER")]
for k, v in dict(map="other", layer="u", state="TN", source="NPS").items():
    assert got(low, [{**line, k: v}]) == [("NCWRC", "NC", "FEWER")], k
# a line without a reason, a day or a number counts for nothing; every line of ours has them
with open(f"{D}/known.csv", "w", newline="") as f:
    w = csv.DictWriter(f, list(line))
    w.writeheader()
    w.writerows([line, {**line, "why": ""}, {**line, "why": "known"}, {**line, "date": ""}, {**line, "least": ""}])
assert C.known(f"{D}/known.csv") == [line]
with open(C.KNOWN) as f:
    assert len(C.known()) == len(list(csv.DictReader(f)))

# a whole map, saved as the live one, then built again without one agency's sites
def built(sites, stock=("PFBC",) * 8):
    os.makedirs(f"{D}/se_pa/context", exist_ok=True)
    lay = lambda *f: {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": p, "geometry": g} for p, g in f]}
    pt, ln = {"type": "Point", "coordinates": [-75.5, 40]}, {"type": "LineString", "coordinates": [[-75.5, 40], [-75.5, 40.1]]}
    with open(f"{D}/se_pa/map3d_data.js", "w") as f:
        f.write("window.X=" + json.dumps(dict(streams=lay(), parking=lay(*[({"src": s}, pt) for s in sites]), trails=lay(({"of": "PGC"}, ln), ({}, ln)))) + ";")
    with open(f"{D}/se_pa/map3d_layers.js", "w") as f:
        f.write("window.Y=" + json.dumps(dict(falls=lay(({"src": "OpenStreetMap · USGS GNIS"}, pt)), closures=lay(({"source": "PennDOT 511"}, pt)))) + ";")
    open(f"{D}/se_pa/stream_reaches_ranked.csv", "w").write("x\n")
    with open(f"{D}/se_pa/context/stock_events.csv", "w") as f:
        f.write("state,source\n" + "".join(f"PA,{s}\n" for s in stock))


C.LIVE, C.KNOWN = f"{D}/live.csv", f"{D}/none.csv"
built(["PFBC, OSM", "PFBC", "DCNR", "OSM"])
assert C.main(["--save", "se_pa"]) == 0
have = C.live("se_pa")
assert {(l, s): v for (l, _, s), v in have.items()} == {("access sites", "PFBC"): 2, ("access sites", "DCNR"): 1, ("trail miles", "PGC"): 7, ("waterfalls", "USGS GNIS"): 1, ("closures drawn", "PennDOT 511"): 1, ("stock_events", "PFBC"): 8}, have
assert C.main(["se_pa"]) == 0
built(["PFBC", "PFBC", "OSM"])
assert C.main(["se_pa"]) == 1 and "DCNR,1,0,LOST" in open(f"{D}/source_counts.csv").read()
built(["PFBC", "PFBC", "DCNR"], ())
assert C.main(["se_pa"]) == 1                              # the table is there and empty
built(["PFBC", "PFBC", "DCNR"])
os.remove(f"{D}/se_pa/context/stock_events.csv")
assert C.main(["se_pa"]) == 1                              # a table the live build has, and this one hasn't
# a builder's counts: its own tables only
with open(f"{D}/se_pa.csv", "w") as f:
    f.write("map,layer,source,rows\nse_pa,stock_events,PFBC,8\nse_pa,access_roads,OSM,9\n")
assert C.main(["--counts", D, "se_pa"]) == 0
print("ok")
