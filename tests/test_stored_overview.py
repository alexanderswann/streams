"""A picture layer that its server draws only when zoomed out is called an overview, not "0 colours" (nothing here); one
drawn only when zoomed in is "not read"; no picture is asked for either (2026-12-25)."""
import os, sys
os.environ.setdefault("AREA", "la")
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", d) for d in ("scripts", "audit/scripts")]
import numpy as np, stored, inventory_settle as S

asked = []


class R:
    def __init__(self, j): self.j = j
    def json(self): return self.j


def fetch(how, url, **k):
    asked.append(url)
    return R(page)


stored.netfetch.fetch = fetch
page = dict(minScale=4622325, maxScale=1250001)
v, labels, note = stored.sample_colours("https://x.gov/MapServer/", "2", [(-110.0, 43.0)] * 3, "x")
assert np.isnan(v).all() and len(v) == 3 and labels == [] and asked == ["https://x.gov/MapServer/2"], asked
assert note == "an overview picture: its server draws it only when zoomed out past 1:1,250,001", note
assert note.startswith(stored.OVERVIEW)
u = S.line_units(dict(note=note, features="0", read="2026-12-25"), "colours", None)[""]
assert u.state == "empty" and "overview" in u.why, u
for page, says in ((dict(minScale=50000, maxScale=0), "zoomed in past 1:50,000"), (dict(error=dict(code=500)), "error")):
    try:
        stored.sample_colours("https://x.gov/MapServer", "2", [(-110.0, 43.0)], "x")
        assert False, "read without a word"
    except ValueError as e:
        assert says in str(e), e
print("test_stored_overview OK")
