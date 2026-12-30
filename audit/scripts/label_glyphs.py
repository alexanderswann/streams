"""Every character of a label on the maps has its glyph file on the site (2026-12-30: "≈" in "≈38 ft drop" asked for 8704-8959.pbf, which
the site doesn't have). MapLibre draws a label from lib/glyphs/<font>/<range>.pbf, 256 characters a file; a character whose file is missing is a
404 and a gap in the word. Read per map: the label layers of its tile files (LABELS), the drainages, forks, towns and trails' names (map3d_core.js), the
sections' (facts.js); and the map of all areas (index.html, overview.pmtiles). USES: how many "text-field"s each page file has;
tests/test_label_glyphs.py stops when one is added there and not here.
FAILS (exit 1) on a character without its file; a map built before 2026-12-30 has "≈" in its falls' and drops' heights (06_map.py height_text
writes "about" since): told, NOT JUDGED, until its next build. Mended by writing it another way where the label is made, or by adding the font's file.
    SITE_DIR=<folder of maps> .venv/bin/python audit/scripts/label_glyphs.py [area ...]
"""
import collections, gzip, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), f"{ROOT}/scripts"]
import sitefile, tilelib

MEDIUM, ITALIC = "Noto-Sans-Medium", "Noto-Sans-Italic"
# tile file: [(its layer, the label's property, its fonts)]
LABELS = {"map.pmtiles": [("drops", "lb", [MEDIUM]), ("falls", "lb", [MEDIUM]), ("unmapped", "lb", [MEDIUM]), ("streams", "n", [ITALIC])],
          "land.pmtiles": [("land-lbl", "t", [MEDIUM]), ("parcels-lbl", "t", [MEDIUM])],
          "streets.pmtiles": [("st", "n", [MEDIUM]), ("sh", "r", [MEDIUM])],
          "overview.pmtiles": [("names", "d", [MEDIUM])]}
USES = {"map3d.html": 12, "map_streets.js": 2, "map_facts.js": 1, "map_land.js": 1, "map_public.js": 1, "web/lib/streams/onemap.js": 2}


OLD = lambda c, where: c == "≈" and where in ("map.pmtiles drops", "map.pmtiles falls", "map.pmtiles unmapped")


def _vi(b, i):
    v = s = 0
    while True:
        c = b[i]; i += 1
        v |= (c & 127) << s
        if c < 128:
            return v, i
        s += 7


def _fields(b):
    i = 0
    while i < len(b):
        t, i = _vi(b, i)
        if t & 7 == 2:
            n, i = _vi(b, i)
            yield t >> 3, b[i:i + n]; i += n
        elif t & 7 == 0:
            v, i = _vi(b, i); yield t >> 3, v
        else:
            i += 8 if t & 7 == 1 else 4


def tile_texts(tile, want, odd):
    """[(layer, text)] of a tile's labels that odd(text) picks. want: {layer: property}. Features are read only where a value is picked."""
    out = []
    for f, layer in _fields(tile):
        if f != 3:
            continue
        name, keys, vals, feats = None, [], [], []
        for g, v in _fields(layer):
            if g == 1:
                name = v.decode()
                if name not in want:
                    break
            elif g == 2: feats.append(v)
            elif g == 3: keys.append(v.decode())
            elif g == 4: vals.append(next((x.decode() for h, x in _fields(v) if h == 1), None))
        if name not in want or want[name] not in keys:
            continue
        k, picked = keys.index(want[name]), {i for i, v in enumerate(vals) if v and odd(v)}
        if not picked:
            continue
        used = set()
        for ft in feats:
            tags = next((v for g, v in _fields(ft) if g == 2), b"")
            i, t = 0, []
            while i < len(tags):
                v, i = _vi(tags, i); t.append(v)
            used |= {v for a, v in zip(t[::2], t[1::2]) if a == k}
        out += [(name, vals[i]) for i in picked & used]
    return out


def ranges(folder):
    """{font: the first character of each of its files}."""
    return {f: {int(x.split("-")[0]) for x in os.listdir(f"{folder}/{f}") if x.endswith(".pbf")} for f in (MEDIUM, ITALIC)}


