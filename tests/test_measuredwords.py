"""The cards say measured or estimated (scripts/measuredwords.py; the user, 2026-12-29), for the flow, the summer water
temperature and the fish. The class, not one creek: every kind of measurement the map's steps leave on a stretch, on the
stretch or up or down its creek, in the words handflow.py and 06_map.py really write. A stretch with a measurement of its
own never reads "estimated", in no part of the row, and one without never reads "measured here"; a dam's stretch with no
figure says neither; a sighting or a stocking list is no survey. The words beside the card's folded sections agree with
the rows', and nothing here moves a figure."""
import ast, itertools, os, re, sys, types
import numpy as np, pandas as pd, shapely

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, f"{HERE}/../scripts")
import handflow, measuredwords as M
from units import degf, mi

src = open(f"{HERE}/../scripts/06_map.py").read()
WANT = {"cfs", "gauge_label", "water_word", "peers", "peers_of", "trout_why", "flow_who", "nhd_tag", "summer_flow", "model_flow",
        "low_line", "gauge_words", "dam_words", "card_flow", "flow_row"}
page = {"pd": pd, "re": re, "THIS_YEAR": 2026, "FLOW_DRIES": True, "LBL": {"flow": "TNC Natural Flows model"},
        "statehydro": types.SimpleNamespace(label=lambda b: b), "measuredwords": M}
for n in ast.parse(src).body:
    if (isinstance(n, ast.FunctionDef) and n.name in WANT) or (isinstance(n, ast.Assign) and
                                                              getattr(n.targets[0], "id", "") == "_GAUGE_WORDS"):
        exec(ast.get_source_segment(src, n), page)
guess, own = re.compile(r"\bestimated\b"), re.compile(r"\bmeasured here\b")


# ---- the flow
def reach(**k):
    r = dict(water_class="year-round", water_rule=None, model_class="year-round", water_floor=None, flow="perennial", flow_by=None,
             flow_src="model", flow_years=1.0, dry_cfs=2.39, dry_cfs_drought=1.4, below_dam=None, below_div=None, div_share=np.nan,
             div_years=None, water_by_gauge=False, gauge_name=None, gauge_share=np.nan, gauge_years=None, water_term=1.0,
             trout_water=None, flow_from=None, flow_dam=None, low_cfs=2.39, low_cfs_dry=1.4, low_from=None, low_note=None,
             q_ann_cfs=9.0, mean_from=None, flow_years_at=None)
    return types.SimpleNamespace(**{**r, **k})


p = lambda kind, **k: types.SimpleNamespace(**{**dict(kind=kind, y0=1975, y1=2001, days=8, lo=0.1, hi=1.5, est=np.log(0.5), ran=0.1), **k})
STAT = "USGS's published low-flow statistics for its station {} come to about 1.2 cfs in a typical July–October"    # (handflow.py's, once it reads them)
for kind, away, frm in itertools.product(("gauge", "hand", "short", "stat"), (0, 0.8, 12.4), (True, False)):
    for down in (True, False) if away else (True,):
        note = handflow.words(p(kind), away, down)
        if kind == "stat" and "statistics" not in note:
            note = STAT.format(f"{away} mi {'down' if down else 'up'} this creek" if away else "here")
        # the figure goes by the place (low_from: its kind), or the place says too little alone (low_from "map" or none)
        for low in (kind,) if frm else ("map", None):
            r = reach(low_from=low, low_note=note, low_cfs=0.5)
            said = page["flow_row"](r)
            assert M.flow(r) == (M.CREEK if away else M.HERE), (kind, away, low, note)
            assert not guess.search(said) and said.startswith("measured on this creek · " if away else "measured here · "), said
            assert note in said and said.count("low flow about") == 1, said
