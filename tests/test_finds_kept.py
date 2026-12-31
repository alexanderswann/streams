"""A stored find of trout on a creek the map draws is on its card, or listed with the reason (2026-12-29): the samples that did not take
every fish are finds too, a name's short forms are the creek's, a watershed's name is no creek's, and finds.left_out misses none.
.venv/bin/python tests/test_finds_kept.py"""
import ast, difflib, functools, glob, json, os, re, sys
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, R)
os.environ.setdefault("AREA", "la")
import numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import LineString, Point
import finds, fishspecies, nhdline, surveyfiles, troutspecies, waternames, troutdata as T

x0, y0 = T._area_u.representative_point().coords[0]
at = lambda x, y=0: Point(x0 + x, y0 + y)
line = lambda *p: LineString([(x0 + x, y0 + y) for x, y in p])
ll = lambda x, y=0: gpd.GeoSeries([at(x, y)], crs=T.CRS).to_crs(4326).iloc[0]

# ---- 1. what each source's records are: every source whose samples did not take every fish says so ----
D = f"{R}/../data"
said = pd.read_csv(f"{D}/survey_record_is.csv", dtype=str, keep_default_na=False)
assert not said.key.duplicated().any() and said["is"].isin(["find", "catch", "no"]).all()
assert (said.why.ne("") == said["is"].eq("no")).all() and (said.how.ne("") == said["is"].ne("no")).all()
specs = json.load(open(f"{D}/survey_sources.json"))
no_word = [s["key"] for s in specs if not s.get("full_community") and surveyfiles.record_is(s["key"])["why"] == surveyfiles.NOT_SAID]
for p in glob.glob(f"{D}/survey_pdf/*.csv"):
    t = pd.read_csv(p, low_memory=False)
    if {"lat", "lon", "species", "year"} <= set(t.columns):
        full = pd.to_numeric(t.get("full_community", pd.Series(0, index=t.index)), errors="coerce").fillna(0).gt(0)
        if any(T.names_trout(x) for x in t.species[pd.to_numeric(t.lat, errors="coerce").notna() & ~full].dropna().unique()):
            k = os.path.basename(p)[:-4]
            no_word += [k] if surveyfiles.record_is(k)["why"] == surveyfiles.NOT_SAID else []
assert not no_word, f"sources that name trout and do not say what their records are (data/survey_record_is.csv): {no_word}"
assert surveyfiles.record_is("a new source")["is"] == "no" and surveyfiles.record_is("or_fhd2_019")["is"] == "no"

# ---- the samples of such a source: finds of trout, by its latest year; a year with none, a lake's, a map's and stocked trout are none ----
wide = (-180, -90, 180, 90)
def source(key, agency, rows, **k):
    spec = dict(key=key, agency=agency, extent=wide, **k)
    d = [dict(water=w, year=y, species=sp, lat=ll(x).y, lon=ll(x).x, lake=lake, absent=False) for w, x, y, sp, lake in rows]
    return spec, pd.DataFrame(d)
S = [source("uwyo_s2d_western_fish_occurrences", "University of Wyoming (Walters lab)",
            [("North Bitch Creek", 0, 2015, "cutthroat trout, mottled sculpin", False), ("North Bitch Creek", 0, 2009, "cutthroat trout", False),
             ("North Bitch Creek", 0, 2018, "mottled sculpin", False), ("Bear Lake", 900, 2015, "cutthroat trout", True), ("Dry Creek", 1500, np.nan, "brook trout", False)]),
     source("or_fhd2_019", "ODFW", [("Falls Creek", 3000, 2023, "coastal cutthroat trout", False)]),
     source("grsm_creel", "NPS Great Smoky Mountains NP", [("Little River", 5000, 2004, "rainbow trout, stocked brown trout", False)]),
     source("md_dnr_gifs_individual_fish", "MD DNR", [("Jones Creek", 7000, 2025, "stocked rainbow trout", False), ("Toccoa River", 8000, 2025, "mountain whitefish, steelhead", False)]),
     source("a_new_source", "Somebody", [("New Creek", 9000, 2020, "brown trout", False)])]
