"""A creek's late-summer low flow can't be over its yearly mean, and over 55 % of it is suspicious off spring creeks
(audit/scripts/low_vs_mean.py; Crystal Creek on the Jackson map read 54.5 and 50.9 cfs, 2026-12-29)."""
import os, sys
import numpy as np, pandas as pd

sys.path.insert(0, f"{os.path.dirname(os.path.realpath(__file__))}/../audit/scripts")
import low_vs_mean

t = pd.DataFrame([  # low, mean, limestone, class
    (54.5, 50.9, 0.0, "year-round"), (6.0, 10.0, 0.0, "year-round"), (6.0, 10.0, 0.8, "year-round"), (2.0, 10.0, 0.0, "year-round"),
    (0.02, 0.01, 0.0, "year-round"), (54.5, 50.9, 0.0, "reservoir"), (np.nan, 5.0, 0.0, "year-round"), (5.0, np.nan, 0.0, "year-round")],
    columns=["low_cfs", "q_ann_cfs", "carb_ws", "water_class"])
above, high = low_vs_mean.check(t)
assert above.tolist() == [True] + [False] * 7, above.tolist()
assert high.tolist() == [True, True] + [False] * 6, high.tolist()       # (a limestone spring creek runs even)
old = low_vs_mean.check(t.rename(columns={"low_cfs": "dry_cfs"}).drop(columns="carb_ws"))
assert old[0].tolist() == above.tolist() and old[1].tolist() == [True, True, True] + [False] * 5
print("low flow against the mean flow: OK")