def lacking(text, have):
    """The characters of a label that have no file (a line break is none; capitals too, for the labels drawn in them)."""
    return {c for c in text + text.upper() if ord(c) >= 32 and ord(c) // 256 * 256 not in have}


def of_tiles(path, rows, G):
    have = {l: set.intersection(*(G[f] for f in fonts)) for l, _, fonts in rows}
    every = set.intersection(*have.values())
    out = collections.Counter()
    for t in tilelib.read_pmtiles(path)[0].values():
        t = gzip.decompress(t) if t[:2] == b"\x1f\x8b" else t
        for l, s in tile_texts(t, {l: p for l, p, _ in rows}, lambda v: lacking(v, every)):
            for c in lacking(s, have[l]):
                out[c, f"{os.path.basename(path)} {l}", s.replace("\n", " ")] += 1
    return out


def js(path):
    t = sitefile.read_text(path)
    return json.loads(t[t.index("=") + 1:].strip().rstrip(";"))


def names(v):
    """Every "name" of the drainages and the forks in them."""
    if isinstance(v, dict):
        return [x for k, y in v.items() for x in ([y] if k == "name" and isinstance(y, str) else names(y))]
    return [x for y in v for x in names(y)] if isinstance(v, list) else []


def of_map(d, G):
    out = collections.Counter()
    for f in ("map.pmtiles", "land.pmtiles", "streets.pmtiles"):
        if os.path.exists(f"{d}/{f}"):
            out += of_tiles(f"{d}/{f}", LABELS[f], G)
    say = lambda where, texts: out.update((c, where, s) for s in texts if isinstance(s, str) for c in lacking(s, G[MEDIUM]))
    if sitefile.exists(f"{d}/map3d_core.js"):
        core = js(f"{d}/map3d_core.js")
        say("towns", [x[0] for x in core.get("towns") or []])
        say("trails' names", [x.get("t") for k in ("trail_labels", "pct_labels") for x in core.get(k) or []] + [(core.get("lbl") or {}).get("long_trail")])
        both = G[MEDIUM] & G[ITALIC]                              # (a drainage in one font, its forks in the other)
        out.update((c, "drainages and forks", s) for s in names(core.get("drains")) for c in lacking(s, both))
    if sitefile.exists(f"{d}/facts.js"):
        say("sections (facts.js)", [n.get("n") for n in js(f"{d}/facts.js").get("names") or [] if n.get("k") == "s"])
    return out


def main(site, areas):
    G = ranges(f"{site}/lib/glyphs" if os.path.isdir(f"{site}/lib/glyphs") else f"{ROOT}/scripts/web/lib/glyphs")
    bad = 0
    for a in areas or sorted(x for x in os.listdir(site) if os.path.exists(f"{site}/{x}/map.pmtiles")):
        r = of_map(f"{site}/{a}", G)
        print(f"{a}: " + ("every label's characters have their files" if not r else f"{len({k[0] for k in r})} character(s) without a glyph file"))
        by = {}
        for c, where, s in r:
            by.setdefault((c, where), []).append(s)
        for (c, where), s in sorted(by.items()):
            print(f"  {c} U+{ord(c):04X} ({ord(c) // 256 * 256}-{ord(c) // 256 * 256 + 255}.pbf) in {where}, {len(s)} label(s): {' · '.join(sorted(s)[:3])[:160]}")
        new = [k for k in by if not OLD(*k)]
        if by and not new:
            print("  NOT JUDGED: the heights' old writing, until the map's next build (06_map.py, tiles.py)")
        bad += bool(new)
    if os.path.exists(f"{site}/overview.pmtiles"):
        r = of_tiles(f"{site}/overview.pmtiles", LABELS["overview.pmtiles"], G)
        m = re.search(r'id="om-areas">(.*?)</script>', open(f"{site}/index.html", encoding="utf-8").read(), re.S)
        r.update((c, "index.html", x["t"]) for x in (json.loads(m.group(1))["areas"] if m else []) for c in lacking(x["t"], G[MEDIUM]))
        print("map of all areas: " + ("every label's characters have their files" if not r else str(sorted(r)[:10])))
        bad += bool(r)
    return bad


if __name__ == "__main__":
    sys.exit(1 if main(os.environ.get("SITE_DIR", f"{ROOT}/publish/streams-site/docs"), sys.argv[1:]) else 0)
