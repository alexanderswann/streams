"""The cards say measured or estimated (scripts/measuredwords.py; the user, 2026-12-29), for the flow, the summer water
temperature and the fish. The class, not one creek: every kind of measurement the map's steps leave on a stretch, on the
stretch or up or down its creek, in the words handflow.py and 06_map.py really write. A stretch with a measurement of its
own never reads "estimated", in no part of the row, and one without never reads "measured here"; a dam's stretch with no
figure says neither; a sighting or a stocking list is no survey. The words beside the card's folded sections agree with
the rows', and nothing here moves a figure."""
import ast, itertools, os, re, sys, types
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, f"{HERE}/../scripts")
import handflow, measuredwords as M
from units import degf, mi

src = open(f"{HERE}/../scripts/06_map.py").read()
WANT = {"cfs", "gauge_label", "water_word", "peers", "peers_of", "trout_why", "flow_who", "nhd_tag", "summer_flow", "model_flow",
        "low_line", "gauge_words", "dam_words", "card_flow", "flow_row"}
page = {"pd": pd, "re": re, "THIS_YEAR": 2026, "FLOW_DRIES": True, "LBL": {"flow": "TNC Natural Flows model"},
        "statehydro": types.SimpleNamespace(label=lambda b: b), "measured": M}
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
assert "and flows USGS measured on creeks around here · " in page["flow_row"](reach(low_from="map", low_cfs=0.8))
for name, r in dict(dam=reach(flow_from="dam", low_cfs=np.nan, low_cfs_dry=np.nan, flow_dam="High Lake"),
                    lake=reach(water_class="reservoir"),
                    none=reach(water_rule="no estimate", dry_cfs=np.nan, low_cfs=np.nan)).items():
    said = page["flow_row"](r)
    assert M.flow(r) == M.NONE and not said.startswith(("measured", "estimated")), (name, said)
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
        (dict(dna_none="DNA test for brook trout and bull trout: not found, 2020"),
         "measured on this creek: a DNA test found no brook trout or bull trout in 2020", "measured, DNA test 2020"),
        (dict(dna_none="snorkel count for trout: not found, 2012"), "measured on this creek: a snorkel count found no trout in "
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

# ---- the first words are no record: who reads the trout row's records reads it without them
import creekfacts
for first in (M.fish_words(fish(trout_found=2026.0)), M.fish_words(fish(trout_stocked=2026.0)), M.fish_words(fish())):
    assert creekfacts.proof(f"{first} · on Virginia's trout stocking plan (put-and-take, RBT)") == "k" and creekfacts.proof(first) is None, first
assert creekfacts.proof(M.fish_words(fish(trout_survey=2014.0)) + " · survey 2014: brook trout (VA DWR)").startswith("f2014")
print("who reads the records reads them without the first words: OK")
