"""pagecheck.py: a failed load from another host, which MapLibre writes to the console as an error, is the network's and not the page's; everything
else on the console stays the page's error, and so does a host whose tiles fail in a second load too. python tests/test_pagecheck.py"""
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "test_site"))
from pagecheck import judge, outside, tidy  # noqa: E402

OWN = "127.0.0.1:18893"
AT = "\n    at http://127.0.0.1:18893/streams-test/lib/maplibre-gl-5.24.1/maplibre-gl.js:42:1"
TILE = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/10/276/405.png"
net = [f"pt: AJAXError: Internal Server Error (500): {TILE}{AT}", f"AJAXError: Failed to fetch (0): {TILE}", f"Error: AJAXError: Not Found (404): {TILE}{AT}{AT}"]
page = [f"pt: AJAXError: Not Found (404): http://{OWN}/streams-test/smokies/map.pmtiles{AT}",       # a file of the site's own
        "TypeError: Cannot read properties of undefined (reading 'x')" + AT,                         # a fault in the page's code
        f"TypeError: no height\npt: AJAXError: Internal Server Error (500): {TILE}{AT}",             # a fault beside a failed load
        f"pt: AJAXError: Internal Server Error (500): {TILE} TypeError: x is not a function{AT}",
        f"could not draw {TILE}", "", "AJAXError: Bad (500): "]
for s in net:
    assert outside(s, OWN), s
for s in page:
    assert not outside(s, OWN), s

S3, ESRI = "s3.amazonaws.com", "server.arcgisonline.com"
assert outside(net[0], OWN) == S3


def loads(*rs):
    """judge() on these loads, one after the other -> (errors, how many it took)"""
    left = list(rs)
    ok, errs, _ = judge(lambda: left.pop(0), again=0)
    return ok, errs, len(rs) - len(left)


good, miss = (True, [], [], set()), (True, [], ["500"], {S3})
assert loads(good, good) == (True, [], 1)                                  # nothing wrong: one load
assert loads(miss, good) == (True, [], 2)                                  # one hiccup: the second load is clean
ok, errs, n = loads(miss, miss)
assert n == 2 and len(errs) == 1 and S3 in errs[0], errs                    # gone for good: an error
assert loads(miss, (True, [], ["500"], {ESRI})) == (True, [], 2)            # two hosts, a hiccup each
own = ["load failed: 404 map.pmtiles"]
assert loads((True, own, ["500"], {S3}), good) == (True, own, 1)            # an error of ours is never loaded away
assert loads(miss, (True, own, [], set())) == (True, own, 2)                # ... nor missed when it comes in the second load
assert loads(miss, (False, [], [], set()))[0] is False                      # ... nor a second load that never ended
# what killed runs left behind goes a day later, and nothing else: not a young one, not one a browser has open, not another program's
with tempfile.TemporaryDirectory() as T:
    def left(name, days, pid=None):
        d = os.path.join(T, name)
        os.mkdir(d)
        open(d + "/Local State", "w").close()
        if pid:
            os.symlink(f"a-mac.local-{pid}", d + "/SingletonLock")
        for p in [d + "/Local State", *([d + "/SingletonLock"] if pid else []), d]:
            os.utime(p, (time.time() - days * 86400,) * 2, follow_symlinks=False)
        return d
    dead = subprocess.Popen(["true"])
    dead.wait()
    old, crashed = left("pagecheckaaaaaaaa", 2), left("pagecheckbbbbbbbb", 2, dead.pid)
    keep = [left("pagecheckcccccccc", .5), left("pagecheckdddddddd", 2, os.getpid()), left("other", 9), left("pagecheck_notes_of_mine", 9)]
    assert sorted(tidy(T)) == [old, crashed] and not os.path.exists(old) and all(os.path.isdir(d) for d in keep), os.listdir(T)
print(f"ok: {len(net)} failed loads of other hosts told from {len(page)} errors of the page")