for name, r in dict(
        dam_gauge=reach(flow_from="gauge", gauge_name="BIG R NR TOWN CA", gauge_share=1.0, gauge_years="2011–2024", mean_from="gauge",
                        flow_years_at="2011–2024", flow_dam="High Lake"),
        gauge_untold=reach(gauge_name="BIG R NR TOWN CA", gauge_share=1.0, gauge_years="2011–2024", below_dam="in:High Lake"),
        class_gauge=reach(water_rule="gauge", gauge_name="BIG R NR TOWN CA", gauge_share=0.9, gauge_years="2011–2024"),
        diverted=reach(water_by_gauge=True, below_div="the diversions on Big River", div_share=0.4, div_years="2011–2024")).items():
    said = page["flow_row"](r)
    assert M.flow(r) == M.CREEK and re.match("measured on this creek(?: · |: the USGS gauge)", said) and not guess.search(said), (name, said)
    assert "gauge" in said, f"{name}: measured, and the row doesn't say by what: {said}"
for name, r in dict(plain=reach(), around=reach(low_from="map", low_cfs=0.8), lake=reach(flow_from="lake", flow_dam="Clear Lake"),
                    typical=reach(water_rule="typical", model_class="mostly dry"), trout=reach(water_rule="trout water"),
                    scaled=reach(flow_src="scaled")).items():
    said = page["flow_row"](r)
    assert M.flow(r) == M.GUESS and said.startswith("estimated from ") and "measured here" not in said and "on this creek" not in said, (name, said)
assert "and flows measured on creeks around here · " in page["flow_row"](reach(low_from="map", low_cfs=0.8))
for name, r in dict(dam=reach(flow_from="dam", low_cfs=np.nan, low_cfs_dry=np.nan, flow_dam="High Lake"),
                    lake=reach(water_class="reservoir"),
                    none=reach(water_rule="no estimate", dry_cfs=np.nan, low_cfs=np.nan)).items():
    said = page["flow_row"](r)
    assert M.flow(r) == M.NONE and not said.startswith(("measured", "estimated")), (name, said)
# an old gauge that found its creek dry is told of beside an estimate, and measures nothing of it (handflow.once_dry())
old = types.SimpleNamespace(kind="gauge", y0=1917, y1=1961, summers=(1954, 1960))
for away, low, how in itertools.product((0.0, 0.8), (22.2, 0.02), (None, "map", "like")):
    note = handflow.once_dry(old, away, False, low)
    r = reach(low_note=note, low_from=how, low_cfs=low)
    said = page["flow_row"](r)
    assert M.flow(r) == M.GUESS and said.startswith("estimated from ") and note in said and said.count("low flow about") == 1, said
    assert said.index(note) < 330, "the gauge's words come late in the row: " + said
    assert M.may_be_less(note) == (low > 1) == ("far smaller than this estimate" in said), said
r = reach(low_note=handflow.once_dry(old, 0.0, True, 22.2), gauge_name="BIG R NR TOWN CA", gauge_share=0.1, gauge_years="1954–1960")
assert "kept flowing 10% of summers in 1954–1960; the low flow told here is the flow model's" in page["flow_row"](r), page["flow_row"](r)
r = reach(low_note=handflow.once_dry(old, 0.0, True, 22.2) + "; " + handflow.words(p("hand", days=1)), low_from="map")
assert M.flow(r) == M.HERE and page["flow_row"](r).startswith("measured here · "), page["flow_row"](r)
assert M.label(M.GUESS, M.GUESS, True) == "summer flow estimated, may be far less · temp. estimated" and M.label(M.NONE, M.GUESS, True) == M.label(M.NONE, M.GUESS)
# ... and where the low flow stands first: the closed Water section, and a drop's own popup (06_map.py's two statements, run as they stand)
s_show = pd.DataFrame([vars(reach(water_aug=17.0, tailwater=None, sid=i, low_note=n)) for i, n in enumerate((None, handflow.once_dry(old, 0.0, True, 22.2)))])
known = src[src.index("_known = pd.DataFrame("):]
env = dict(pd=pd, measuredwords=types.SimpleNamespace(**{**vars(M), "fish_label": lambda r: ""}), s_show=s_show, summer_flow=page["summer_flow"], props=s_show)
exec(known[:known.index("LBL[")], env)
assert env["_known"].hw.tolist() == [M.COMMON["hw"], "summer flow estimated, may be far less · temp. estimated"], env["_known"].hw.tolist()
drop = src[src.index('(f"summer: {r.water_class}"'):]
drop = "lambda r: " + drop[:drop.index("if isinstance(r.water_class, str)")] + ")"
say = eval(drop, dict(page, pd=pd))
assert say(reach(low_cfs=22.2, low_less=True)) == "summer: year-round (about 22 cfs typical low flow, but an old gauge found almost none)", say(reach(low_cfs=22.2, low_less=True))
assert say(reach(low_cfs=22.2)) == say(reach(low_cfs=22.2, low_less=False)) == "summer: year-round (about 22 cfs typical low flow)"
print("flow, every kind of measurement, on the stretch and off it: OK")

