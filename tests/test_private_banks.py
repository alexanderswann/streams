"""Of Andrew's wishes for the maps (the user, 2026-12-30): a stretch the state lists as open whose banks are private land is said as both.
    .venv/bin/python tests/test_private_banks.py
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


def test_private_banks_are_said():
    """the state lists it as open, the land records show private banks: both, and a warning by Directions; public or unknown land as before"""
    f = between(read("map_shell.js"), "  function landWords(", "  // Directions to where a way in starts")
    r = js(f + """JSON.stringify([["p", "listed as public"], ["o", "listed as public"], ["", "listed as public"], ["h6", "listed as public"], ["p", ""],
      ["p", "closed"], ["o", "public: both banks"], ["p", "not sure"]].map(([la, v]) => landWords({la}, v)))""")
    assert r[0][0] == "Listed as open to the public, but the banks are private land." and "signs" in r[0][1] and "Who can fish here" in r[0][1], r[0]
    assert r[1] == r[2] == r[3] == ["Listed as open to the public.", ""], r[1:4]
    assert r[4][0] == "Private land." and r[5][0] == "Closed to the public." and r[6] == ["Public land.", ""] and r[7][0].startswith("Not known"), r[4:]


def test_the_list_says_it_too():
    f = between(read("map_list.js"), "  const listed = r =>", "  const facts = x =>")
    r = js("""var window = globalThis, F = [], told = null; window.publicListed = () => told;""" + f + """
      JSON.stringify([["listed as public", "p"], ["listed as public", "o"], ["listed as public", undefined], ["closed", "p"], [null, "p"]].map(([t, la]) => { told = t; return listed({id: 1, la}); }))""")
    assert r == ["listed as public, private banks", "listed as public", "listed as public", "closed", None], r


if __name__ == "__main__":
    if not shutil.which("osascript"):
        raise SystemExit("test_private_banks: skipped (no JavaScript here)")
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); print("ok", k)