keep = {k: getattr(surveyfiles, k) for k in ("specs", "samples", "unplaced", "pdf_samples", "pdf_unplaced")}
docs, T._documents = T._documents, lambda *a: []
surveyfiles.specs = lambda: [s for s, _ in S]
surveyfiles.samples = lambda sp, b: next(d for s, d in S if s["key"] == sp["key"])
surveyfiles.unplaced = lambda *a: pd.DataFrame()
surveyfiles.pdf_samples = lambda b: {"odfw_aqi_reach": pd.DataFrame([dict(water="Opal Creek", year=1994, species="cutthroat trout", lat=ll(11000).y, lon=ll(11000).x, lake=False, full=False, source="")]),
                                     "pa_pfbc_biologist_reports": pd.DataFrame([dict(water="Penns Creek", year=1994, species="brown trout", lat=ll(12000).y, lon=ll(12000).x, lake=False, full=False, source="")])}
surveyfiles.pdf_unplaced = lambda: {}
T._fish.clear()
e = pd.concat([x for x in T._survey_files()[0] if len(x)], ignore_index=True)
got = set(zip(e.kind, e.water, e.year, e.trout, e.label))
want = {("University of Wyoming (Walters lab) survey", "North Bitch Creek", 2015, True, "University of Wyoming (stream species dataset) fish survey 2015: cutthroat trout"),
        ("angler catch", "Little River", 2004, True, "anglers' catch 2004: rainbow trout, stocked brown trout (Great Smoky Mountains National Park creel survey)"),
        ("stocking (fish in a MD DNR survey)", "Jones Creek", 2025, True, "stocked trout caught in 2025: rainbow trout (MD DNR electrofishing)"),
        ("odfw aqi reach survey", "Opal Creek", 1994, True, "ODFW stream survey 1994: cutthroat trout")}
assert got == want, sorted(map(str, got ^ want))
stored = pd.concat(T._fish, ignore_index=True)
assert len(stored) == 12, stored                                                  # every sample stays stored as it was taken
# a find another record tells of (the program's own data, a document with its numbers) is told once, in the other's words
f = T._finds(gpd.GeoDataFrame(dict(water="Jones Creek", year=[2025, 2021], species="brook trout"), geometry=[at(7000), at(7000)], crs=T.CRS), "GA DNR", "trout sample")
mine = T._ev(gpd.GeoDataFrame(dict(water=["Jones Creek"]), geometry=[at(7040)], crs=T.CRS), "GA DNR survey", "Jones Creek", 2025, True, "GA DNR trout sample 2025: brook trout (7)", brook=True)
assert [len(x) for x in T.told_once([f, mine])] == [0, 1] and [len(x) for x in T.told_once([f, f, mine.assign(year=2020)])] == [1, 0, 1]
test = mine.assign(kind="USFS eDNAtlas", label="DNA test for brook trout: found, 2025")
assert [len(x) for x in T.told_once([test, f])] == [1, 1] and not len(T._not_told_again(test, [mine]))      # (a DNA test tells of no fish in hand)
assert not any(len(T._finds(x, "GA DNR", "trout sample")) for x in (mine.assign(species="creek chub"), mine.assign(species="brown trout").iloc[:0]))
assert "aimed" not in T.told_once([f])[0] and f.wild_brook.all() and len(f) == 1
T._documents = docs
for k, v in keep.items():
    setattr(surveyfiles, k, v)
of = lambda s: s.get("agency") or s["key"]
lakes = {of(s) for s in specs if s.get("all_lake")} - {of(s) for s in specs if not s.get("all_lake")}
assert T.why_no_find("CDFW lake survey") == "a lake's" and lakes and {surveyfiles.why(a + " survey record") for a in lakes} == {"a lake's"}
assert T.names_trout("o. mykiss, sucker") is False and T.names_trout(fishspecies.name("o. mykiss")) and T.names_trout(fishspecies.name("rainbow_trout"))
assert not T.names_trout("steelhead, chinook salmon") and not T.names_trout("mountain whitefish") and T.names_trout("wild trout")