# ---- the summer water temperature
HOW = "estimated from elevation and stream size, ± 3 °F"
wet = lambda **k: types.SimpleNamespace(**{**dict(water_aug=17.0, tailwater=None), **k})
word = lambda r, how=HOW, on="": M.temperature_words(r, how, degf, mi, on)
assert word(wet()) == HOW and M.temperature(wet()) == M.GUESS and not own.search(word(wet()))
fit = word(wet(temp_site=True))
assert M.temperature(wet(temp_site=True)) == M.CREEK and M.temperature(wet(temp_site=False)) == M.GUESS
assert fit == "measured on this creek: the figure goes by that and by elevation and stream size", fit
log = dict(meas_c=18.0, meas_n=63, meas_summers=5, meas_y0=2012, meas_y1=2019, meas_by="USFS", meas_use=True, meas_logger=True,
           meas_logger_rel=np.nan, meas_logger_km=np.nan, meas_logger_by=None)
far = dict(meas_logger_rel=0.8, meas_logger_km=3.2, meas_logger_by="USGS")
for a, b, c in itertools.product((True, False), (True, False), ({}, far)):
    r = wet(**{**log, "meas_use": a, "meas_logger": b, **c})
    for how, on in ((HOW, ""), ("estimated for the summers of 2015–2024 from elevation and stream size, ± 3 °F; about", "the summers of 2015–2024")):
        said = word(r, how, on)
        assert M.temperature(r) == M.HERE and said.startswith("measured here: ") and not guess.search(said), said
        assert "elevation and stream size" in said or a or c, said
assert M.temperature(wet(tailwater="Big Dam", temp_site=True)) == M.NONE == M.temperature(wet(water_aug=np.nan))
# the sites the fit read, placed on the reaches: the line's own, of about its size
s = pd.DataFrame(dict(comid=[1, 1, 2, 3, np.nan], area_km2=[10.0, 60.0, 10.0, 10.0, 10.0], area_full_km2=[np.nan] * 5))
near = pd.DataFrame(dict(comid=[1, 1, 3], name=["a", "b", "c"], miss=[2.0, 9.0, 1.0], rel=[0.9, 0.3, 0.9], da_km2=[1.0, 11.0, np.nan]))
assert M.thermometers(s, near).tolist() == [True] + [False] * 4, M.thermometers(s, near)
assert not M.thermometers(s, None).any() and not M.thermometers(s, near[:0]).any()
print("water temperature: OK")

# ---- the fish
fish = lambda **k: types.SimpleNamespace(**{**dict(trout_survey=np.nan, trout_absent=np.nan, trout_found=np.nan, trout_stocked=np.nan,
                                                   trout_none=np.nan, trout_ev=None, dna_none=None, trout_water=None, brook_water=None), **k})
