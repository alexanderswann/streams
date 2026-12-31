"""Surveys taken out of documents (data/fish_surveys_documents.csv): the table's own checks, and what each kind of row
becomes (troutdata._documents): a survey that found trout, one of every fish that found none, stocked fish, a single
species not found, a species' DNA, salmon, and a site no description fixes."""
import os, sys
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import geopandas as gpd, pandas as pd
import fishdocs, troutdata as T, troutspecies

t = fishdocs.read()                 # the table in the repository
assert len(t) and not fishdocs.problems(pd.read_csv(fishdocs.TABLE, dtype=str, keep_default_na=False))
assert (t.lat.isna() == t.lon.isna()).all() and t.link.str.startswith("https://").all()

at = gpd.GeoSeries([T._area_u.representative_point()], crs=T.CRS).to_crs(4326).iloc[0]
base = dict.fromkeys(fishdocs.COLS, "") | dict(source_id="CA-1", water="Trout Creek", state="CA", county="Ventura", lat=f"{at.y:.5f}",
    lon=f"{at.x:.5f}", year="2019", species="rainbow trout", found="yes", method="electrofishing", surveyor="CDFW", title="A report",
    link="https://example.org/a", how_placed="the bridge")
def table(*rows):
    return pd.DataFrame([base | r for r in rows]).astype(str)
def north(k):       # another site, k km up
    return f"{at.y + k / 111:.5f}"
nowhere = dict(lat="", lon="", how_placed="", landmarks="the old camp")

for bad, word in ((dict(found="maybe"), "yes nor no"), (dict(year="19x"), "no number"), (dict(link="http://example.org"), "https"),
                  (dict(how_placed=""), "how_placed"), (dict(lat=""), "alone"), (dict(nowhere, landmarks=""), "landmarks"),
                  (dict(species="any trout"), "found none"), (dict(species="brook trout, brown trout"), "one species"),
                  (dict(wild_or_stocked="both"), "wild"), (dict(found="no", count="3"), "count beside"), (dict(surveyor=""), "surveyor"),
                  (dict(state="California"), "two letters"), (dict(lat="12.0"), "outside")):
    why = fishdocs.problems(table({}, dict(water="Other Creek", source_id="CA-2") | bad))
    assert len(why) >= 1 and all(w.startswith("row 3") for w in why) and any(word in w for w in why), (bad, why)
assert "twice" in fishdocs.problems(table({}, {}))[0] and not fishdocs.problems(table({}))

rows = table(
    dict(year="2008", count="9"), dict(year="2019", count="40"), dict(year="2019", species="brown trout", fish_per_mile="1200"),
    dict(year="2019", species="arroyo chub"), dict(year="2008", species="brook trout", count="2"), dict(year="1985", count="7"),
    dict(lat=north(2), species="any fish", found="no", year="2018"), dict(lat=north(2), species="any trout", found="no", year="2003"),
    dict(lat=north(3), species="brook trout", found="no", year="2017"),
    dict(lat=north(4), species="rainbow trout", method="DNA", year="2018"), dict(lat=north(4), species="brown trout", method="DNA", year="2018", found="no"),
    dict(lat=north(4), species="arroyo chub", method="DNA", year="2018", found="no"),
    dict(lat=north(5), species="brown trout", wild_or_stocked="stocked", year="2020", count="12", method=""),
    dict(lat=north(6), species="Chinook salmon", year="2011"),
    dict(lat=north(8), species="trout species", year="2021", count="", method="visual survey", surveyor="NPS"), dict(lat=north(8), species="signal crayfish", year="2021", count="", method="visual survey", surveyor="NPS"),       # trout seen, kind not told
    # a survey of every fish that found none, beside a row of the same survey that did find trout: no no-trout record
    dict(lat=north(7), species="any trout", found="no", year="2015"), dict(lat=north(7), year="2015"),
    dict(nowhere, water="Lost Creek", year="2001"), dict(nowhere, water="Lone Creek", year="2002"), dict(nowhere, water="Lone Creek", year="2002", species="brown trout"),
    dict(state="VT", water="Far Brook"), dict(lat=f"{at.y + 8:.4f}", water="Off Map Creek"))
