"""The front page of the one map (13_overview.py; the user, 2026-12-29: "i want to not use leaflet at all, i want it all
to be map libre, the zooming into a region is clunky and i want to fix that"):
  index.html         the list of maps and the map of the whole country, a small page (it carried every region's outlines and
                     rivers itself until then: 21 MB). The list is in the page as it is, so it can be read and tapped before
                     any script has run; lib/streams/onemap.js makes the map, and opens a region in that same map as you
                     come near it. A region's own page takes the list and the regions (#om-front, #om-areas) from here once
                     you leave the region.
  overview.pmtiles   what the map draws before a region's own tiles take over: every region's drainage outlines, main
                     rivers (order 4 and up), long trail and drainage names, zooms 0-6 (deeper zooms reuse 6), from the
                     overview.json each 06_map.py writes. Read by byte ranges, a few KB at a time.
"""
import html as H, json, os, re
import numpy as np
from shapely.geometry import MultiLineString, Point, shape
from shapely.ops import linemerge

import tilelib

HERE = os.path.dirname(os.path.abspath(__file__))
TILES = "overview.pmtiles"
MAXZ = 6
RIVER_Z = {7: 0, 6: 2, 5: 4, 4: 5}            # a river's first zoom by its order (7 and over: 7)
NAME_KM2 = 60                                 # a drainage is named from this size, as on the old page


def darks(a):
    """{drainage: its label's colour} as the region's map has it (map3d_core.js: dark), else the colour darkened."""
    kept = {d["name"]: d.get("dark") for d in (a.get("core") or {}).get("drains", [])}
    dim = lambda h: "#" + "".join(f"{int(int(h[i:i + 2], 16) * 0.685 + 0.5):02x}" for i in (1, 3, 5))
    return {d["name"]: kept.get(d["name"]) or dim(d["color"]) for d in a["drains"]}


def widths(src=None):
    """map3d.html's stream widths by zoom on the 2D map (ZW), read from its code, so a region's creeks are drawn as wide
    before it opens as after."""
    src = src if src is not None else open(os.path.join(HERE, "map3d.html"), encoding="utf-8").read()
    m = re.search(r"const ZW = (?:FLAT \? )?(\[\[.*?\]\])\s*[;:]", src, re.S)
    if not m:
        raise SystemExit("frontmap.widths: map3d.html has no `const ZW = [[...]]` (the stream widths): the front page reads them there")
    return json.loads(m.group(1))


def rivers(a):
    """The region's main rivers, their pieces joined where name, drainage, colour and order are the same."""
    by = {}
    for f in a["streams"]["features"]:
        p, g = f["properties"], shape(f["geometry"])
        k = (p.get("name") or "", p["drainage"], p["c"], min(7, int(p["strahler"])))
        by.setdefault(k, []).extend(g.geoms if g.geom_type == "MultiLineString" else [g])
    for (n, d, c, o), ls in sorted(by.items()):
        yield linemerge(MultiLineString(ls)) if len(ls) > 1 else ls[0], dict(a=a["key"], n=n, d=d, c=c, o=o), RIVER_Z[o]


def tiles(areas, path):
    """overview.pmtiles from the regions' overview.json (each with its map3d_core.js as "core", where there is one).
    Returns {layer: features}."""
    ts, n = tilelib.TileSet(maxzoom=MAXZ, minzoom=0), {}

    def add(name, rows, simplify):
        if rows:
            g, p, z = zip(*rows)
            geoms = np.empty(len(g), dtype=object)
            geoms[:] = g
            ts.add_layer(name, geoms, list(p), minzoom=np.array(z), simplify=simplify, ids=np.arange(len(g)))
            n[name] = len(g)
    add("basins", [(shape(f["geometry"]), dict(a=a["key"], d=f["properties"]["drainage"], k=f["properties"]["km2"], c=f["properties"]["c"]), 0)
                   for a in areas for f in a["basins"]["features"]], 3.0)
    add("rivers", [r for a in areas for r in rivers(a)], 3.0)
    add("trail", [(shape(f["geometry"]), dict(a=a["key"], n=a.get("trail_name") or "Long trail"), 0)
                  for a in areas for f in (a.get("trail") or {"features": []})["features"]], 4.0)
    add("names", [(Point(d["lab"][1], d["lab"][0]), dict(a=a["key"], d=d["name"], k=d["km2"], c=c[d["name"]]), 5)
                  for a in areas for c in [darks(a)] for d in a["drains"] if d.get("lab") and (d.get("km2") or 0) >= NAME_KM2], 0)
    ts.write_pmtiles(path, name="overview")
    return n


def listed(a):
    """What the page knows of a region before it opens: its name, box, start point and size, and its tiles' credits."""
    D = a.get("core") or {}
    (s, w), (n, e) = a["bounds"]
    v = (D.get("tiles") or {}).get("view") or [w, s, e, n]
    return dict(k=a["key"], t=a["label"], b=[round(x, 4) for x in (w, s, e, n)], v=[round(x, 4) for x in v],
                h=[round(a["home"]["lon"], 4), round(a["home"]["lat"], 4), a["home"]["label"]], n=a["reaches"], d=len(a["drains"]),
                y=a["built"], cr=(D.get("lbl") or {}).get("credits") or "")


def cards(L):
    """The list of maps, as links to each region's own page (they work with no script too; onemap.js opens them in place)."""
    return "\n".join(f'<a class="om-a" data-k="{H.escape(a["k"])}" href="{H.escape(a["k"])}/stream_map.html"><span><b>{H.escape(a["t"])}</b>'
                     f'<small>{a["n"]:,} creeks · {a["d"]} drainages<span class="om-built"> · built {a["y"]}</span></small></span>'
                     f'<span class="om-far">›</span></a>' for a in L)


def page(L, head, preview="0", credit=""):
    """index.html. L: the regions (listed()); head: weblib.head("")."""
    nums = "one two three four five six seven eight nine ten eleven twelve".split()
    t = open(os.path.join(HERE, "front.html"), encoding="utf-8").read()
    data = json.dumps(dict(areas=L, zw=widths(), credit=credit), separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    for k, v in (("__WEBAPP__", head), ("__CARDS__", cards(L)), ("__DATA__", data), ("__PREVIEW_V__", preview),
                 ("__NAREAS__", nums[len(L) - 1] if len(L) <= len(nums) else str(len(L)))):
        if k not in t:
            raise SystemExit(f"front.html has no {k}")
        t = t.replace(k, v)
    return t
