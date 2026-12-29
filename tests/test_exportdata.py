"""export_data.json (exportdata.py), what the site keeps of a map's two whole data files for "Export for Gaia GPS / onX":
  - read back, it gives the reaches at MIN or more, the named parking and the falls of the two files: every field the
    export reads and every coordinate, exactly (a point finer than 0.00001 degree, a line in two parts, no line);
  - lib/streams/export.js, run by JavaScriptCore (macOS) on a site that has only that file, writes the very GPX and KML it
    writes from the two files, at every floor, for the whole map and a view, with and without points; and it asks for no
    other data file then, and still reads the two where there is no export_data.json;
  - no floor the export offers is under MIN, and every field its code and the calendar's line read is in the file."""
import json, os, re, subprocess, sys, tempfile
here = os.path.dirname(os.path.abspath(__file__))
SCR = os.path.join(here, "..", "scripts")
sys.path.insert(0, SCR)
import exportdata as X
import weblib
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc"

# ---- a small map
LONG = "year-round \u00b7 " + "NHD maps it perennial, " * 6
FLOWS = [LONG + "x" * 60, LONG + "\U0001f41f" * 40, "summer: low", None, "none", "a " * 90, "b" * 180, "c" * 181, "  " + "d e" * 70 + "  "]
feat = lambda p, g: {"type": "Feature", "properties": p, "geometry": g}
line = lambda c: {"type": "LineString", "coordinates": c}
streams = []
for i in range(60):
    x, y = -72.9 + i * 0.013, 44.1 + (i % 7) * 0.02
    x, y = round(x, 5), round(y, 5)
    c = [[round(x + k * 0.00037, 5), round(y + ((k * k) % 11) * 0.00021, 5)] for k in range(2 + i % 9)]
    p = {"n": [None, "Mad River", "Caf\u00e9 Brook", "O'Neil <Creek> & \"Fork\""][i % 4], "d": "Winooski", "k": ["Mad River", "Winooski", None][i % 3],
         "o": i % 5 or None, "a": 0.4 + i * 3.1, "fs": 30 + i, "tr": ["brook trout", "", "None", "brown trout (stocked)"][i % 4],
         "dq": FLOWS[i % len(FLOWS)], "fl": "summer: year-round", "acc": "<b>Drive</b> 12 min &rarr; hike " + "far " * (i * 3) + "\u2192 there",
         "el": 300.5 + i, "gr": round(i / 7, 1), "ht": None if i % 2 else "warm in July", "burn": "", "flags": "x &amp; y", "wq": None if i % 3 else "pH 6.8 measured (2012\u20132024, 14 readings)", "x": x, "y": y,
         "fx": "a b", "cz": "zz", "sp": "K", "ss": 40 if i % 3 else None, "sx": "1 1 1 1 9 A0 d", "zz": "not the export's"}
    streams.append(feat({k: v for k, v in p.items() if v is not None or i % 5}, line(c)))
streams[40]["geometry"]["coordinates"][1][0] += 0.0000012345                    # finer than the file's step: kept whole
streams[41]["geometry"] = {"type": "MultiLineString", "coordinates": [[[-72.5, 44.2], [-72.50001, 44.2]], [[-72.4, 44.3], [-72.39, 44.31]]]}
streams[42]["geometry"] = None
streams[43]["geometry"]["coordinates"] = [[-72.123456789, 44.1, 5.0], [-72.1, 44.1, 6.0]]
pt = lambda x, y: {"type": "Point", "coordinates": [x, y]}
parking = [feat({"n": n, "k": k, "t": t, "st": "closed", "fee": None, "no": "a <i>note</i>", "src": s, "u": "https://x.y/?a=1&b=2", "w": 3}, pt(-72.7 + i / 9, 44.123456789))
           for i, (n, k, t, s) in enumerate([("Lot A", "trailhead", "gravel", "OSM"), (None, "parking", "", "USFS"), ("", "parking", None, "USFS"),
                                            ("None", "access", "ramp", "Vermont F&W"), ("Sh\u00e9d Rd", "access", "ramp", "Vermont F&W, OSM")])]