def place(rows_, known, sites=None):
    assert set(zip(rows_.state, rows_.county, rows_.water)) == {("CA", "Ventura", "Lost Creek"), ("CA", "Ventura", "Lone Creek")} and "Far Brook" in set(known.water)
    ok = rows_.water.eq("Lone Creek")
    return (gpd.GeoDataFrame(rows_[ok].reset_index(drop=True), geometry=[T._area_u.representative_point()] * int(ok.sum()), crs=T.CRS),
            rows_[~ok].assign(why="no NHD water of that name in the map"))
real = fishdocs.read
def small():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        rows.to_csv(f"{d}/t.csv", index=False)
        return real(f"{d}/t.csv")
fishdocs.read, T._place_by_name = small, place
for x in (T._fish, T._sal_ev, T._dna):
    x.clear()
left = []
e = pd.concat(T._documents(left))
got = {(k, y, tr, w, l_) for k, y, tr, w, l_ in zip(e.kind, e.year, e.trout, e.wild_brook, e.label)}
want = {("NPS survey", 2021, True, False, "NPS visual survey 2021: trout species"),
        ("CDFW survey", 2019, True, False, "CDFW electrofishing 2019: rainbow trout (40), brown trout (1,200 a mile)"),
        ("CDFW survey", 2008, True, False, "CDFW electrofishing 2008: rainbow trout (9), brook trout (2)"),
        ("CDFW survey, none found", 2018, False, False, "CDFW electrofishing 2018: no fish found"),
        ("CDFW survey", 2015, True, False, "CDFW electrofishing 2015: rainbow trout"),
        (T.DOC_DNA, 2018, True, False, "DNA test for rainbow trout: found, 2018 (CDFW)"),
        ("stocking (fish in a CDFW survey)", 2020, True, False, "stocked trout caught in 2020: brown trout (12) (CDFW survey)")}
assert got == want, sorted(got ^ want, key=str)
assert not e.lake.any() and not T.DOC_DNA.endswith("survey")
s = pd.concat(T._sal_ev)
assert list(zip(s.kind, s.label)) == [("CDFW survey", "CDFW electrofishing 2011: Chinook salmon")]
d = pd.concat(T._dna)
assert sorted(zip(d.species, d.year, d.how)) == [("brook trout", 2017, "survey"), ("brown trout", 2018, "DNA test")], d
f = pd.concat(T._fish)
assert {(w, y, x) for w, y, x in zip(f.water, f.year, f.species)} >= {
    ("Trout Creek", 2008, "brook trout, rainbow trout"), ("Trout Creek", 2019, "arroyo chub, brown trout, rainbow trout"),
    ("Lone Creek", 2002, "brown trout, rainbow trout"), ("Trout Creek", 2011, "chinook salmon")}, f
assert not f.water.isin(["Lost Creek", "Far Brook", "Off Map Creek"]).any() and (f.year >= T.RECORDS_SINCE).all()
assert [(x, y, l_) for q in left for x, y, l_ in zip(q.water, q.source, q.landmarks)] == [("Lost Creek", "CA-1", "the old camp")]

# how good each method's evidence is: a multi-pass estimate, other electrofishing, one pass, a snorkel count, fish seen
R = fishdocs.rank
order = ["multi-pass electrofishing, estimate, all sizes; from fish per 100 m", "electrofishing and snorkeling, estimate, all sizes", "electrofishing",
         "snorkel count in one deep pool, all sizes; from fish per 100 m", "fish seen during a frog survey"]
assert [R(m) for m in order] == [0, 1, 2, 3, 5] and R("3 or 4 passes of electrofishing in 98 ft, estimate, all sizes") == 0
assert R("4-pass electrofishing, estimate, all sizes") == 0 and R("multi-pass electrofishing, fish caught") == 1 and R("single-pass electrofishing, at least") == 2
assert R("night snorkel estimate, all sizes") == 3 and R("creel (anglers' catch)") == 4 and R("") == 4 and R("camera count of the fish going up, 2007") == 5
# a method's words on the card: its name, and what its numbers count where that is not every trout
S = lambda m, sp=("rainbow trout", "brown trout"): fishdocs.says(m, sp)
assert S("multi-pass electrofishing, estimate, all sizes; from fish per 100 m") == ("multi-pass electrofishing", [])
assert S("multi-pass electrofishing, estimate of trout over 6 in only, brown and rainbow trout together (mean of two parts of the site by length: 204; 225)"
         ) == ("multi-pass electrofishing", ["trout over 6 in only", "brown and rainbow trout together"])
