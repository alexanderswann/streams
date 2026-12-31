"""The file "Export for Gaia GPS / onX" reads (lib/streams/export.js): <area>/export_data.json, on the site as .json.gz.

Until 2026-12-25 the export read the maps' whole data files, map3d_data.js and map3d_layers.js, and since the pages went
to tiles (2026-11-30) it was the only thing on the site that did: 210 MB of the 922 MB the 14 maps took, with 1 GB the
limit. This file holds what the export uses of them and nothing else, so its output is the same to the byte:
  - the reaches with a fish score of MIN or more (the lowest floor the export offers), in the maps' order, with the
    fields its notes read (REACH), the calendar's "Best time" line included (map_calendar.js calRow);
  - their lines at every digit the maps have;
  - the trailheads, parking and access points with a name, the waterfalls and swimming holes, with the fields it reads.
It is made from the two files at publish (weblib.pack), not by a build step, so a map already built or already live gets
one without a rebuild. "of" names the two files it was made from by their sha1 (of the plain bytes): the audits find the
data files of a published map by it (audit/scripts/sitefile.py), and any change in either file changes this one, which
the publish gate then judges as a change to both (build_stamp.gate).

The format, JSON: {"v": 1, "of": {name: sha1}, "min": MIN, "n": reaches, "cols": {field: column}, "lines": text,
"raw": {reach: lines}, "parking": [features], "falls": [features]}
  a column   the field's value for each reach, null where it has none; or, for texts that repeat, {"u": the different
             values, "i": for each reach the number of its value in u}
  lines      each reach's lines: reaches parted by ",", a reach's lines by ".", a line being its points' steps of 0.00001
             degree from the point before (its first point: from the first point of the line before it, whichever reach
             that is in), y then x, each a zigzag base-32 number in ALPHA's characters (32 or more: another follows)
  raw        the lines of a reach (written "" in lines) that has a point 0.00001 degree doesn't give exactly
    exportdata.py make <area folder>             the file's bytes for that folder's data files, on standard output
    exportdata.py made-of <file> <area folder>   exit 0 where <file> was made from that folder's data files"""
import gzip, hashlib, json, os, re, sys

FILE = "export_data.json"
SOURCES = ("map3d_data.js", "map3d_layers.js")
MIN = 45                      # export.js offers 45, 55, 65 and 75 (tests/test_exportdata.py: no floor under this one)
# what the notes read of a reach, then what the calendar's line reads (map_calendar.js calRow, map_score.js ssParts)
REACH = ("n", "k", "d", "tr", "fs", "o", "a", "el", "gr", "dq", "fl", "acc", "ht", "burn", "flags", "wq", "y", "x",
         "fx", "cz", "shut", "sp", "spn", "g", "dh", "dr", "ss", "sx", "nw", "va")
PARK = ("n", "k", "t", "st", "fee", "no", "src", "u")
FALL = ("name", "kind", "note", "src")
FLOW = 180                    # the flow line is cut to this many characters (export.js creekNote)
ALPHA = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_"
STEP = 1e5
# JavaScript's white space (\s and trim())
JS_SPACE = "\t\n\x0b\x0c\r \xa0\u1680\u2028\u2029\u202f\u205f\u3000\ufeff" + "".join(map(chr, range(0x2000, 0x200B)))
_dec = json.JSONDecoder()
_dumps = lambda o: json.dumps(o, separators=(",", ":"), ensure_ascii=False)
_ws = re.compile(r"[\s,]*")


def sections(s, want):
    """The features of a data file's FeatureCollections named in want, one at a time as (key, feature), from its text
    ("window.MAP3D={...}", "Object.assign(window.MAP3D, {...})"): a map of 250 MB is never whole in memory as objects."""
    i = s.index("{", s.index("MAP3D")) + 1
    while True:
        i = _ws.match(s, i).end()
        if s[i] == "}":
            return
        key, i = _dec.raw_decode(s, i)
        i = _ws.match(s, s.index(":", i) + 1).end()
        if key in want and s[i] == "{":
            j = s.index('"features"', i)
            if s.count("{", i, j) - s.count("}", i, j) != 1:          # "features" isn't the collection's own key
                raise SystemExit(f"exportdata: {key} is not a FeatureCollection as 06_map.py writes one")
            j = s.index("[", j) + 1
            while True:
                j = _ws.match(s, j).end()
                if s[j] == "]":
                    break
                f, j = _dec.raw_decode(s, j)
                yield key, f
            j = _ws.match(s, j + 1).end()
            if s[j] != "}":
                raise SystemExit(f"exportdata: {key} has more after its features")
            i = j + 1
        else:
            _, i = _dec.raw_decode(s, i)


def _cut(v):
    """The flow text as export.js cuts it: val(), then cut(text, FLOW); a text it wouldn't cut stays as it is."""
    if not isinstance(v, str):
        return v
    t = v.strip(JS_SPACE).encode("utf-16-le")
    if len(t) // 2 <= FLOW:
        return v
    head = t[:2 * (FLOW - 1)].decode("utf-16-le", "surrogatepass")
    return re.sub(f"[{JS_SPACE}]+[^{JS_SPACE}]*$", "", head) + "…"


def _num(v, out):
    v = ~(v << 1) if v < 0 else v << 1
    while v >= 32:
        out.append(ALPHA[32 | (v & 31)])
        v >>= 5
    out.append(ALPHA[v])


