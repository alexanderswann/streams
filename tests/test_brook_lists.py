"""Which lists make a reach wild brook trout water (brookpatches.brook_lists), what they still say on the card, and that no list says it of a
river (scoring.brook_water): Wyoming's list of five trout had sized the Snake River for brook trout (2026-12-29)."""
import os, sys
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import numpy as np, pandas as pd
import brookpatches as B, scoring

SNAKE = "Wyoming trout stream, blue ribbon: brook trout, brown trout, lake trout, mountain whitefish, snake river cutthroat (WGFD): Snake River"
WHITEFISH = "Wyoming trout stream, green ribbon: brook trout, mountain whitefish (WGFD): Trail Creek"
CLASS_A = "Class A wild trout stream ({} trout) (PFBC): Slate Run"
ALONE, MIXED = f"{B.BEFORE}: brook trout only", f"{B.BEFORE}: brook trout with other trout"
VT, VT_ALONE = "Mixed wild trout water: Vermont Fish & Wildlife, sampled 2010", "Wild brook trout water: Vermont Fish & Wildlife"

# ---- what a designation says ----
for label, wild, want in ((SNAKE, True, (True, True, True)), (WHITEFISH, True, (True, True, False)), (CLASS_A.format("brook"), True, (True, True, False)),
                          (CLASS_A.format("mixed brook/brown"), True, (True, True, True)), (CLASS_A.format("brown"), False, (True, False, True)),
                          (ALONE, True, (True, True, False)), (MIXED, True, (True, True, True)), (VT, True, (True, True, True)), (VT_ALONE, True, (True, True, False)),
                          (f"{B.EXPECTED}: with rainbow trout; on surveys from before 2014", True, (True, True, True)),
                          (f"{B.EXPECTED}: brook trout only", True, (True, True, False)), ("Brook trout stream (MassWildlife, 2017)", True, (True, True, False)),
                          ("Wild trout stream: natural reproduction (PFBC): Slate Run", False, (False, False, False))):
    assert B.names_trout(label, wild) == want, (label, B.names_trout(label, wild))

# ---- the reaches ----
small, big = B.SHARED_KM2 - 1, B.SHARED_KM2 + 1
def read(*lists, km2=small):
    """(brook_water, brook_among) of one reach that reads these designations: (label, wild_brook, whether an area)."""
    t = pd.DataFrame([dict(sid="a", label=l, wild_brook=w, broad=b) for l, w, b in lists] + [dict(sid="z", label=ALONE, wild_brook=True, broad=True)])
    water, among = B.brook_lists(t, pd.Series(["a", "z", "none"], name="sid"), [km2, 5.0, 5.0])
    assert water.tolist()[1:] == [ALONE, None] or pd.isna(water[2]) and water[1] == ALONE
    assert pd.isna(among[1]) and pd.isna(among[2])
    return tuple(None if pd.isna(x) else x for x in (water[0], among[0]))
a_brook, a_mixed, a_brown = (CLASS_A.format(x) for x in ("brook", "mixed brook/brown", "brown"))
line, area = (lambda l, w=True: (l, w, False)), (lambda l, w=True: (l, w, True))
assert read(line(SNAKE), km2=7000) == (None, SNAKE)                                          # the Snake River: no brook trout water, its words stay
assert read(line(SNAKE)) == (SNAKE, None)                                                    # a small creek so listed is, on most creeks surveyed
assert read(line(a_brook), km2=big) == (a_brook, None) and read(area(ALONE), km2=big) == (ALONE, None)
assert read(line(a_mixed), km2=big) == (None, a_mixed) and read(area(MIXED), km2=big) == (None, MIXED) and read(area(MIXED)) == (MIXED, None)
assert read(line(WHITEFISH), km2=big) == (WHITEFISH, None)                                   # whitefish are no trout
assert read(line(a_brown, False), area(MIXED)) == (None, MIXED) == read(line(a_brown, False), area(ALONE))[:1] + (MIXED,)     # its own list goes first
assert read(line(a_brown, False), area(ALONE)) == (None, ALONE)
assert read(line(a_brook), area(MIXED), km2=big) == (a_brook, None)
assert read(line("Wild trout stream: natural reproduction (PFBC): Slate Run", False), area(MIXED)) == (MIXED, None)          # ... where it says which trout
assert read(line("Brook trout habitat (fish observed; ODFW Fish Habitat Distribution)"), line("Rainbow trout habitat (fish observed; ODFW Fish Habitat Distribution)", False),
            km2=big)[0] is None                                                              # one list a species: they speak together
assert read(area(ALONE), area(VT), km2=big) == (None, ALONE) and read(area(VT)) == (VT, None)
assert read(line(a_brown, False)) == (None, None)
south = pd.DataFrame([dict(sid=x, label=MIXED, wild_brook=True, broad=True) for x in ("nc", "va")])                          # over 5 sq mi in the southern states: rainbow trout water
assert B.brook_lists(south, pd.Series(["nc", "va"], name="sid"), [20.0, 20.0], [B.SHARED_SOUTH_KM2, B.SHARED_KM2])[0].isna().tolist() == [True, False]
none = B.brook_lists(pd.DataFrame(columns=["sid", "label", "wild_brook", "broad"]), pd.Series(["a"], name="sid"), np.nan)
assert all(x.isna().all() for x in none)
drops = B.brook_lists(pd.DataFrame(dict(did=["d"], label=[a_mixed], wild_brook=[True], broad=[False])), pd.Series(["d"], name="did"), np.nan)
assert drops[1][0] == a_mixed                                                                # (a drop's own reading: its reach's stands for it)

# ---- the card keeps every word ----
s = pd.DataFrame(dict(sid=["snake", "patch", "creek"], trout_water=[SNAKE, "Wild trout stream (PFBC)", ALONE], brook_water=[None, None, ALONE], brook_among=[SNAKE, MIXED, None],
                      trout_water_2024=[SNAKE, "Wild trout stream (PFBC)", None], brook_water_2024=None, brook_among_2024=[SNAKE, f"{B.EXPECTED}: with brown trout", None],
                      brook_list=[SNAKE, None, None], spp_found=["brook", "brook", "brook"], brook_found=None))
assert B.words(s)[1].tolist() == [SNAKE, f"{B.EXPECTED}: with brown trout", B.DROPPED]
assert B.words(s.drop(columns=[c for c in s if "2024" in c]))[1].tolist() == [SNAKE, MIXED, ALONE]

# ---- the score: no list says it of a river, a survey of the last ten years does ----
year, river = scoring.THIS_YEAR, scoring.BROOK_RIVER_KM2
s = pd.DataFrame([(river - 1, a_brook, None), (river, a_brook, None), (river, None, year - 3), (river, None, year - 30), (river - 1, None, year - 30), (river - 1, None, None)],
                 columns=["area_km2", "brook_water", "brook_found"]).assign(trout_absent=np.nan)
assert np.asarray(scoring.brook_water(s), bool).tolist() == [True, False, True, False, True, False]
arm = s[:1].assign(area_km2=2.0, river_km2=river)                                            # a side channel is its river
assert not np.asarray(scoring.brook_water(arm), bool).any()
print("test_brook_lists: ok")
