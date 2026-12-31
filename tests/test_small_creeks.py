"""The small creeks stay on the map at every zoom (the user, 2026-12-01: "when i zoom out i dont wan the smaller streams to dissapear"; 2026-12-30: yes to keeping
them, against Andrew's "hide until zoomed in"). Thinner is fine, gone is not. Without a filter each creek outside a lake is in the tiles of every zoom, as its own line
(streams) or as the thin one before it (streams-lo); only a headwater shorter than a pixel, all its reaches together, waits until it is one. And the page draws both,
in every colour mode, never fainter or thinner than the eye can see."""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("AREA", "central_vt")
os.environ["BUILD_STAMP"] = "off"
sys.path.insert(0, f"{ROOT}/scripts")
import numpy as np, shapely
import tilelib, tiles

FIRST, OWN = 5, 10                                            # the tiles' first zoom; from here every reach has its own line
code, page = (open(f"{ROOT}/scripts/{f}").read() for f in ("tiles.py", "map3d.html"))

# ---- the tiles: a brook of every size, drawn at every zoom ----
line = lambda m, x=0.0, y=0.0: shapely.LineString([(-79.5 + x + i * m / 4 / 88000, 37.8 + y + (i % 2) * m / 9 / 111000) for i in range(5)])
creeks = [dict(o=o, a=a, fs=fs, m=m) for o, a in ((1, 0.2), (1, 1.0), (2, 1.5), (2, 4.9), (3, 12.0), (5, 900.0)) for fs in (0, 14, 70, 90) for m in (60, 400, 2500)]
lines = np.array([line(c["m"], y=i / 100) for i, c in enumerate(creeks)], dtype=object)
own = np.array([tiles.stream_minzoom(c) for c in creeks])
thin = tiles.small_from(lines, [c["o"] for c in creeks], FIRST)
assert own.max() == OWN and own.min() >= FIRST
gone = []
for c, g, a, b in zip(creeks, lines, own, thin):
    for z in range(FIRST, 14):
        if z >= a:
            continue
        px = float(shapely.length(tilelib.to_merc(np.array([g], dtype=object)))[0]) * 512 * 2 ** z / (2 * tilelib.HALF)
        n = tilelib.TileSet(maxzoom=z, minzoom=z).add_layer("streams-lo", [g], [{"o": c["o"]}], minzoom=z, maxzoom=z, simplify=tiles.LO_SIMPLIFY, merge=True) if z >= b else 0
        if not n and not (c["o"] == 1 and px < 1.01):
            gone.append((c, z, round(px, 1)))
assert not gone, gone[:5]
assert thin[[c["o"] > 1 for c in creeks]].max() == FIRST, "a creek of short reaches stays whole"
# a headwater of six reaches of 300 m, none a pixel long by itself at zoom 7, is drawn there whole; a lone one waits
six = np.array([line(300, x=i * 300 / 88000) for i in range(6)] + [line(300, y=1.0)], dtype=object)
z = tiles.small_from(six, [1] * 7, FIRST)
assert (z[:6] == z[0]).all() and z[0] <= 7 < z[6], z
built = re.search(r'lo = np\.flatnonzero\(mz\[:n0\] > ts\.minzoom\).*?merge=True\)', code, re.S).group()          # all that have no line of their own yet, up to the zoom before it
assert "small_from(g, " in built and "minzoom=z0, maxzoom=mz[lo] - 1" in built and 'ts.add_layer("streams-lo"' in built, built

# ---- the page: both layers on from the start, no gap between them ----
lo = re.search(r'map\.addLayer\(\{id: "streams-lo".*?\}\}\);', page, re.S).group()
assert "maxzoom: 10," in lo and "visibility" not in lo and "filter" not in lo and "minzoom" not in lo, lo
assert '["streams-lo", "streams-rest", "halo", "like-glow", "iso-glow", "streams", "streams-none"], true]' in page, "the Streams switch is on at the start"
assert page.count('set("streams-lo", ') == 1 and 'set("streams-lo", ["boolean", !(window.streamFilter && streamFilter.expr().length > 1)])' in page, "hidden by a filter, by nothing else"
# its width and strength for the smallest creek and a score of nothing, flat and in 3D
num = lambda s: [[float(v) for v in t.split(",")] for t in re.findall(r"\[([\d., ]+)\]", s)]
flat, three = num(re.search(r"const ZW = \[(.*?)\];", page, re.S).group(1)), num(re.search(r"ZW3 = \[(.*?)\];", page, re.S).group(1))
W, OP = (num(re.search(rf"const {k} = (\[.*?\]);", page).group(1))[0] for k in ("W", "OP"))
assert '["max", fl, ["+", b, ["*", ["max", 0, ["-", PX(k), 0.8]], g]]]' in page and "ZW.filter(([z]) => z <= 10)" in page
for zw in (flat, three):
    assert [r[0] for r in zw][:6] == [5, 6, 7, 8, 9, 10]
    w = [max(fl, b + g * max(0, W[1] - 0.8)) for z, b, g, fl, af in zw]
    assert min(w) >= 0.5 and w[:6] == sorted(w[:6]), w                                  # thinner the farther out, never under half a pixel
low = float(re.search(r'\["<", v, LOW\], \["\*", OPO, ([\d.]+)\], OPO\]', page).group(1))
thinline = float(re.search(r"const LO_OP = ([\d.]+);", page).group(1))
assert OP[1] * low >= 0.4 and thinline >= 0.6, (OP[1] * low, thinline)
print("test_small_creeks: ok")