import troutdata
EDNA = "eDNA sample 2020-08-18: brook trout found (USFS eDNAtlas; Virginia Department of Game and Inland Fisheries)"
for k, words, few in (
        (dict(trout_survey=2015.0, trout_found=2021.0), "measured on this creek: a survey found trout in 2015", "measured, found 2015"),
        (dict(trout_absent=2014.0), "measured on this creek: a survey found no trout in 2014", "measured, none found 2014"),
        (dict(trout_survey=2008.0, trout_absent=2014.0), "measured on this creek: a survey found no trout in 2014, an earlier one found "
         "them in 2008", "measured, none found 2014"),
        (dict(trout_survey=2014.0, trout_absent=2014.0), "measured on this creek: a survey found trout in 2014", "measured, found 2014"),
        (dict(trout_none=2012.0), "measured on this creek: a survey found no trout in 2012", "measured, none found 2012"),   # (a document's)
        (dict(trout_absent=2009.0, trout_none=2012.0, trout_found=2015.0, trout_ev=EDNA), "measured on this creek: a survey found no trout "
         "in 2012", "measured, none found 2012"),
        (dict(trout_found=2020.0, trout_ev=f"VA DWR stocked it 3x in 2026 · {EDNA}"), "measured on this creek: trout DNA was in its water in 2020",
         "measured, DNA found 2020"),
        (dict(trout_stocked=2015.0, trout_ev="stocked trout caught in 2015: brown trout (CT DEEP sample)"), "measured on this creek: a survey found "
         "stocked trout alone in 2015", "measured, stocked trout 2015"),
        (dict(trout_found=2018.0, trout_ev="DNA test for rainbow trout: found, 2018 (a study)"), "measured on this creek: trout DNA was in its "
         "water in 2018", "measured, DNA found 2018"),
        (dict(dna_none=troutdata.dna_words([("brook trout", 2020, "DNA test"), ("bull trout", 2020, "DNA test")], None)),
         "measured on this creek: a DNA test found no brook trout or bull trout in 2020", "measured, DNA test 2020"),
        (dict(dna_none=troutdata.dna_words([("trout", 2012, "snorkel count")], None)), "measured on this creek: a snorkel count found no trout in "
         "2012", "measured, snorkel count 2012")):
    r = fish(**k)
    assert M.fish_words(r) == words and M.fish_label(r) == few and not guess.search(words + few), (M.fish_words(r), M.fish_label(r))
for k in ({}, dict(trout_found=2021.0), dict(trout_stocked=2026.0), dict(trout_water="wild trout water"), dict(brook_water="brook trout patch"),
          dict(trout_found=2021.0, trout_ev="iNaturalist: 3 trout sightings on this creek nearby, latest 2021")):
    r = fish(**k)
    assert not M.fish_missed(r)
    assert M.fish_words(r).startswith("estimated from ") and "measured" not in M.fish_words(r) + M.fish_label(r), M.fish_words(r)
assert M.fish_missed(fish(trout_found=2014.0, trout_ev="EPA NRSA fish sample 2014: brook trout (3)")), "a new kind of survey passes unseen"
print("fish: OK")

# ---- the stored records of a creek (surveyed()): a card says "no fish survey" only where the map holds none near it
import geopandas as gpd
from shapely.geometry import LineString, Point
import finds, troutdata as T
line = lambda y, x0, x1: LineString([(x0, y), (x1, y)])
S = gpd.GeoDataFrame(dict(sid=list("abcdefgh"), name=["Mossy Creek"] * 4 + ["Dry Run", None, "Big Lick Creek", "Mossy Creek"]),
                     geometry=[line(0, 0, 1000), line(0, 1000, 3000), line(0, 3000, 6000), line(0, 6000, 9000), line(900, 0, 1000), line(3000, 0, 500),
                               line(20000, 0, 1000), line(30000, 0, 1000)], crs=T.CRS)
def stored(*rows):
    d = pd.DataFrame([dict(dict(kind="VAFWIS observation", water="Mossy Creek", year=2025.0, species="blacknose dace, brown trout", full=False,
                                label="VA DWR record 2025"), **{k: v for k, v in r.items() if k != "at"}) for r in rows])
    return gpd.GeoDataFrame(d, geometry=[Point(*r["at"]) for r in rows], crs=T.CRS)
