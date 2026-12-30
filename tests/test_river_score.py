"""The rivers' part of the fish score (scoring.RIVER_SCORE), a proposal kept off until the user has chosen: off, nothing changes; on, shade and the
valley's side give way to the water's temperature on a wide river, and the state's class of trout water closes part of what is left to 100."""
import os, sys
os.environ.setdefault("AREA", "la")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import numpy as np, scoring, troutdata as T

assert scoring.RIVER_SCORE == "off"          # (no map reads it before the user has seen it)
sq = 2.589988
assert scoring.shade_counts([1, 10 * sq, 100 * sq, 2707 * sq]).round(3).tolist() == [1, 1, 0, 0]
assert abs(float(scoring.shade_counts(np.sqrt(1000) * sq)) - 0.5) < 1e-3          # half way by the log
for label, step in (("Wyoming trout stream, blue ribbon: brook trout, brown trout (WGFD): Snake River", 3), ("Wyoming trout stream, green ribbon: brook trout (WGFD)", 0),
                    ("Blue Ribbon trout stream: 600 lb or more of trout a mile (WGFD): SNAKE RIVER", 3), ("Red Ribbon trout stream: 300-599 lb of trout a mile (WGFD)", 2),
                    ("Class A wild trout stream (brown trout) (PFBC): Penns Creek", 3), ("Wild trout stream, class I (brook trout) (VA DWR)", 3),
                    ("Wild trout stream, class II (brown, rainbow trout) (VA DWR)", 2), ("Wild trout stream, class IV (brook trout) (VA DWR)", 0),
                    ("Natural trout water, class VI (VA DEQ): South River", None), ("Wild trout stream: natural reproduction (PFBC)", None), (None, None)):
    assert T.trout_class(label) == step, label
assert scoring.CLASS_LIFT[3] > scoring.CLASS_LIFT[2] > 0 and not {0, 1} & set(scoring.CLASS_LIFT)      # no class takes anything off
print("test_river_score: ok")
