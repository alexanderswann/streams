#!/usr/bin/env python3
"""The settings a map was built with, a standing check (2026-12-25): the states and the area-specific sources in the judged
build's area.json (00_area.py) are those its own code (its derive.py and sources.py) works out for its outline. A build that starts at a
later step reads the area.json its machine kept, and every source added to sources.py since is left out without a word: a
w_nc rebuild on settings of Dec 2 lost South Carolina's stockings and trout water classes and the wild and scenic rivers'
labels, and every other check passed it. (The drivers work the settings out again since: scripts/settings.sh.)

  area_settings.csv   map, setting, what the kept file lacks, what it has that the code doesn't give
Exit 1 when a map's kept settings differ. Read offline (the state outlines and PRISM's grid as kept).
    AUDIT_BUILD_ROOT=<root> AUDIT_TABLES=<out> python audit/scripts/area_settings.py [area ...]
"""
import csv, json, os, sys
os.environ["NET_FAIL"] = "1"
os.environ["AREA_SETUP"] = "1"
os.environ["BUILD_STAMP"] = "off"                  # a check, no build step
sys.path.insert(0, os.path.dirname(__file__))
from common import BROOT, NAMES, TABLES
sys.path.insert(0, f"{BROOT}/scripts")               # the judged build's own code
KEYS = ("states", "sources", "bathymetry", "lake_states", "gnis_states", "counties")

rows, bad = [], 0
for area in sys.argv[1:] or NAMES:
    os.environ["AREA"] = area
    with open(f"{BROOT}/data/derived/{area}/_shared/area.json") as f:
        kept = json.load(f)
    import config, derive                                             # noqa: E402  (after AREA is set; AREAS holds every map)
    now = derive.settings(area, config.AREAS.get(area) or config.NEW_AREAS[area], need_hu4=False)
    out = []
    for k in KEYS:
        a, b = set(kept.get(k) or ()), set(now[k])
        if a != b:
            out.append((k, " ".join(sorted(b - a)), " ".join(sorted(a - b))))
    rows += [(area, *r) for r in out]
    bad += bool(out)
    print(f"{area}: " + ("ok" if not out else "; ".join(
        f"{k}" + (f" lacks {l}" if l else "") + (f" has {h}, which the code doesn't give" if h else "") for k, l, h in out)))
with open(f"{TABLES}/area_settings.csv", "w", newline="") as f:
    csv.writer(f).writerows([("map", "setting", "lacks", "no longer given"), *rows])
if bad:
    print(f"FAIL: {bad} map(s) built with settings its code no longer works out: 00_area.py, then the steps from 11_context.py on")
sys.exit(bool(bad))