def cards(*rows, **k):
    near = M.surveyed(S, stored(*rows))
    return {i: M.fish(fish(near=n, **k)) for i, n in zip(S.sid, near)}
NO = "no fish survey of this creek near here in our records"
got = cards(dict(at=(500, 10)), dict(at=(500, 10), year=1994.0), dict(at=(500, 10), year=2007.0, species="american eel"))
assert got["a"] == (M.CREEK, "a survey found trout in 2025 (VA DWR, on this stretch)", "measured, found 2025"), got["a"]
assert got["b"][1] == "a survey found trout in 2025 (VA DWR, 0.3 mi away)" and got["c"][1].endswith("(VA DWR, 1.6 mi away)"), (got["b"], got["c"])
assert all(NO in got[i][1] for i in "defgh"), got       # past 3 miles, another creek, a creek with no name, the same name 19 miles off
# the newest speaks, the trout records' or the stored ones'
near = {i: n for i, n in zip(S.sid, M.surveyed(S, stored(dict(at=(500, 10)))))}["a"]
assert M.fish(fish(near=near, trout_survey=2026.0))[1] == "a survey found trout in 2026" and M.fish(fish(near=near, trout_absent=2026.0))[1] == \
    "a survey found no trout in 2026, an earlier one found them in 2025 (VA DWR, on this stretch)"
assert M.fish(fish(near=near, trout_survey=2014.0, trout_absent=2016.0))[1].startswith("a survey found trout in 2025 (")
# other fish alone: an estimate still, and the card says what the records name; a survey that took every fish speaks for a mile
eel = cards(dict(at=(500, 10), year=2007.0, species="american eel"))
assert eel["a"][0] == M.GUESS and "name no trout, the latest of 2007 (VA DWR, on this stretch)" in eel["a"][1] and NO not in eel["a"][1] and \
    eel["a"][2] == "estimated, other fish found 2007", eel["a"]
dace = cards(dict(at=(500, 10), kind="NC DEQ survey", label="NC DEQ fish sample 2012", year=2012.0, species="blacknose dace", full=True))
assert dace["a"][1] == "a survey found no trout in 2012 (NC DEQ, on this stretch)" and dace["b"][0] == M.CREEK and dace["c"][0] == M.GUESS and \
    "name no trout, the latest of 2012 (NC DEQ, 1.6 mi away)" in dace["c"][1], dace
sea = cards(dict(at=(500, 10), species="chinook salmon, o. mykiss"))["a"]
assert sea[0] == M.GUESS and "name salmon or steelhead but no resident trout" in sea[1], sea
# stocked fish alone, and the hybrids that are stocked
for sp in ("Brown Trout, Stocked", "tiger trout"):
    assert cards(dict(at=(500, 10), kind="CT DEEP survey", species=sp))["a"][2] == "measured, stocked trout 2025", sp
# an agency's records without a year: said, and not taken for a survey
wv = cards(dict(at=(500, 10), kind="WVDNR Fisheries Management Unit (copy by DPMC_GIS) survey record", label="WVDNR", year=np.nan,
                species="wild trout (species not named in table)"))["a"]
assert wv == (M.GUESS, "WVDNR Fisheries Management Unit's records of trout on this creek, which give no year", "estimated, trout on record"), wv
near = dict(list="WVDNR")
assert M.fish_words(fish(near=near, trout_found=2025.0)) == "estimated from trout seen on this creek (2025) and WVDNR's records of trout on this creek, which give no year"
assert M.fish_words(fish(near=dict(near, other=(2010, "EPA NRSA", 0.7)))) == "estimated from WVDNR's records of trout on this creek, which give no year: the dated fish " \
    "records of this creek near here name no trout, the latest of 2010 (EPA NRSA, 0.7 mi away)"
