"""troutdata.label_rank: which designation a popup names where several lie on one line (2026-12-25)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from troutdata import label_rank as r
want = [("Class A wild trout stream (brown trout) (PFBC)", 0), ("Wild trout stream, class II (VA DWR)", 0),
        ("Wild trout stream: natural reproduction (PFBC)", 1), ("Primary trout stream: self-sustaining trout (GA)", 1),
        ("Yellowstone cutthroat trout population (WY)", 1), ("Coastal cutthroat trout habitat (ODFW)", 1),
        ("Coastal cutthroat trout, presumed (ODFW)", 2), ("Catch-and-Release All Tackle (PFBC)", 2),
        ("Existing use HQ-CWF: designated class a wild trout (PA DEP Chapter 93)", 3),
        ("Designated use HQ-CWF: high quality-cold water fishes (PA DEP Chapter 93)", 4), ("Trout waters, class Tr (NC DEQ)", 4),
        ("Trout water, designated use B2 : entire auid (WV)", 4), ("Naturally reproducing trout stream (TDEC use class)", 1)]
for d, k in want:
    assert r(d) == k, (d, r(d), k)
# the existing use before the designated one, whichever comes first in the list
assert sorted(["Designated use TSF: trout stocking (PA DEP Chapter 93)", "Existing use CWF (PA DEP Chapter 93)"], key=r)[0].startswith("Existing")
print("label rank: ok")