falls = [feat({"name": n, "kind": k, "note": "tall", "src": s, "html": "<p>x</p>"}, pt(-72.6 + i / 7, 44.2))
         for i, (n, k, s) in enumerate([("Moss Glen", "waterfall", "USGS GNIS"), (None, "swimming hole", "OSM"), ("The Potholes", "pothole", "")])]
fc = lambda f: {"type": "FeatureCollection", "features": f}
J = lambda o: json.dumps(o, separators=(",", ":"), ensure_ascii=False)
DATA = ("window.MAP3D=" + J({"center": [44.1, -72.8], "divides": {"streams": 1}, "streams": fc(streams), "label": "}],{", "parking": fc(parking), "roads": fc([])}) + ";").encode()
LAYERS = ("if (window.MAP3D) Object.assign(window.MAP3D, " + J({"lakes": fc([feat({"n": "falls"}, None)]), "falls": fc(falls), "z": None}) + ");").encode()

# ---- the file read back
raw = X.make(DATA, LAYERS)
got, want = X.read(raw), [f for f in streams if f["properties"]["fs"] >= X.MIN]
assert raw == X.make(DATA, LAYERS)
assert len(got["streams"]) == len(want) == 45
parts = lambda g: [] if not g else [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]
for q, f in zip(got["streams"], want):
    for k in X.REACH:
        assert q["properties"].get(k) == (X._cut(f["properties"].get(k)) if k == "dq" else f["properties"].get(k)), k
    assert parts(q["geometry"]) == parts(f["geometry"])
assert set(json.loads(raw)["raw"]) == {"25", "28"}, set(json.loads(raw)["raw"])
assert [f["geometry"] for f in got["parking"]] == [parking[i]["geometry"] for i in (0, 3, 4)]
assert got["parking"][0]["properties"] == {"n": "Lot A", "k": "trailhead", "t": "gravel", "st": "closed", "no": "a <i>note</i>", "src": "OSM", "u": "https://x.y/?a=1&b=2"}
assert [f["properties"].get("name") for f in got["falls"]] == ["Moss Glen", None, "The Potholes"]
assert X.read(X.make(DATA, None))["falls"] == []
assert X.read(X.make(b'window.MAP3D={"streams":{"type":"FeatureCollection","features":[]}};', None))["streams"] == []

# ---- the floors and the fields
js = open(f"{SCR}/web/lib/streams/export.js").read()
floors = json.loads(re.search(r'class="sx-min">\$\{(\[[\d, ]+\])', js).group(1))
assert floors and min(floors) >= X.MIN, f"the export offers a floor under exportdata.MIN: {floors}"
cal, score = open(f"{SCR}/map_calendar.js").read(), open(f"{SCR}/map_score.js").read()
ss = score[score.index("function ssParts(p)"):score.index("// \"Oct 1")]
for what, text, ok in (("map_calendar.js", cal, X.REACH), ("map_score.js ssParts", ss, X.REACH),
                       ("export.js", js, X.REACH + X.PARK + X.FALL + ("status", "ok", "text", "properties"))):
    reads = set(re.findall(r"(?<![\w.$])p\.([a-z]+)\b", text))
    assert reads and reads <= set(ok), f"{what} reads {sorted(reads - set(ok))} of a reach: add it to exportdata.REACH"