# ---- 2. a creek's name with its short forms is the creek's ----
for a, b in (("Back Creek, NF", "North Fork Back Creek"), ("Spy Run, N. Fork", "North Fork Spy Run"), ("SF Santa Ana River", "South Fork Santa Ana River"),
             ("MP Little River", "Middle Prong Little River"), ("M Fk S Fk New R", "Middle Fork South Fork New River"), ("Naked Creek, Wb", "West Branch Naked Creek"),
             ("Howard Br", "Howard Branch"), ("S Hominy Cr", "South Hominy Creek"), ("Little Washougal R - EF", "East Fork Little Washougal River")):
    assert sorted(waternames.long_name(a).split()) == sorted(waternames.long_name(b).split()), (a, waternames.long_name(a))
assert waternames.long_name("R. D. Bailey Creek") == "r d bailey creek" and waternames.long_name("Howard's Creek") == "howards creek" and waternames.long_name(np.nan) == ""
src = ast.parse(open(f"{R}/11_context.py").read())
names = {"norm", "cut_lines", "alike", "record_hits", "stock_hits", "STOCKED_KIND", "trout_attrs", "whole_area", "GENERIC", "SEEN", "DOC_NONE", "DNA_NONE", "NOT_EXACT"}
body = [n for n in src.body if getattr(n, "name", None) in names or isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) in names]
def card(reach, ev):
    ns = dict(gpd=gpd, stocked=__import__("stocked"), same_water=waternames.same_water, CRS=T.CRS, pd=pd, np=np, re=re, os=os, difflib=difflib, functools=functools, troutspecies=troutspecies, nhdline=nhdline, statestreams=__import__("statestreams"), finds=finds, troutdata=T,
              side_stream=waternames.side_stream, long_name=waternames.long_name, short_name=waternames.short_name, kept_finds=lambda s: (), state_of=lambda s: {}, CA=False, MAP_OUT="/nowhere", trout_ev=ev, dna_ev=pd.DataFrame())
    exec(compile(ast.Module(body, []), "11_context", "exec"), ns)
    t = ns["trout_attrs"](reach).set_index("sid")
    return t, pd.concat(ns["trout_attrs"].hits)
def reaches(**k):
    return gpd.GeoDataFrame(dict(sid=list(k), name=[v[0] for v in k.values()], area_km2=5.0), geometry=[v[1] for v in k.values()], crs=T.CRS)
def rec(water, x, y, year, kind="PFBC survey", trout=True, lake=False, label=None, brook=False):
    return dict(kind=kind, water=water, year=year, trout=trout, lake=lake, wild_brook=brook, comid=np.nan, geometry=at(x, y), label=label or f"{kind} {year}: " + ("brown trout" if trout else "no trout found"))
recs = lambda *r: gpd.GeoDataFrame(list(r), geometry="geometry", crs=T.CRS)
s = reaches(main=("Back Creek", line((0, 0), (3000, 0))), fork=("North Fork Back Creek", line((1000, 0), (1000, 2000))), un=(None, line((2000, 0), (2000, 900))))
none = rec("North Fork Back Creek", 1000, 900, 1998, trout=False)
t, _ = card(s, recs(rec("Back Creek, NF", 1003, 700, 2015), none))
assert t.trout_found["fork"] == 2015 and pd.isna(t.trout_found["main"]) and pd.isna(t.trout_found["un"]), t.trout_found.to_dict()
t, _ = card(s, recs(rec("Back Creek, NNT to", 1990, 500, 2015)))                        # Connecticut's no-name tributary is not the creek
assert t.trout_found["un"] == 2015 and pd.isna(t.trout_found["main"])

# ---- 3. no source gives a watershed's name for its water's ----
for sp in specs:
    if sp.get("full_community") or surveyfiles.record_is(sp["key"])["is"] != "no":
        for w in (sp, sp.get("site_table") or {}, sp.get("site_layer") or {}):
            assert not re.search(r"(?i)huc|watershed", str(w.get("water_field") or "")) or sp["key"] == "de_watar_2024", (sp["key"], w["water_field"])