# no survey: a sighting, a museum's fish, a map of fish waters, anglers' catch, a report that names no place, a lake's
for k in ("iNaturalist (GBIF)", "GBIF record", "GBIF record (coarse)", "ODFW survey record", "report table (placed by water name)", "CDFW lake survey"):
    assert NO in cards(dict(at=(500, 10), kind=k))["a"][1], k
assert NO in cards(dict(at=(500, 10), water="Mossy Lake"))["a"][1] and M.surveyed(S, None).tolist() == [None] * 8
# the words of any of them are the row's first part, whole
for c in (got["a"], eel["a"], dace["a"], sea, wv):
    assert " · " not in c[1] and M.records(f"{'measured on this creek: ' if c[0] == M.CREEK else 'estimated from '}{c[1]} · wild trout water") == "wild trout water", c
# which reaches a record speaks for: 11_context.py's own answer (record_hits), on every kind of name
import difflib, functools, nhdline, statestreams, waternames
ctx = ast.parse(open(f"{HERE}/../scripts/11_context.py").read())
need = {"norm", "alike", "record_hits", "cut_lines", "GENERIC", "SEEN", "DNA_NONE", "whole_area"}
ns = dict(pd=pd, np=np, functools=functools, difflib=difflib, troutdata=T, nhdline=nhdline, CA=False, side_stream=waternames.side_stream,
          long_name=waternames.long_name, short_name=waternames.short_name, statestreams=statestreams, finds=finds)
exec(compile(ast.Module([n for n in ctx.body if getattr(n, "name", None) in need or isinstance(n, ast.Assign) and
                         getattr(n.targets[0], "id", None) in need], []), "11_context", "exec"), ns)
rng = np.random.default_rng(5)
NAMES = ["Mossy Creek", "North Fork Mossy Creek", "Soda Fork", "Vineager Run", "Little River", "Middle Prong Little River", None, None, "Back Creek", "Dan River"]
SAID = ["Mossy Cr", "Mossy Creek, NF", "Soda Fork South Santiam River", "Vinegar Run", "MP Little River", "", "UT Back Creek", "Dan R", "Elk Creek", None]
xy = rng.uniform(0, 14000, (240, 2))
R = gpd.GeoDataFrame(dict(sid=[f"r{i}" for i in range(240)], name=rng.choice(np.array(NAMES, object), 240), area_km2=5.0),
                     geometry=[LineString([p_, p_ + q_]) for p_, q_ in zip(xy, rng.uniform(-700, 700, (240, 2)))], crs=T.CRS)
at = np.vstack([rng.uniform(0, 14000, (200, 2)), shapely.get_coordinates(R.geometry.interpolate(.4).values[:200]) + rng.normal(0, 25, (200, 2))])
E = stored(*(dict(at=p_, water=w_) for p_, w_ in zip(at, rng.choice(np.array(SAID, object), 400)))).assign(trout=True, lake=False, wild_brook=False)
by_line = E.assign(somewhere=rng.random(400) < .5)                                 # (places taken from the creek's own line: finds.somewhere)
bare = R[R.name.isna()].reset_index(drop=True)
for on_, n_ in ((bare, 10), (R, 0)):
    a_, b_ = (len(set(finds.near_creek(on_, q_)[1])) for q_ in (E, by_line))
    assert a_ - b_ >= n_, (a_, b_)
for R, E in ((R, E), (R.assign(name_by=np.where(R.name.notna() & (rng.random(240) < .3), "state", None)), E), (R, by_line), (bare, by_line)):      # (also with names that only a state's lines give)
    h, (r_, e_, m_) = ns["record_hits"](R, E), finds.near_creek(R, E)
    a_, b_ = set(zip(h.sid, h.e)), set(zip(R.sid.to_numpy()[r_], e_))
    side = {i for i, w_ in enumerate(E.water) if w_ == "UT Back Creek"}              # (record_hits looks further for a side stream our map names)
    assert len(b_) > (1200 if R is not bare else 60) and {x for x in a_ if x[1] not in side} == {x for x in b_ if x[1] not in side} and b_ - a_ == set(), (len(a_), len(b_), list(a_ ^ b_)[:5])