assert S("electrofishing, one pass: no trout; mine drainage") == ("electrofishing", ["one pass", "mine drainage"])
assert S("electrofishing in fall, estimate, adult trout only") == ("electrofishing in fall", ["adult trout only"])
assert S("electrofishing of 24,300 ft on five dates, 2002 and 2003, fish caught (34 of the rainbow trout over 6 in)"
         ) == ("electrofishing of 24,300 ft on five dates", ["2002 and 2003", "fish caught"])
# (the species filter reads the kinds a label names: a kind the survey did not find is not named)
assert S("snorkel count, all sizes (55 trout a mile over 6 in); from trout per 100 m; steelhead and rainbow trout not told apart") == ("snorkel count", [])
assert S("snorkel count, brown, rainbow and brook trout together") == ("snorkel count", []) and S("") == ("survey", [])
assert S("nets, traps and electrofishing, 3-7 June, all fish caught") == ("nets, traps and electrofishing", ["3-7 June"])
assert S("hook and line, backpack electrofishing") == ("hook and line, backpack electrofishing", []) and S("snorkel count, checked by electrofishing") == ("snorkel count", ["checked by electrofishing"])
assert S("backpack and barge electrofishing, one pass, all species") == ("backpack and barge electrofishing", ["one pass"])
assert fishdocs.rank("mark-recapture in January, all trout") == 1 and fishdocs.rank("snorkel estimate checked by electrofishing") == 1
assert S("three-pass depletion electrofishing, estimate for the site (464 m2): 3.0 per 100 m2; 13 young of the year, 2 older") == (
    "three-pass depletion electrofishing", ["estimate for the site", "13 young of the year", "2 older"])
assert S("multi-pass electrofishing of a fixed reach of about 330 ft, estimate: 12 older trout and 5 young of the year per 100 m2") == ("multi-pass electrofishing of a fixed reach of about 330 ft", [])
assert S("whole-community sample, July 15, 2021: fish counted, not an estimate; 4 kinds of fish, no trout") == ("whole-community sample", ["July 15, 2021: fish counted"])
assert S("the park's list of brook trout water: 0.43 miles, southern Appalachian strain; no count, the surveys behind it are not dated", ("brook trout",)) == (
    "list of brook trout water", ["0.43 miles", "southern Appalachian strain"])
assert S("three-pass electrofishing; a visit before the last of 4 that year, which found none")[1] == ["a visit before the last of 4 that year, which found none"]
for x_, want in (("U.S. Geological Survey, mark-recapture electrofishing each fall", "U.S. Geological Survey"), ("U.S. Fish and Wildlife Service, Northeast Fishery Center", None),
                 ("National Park Service study, hook and line and electrofishing, 1994", "National Park Service"), ("ODFW redd survey, 9-13 Sep and 7-11 Oct 2024", "ODFW"),
                 ("University of California, Davis (Agnew) for a project", "University of California, Davis for a project")):
    assert fishdocs.agency(x_) == (want or x_), fishdocs.agency(x_)
# ... and as the card writes it
for x_, want in (("California Dept. of Fish and Wildlife, Heritage and Wild Trout Program", "CDFW"), ("California Department of Fish and Game for the National Park Service", "CDFW for NPS"),
                 ("U.S. Fish and Wildlife Service, Northeast Fishery Center", "USFWS"), ("PG&E", "PG&E"), ("Friends of the Teton River, Idaho Fish and Game", "Friends of the Teton River, IDFG"),
                 ("Oregon Department of Fish and Wildlife with the U.S. Forest Service", "ODFW with USFS"), ("Virginia Tech for the Virginia Department of Game and Inland Fisheries", "Virginia Tech for Virginia DGIF")):
    assert fishdocs.short(x_) == want, fishdocs.short(x_)