# ---- 4. points that are no sites (where the forms were filled in): the samples go by their creeks' names, never to the point ----
spec = next(s for s in specs if s["key"] == "ga_trout_standardized_sampling")
ask, surveyfiles._arcgis = surveyfiles._arcgis, lambda s, b: pd.DataFrame([dict(master_stream=w, master_species="BKT", total_fish=3, fiscal_year=2026, master_sample_date=1784131200000, _lon=-83.5883, _lat=34.8437) for w in ("NF_Moccasin", "Bear_Den")])
assert spec["no_place"] and not len(surveyfiles.samples(spec, (-84, 34, -83, 35)))
u = surveyfiles.unplaced(spec, (-84, 34, -83, 35))
assert u.water.tolist() == ["NF Moccasin", "Bear Den"] and u.state.eq("GA").all() and u.species.eq("brook trout").all(), u
surveyfiles._arcgis = ask

# ---- 5. the class: each stored find on a drawn creek is on a card, or listed with the reason ----
ev = recs(rec("Back Creek", 200, 10, 2015), none, rec("Back Creek", 200, 10, 2010, label="PFBC survey 2010: brook trout"),
          *(rec("Back Creek", 2500, 5, y, label=f"NCWRC survey {y}: rainbow trout") for y in (2021, 2020, 2019)),
          rec("Unnamed tributary of Back Creek", 600, 5, 2016), rec("Back Creek", 900, 5, 2012, kind="stocking (fish in a CT DEEP survey)"), rec("Back Creek Pond", 1500, 20, 2016, lake=True), rec("Back Creek", 2600, 5, 2024, kind="PFBC stocking"))
fish = gpd.GeoDataFrame([dict(kind=k, water=w, year=y, species=sp, geometry=at(x, 5)) for k, w, x, y, sp in (
    ("PFBC survey", "Back Creek", 205, 2015, "brown trout, creek chub"), ("PFBC survey", "Back Creek", 205, 2003, "brown trout"), ("PFBC survey", "Back Creek", 205, 2003, "creek chub"),
    ("CT DEEP survey", "Back Creek", 900, 2012, "brown trout"), ("ODFW survey record", "", 1200, 2017, "coastal cutthroat trout"), ("GBIF record (square)", "", 1300, 2003, "brown trout"), ("GBIF record", "", 1300, 2003, "steelhead"),
    ("TWRA brook trout restoration", "", 1800, 2003, "brook trout"), ("University of Wyoming (Walters lab) survey record", "Back Creek", 1700, np.nan, "brook trout"),
    ("Somebody survey record", "Back Creek", 1700, 2020, "brook trout"), ("a new kind", "Back Creek", 1700, 2020, "brook trout"), ("a new kind", "", 90000, 2020, "brook trout"))],
    geometry="geometry", crs=T.CRS)
t, h = card(s, ev)
left = finds.left_out(s, ev, h, t.trout_ev.to_dict(), fish, T.names_trout, T.why_no_find, waternames.side_stream, T.lake_name)
why = dict(zip(zip(left.kind, left.year.fillna(0)), left.why))
older = "the card names newer records"         # (three of them: a stocking in 2024, surveys of 2021 and 2020)
assert why == {("PFBC survey", 2010): older, ("PFBC survey", 2015): older, ("PFBC survey", 2019): older, ("PFBC survey", 2016): "a lake's", ("PFBC survey", 2003): "a newer find at its place is told",
               ("ODFW survey record", 2017): surveyfiles.record_is("or_fhd2_019")["why"], ("GBIF record (square)", 2003): T.NOT_FINDS["GBIF record (square)"],
               ("TWRA brook trout restoration", 2003): "brook trout put there, not found there", ("University of Wyoming (Walters lab) survey record", 0): "its source gives no year",
               ("Somebody survey record", 2020): finds.NO_REASON, ("a new kind", 2020): finds.NO_REASON}, why
assert (left.why.eq("a creek's own tributary that the map does not draw").sum(), len(left)) == (1, 12), left

# ---- 6. a sample known by its creek and a square 0.6 mi wide (near) is told by a record of that creek within its reach, not by another creek's ----
sq = lambda w, y, near=1700.0, x=1700: dict(kind="WGFD survey", water=w, year=y, species="brown trout", near=near, geometry=at(x, 5))
def of(*f):
    l = finds.left_out(s, ev, h, t.trout_ev.to_dict(), gpd.GeoDataFrame(list(f), geometry="geometry", crs=T.CRS), T.names_trout, T.why_no_find, waternames.side_stream, T.lake_name)
    return l[l.kind.eq("WGFD survey")].why.tolist()
