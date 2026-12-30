"""audit/scripts/site_files.py: the publish stops when a page, or the code it loads, asks for a file the site does not
have. Checked on a small site made of the project's own page code and lib/streams/: complete, it passes; with any one file
the pages ask for taken off, it says so, the export's data file (2026-12-25) among them; the whole data files may be off
the site only where export_data.json is there. With SITE=<docs folder> also that site as it is, and with each map's
export_data.json (or its two whole data files) left out."""
import glob, os, re, shutil, subprocess, sys, tempfile
here = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(here, "..")
sys.path.insert(0, os.path.join(ROOT, "audit", "scripts"))
import site_files


def small(t):
    """A site of two maps: the real code (scripts/web, map3d.html, profiles.html), empty data files."""
    web = f"{ROOT}/scripts/web"
    shutil.copytree(f"{web}/lib", f"{t}/lib")
    shutil.copytree(f"{web}/icons", f"{t}/icons") if os.path.isdir(f"{web}/icons") else os.makedirs(f"{t}/icons")
    for f in ("sw.js", "offline.js"):
        shutil.copy(f"{web}/{f}", t)
    def put(rel, text=""):
        os.makedirs(os.path.dirname(f"{t}/{rel}"), exist_ok=True)
        if not os.path.exists(f"{t}/{rel}"):
            open(f"{t}/{rel}", "w").write(text)
    for f in ("icons/icon-192.png", "icons/apple-touch-icon.png", "manifest.webmanifest", "offline.json"):
        put(f, "{\"files\":[]}")
    links = " ".join(f'<a href="{a}/stream_map.html">' for a in ("a", "b"))
    put("index.html", f'{links}<a href="credits.html"><script src="offline.js"></script>')
    put("credits.html", '<a href="a/map.pmtiles"><a href="index.html">')
    put("overview.pmtiles")                                  # the map of all areas' tiles
    page = open(f"{ROOT}/scripts/map3d.html").read().replace("<!--webapp-->", '<link rel="manifest" href="../manifest.webmanifest"><script src="../offline.js"></script>')
    page += "".join(open(f).read() for f in sorted(glob.glob(f"{ROOT}/scripts/map_*.js")))          # pages.py puts them in the page
    prof = open(f"{ROOT}/scripts/profiles.html").read()
    for a in ("a", "b"):
        put(f"{a}/stream_map.html", page); put(f"{a}/stream_map_3d.html", page); put(f"{a}/profiles.html", prof)
        for f in ("map.pmtiles", "detail.pmtiles", "land.pmtiles", "relief.pmtiles", "map3d_core.js.gz", "index.js.gz", "land_core.js.gz",
                  "names.js.gz", "today_data.js.gz", "facts.js.gz", "coverage_data.js.gz", "routes_data.js.gz", "export_data.json.gz", "profiles_x.js.gz",
                  "public.pmtiles", "public_core.js", "streets.pmtiles"):
            put(f"{a}/{f}")
        put(f"{a}/profiles_index.js", 'x={"r":{"file": "profiles_x.js"}}')
        put(f"{a}/offline.json", '{"files":[["map.pmtiles",0,"h"]]}')


with tempfile.TemporaryDirectory() as t:
    small(t)
    assert site_files.problems(t) == [], site_files.problems(t)
    for gone, named in (("b/export_data.json.gz", "lib/streams/export.js asks for b/map3d_data.js"), ("a/map3d_core.js.gz", "a/stream_map.html"),
                        ("b/relief.pmtiles", "b/stream_map.html"), ("a/names.js.gz", "a/stream_map.html"), ("b/today_data.js.gz", "b/stream_map_3d.html"), ("lib/streams/export.js", "offline.js"),
                        ("lib/streams/inflate.js", "lib/streams/load.js"), ("a/map.pmtiles", "credits.html"), ("b/stream_map.html", "index.html"),
                        ("a/profiles_x.js.gz", "a/profiles_index.js"), ("a/detail.pmtiles", "lib/streams/map_tiles.js"), ("credits.html", "index.html"),
                        ("overview.pmtiles", "lib/streams/onemap.js")):
        shutil.move(f"{t}/{gone}", f"{t}/away")
        said = site_files.problems(t)
        assert any(s.startswith(named) for s in said), (gone, said)
        shutil.move(f"{t}/away", f"{t}/{gone}")
    # one map as before 2026-12-25: its two whole data files, no export_data.json; one of the two is not enough
    os.remove(f"{t}/b/export_data.json.gz")
    open(f"{t}/b/map3d_data.js.gz", "w").close()
    said = site_files.problems(t)
    assert len(said) == 2 and all("export.js asks for b/" in s for s in said), said      # export_data.json, map3d_layers.js
    open(f"{t}/b/map3d_layers.js.gz", "w").close()
    assert site_files.problems(t) == [], site_files.problems(t)
    # a link needs the file under its own name: nothing unpacks a .gz the browser opens itself
    open(f"{t}/credits.html", "w").write('<a href="a/map3d_core.js">')
    assert site_files.problems(t) == ["credits.html asks for a/map3d_core.js: not on the site"]
    open(f"{t}/credits.html", "w").write("")
    open(f"{t}/a/offline.json", "w").write('{"files":[["map.pmtiles",7,"h"]]}')
    assert site_files.problems(t) == ["a/offline.json lists map.pmtiles, 7 bytes: another size"]
    r = subprocess.run([sys.executable, f"{ROOT}/audit/scripts/site_files.py", t], capture_output=True, text=True)
    assert r.returncode == 1 and "MISSING" in r.stdout
sh = open(f"{ROOT}/scripts/publish_site.sh").read()
assert re.search(r"^\$PY audit/scripts/site_files\.py \$DEST \|\| \{[^}]*exit 1", sh, re.M), "publish_site.sh runs it and stops on it"
assert sh.index("weblib.py lists $DEST") < sh.index("site_files.py $DEST") < sh.index("commit -q -m")

if os.environ.get("SITE"):
    s = os.path.abspath(os.environ["SITE"])
    assert site_files.problems(s) == [], site_files.problems(s)[:5]
    have = os.path.exists
    site_files.os.path.exists = lambda p: not re.search(r"/(export_data\.json|map3d_data\.js|map3d_layers\.js)(\.gz)?$", str(p)) and have(p)
    try:
        said = site_files.problems(s)
    finally:
        site_files.os.path.exists = have
    maps = [k for k in os.listdir(s) if have(f"{s}/{k}/stream_map.html")]
    assert {re.search(r"export\.js asks for (\w+)/", x).group(1) for x in said if "export.js asks" in x} == set(maps), said[:5]
print("ok")