import fishspecies        # (a map whose table held a fish with no name in it stopped the step: snail bullhead, taken for a snail)
assert fishspecies.name("snail bullhead") == "snail bullhead" and fishspecies.name("Snail Darter") == "snail darter" and fishspecies.name("river snail") is None
assert fishdocs.is_list("present, the State biologist says") and not fishdocs.is_list("present by survey") and fishdocs.rank("estimate for the stretch from site counts") == 1
assert fishdocs.is_list("the park's list of brook trout water: 1 mile") and not fishdocs.is_list("electrofishing of listed sites")
for x_, want in (("Bull Trout in Oregon (Goetz, 1997)", "Bull Trout in Oregon (1997)"), ("Changes (Moore, Ridley, Larson)", "Changes"), ("A list (Lennon and Parker, 1960)", "A list (1960)"),
                 ("Fin samples (Stephens 2007, Stephens and May 2010), USFWS", "Fin samples (2010), USFWS"), ("Trout (Sweka and others, 2017)", "Trout (2017)"),
                 *((k, k) for k in ("Draft (July 2003)", "Project (FERC 2088)", "Report (National Park Service, Northeast Region)", "USFWS (ESA 1985)", "Surveys (Pennsylvania and SRBC)", "Alcoa (Tapoco)"))):
    assert fishdocs.without_authors(x_) == want, (x_, fishdocs.without_authors(x_))
assert S("creel (anglers' catch, estimated from interviews)") == ("creel", [])

# two methods at one place in one year: the better evidence speaks, the others are named, with the trout only they found
pool, multi = "snorkel count in one deep pool, all sizes; from fish per 100 m", "multi-pass electrofishing, estimate, all sizes; from fish per 100 m"
over = "multi-pass electrofishing, estimate of trout over 6 in only, brown and rainbow trout together (mean of two parts of the site by length: 204; 225)"
rows = table(
    dict(year="2008", fish_per_mile="789", method=multi), dict(year="2008", species="brown trout", fish_per_mile="1851", method=multi),
    dict(year="2008", fish_per_mile="3299", method=pool), dict(year="2008", species="hardhead", fish_per_mile="20", method=pool),
    dict(year="2007", fish_per_mile="50", method=multi),
    dict(lat=north(2), year="2009", fish_per_mile="483", method=multi), dict(lat=north(2), year="2009", species="brook trout", fish_per_mile="64", method=pool),
    dict(lat=north(2), year="2009", method="seen from the bank, so low"),
    dict(lat=north(4), year="1996", species="trout species", count="42", fish_per_mile="215", method=over), dict(lat=north(4), year="1996", method=over),
    dict(lat=north(4), year="1996", species="brown trout", method=over),
    dict(lat=north(6), year="2010", method=pool), dict(lat=north(6), year="2010", method=multi, surveyor="USFS"),
    dict(lat=north(8), year="2020", species="any trout", found="no", method="electrofishing of all fish in the pools left; the creek had stopped flowing"),
    dict(lat=north(9), year="2009", species="any fish", found="no", method="electrofishing in 2008 and 2009, no fish caught"))
place = lambda rows_, states, county_of: (rows_[:0], rows_[:0])
for x in (T._fish, T._sal_ev, T._dna):
    x.clear()
e = pd.concat(T._documents([]))
want = {("CDFW survey", 2008, True, False, "CDFW multi-pass electrofishing 2008: rainbow trout (789 a mile), brown trout (1,851 a mile); also a snorkel count in one deep pool"),
        ("CDFW survey", 2009, True, False, "CDFW multi-pass electrofishing 2009: rainbow trout (483 a mile); also a snorkel count in one deep pool (brook trout), "
                                          "seen from the bank"),            # (the best count found no brook trout: not their creek)
        ("CDFW survey", 1996, True, False, "CDFW multi-pass electrofishing 1996: trout species (215 a mile), rainbow trout, brown trout; trout over 6 in only; "
                                           "brown and rainbow trout together"),
        ("CDFW survey", 2010, True, False, "CDFW snorkel count in one deep pool 2010: rainbow trout"), ("USFS survey", 2010, True, False, "USFS multi-pass electrofishing 2010: rainbow trout"),
        ("CDFW survey, none found", 2020, False, False, "CDFW electrofishing of all fish in the pools left 2020: no trout found; the creek had stopped flowing"),
        ("CDFW survey, none found", 2009, False, False, "CDFW electrofishing in 2008 and 2009: no fish found")}
