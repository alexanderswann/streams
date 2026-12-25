"""netfetch.last_good(grows=True): a season's list is never written over by an empty or half-empty answer. No network."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import netfetch  # noqa: E402

D = tempfile.mkdtemp()
netfetch._dir = lambda: D
netfetch.wait = lambda *a, **k: None
netfetch.note = lambda *a, **k: None
season = {"rows": [{"water": f"Creek {i}", "date": "2026-04-01", "species": ["brown", ""]} for i in range(20)]}
less, more, none = {"rows": season["rows"][:5]}, {"rows": season["rows"] + [{"water": "X", "date": "d", "species": []}]}, {"rows": []}


def ask(*answers, **kw):
    left = list(answers)
    d = netfetch.last_good("s", lambda: left.pop(0), "a season", **kw)
    return d, len(left)


assert netfetch._filled(season) == 60 and netfetch._filled(none) == 0 and netfetch._filled(0) == 1
assert ask(none, grows=True) == (none, 0)                       # nothing kept yet: taken (a county with no stockings)
assert ask(season, grows=True) == (season, 0)
assert ask(none, none, grows=True) == (season, 0)               # asked twice, then the copy
assert ask(less, season, grows=True) == (season, 0)             # the second answer is whole
assert ask(more, season, grows=True) == (more, 1)               # one more stocking: taken at once
assert ask(none, none, grows=True) == (more, 0)                 # and it is what is kept now
assert ask(none) == (none, 0)                                   # another source may be empty (no closure in force)
assert ask(season) == (season, 0)
said = []
netfetch.note = said.append
assert ask(less) == (less, 0) and len(said) == 1 and "15 values" in said[0] and "60" in said[0]        # taken, but said,
assert netfetch._held(f"{D}/s.fuller.json.gz") == 60 and netfetch._held(f"{D}/s.json.gz") == 15        # and the fuller kept
assert ask(season) == (season, 0) and len(said) == 1            # growing is no news
print("ok: test_last_good_grows")
