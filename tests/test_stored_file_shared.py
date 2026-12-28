"""stored._file_shared: a whole file fetched for one map is every map's, without a second download or a second copy; a
later read of one map leaves the other's. No network. Run: .venv/bin/python tests/test_stored_file_shared.py"""
import datetime as dt
import gzip
import json
import os
import sys
import tempfile

os.environ.setdefault("AREA", "central_vt")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import netfetch  # noqa: E402
import stored  # noqa: E402

R = tempfile.mkdtemp()
stored.NATIONAL = f"{R}/_national"
D = {a: f"{R}/{a}/_shared/netcache" for a in ("a", "b", "c")}
for d in D.values():
    os.makedirs(d)
here = {"d": D["a"]}
netfetch._dir = lambda: here["d"]
netfetch.note = lambda *a, **k: None


def put(area, days, data):
    with gzip.open(f"{D[area]}/x.json.gz", "wt") as f:
        json.dump({"fetched": (dt.datetime.now() - dt.timedelta(days=days)).isoformat(timespec="seconds"), "what": "x", "data": data}, f)


def read(area):
    with gzip.open(f"{D[area]}/x.json.gz", "rt") as f:
        return json.load(f)["data"]


assert not stored._file_shared("x")                              # no map has it
put("b", 9, "old")
assert not stored._file_shared("x") and not os.path.exists(f"{D['a']}/x.json.gz")      # too old to be shared
put("b", 1, "new")
put("c", 2, "older")
assert stored._file_shared("x") and read("a") == "new"           # the newest of the others'
assert os.path.samefile(f"{D['a']}/x.json.gz", f"{D['b']}/x.json.gz")
assert not stored._file_shared("x")                              # it has it now
netfetch.last_good("x", lambda: "newest", "x")                   # this map reads it again: the others keep theirs
assert (read("a"), read("b"), read("c")) == ("newest", "new", "older")
here["d"] = D["b"]
assert stored._file_shared("x") and read("b") == "newest"        # an older copy gives way
assert not [f for d in D.values() for f in os.listdir(d) if f != "x.json.gz"]
print("ok: test_stored_file_shared")