got = {(k, y, tr, w, l_) for k, y, tr, w, l_ in zip(e.kind, e.year, e.trout, e.wild_brook, e.label)}
assert got == want, sorted(got ^ want, key=str)

# a map with no survey that found a fish in it: nothing, and no failure
rows = table(dict(lat=f"{at.y + 8:.4f}"), dict(species="any trout", found="no", year="2016"))
assert [(k, tr) for e in T._documents([]) for k, tr in zip(e.kind, e.trout)] == [("CDFW survey, none found", False)]
rows = table(dict(lat=f"{at.y + 8:.4f}"))
assert not T._documents([])

# fish seen by people there for something else: a sighting, no survey
for how, want in (("fish seen during a frog survey; none seen in January 2021", True), ("seen from the bank, so low", True), ("visual survey", False), ("snorkeling: fish seen, not an estimate", False),
                  ("electrofishing; more seen", False), ("fish seen on foot, spawning survey", False), ("field survey in low clear water, no fish seen or caught", False)):
    assert fishdocs.is_sighting(how) == want, how
T._fish.clear()
rows = table(dict(year="2018", method="fish seen during a frog survey; none seen in January 2021"), dict(year="2018", lat=north(3), method="electrofishing"), dict(year="2018", lat=north(3), method="seen from the bank"))
got = pd.concat(T._documents([]))
assert sorted(got.kind) == ["CDFW survey", T.DOC_SEEN] and got.trout.all()

# one method's rows with each species' own numbers are one survey; a list of waters is no survey and gives no year of trout found
depl = "three-pass depletion electrofishing, estimate for the site (464 m2): {} per 100 m2; {} young of the year, {} older"
rows = table(dict(year="2024", count="15", method=depl.format("3.0", 13, 2)), dict(year="2024", species="brook trout", count="9", method=depl.format("2.0", 8, 1)),
             dict(lat=north(3), year="2015", species="brook trout", method="the park's list of brook trout water: 1.5 miles, mixed strains; no count"))
got = pd.concat(T._documents([]))
assert set(zip(got.kind, got.year.fillna(0), got.label, got.wild_brook)) == {
    ("CDFW survey", 2024, "CDFW three-pass depletion electrofishing 2024: rainbow trout (15), brook trout (9); estimate for the site", False),
    ("list of trout waters (document)", 0, "CDFW list of brook trout water, 2015: brook trout; 1.5 miles; mixed strains", True)}, got[["kind", "year", "label"]].to_dict("records")

# "none" is a survey with no trout only where every fish was taken; a count by eye that saw none is a line on the card
for how, want in (("backpack electrofishing", True), ("one seine or electrofishing sample of all species", True), ("fish surveys by Georgia Power, 1988-1991", True),
                  ("fish community sample, all species", True), ("rotenone", True), ("electrofishing in the shallow units and snorkeling in the pools", True),
                  ("snorkel count of all fish; an otter was hunting in the site", False), ("seen from the bank", False), ("smolt trap", False),
                  ("hook and line", False), ("adults worked out from 18 redds counted", False), ("fish caught for tagging", False), ("", False), ("DNA", False)):
    assert fishdocs.every_fish(how) == want, how
T._dna.clear()
T._fish.clear()
rows = table(dict(species="any trout", found="no", year="2016", method="snorkel count in one pool, mean of the passes"),
             dict(species="any trout", found="no", year="2017", method="snorkel count"), dict(species="any trout", found="no", year="2017", method="electrofishing"),
             dict(species="any trout", found="no", year="2018", method="snorkel count"), dict(year="2018", method="electrofishing"))
