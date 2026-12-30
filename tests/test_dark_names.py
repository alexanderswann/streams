"""Of Andrew's wishes for the maps (the user, 2026-12-30): the light map's names in dark ink, as they come over a picture or a topo map.
    .venv/bin/python tests/test_dark_names.py
"""
import json, os, shutil, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
read = lambda f: open(os.path.join(HERE, "..", "scripts", f), encoding="utf-8").read()


def js(code):
    out = subprocess.run(["osascript", "-l", "JavaScript", "-e", code], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[:600]
    return json.loads(out.stdout)


def between(t, a, b):
    i = t.index(a)
    return t[i:t.index(b, i)]


def test_dark_names_only_on_the_light_map():
    f = between(read("map3d.html"), "  function labelInk() {", "  // layer ids filled in by the load handler")
    r = js("""const seen = []; let base = "visible"; const map = {getLayer: () => 1, getLayoutProperty: () => base, setPaintProperty: (l, k, v) => seen.push([l, k, v])};""" + f +
           """labelInk(); base = "none"; labelInk(); base = undefined; labelInk(); JSON.stringify(seen)""")
    assert [x[2] for x in r] == [0.35, 1, 0.35] and {(x[0], x[1]) for x in r} == {("labels-ref", "raster-brightness-max")}, r
    page = read("map3d.html")
    assert page.count("labelInk();") == 2                                                                       # as the map opens, and with a new base map
    assert 'setPaintProperty("labels-ref", "raster-brightness-max", 1)' in read("web/lib/streams/onemap.js")    # (taken back outside a region)


if __name__ == "__main__":
    if not shutil.which("osascript"):
        raise SystemExit("test_dark_names: skipped (no JavaScript here)")
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); print("ok", k)
