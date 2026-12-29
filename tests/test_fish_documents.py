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
    why = fishdocs.problems(table({}, dict(water="Other Creek") | bad))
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
    dict(lat=north(8), species="trout species", year="2021", count="", method="visual survey", surveyor="NPS"),       # trout seen, kind not told
    # a survey of every fish that found none, beside a row of the same survey that did find trout: no no-trout record
    dict(lat=north(7), species="any trout", found="no", year="2015"), dict(lat=north(7), year="2015"),
    dict(nowhere, water="Lost Creek", year="2001"), dict(nowhere, water="Lone Creek", year="2002"), dict(nowhere, water="Lone Creek", year="2002", species="brown trout"),
    dict(state="VT", water="Far Brook"), dict(lat=f"{at.y + 8:.4f}", water="Off Map Creek"))
def place(rows_, states, county_of):
    assert county_of == {"Lost Creek": ("CA", "Ventura"), "Lone Creek": ("CA", "Ventura")}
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
        ("CDFW survey", 2008, True, True, "CDFW electrofishing 2008: rainbow trout (9), brook trout (2)"),
        ("CDFW survey", 2018, False, False, "CDFW electrofishing 2018: no fish found"),
        ("CDFW survey", 2015, True, False, "CDFW electrofishing 2015: rainbow trout"),
        (T.DOC_DNA, 2018, True, False, "DNA test for rainbow trout: found, 2018 (CDFW)"),
        ("stocking (fish in a CDFW survey)", 2020, True, False, "CDFW survey 2020: brown trout (12), stocked")}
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
print("test_fish_documents: ok")