got = pd.concat(T._documents([]))
assert set(zip(got.year, got.trout)) == {(2017, False), (2018, True)}
d_ = pd.concat(T._dna)
assert list(zip(d_.species, d_.year, d_.how)) == [("trout", 2016, "snorkel count in one pool")]
assert T.dna_words([("trout", 2016, "snorkel count in one pool")], None) == "Snorkel count in one pool for trout: not found, 2016"
assert T.dna_words([("trout", 2016, "snorkel count")], "brown 2018") is None and T.dna_words([("trout", 2016, "snorkel count")], "brown 2012")

# a survey a report's species table (data/survey_pdf) holds too: stored once, told in the documents' words; a program's own sample keeps its record
def held(kind):
    T._fish.clear()
    T._fish.append(gpd.GeoDataFrame(dict(kind=kind, water="Trout Creek", year=[2024], species="rainbow trout, brook trout, blacknose dace", full=True, label="x"),
                                    geometry=gpd.GeoSeries([at], crs=4326).to_crs(T.CRS).values, crs=T.CRS))
    return T._documents([], {"park table survey"})
rows = table(dict(year="2024", count="15"), dict(year="2024", species="brook trout", count="9"))
got = pd.concat(held("park table survey"))
assert list(got.label) == ["CDFW electrofishing 2024: rainbow trout (15), brook trout (9)"] and len(T._fish) == 1
mine = T._ev(T._fish[0], "park table survey", "Trout Creek", [2024], True, "park table fish sample 2024", lake=False, brook=True)
older = T._ev(T._fish[0], "park table survey", "Trout Creek", [2023], True, "park table fish sample 2023", lake=False, brook=True)
assert not len(T._not_told_again(mine, [got])) and len(T._not_told_again(older, [got])) == 1
assert not len(held("CDFW lab survey"))

# fish seen from the bank, "most likely Brook Trout": a sighting, no brook trout water; a survey's is
rows = table(dict(species="brook trout", year="2022", method='seen from the bank, "most likely Brook Trout"'), dict(lat=north(2), species="brook trout", year="2022"))
got = pd.concat(T._documents([])).sort_values("wild_brook")
assert list(zip(got.kind, got.wild_brook)) == [(T.DOC_SEEN, False), ("CDFW survey", True)], got
# steelhead in a trap or counted on their way up are fish of the sea (as StreamNet's counts); young ones caught in the creek are its trout
rows = table(*[dict(lat=north(k), species="steelhead", year="2021", count="308", method=m) for k, m in enumerate(
    ("downstream-migrant trap in spring: young fish on their way to sea caught, not an estimate", "adults seen", "camera count of the fish going up", "electrofishing"))],
             dict(lat=north(5), species="rainbow trout", year="2021", method="smolt trap"))
T._sal_ev.clear()
got, sea = pd.concat(T._documents([])), pd.concat(T._sal_ev)
assert len(got) == 2 and len(sea) == 3 and sea.label.str.contains("steelhead").all(), (got.label, sea.label)
# one survey told in two documents of one filing is one survey (ids of one row of the inventory)
rows = table(dict(source_id="CA-7/a-1", count="4"), dict(source_id="CA-7/b-2", species="brown trout", link="https://example.org/b", count="2"))
assert [x.label.tolist() for x in T._documents([])] == [["CDFW electrofishing 2019: rainbow trout (4), brown trout (2)"]]