print(f"the stored records of a creek, {len(b_):,} pairs as 11_context.py has them: OK")

# ---- beside the folded sections: the same as in the rows, and what most reaches say is left out of the data
for a, b in itertools.product((M.HERE, M.CREEK, M.GUESS, M.NONE), repeat=2):
    t = M.label(a, b)
    assert ("measured" in t) == ({a, b} & {M.HERE, M.CREEK} != set()) and ("estimated" in t) == (M.GUESS in (a, b)), (a, b, t)
    assert len(t) <= 40, f"too long for a phone: {t}"
assert M.COMMON["hf"] == M.fish_label(fish()) and M.COMMON["hw"] == M.label(M.GUESS, M.GUESS) == "summer flow and temperature estimated"
shell = open(f"{HERE}/../scripts/map_shell.js").read()
assert all(f'how("{k}")' in shell and f'"{k}"' in src for k in M.COMMON)
print("the words beside the sections: OK")

# ---- the files for Gaia GPS and onX keep the records alone: export.js drops the row's first words, whole
export = open(f"{HERE}/../scripts/web/lib/streams/export.js").read()
drop = re.search(r'val\(p\.tr\)\.replace\(/(.+?)/, ""\)', export).group(1)
for k in (dict(trout_survey=2015.0), dict(trout_survey=2008.0, trout_absent=2014.0), {}, dict(trout_found=2021.0), dict(trout_water="wild trout water")):
    first = M.fish_words(fish(**k))
    assert re.sub(drop, "", first) == "" and re.sub(drop, "", f"{first} · wild trout water · sample 2015") == "wild trout water · sample 2015", first
print("the exported files' trout line: OK")

# ---- the first words are no record: who reads the trout row's records reads it without them (creekfacts.py had read "no fish survey
# ... near here (2026)" as a survey of 2026 that found none, on 3,972 stretches of the Lexington map)
firsts = [M.fish_words(fish(**k)) for k in (dict(trout_found=2026.0), dict(trout_stocked=2026.0), {}, dict(trout_survey=2014.0), dict(near=dict(other=(2026, "VA DWR", 1.0))))]
for first in firsts:
    assert M.records(first) == "" and M.records(f"{first} · on Virginia's trout stocking plan · x") == "on Virginia's trout stocking plan · x", first
assert M.records(None) == "" and M.records("survey 2014: brook trout (VA DWR)") == "survey 2014: brook trout (VA DWR)"
if os.path.exists(f"{HERE}/../scripts/creekfacts.py"):      # (with the live score's cards)
    import creekfacts
    for first in firsts:
        assert creekfacts.proof(f"{first} · on Virginia's trout stocking plan (put-and-take, RBT)") == "k" and creekfacts.proof(first) is None, first
    assert creekfacts.proof(M.fish_words(fish(trout_survey=2014.0)) + " · survey 2014: brook trout (VA DWR)").startswith("f2014")
print("who reads the records reads them without the first words: OK")

# ---- the page's script is one a browser reads: a name declared twice in one function stops all of it (`known`, 2026-12-29)
import shutil, subprocess, tempfile
def fault(text):
    """What a JavaScript engine says of a script it can't read; "" where it reads it."""
    js = ('ObjC.import("Foundation"); function run(a) { try { new Function(ObjC.unwrap($.NSString.stringWithContentsOfFileEncodingError(a[0], 4, '
          'null))); return "" } catch (e) { return String(e) } }')
    with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8") as f:
        f.write(text), f.flush()
        return subprocess.run(["osascript", "-l", "JavaScript", "-e", js, f.name], capture_output=True, text=True, timeout=60).stdout.strip()
if shutil.which("osascript"):       # (a Mac's; the Linux builder has none)
    assert fault("function f() { const how = 1; { const how = 2; } }") == "" != fault("function f() { const how = 1; const how = 3; }")
    assert fault(shell) == "", f"map_shell.js: {fault(shell)}"
    print("the page's script reads: OK")