def _lines(geoms):
    """The reaches' lines as one text, and the lines of those it can't hold exactly."""
    out, raw, px, py = [], {}, 0, 0
    for i, g in enumerate(geoms):
        ls = [] if not g else [g["coordinates"]] if g["type"] == "LineString" else \
            g["coordinates"] if g["type"] == "MultiLineString" else []
        steps = [[(round(c[0] * STEP), round(c[1] * STEP)) for c in l] for l in ls]
        if any(not l or any(len(c) != 2 or X / STEP != c[0] or Y / STEP != c[1] for c, (X, Y) in zip(l, q))
               for l, q in zip(ls, steps)):
            raw[str(i)] = ls
            out.append("")
            continue
        parts = []
        for q in steps:
            t, x, y = [], px, py
            for X, Y in q:
                _num(Y - y, t)
                _num(X - x, t)
                x, y = X, Y
            px, py = q[0]
            parts.append("".join(t))
        out.append(".".join(parts))
    return ",".join(out), raw


def _column(vals):
    if any(isinstance(v, str) for v in vals) and all(v is None or isinstance(v, str) for v in vals):
        u = list(dict.fromkeys(vals))
        if len(u) * 4 < len(vals):
            at = {v: i for i, v in enumerate(u)}
            return {"u": u, "i": [at[v] for v in vals]}
    return vals


def make(data, layers):
    """export_data.json's bytes, from the bytes of map3d_data.js and map3d_layers.js (None: a map without one)."""
    of = {n: hashlib.sha1(b).hexdigest() for n, b in zip(SOURCES, (data, layers)) if b is not None}
    reaches, geoms, parking, falls = [], [], [], []
    point = lambda f, keys: {"type": "Feature", "properties": {k: f["properties"][k] for k in keys
                             if f["properties"].get(k) not in (None, "")}, "geometry": f["geometry"]}
    for key, f in sections(data.decode("utf-8"), ("streams", "parking")):
        p = f["properties"]
        if key == "streams":
            if (p.get("fs") or 0) >= MIN:
                reaches.append({**{k: p.get(k) for k in REACH}, "dq": _cut(p.get("dq"))})
                geoms.append(f.get("geometry"))
        elif f.get("geometry") and p.get("n") not in (None, ""):
            parking.append(point(f, PARK))
    if layers is not None:
        falls = [point(f, FALL) for _, f in sections(layers.decode("utf-8"), ("falls",)) if f.get("geometry")]
    cols = {k: _column([r[k] for r in reaches]) for k in REACH if any(r[k] is not None for r in reaches)}
    lines, raw = _lines(geoms)
    return _dumps({"v": 1, "of": of, "min": MIN, "n": len(reaches), "cols": cols, "lines": lines, "raw": raw,
                   "parking": parking, "falls": falls}).encode("utf-8")


def read(raw):
    """The file read back, as export.js reads it: {"of", "min", "streams": [features], "parking", "falls"}."""
    d = json.loads(raw)
    reaches = [{} for _ in range(d["n"])]
    for k, c in d["cols"].items():
        for r, v in zip(reaches, [c["u"][i] for i in c["i"]] if isinstance(c, dict) else c):
            if v is not None:
                r[k] = v
    at = {ch: i for i, ch in enumerate(ALPHA)}
    px = py = 0
    feats = []
    for i, t in enumerate(d["lines"].split(",") if d["n"] else []):
        ls = list(d["raw"].get(str(i), []))
        for part in t.split(".") if t else []:
            nums, v, sh = [], 0, 0
            for ch in part:
                c = at[ch]
                v |= (c & 31) << sh
                sh += 5
                if c < 32:
                    nums.append(~(v >> 1) if v & 1 else v >> 1)
                    v = sh = 0
            x, y, l = px, py, []
            for dy, dx in zip(nums[::2], nums[1::2]):
                x, y = x + dx, y + dy
                l.append([x / STEP, y / STEP])
            px, py = px + nums[1], py + nums[0]
            ls.append(l)
        feats.append({"type": "Feature", "properties": reaches[i],
                      "geometry": {"type": "MultiLineString", "coordinates": ls}})
    return {"of": d["of"], "min": d["min"], "streams": feats, "parking": d["parking"], "falls": d["falls"]}


def data_file(folder, name):
    """The plain bytes of a data file in an area's folder, kept plain or as .gz; None where neither is there."""
    for p, op in ((f"{folder}/{name}", open), (f"{folder}/{name}.gz", gzip.open)):
        if os.path.exists(p):
            with op(p, "rb") as f:
                return f.read()
    return None


def made_of(path):
    """{name: sha1}: the data files the export file at path (plain or .gz) was made from, from its first bytes; None
    where there is no such file."""
    for p, op in ((path, open), (path + ".gz", gzip.open)):
        if os.path.exists(p):
            with op(p, "rb") as f:
                m = re.match(rb'\{"v":\d+,"of":(\{[^}]*\})', f.read(400))
            return json.loads(m.group(1)) if m else None
    return None


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["make"] and len(a) == 2:
        sys.stdout.buffer.write(make(*(data_file(a[1], n) for n in SOURCES)))
    elif a[:1] == ["made-of"] and len(a) == 3:
        here = {n: hashlib.sha1(b).hexdigest() for n in SOURCES if (b := data_file(a[2], n)) is not None}
        sys.exit(0 if made_of(a[1].removesuffix(".gz")) == here else 1)
    else:
        raise SystemExit("usage: exportdata.py make <area folder> | made-of <file> <area folder>")
