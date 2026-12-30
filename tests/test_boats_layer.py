"""Of Andrew's wishes for the maps (the user, 2026-12-30): boat ramps and hand launches as a layer of their own.
    .venv/bin/python tests/test_boats_layer.py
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


def test_boats_have_a_switch():
    page, shell = read("map3d.html"), read("map_shell.js")
    assert page.count('ov.push(["poi-bt"') == 1 and '"poi-boat", "poi-boat-far"' in page                         # listed once, off at first, its points can be tapped
    assert between(page, 'ov.push(["poi-bt"', "on =>").rstrip().endswith("ids, false,")
    assert '"poi-ac", "poi-bt"' in read("layer_order.js") and '"poi-ac", "poi-bt"]' in shell and '"poi-boat": "poi-bt"' in read("map_saved.js")
    # the letters and kinds are accesspoints.py's own: a new kind there must be given a letter here
    kinds = between(read("accesspoints.py"), "TYPES = (", ")")
    assert all(k in kinds and k in between(page, "const BOATS = [", "]") for k in ("boat ramp", "hand launch"))
    assert 'ov.push(["poi-ac"' in page                                                                         # (the layer with all access places stays)


if __name__ == "__main__":
    if not shutil.which("osascript"):
        raise SystemExit("test_boats_layer: skipped (no JavaScript here)")
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); print("ok", k)