# ---- export.js itself
PRE = r"""
const LOG = [];
const RealDate = Date;
Date = class extends RealDate { constructor(...a) { if (a.length) super(...a); else super(1766700000000); } };
var window = globalThis;
window.calRow = p => "<tr><td><div class=\"calh\"><span>Best time</span> " + [p.fx, p.cz, p.sp, p.sx, p.ss].join("/") + "</div></td></tr>";
window.troutCal = {ready: () => true};
const plain = h => String(h).replace(/<[^>]*>/g, "").replace(/&rarr;/g, "\u2192").replace(/&amp;/g, "&");
var document = {createElement: () => ({set innerHTML(h) { this.h = h; }, get textContent() { return plain(this.h); },
                                       querySelector() { return {textContent: plain(this.h)}; }})};
const u8 = s => { const o = []; for (const c of s) { const n = c.codePointAt(0);
  if (n < 128) o.push(n); else if (n < 2048) o.push(192 | n >> 6, 128 | n & 63);
  else if (n < 65536) o.push(224 | n >> 12, 128 | n >> 6 & 63, 128 | n & 63);
  else o.push(240 | n >> 18, 128 | n >> 12 & 63, 128 | n >> 6 & 63, 128 | n & 63); } return Uint8Array.from(o); };
if (typeof TextEncoder === "undefined") globalThis.TextEncoder = class { encode(s) { return u8(s); } };
if (typeof TextDecoder === "undefined") globalThis.TextDecoder = class { decode(b) { let s = "";
  for (let i = 0; i < b.length;) { const c = b[i];
    const k = c < 128 ? 0 : c < 224 ? 1 : c < 240 ? 2 : 3; let n = k ? c & (63 >> k) : c;
    for (let j = 1; j <= k; j++) n = n << 6 | b[i + j] & 63; s += String.fromCodePoint(n); i += k + 1; } return s; } };
globalThis.Blob = class { constructor(p) { this.p = p; } };
globalThis.fetch = async url => { LOG.push(url); let b = null; try { b = readFile(url, "binary"); } catch (e) { b = null; }
  return b ? {ok: true, status: 200, arrayBuffer: async () => b, text: async () => new TextDecoder().decode(b)} : {ok: false, status: 404}; };
"""
RUN = r"""
(async () => {
  const out = {};
  for (const site of ["old", "new"]) {
    LOG.length = 0;
    const r = out[site] = {};
    const ctx = {root: arguments[0] + "/" + site + "/", area: "a", label: "Area streams"};
    for (const format of ["gpx", "kml"]) for (const min of [45, 55, 65, 75]) for (const falls of [true, false]) for (const park of [true, false])
      for (const view of [null, [[44.1, -72.7], [44.3, -72.3]]]) {
        const f = await StreamsExport.build(ctx, {scope: view ? "view" : "map", format, min, falls, park, view});
        r[[format, min, falls, park, !!view]] = {files: f.map(x => [x.name, x.type, x.text, x.items, x.bytes]), counts: f.counts};
      }
    out[site + "Asked"] = [...new Set(LOG.map(u => u.replace(/^.*\/a\//, "")))].sort();
  }
  print(JSON.stringify(out));
})().catch(e => { print("ERROR " + e + "\n" + e.stack); });
"""
if not os.path.exists(JSC):
    print("ok (no JavaScriptCore here: export.js not run)")
    sys.exit()
with tempfile.TemporaryDirectory() as t:
    for site in ("old", "new"):
        os.makedirs(f"{t}/{site}/a")
        for n, b in zip(X.SOURCES, (DATA, LAYERS)):
            open(f"{t}/{site}/a/{n}", "wb").write(b)
        open(f"{t}/{site}/a/stream_map.html", "w").write("<p>")
    for n in X.SOURCES:                                       # as the site had them
        open(f"{t}/old/a/{n}.gz", "wb").write(weblib.gz_bytes(open(f"{t}/old/a/{n}", "rb").read())); os.remove(f"{t}/old/a/{n}")
    weblib.pack(f"{t}/new", f"{t}/kept")
    assert sorted(os.listdir(f"{t}/new/a")) == ["export_data.json.gz", "stream_map.html"]
    open(f"{t}/pre.js", "w").write(PRE); open(f"{t}/run.js", "w").write(RUN)
    r = subprocess.run([JSC, f"{t}/pre.js", f"{SCR}/web/lib/streams/inflate.js", f"{SCR}/web/lib/streams/export.js", f"{t}/run.js", "--", t],
                       capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.startswith("{"), (r.stdout[:600], r.stderr[-600:])
    out = json.loads(r.stdout)
assert out["newAsked"] == ["export_data.json.gz"], out["newAsked"]
assert out["oldAsked"] == ["export_data.json", "export_data.json.gz", "map3d_data.js.gz", "map3d_layers.js.gz"], out["oldAsked"]
assert len(out["old"]) == 64
for k, a in out["old"].items():
    assert a == out["new"][k], k
a = out["old"]["gpx,45,true,true,false"]
assert a["counts"]["creeks"] > 5 and a["counts"]["falls"] == 3 and a["counts"]["parking"] == 2 and a["counts"]["osm"], a["counts"]
assert "Best time: a b/zz" in a["files"][0][2] and "\u2026" in a["files"][0][2] and "Caf\u00e9 Brook" in a["files"][0][2]
print("ok")
