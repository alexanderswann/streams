"""One file with every area in it, to send to a phone: output/stream_maps_all.html. No AREA needed; run it after
the areas' 06_map.py (it reads each area's overview.json, map3d_data.js and map3d_layers.js: the layers only the 3D map
draws, inline in stream_map_3d.html until 2026-11-25).

output/index.html (13_overview.py) is only a front page: it opens each area's own map from the folders beside it,
so sent to a phone by itself it has nothing behind its links. This file carries the detail inside it instead. It
opens as the same map of all areas; zoom into an area and that area's layers are unpacked from the file: every
stream reach with the popup of the full map (fish score and standing, summer flow, access, sun and water
temperature, trout records, notes). Like every map here it opens with streams, drainages, the long trail, terrain
shading and place labels only; drops and waterfalls, trailheads and parking, trails and dirt roads, gauges and road
closures, trout records, and lakes (where built: fish records, access, measured depths) each have a switch in the panel. Each area's data sits in the page as gzip (about a
fifth of its size) and is unpacked only when you go there, so the file is tens of MB instead of the 200+ MB of the
six full maps, and a phone holds one or two areas at a time.

Not in it, to keep it that size: the hillshade, fire perimeters, land-status and trout-water outlines, drainage
fork outlines, labels that bend along creeks and trails, the 3D view and the creek profiles. Those are in the
per-area maps. The map library is inside too (MapLibre, 2026-12-29; Leaflet from the network before); the base map
needs a connection. The page itself is portable.html.
"""
import base64, gzip, json, os, datetime as dt
from config import AREAS, ROOT, worked_out
import pages         # map_score.js as the pages carry it (score_js)

OUT = f"{ROOT}/output"
SITE = "https://alexanderswann.github.io/streams/"    # the website (publish_site.sh; 15_preview.py's SITE)
CORE = ["streams", "streams_lake", "drops", "falls", "parking", "gauges", "closures", "trout", "lakes", "lake_depth"]
EXTRA = ["trails", "roads"]


def pack(obj):
    return base64.b64encode(gzip.compress(json.dumps(obj, separators=(",", ":")).encode(), 9)).decode()


areas, blobs, sizes = [], [], []
for key in AREAS:
    if AREAS[key].get("hidden"):     # built and kept, but not shown (config.py: the Adirondack maps since 2026-11-20)
        continue
    p, q = f"{OUT}/{key}/overview.json", f"{OUT}/{key}/map3d_data.js"
    if not (os.path.exists(p) and os.path.exists(q)):
        continue
    with open(p) as f:
        a = json.load(f)
    with open(q) as f:
        s = f.read()
    d = json.loads(s[s.index("{"):s.rindex("}") + 1])
    # the layers only the 3D map draws: map3d_layers.js (06_map.py, 2026-11-25); before, inline in the 3D page
    p3 = f"{OUT}/{key}/map3d_layers.js"
    if not os.path.exists(p3):
        p3 = f"{OUT}/{key}/stream_map_3d.html"
    if os.path.exists(p3):
        with open(p3) as f:
            h = f.read()
        mark = "Object.assign(window.MAP3D, "
        if mark in h:
            d.update(json.JSONDecoder().raw_decode(h, h.index(mark) + len(mark))[0])
    lbl = d.get("lbl") or {}
    a.update(built=dt.datetime.fromtimestamp(os.path.getmtime(q)).strftime("%Y-%m-%d"), long_trail=lbl.get("long_trail"),
             closures_fetched=d.get("closures_fetched"), credits=lbl.get("credits"), acc_asof=lbl.get("acc_asof"),
             **({"stale": lbl["stale"]} if lbl.get("stale") else {}))    # layers read from a saved copy (06_map.py)
    # the trout calendar's per-reach terrain horizon and time zone (cz, 06_map.py since 2026-11-24) stay out: this map
    # has no calendar (map_calendar.js is the area pages' only), and they would add about 1.5 MB packed over 8 maps; so
    # do the reaches' trout species (sp, 2026-11-25), which only the area pages' species filter reads (map_filter.js),
    # and an unnamed reach's creek profile (pu, 2026-11-30): this map's stream popups link no profile
    for k_ in ("streams", "streams_lake"):
        for f_ in (d.get(k_) or {}).get("features", []):
            f_["properties"].pop("cz", None)
            f_["properties"].pop("sp", None)
            f_["properties"].pop("ssp", None)
            f_["properties"].pop("spn", None)
            f_["properties"].pop("pu", None)
    core, extra = pack({k: d.get(k) for k in CORE}), pack({k: d.get(k) for k in EXTRA})
    blobs.append(f'<script type="text/plain" id="core-{key}">{core}</script>\n<script type="text/plain" id="extra-{key}">{extra}</script>')
    sizes.append((key, len(core) / 1e6, len(extra) / 1e6))
    areas.append(a)
if not areas:
    raise SystemExit("no area has an overview.json and map3d_data.js yet: run 06_map.py for one first")

# the page (portable.html), with everything it needs inside: MapLibre and the labels' font from the site's lib/ (weblib.py)
_file = lambda f_: open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f_), encoding="utf-8").read()
LIB = "web/lib/maplibre-gl-5.24.1/maplibre-gl"
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "web/lib/glyphs/Noto-Sans-Medium/0-255.pbf"), "rb") as f:
    glyphs = base64.b64encode(f.read()).decode()
from flowlib import SENTINEL_CREDIT      # the Copernicus credit: every area keeps the greenness (2026-12-10)
html = _file("portable.html")
for k_, v_ in {"__MAPLIBRE_CSS__": _file(LIB + ".css"), "__MAPLIBRE_JS__": _file(LIB + ".js"), "__GLYPHS__": glyphs,
               "__SCORE_JS__": pages.score_js(),            # the fish score's breakdown in the popups
               "__SPECS_JS__": _file("map_specs.js"),            # the specs line in the popups (no "Similar streams")
               "__LAYER_ORDER_JS__": _file("layer_order.js"),    # the switches' order
               "__SITE__": SITE, "__SENTINEL__": " · " + SENTINEL_CREDIT,
               "__AREAS__": json.dumps(areas, separators=(",", ":")), "__BLOBS__": "\n".join(blobs)}.items():
    assert k_ in html, f"portable.html has no {k_}"
    html = html.replace(k_, v_)
path = f"{OUT}/stream_maps_all.html"
with open(path, "w", encoding="utf-8") as f:
    f.write(html)
print(f"{path}: {len(areas)} areas, {len(html) / 1e6:.1f} MB")
print("  packed MB (streams and points / trails and roads): " + ", ".join(f"{k} {c:.1f} / {e:.1f}" for k, c, e in sizes))
