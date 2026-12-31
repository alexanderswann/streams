"""audit/scripts/warm_waters.py: which reaches the state's list covers."""
import os, sys
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "audit", "scripts"))
import pandas as pd
import warm_waters as W

t = pd.read_csv(W.LIST)
assert set(t.season) == {"all year", "June to September", "none"} and t.name.notna().all() and t.limits.notna().all()
q = lambda n, x, y: (lambda i: None if i < 0 else t.limits[i])(W.listed([n], [x], [y], t)[0])
assert q("Otter Creek", -73.05, 43.60) is None                              # above Proctor: cold water
assert q("Otter Creek", -73.15, 43.90).startswith("Proctor") and q("Otter Creek", -73.17, 44.055) is None and q("Otter Creek", -73.25, 44.15).startswith("Huntington")
assert q("Bartlett Brook", -73.21, 44.42) == "South Burlington" and q("Bartlett Brook", -72.77, 43.75) is None      # (another of the name)
assert q("Lemon Fair River", -73.2, 43.9) == "whole river" and q("New Haven River", -73.1, 44.1) is None and q("Winooski River", -72.8, 44.3) is None
print("test_warm_waters: ok")
