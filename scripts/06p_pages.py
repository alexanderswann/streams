"""The area's two map pages, stream_map_3d.html and stream_map.html (pages.py), from the page code in scripts/ and the
map 06_map.py has built: seconds. Run with AREA=<area>, after 06_map.py (the drivers run it last, run_late.sh), or on
its own after a change to the page code only (tools/overview/batch.sh 06p_pages <maps>: the user's split of the map
step, 2026-12-02). 06_map.py wrote the pages at its end until then; these are the same bytes."""
import os, time
from config import MAP_OUT, AREA, AREA_TITLE, ROOT, SHARED
import pages, todaylive

t0 = time.time()
assert os.path.exists(f"{MAP_OUT}/map3d_core.js"), f"{MAP_OUT}: no map3d_core.js: run 06_map.py first"
# the "Today" choice's data (prototype: the maps with a file in data/today), made again when what it reads is newer
todaylive.refresh(MAP_OUT, SHARED, f"{ROOT}/data/today/{AREA}.json")
for p in pages.write(MAP_OUT, AREA_TITLE):
    print(f"{os.path.relpath(p, os.path.dirname(MAP_OUT))}: {os.path.getsize(p):,} bytes")
print(f"pages written in {time.time() - t0:.1f} s")