# files of placed rows (tools/fish_documents.py --placed): the helper's own columns go, "likely" is said, run again it replaces its rows
import subprocess, tempfile
tool = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "fish_documents.py")
with tempfile.TemporaryDirectory() as d:
    table({}, dict(source_id="CA-2", year="2001")).to_csv(f"{d}/t.csv", index=False)
    table(dict(source_id="CA-9", water="Other Creek", our_sid="a:s1", our_score="80", sure="likely"), dict(source_id="CA-9", water="Other Creek", year="2011", our_sid="", our_score="", sure="yes"),
          ).to_csv(f"{d}/p.csv", index=False)
    table(dict(source_id="new:x-1", water="Far Brook", state="VT", our_sid="a:s1", our_score="80", sure="yes", map="central_vt")).to_csv(f"{d}/q.csv", index=False)
    run = lambda *a: subprocess.run([sys.executable, tool, "--out", f"{d}/t.csv", *a], capture_output=True, text=True)
    for _ in range(2):
        r = run("--placed", f"{d}/p.csv", f"{d}/q.csv")
        assert r.returncode == 0, r.stderr
        j = real(f"{d}/t.csv")
        assert list(j.source_id) == ["CA-1", "CA-2", "CA-9", "CA-9", "new:x-1"] and list(j.columns) == fishdocs.COLS
        assert list(j.how_placed) == ["the bridge", "the bridge", "likely: the bridge", "the bridge", "the bridge"]
    # a survey two files hold (one source, water, year and place) stays once: from the file that places it better
    table(dict(source_id="CA-9", water="Other Creek", sure="likely", count="5"), dict(source_id="CA-9", water="Other Creek", sure="likely", species="brown trout", lat=north(3))).to_csv(f"{d}/p.csv", index=False)
    table(dict(source_id="CA-9", water="Other Creek", sure="yes", lat=f"{at.y + 0.003:.4f}", count="6"), dict(source_id="CA-9", water="Other Creek", sure="yes", year="2013")).to_csv(f"{d}/q.csv", index=False)
    r = run("--placed", f"{d}/p.csv", f"{d}/q.csv")
    j = real(f"{d}/t.csv")
    j = j[j.source_id == "CA-9"]
    assert r.returncode == 0 and sorted(zip(j.year, j.species, j["count"].fillna(0))) == [(2013, "rainbow trout", 0), (2019, "brown trout", 0), (2019, "rainbow trout", 6)], (r.stderr, sorted(zip(j.year, j.species, j["count"])))
    # ... and told in words only by one file, placed by the other
    table(dict(source_id="CA-9", water="Other Creek", lat="", lon="", landmarks="the creek", our_sid="", sure="not placed"), dict(source_id="CA-9", water="Other Creek", lat="", lon="", landmarks="the creek", species="brown trout", sure="not placed")).to_csv(f"{d}/p.csv", index=False)
    table(dict(source_id="CA-9", water="Other Creek", sure="yes")).to_csv(f"{d}/q.csv", index=False)
    r = run("--placed", f"{d}/p.csv", f"{d}/q.csv")
    j = real(f"{d}/t.csv")
    assert r.returncode == 0 and sorted(zip(j.species[j.source_id == "CA-9"], j.lat[j.source_id == "CA-9"].notna())) == [("brown trout", False), ("rainbow trout", True)], (r.stderr, j)
    table(dict(source_id="CA-9", water="Other Creek"), dict(source_id="CA-9", water="Other Creek", year="2011"), dict(source_id="new:x-1", water="Far Brook", state="VT")).to_csv(f"{d}/t.csv", index=False)
    table(dict(), dict(source_id="CA-2", year="2001"), dict(source_id="CA-9", water="Other Creek"), dict(source_id="CA-9", water="Other Creek", year="2011"), dict(source_id="new:x-1", water="Far Brook", state="VT")).to_csv(f"{d}/t.csv", index=False)
    table(dict(source_id="CA-cd140fcb", sure="yes")).to_csv(f"{d}/p.csv", index=False)
    assert run("--placed", f"{d}/p.csv").returncode and len(real(f"{d}/t.csv")) == 5      # (a source this tool writes from its own files)
    table(dict(source_id="CA-8", found="maybe", sure="yes")).to_csv(f"{d}/p.csv", index=False)
    assert "yes nor no" in run("--placed", f"{d}/p.csv").stderr and len(real(f"{d}/t.csv")) == 5
    # one id is one document: "new" and a row of the inventory that covers several documents become each document's own, so a join of
    # one document leaves the others' rows; a table where an id still covers two is refused (23 documents had shared "new")
    a, b, c = (dict(link=f"https://example.org/{k}/report.pdf", sure="yes") for k in "abc")
    os.remove(f"{d}/t.csv")
    table(*[dict(source_id="new", water=f"{w} Creek") | k for w, k in (("Ash", a), ("Birch", b), ("Cedar", b))], *[dict(source_id="CA-7", water=f"{w} Creek") | k for w, k in (("Dogwood", a), ("Elm", c))]).to_csv(f"{d}/p.csv", index=False)
    r = run("--placed", f"{d}/p.csv")
    assert r.returncode == 0, r.stderr
    j = real(f"{d}/t.csv")
    assert len(j) == 5 and j.source_id.nunique() == 4 and j.groupby("source_id").link.nunique().max() == 1 and set(j.source_id.str.extract("^(new:|CA-7/)")[0]) == {"new:", "CA-7/"}, j.source_id
    for sid, k, w in (("new", b, "Fir"), ("CA-7", c, "Gum")):
        table(dict(source_id=sid, water=f"{w} Creek") | k).to_csv(f"{d}/p.csv", index=False)
        r = run("--placed", f"{d}/p.csv")
        assert r.returncode == 0, r.stderr
    assert "5 rows of 4 documents before" not in r.stdout and "4 rows of 4 documents before, 4 of 4 after" in r.stdout, r.stdout
    assert sorted(real(f"{d}/t.csv").water) == ["Ash Creek", "Dogwood Creek", "Fir Creek", "Gum Creek"]
