"""What 06_map.py gives a creek is on its card, and the "Soil" and "Water class" lines are short and in plain words.
    .venv/bin/python tests/test_card_lines.py"""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/scripts")
os.environ.setdefault("AREA", "central_vt")
import numpy as np
import pages, soils, waterclass

read = lambda f: open(f"{ROOT}/scripts/{f}", encoding="utf-8").read()
page = "\n".join(read(f) for f in pages.PAGE_FILES)

# ---- 1. every key 06_map.py gives a reach is read by the pages, or stands here with the reason ----
NOT_READ = {"sa": "stocked_scores.csv alone"}
src = read("06_map.py")
i = src.index("props = pd.DataFrame({")
keys = set(re.findall(r'^    "(\w+)":', src[i:src.index("\n}", i)], re.M)) | set(re.findall(r'^\s*props\["(\w+)"\]\s*=', src, re.M))
assert len(keys) > 40 and {"so", "uc", "bk", "flags"} <= keys, sorted(keys)
missing = {k for k in keys if not k.startswith("_") and not re.search(rf'\bp\.{k}\b|\bhow\("{k}"\)', page)}
assert missing == set(NOT_READ), f"on no card: {sorted(missing - set(NOT_READ))}; read after all: {sorted(set(NOT_READ) - missing)}"
# ... and a row of the old page's card (map_drainages.js, which nobody sees) is on the new one's too
rows = lambda t: set(re.findall(r"<tr><td>([A-Z][^<$]+)</td>", t))
assert rows(read("map_drainages.js")) <= rows(page), rows(read("map_drainages.js")) - rows(page)

# ---- 2. each in its group of the phone card ----
shell = read("map_shell.js")
group = lambda name: shell[shell.index(f'sec("{name}"'):].split("sec(", 2)[1]
assert 'rowOf(tbl, "Soil")' in group("Water") and 'rowOf(tbl, "Water class")' in group("Trout")

# ---- 3. the soil ----
S = lambda *a: soils.card(*a, *[np.nan] * (5 - len(a)))
assert S("Poorly drained silt loam (Cabot) · water table from 0.6 ft", "Poorly drained", 18) == "Silt loam, drains poorly · groundwater 0.6 ft down at its highest"
assert S("Well drained loam (Ericson family) · bedrock from 2.6 ft", "Well drained", np.nan, 80) == "Loam, drains well · bedrock 2.6 ft down in places"
assert S("Excessively drained stratified very stony sand to very gravelly sandy loam (A (b) c) · water table at the surface", "Excessively drained", 0) == \
    "Layers of very stony sand to very gravelly sandy loam, drains very fast · groundwater up to the surface at times"
assert S("Well drained", "Well drained", 300) == "Drains well" and S("Very channery loam (X)", None) == "Very stony loam"
assert S("Unweathered bedrock (Rock outcrop) · bedrock at the surface", None, np.nan, 0, 60) == "Bedrock · 60 % bare rock"
assert S("Stratified g to sand (Riverwash)", None) == "Layers of gravel to sand" and S("Well drained fragmental material (Rubble land)", "Well drained") == "Loose stones, drains well"
assert S("Well drained gravelly medial loam (X)", "Well drained") == "Gravelly ashy loam, drains well" and S("Very parachannery loam (X)", None) == "Very stony loam"
assert S("Material (Urban land)", None) is None and S("Variable (Fluvents)", None) is None and S(None, None) is None and S(np.nan, np.nan) is None
assert set(soils.DRAINS) == {"Excessively drained", "Somewhat excessively drained", "Well drained", "Moderately well drained", "Somewhat poorly drained",
                             "Poorly drained", "Very poorly drained", "Subaqueous"}            # every class on the 14 maps, 2026-12-30

# ---- 4. the class: every one on the 14 maps (2026-12-30) with no code in it, under 100 characters ----
W = lambda x, trout=False: waterclass.card(x, trout)
SEEN = ["Cold freshwater habitat, COLD (Basin Plan)", "Spawning, reproduction and early development, SPWN (Basin Plan)", "Trout resource protection watershed (NCWRC)",
        "Cold-water aquatic life use (WY DEQ)", "Designated use CWF: cold water fishes (PA DEP Chapter 93)", "Designated use TSF: trout stocking (PA DEP Chapter 93)",
        "Designated use HQ-TSF: high quality-trout stocking (PA DEP Chapter 93)", "Existing use CWF (PA DEP Chapter 93)", "Stockable trout water, class V (VA DEQ)",
        "Stockable trout water, class V; Exceptional State Water (Tier III) (VA DEQ)", "Trout water, high likelihood (WVDNR's trout distribution)",
        "Secondary trout stream: stocked trout, little or no reproduction (GA EPD)", "Bull trout spawning and juvenile rearing water (OR DEQ fish use)",
        "Special fishing rules: CCR title 14, 7.40(b)(23)(A) (CDFW)", "No trout present (WGFD stream class)", "Wilderness trout stream: wild brook trout (PFBC)",
        "National Wild and Scenic River: recreational, fishery an outstanding value", "State Scenic Waterway (OPRD)", "Trout natural water: reproducing trout (SC water class)",
        "Trout put-grow-take water (SC water class)", "Tennessee State Scenic River, class Class I Natural River Area", "Broodstock Atlantic salmon stocked water (CT DEEP)"]
for x in SEEN:
    y = W(x)
    assert y and len(y) < 100 and not re.search(r"\b(?:COLD|SPWN|CWF|TSF|HQ|CCR)\b|Designated use|class Class", y), (x, y)
assert W(SEEN[4]) == "Protected for cold-water fish (PA DEP)" and W("Designated use CWF: cold water fishes (PA DEP Chapter 93; section 4)") == "Protected for cold-water fish (PA DEP; section 4)"
assert W("A class nobody listed (X)") == "A class nobody listed (X)" and W(None) is None and W(np.nan) is None and W("") is None
assert W("Yellowstone cutthroat trout may spawn here from about May 1, last fry out of the gravel by about Oct 31 (Idaho DEQ, 2014)") == \
    "Yellowstone cutthroat trout may spawn here from about May 1; the fry leave the gravel by about Oct 31 (Idaho DEQ, 2014)"
# "no trout present" and a find or a trout water never stand on one card; what else the line says stays
assert W(SEEN[14], True) is None and W(SEEN[14] + "; Yellowstone cutthroat trout may spawn here (Idaho DEQ, 2014)", True) == "Yellowstone cutthroat trout may spawn here (Idaho DEQ, 2014)"
print("test_card_lines: ok")
