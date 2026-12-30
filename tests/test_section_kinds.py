"""Of Andrew's wishes for the maps (the user, 2026-12-30): a section's kind (Delayed harvest ...) under its name on the map.
    .venv/bin/python tests/test_section_kinds.py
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


def test_a_sections_kind():
    """under the name only where the name doesn't say it already, and never made up where the agency gives none"""
    r = js("var window = globalThis;" + read("map_facts.js") + """; JSON.stringify([["Mill River (Below dam)", "DH"], ["Mill River (Delayed Harvest)", "DH"],
      ["Mill River (Special Regulation)", "SR"], ["Mill River Tailwater", "SR"], ["Mill River (Town Park)", "YTH"], ["Mill River (Upper)", null], ["Elk Run (Catch and Release)", "CR"]].map(([n, e]) => streamFacts._kind({n, e})))""")
    assert r == ["Delayed harvest", "", "", "Special regulations", "Youth only", "", ""], r


if __name__ == "__main__":
    if not shutil.which("osascript"):
        raise SystemExit("test_section_kinds: skipped (no JavaScript here)")
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); print("ok", k)