bad = fishdocs.problems(table(dict(source_id="CA-7"), dict(source_id="CA-7", water="Other Creek", link="https://example.org/b")))
assert len(bad) == 2 and "one document" in bad[0] and fishdocs.problems(table(dict(source_id="new")))
assert not {"new"} & set(t.source_id) and t.groupby("source_id").link.nunique().max() == 1
# one survey told by two documents (the same water, year, species, gear and agency within 0.3 miles, no count or the same one): once, with its count
u = table(dict(source_id="A-1", water="Buck Fork", year="1975", surveyor="U.S. Fish and Wildlife Service", method="electrofishing of 528-foot sections; kinds only, no count", count=""),
          dict(source_id="B-1", water="Buck Fork", year="1975", surveyor="TWRA, U.S. Fish and Wildlife Service and Forest Service surveys, compiled at a university", method="electrofishing, June 20", count="12", lat=f"{at.y + 0.002:.4f}"),
          dict(source_id="C-1", water="Buck Fork", year="1975", surveyor="U.S. Fish and Wildlife Service", method="snorkel count", count=""),
          dict(source_id="D-1", water="Buck Fork", year="1975", surveyor="PG&E", method="electrofishing", count=""),
          dict(source_id="E-1", water="Buck Fork", year="1975", surveyor="U.S. Fish and Wildlife Service", method="electrofishing", count="15"),
          dict(source_id="F-1", water="Buck Fork", year="1975", surveyor="U.S. Fish and Wildlife Service", method="electrofishing", count="", lat=f"{at.y + 0.02:.4f}"),
          dict(source_id="B-1", water="Buck Fork", year="1975", species="brook trout", surveyor="U.S. Fish and Wildlife Service", method="electrofishing", count=""))
assert u.source_id[fishdocs.told_once(u.reset_index(drop=True))].tolist() == ["A-1"], fishdocs.told_once(u)
assert fishdocs.is_list("the state's account by stream (2008 report), no survey date or place given") and fishdocs.is_list("brook trout water on the national park's map from its surveys of 1973-77")
assert not fishdocs.is_list("electrofishing for brook trout genetics samples, July 1992 to June 1993; no survey date or place given")
assert fishdocs.short("Georgia Department of Natural Resources, Wildlife Resources Division") == "GA DNR" and fishdocs.short("United States Geological Survey") == "USGS"
# a survey without a place says the state its document's own sites of that creek lie in (2026-12-31: the Friends of the Teton River's estimates "above the
# Forest Service boundary" of six creeks stood on their Idaho miles, below the forest; every site of theirs is in Wyoming)
sites = t[t.lat.notna()].groupby(["source_id", "water"]).state.agg(set)
off = {(i, w, st) for i, w, st in zip(t.source_id[t.lat.isna()], t.water[t.lat.isna()], t.state[t.lat.isna()]) if st not in sites.get((i, w), {st})}
assert off == {("new:ferc-20020903-2421", "Little Tennessee River", "TN"), ("new:tn-hiwassee-fishes-1971", "Big Creek", "TN")}, off     # (right: the tailwater of Calderwood is in Tennessee; Polk County's Big Creek is not Georgia's)
print("test_fish_documents: ok")
