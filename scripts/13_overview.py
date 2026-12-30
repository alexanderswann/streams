"""The map of all areas: output/index.html and overview.pmtiles (frontmap.py). No AREA needed; run it after any area's
06_map.py. OVERVIEW_MAPS="<map> <map>": those maps alone (the test site's front page, tools/test_site/deploy.sh).

Every built area's drainage outlines, main rivers (order 4 and up) and long trail on one map, over terrain shading and
place labels, from the overview.json each 06_map.py writes. It is a MapLibre map (since 2026-12-29; Leaflet before, with
everything inside the page), and the same map all the way in: near a region its creeks come from its own map.pmtiles,
and its full map opens in place (lib/streams/onemap.js). The Open Graph tags in its head give links to it the preview
card, a screenshot of the site that 15_preview.py takes (output/preview.jpg, published next to it).

It is also the web app's start page (2026-11-24): weblib.install() puts sw.js, offline.js, the manifest, the icons and
lib/ into output/, where publish_site.sh takes them from. With no connection it shows the saved USGS topo, and the list
marks the areas saved on the device.
"""
import json, os, datetime as dt
from config import AREAS, ROOT
import frontmap, tiles, weblib

OUT = f"{ROOT}/output"
areas = []
only = os.environ.get("OVERVIEW_MAPS", "").split()
for key in AREAS:
    if only and key not in only:
        continue
    if AREAS[key].get("hidden"):     # built and kept, but not shown (config.py: the Adirondack maps since 2026-11-20)
        continue
    p = f"{OUT}/{key}/overview.json"
    if os.path.exists(p) and os.path.exists(f"{OUT}/{key}/stream_map.html"):
        with open(p) as f:
            a = json.load(f)
        a["built"] = dt.datetime.fromtimestamp(os.path.getmtime(f"{OUT}/{key}/stream_map.html")).strftime("%Y-%m-%d")
        a["core"] = tiles.load_js(f"{OUT}/{key}/map3d_core.js")
        areas.append(a)
if not areas:
    raise SystemExit("no area has an overview.json yet: run 06_map.py for one first")
# the credits page beside this one, credits.html (credits.py: every source the maps use, its terms and the maps it
# covers); a download address or a waterfall guide with no entry there gets a NOTE in the log
import credits
credits.write(f"{OUT}/credits.html")

n = frontmap.tiles(areas, f"{OUT}/{frontmap.TILES}")
print(f"{OUT}/{frontmap.TILES}: {os.path.getsize(f'{OUT}/{frontmap.TILES}') / 1e6:.2f} MB, " + ", ".join(f"{v:,} {k}" for k, v in n.items()))
L = [frontmap.listed(a) for a in areas]
# the Copernicus credit (flowlib.SENTINEL_CREDIT): every area keeps the greenness (late_summer_green, 2026-12-10)
from flowlib import SENTINEL_CREDIT
# the preview picture's time in its link: a new picture, a new link (apps keep the old card otherwise)
pv = f"{OUT}/preview.jpg"
html = frontmap.page(L, weblib.head(""), str(int(os.path.getmtime(pv))) if os.path.exists(pv) else "0", SENTINEL_CREDIT)
html = weblib.localize(html, "")     # no script or stylesheet from elsewhere
with open(f"{OUT}/index.html", "w", encoding="utf-8") as f:
    f.write(html)
print(f"{OUT}/index.html: {len(areas)} areas ({', '.join(a['key'] for a in areas)}), {len(html) / 1e3:.0f} KB")
n_web = weblib.install(OUT)          # sw.js, offline.js, the manifest, the icons and lib/ beside it (only what changed)
if n_web:
    print(f"{OUT}: {n_web} web app files written (sw.js, offline.js, manifest, icons, lib/)")