assert of(sq("Back Creek", 2020)) == [], "the same creek and year, half a mile off: the same survey"
assert of(sq("Back Ck", 2018)) == ["a newer find at its place is told"]
assert of(sq("Back Creek", 2023), sq("Little Back Creek", 2020), sq("Back Creek", 2020, near=np.nan), sq("Back Creek", 2020, near=100.0)) == [finds.NO_REASON] * 4
# ... one known by its creek alone (near: 3.1 mi), only where that record names every trout of it, and then listed as told by it
assert of(sq("Back Creek", 2021, near=5000.0) | dict(species="rainbow trout, creek chub")) == [finds.TOLD_BY]
assert of(sq("Back Creek", 2021, near=5000.0) | dict(species="rainbow trout, cutthroat trout")) == [finds.NO_REASON]

# ... nor by another arm's of its creek ("North Fork Back Creek" and "South Fork Back Creek" are 0.9 alike)
arm = lambda w, **k: gpd.GeoDataFrame([rec(w, 2500, 5, 2021, label="NCWRC survey 2021: brown trout")], geometry="geometry", crs=T.CRS)
def told_of(w):
    l = finds.left_out(s, arm(w), h.iloc[:0], {}, gpd.GeoDataFrame([sq("South Fork Back Creek", 2021, near=5000.0)], geometry="geometry", crs=T.CRS), T.names_trout, T.why_no_find, waternames.side_stream, T.lake_name)
    return l[l.kind.eq("WGFD survey")].why.tolist()
assert told_of("South Fork Back Creek") == [finds.TOLD_BY] and told_of("North Fork Back Creek") == [finds.NO_REASON]
# ... its own record at its place tells of it; one without all its trout does not
own = lambda sp: recs(rec("Back Creek", 1700, 5, 2021, label=f"WGFD survey 2021: {sp}"))
for sp, want in (("brown trout", []), ("brook trout", [finds.NO_REASON])):
    l = finds.left_out(s, own(sp), pd.DataFrame(dict(sid=["main"], e=[0])), {"main": f"WGFD survey 2021: {sp}"}, gpd.GeoDataFrame([sq("Back Creek", 2021, near=5000.0)], geometry="geometry", crs=T.CRS), T.names_trout, T.why_no_find,
                       waternames.side_stream, T.lake_name)
    assert l.why.tolist() == want, (sp, l)
# ... and where the map draws no reach of its creek, its trout are not the next creek's 660 ft off, and the list says so (a site there may be 1,000 ft out)
for some, near_, want in ((True, 200, [finds.NOT_DRAWN]), (False, 200, []), (True, 60, [])):
    ev = recs(rec("South Fork Horseshoe Creek", 2000 + near_, 600, 2000, kind="IDFG survey", label="IDFG survey 2000: brook trout") | dict(somewhere=some), rec("Back Creek", 200, 5, 2015) | dict(somewhere=False))
    t, h = card(s, ev)
    l = finds.left_out(s, ev, h, t.trout_ev.to_dict(), fish.iloc[:0], T.names_trout, T.why_no_find, waternames.side_stream, T.lake_name)
    assert l.why.tolist() == want and pd.isna(t.trout_ev["un"]) == bool(want), (some, near_, l)
# (one of a survey's points past the drawn stretch, the others on it: nothing is left out)
pt = lambda x: rec("South Fork Horseshoe Creek", x, 600, 2000, kind="IDFG survey", label="IDFG survey 2000: brook trout") | dict(somewhere=True)
ev = recs(pt(2200), pt(2010))
t, h = card(s, ev)
assert not len(finds.left_out(s, ev, h, t.trout_ev.to_dict(), fish.iloc[:0], T.names_trout, T.why_no_find, waternames.side_stream, T.lake_name)) and set(h.e) == {1}, h
print("test_finds_kept: ok")
