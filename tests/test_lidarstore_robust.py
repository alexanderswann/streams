#!/usr/bin/env python3
"""2026-12-21: PDAL pipelines that hang are killed and tried once more (lidarstore.run_pdal), and 05e takes the hydrology
lock for its trace alone (hydropylock.py, in step with hydrolock.sh's directories). Run:
    .venv/bin/python tests/test_lidarstore_robust.py"""
import os, subprocess, sys, tempfile, time, json
tmp = tempfile.mkdtemp(prefix="robust")
os.environ["LIDAR_STORE"] = f"{tmp}/store"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import lidarstore as ls

def fake(name, body):
    p = f"{tmp}/{name}"
    open(p, "w").write("#!/bin/sh\n" + body)
    os.chmod(p, 0o755)
    return p

# a hung reader (0 % CPU, no answer): killed at the cap with its child, tried once more, then fails (124), twice the cap
ls.PDAL = fake("hang", f'cat > /dev/null\nsleep 300 &\necho $! > {tmp}/child\nsleep 300\n')
t0 = time.time()
rc, txt = ls.run_pdal([{"type": "readers.ept"}], 2)
dt = time.time() - t0
print(f"hung: rc {rc} after {dt:.1f} s: {txt}")
assert rc == 124 and "timed out after 2 s" in txt and 3.5 < dt < 8, (rc, dt)
time.sleep(0.5)
child = int(open(f"{tmp}/child").read())
try:
    os.kill(child, 0)
    raise AssertionError("the hung pipeline's child was left running")
except ProcessLookupError:
    pass
# hung once, then fine: the second try answers
flag = f"{tmp}/once"
ls.PDAL = fake("hang_once", f'cat > /dev/null\nif [ ! -e {flag} ]; then touch {flag}; sleep 300; fi\necho fine\n')
rc, txt = ls.run_pdal([{}], 8)              # (not 2 s: on a busy machine the second try's shell alone took that long)
print("hang once:", rc, txt.strip())
assert rc == 0 and "fine" in txt
# S3 "Could not read": tried again (as before), then fine; "no points" and other failures return at once
flag2 = f"{tmp}/twice"
ls.PDAL = fake("flaky", f'cat > /dev/null\nif [ ! -e {flag2} ]; then touch {flag2}; echo "Could not read from x" >&2; exit 1; fi\necho ok\n')
_sl = time.sleep
time.sleep = lambda s: None
rc, txt = ls.run_pdal([{}], 5)
assert rc == 0 and "ok" in txt, (rc, txt)
ls.PDAL = fake("bad", 'cat > /dev/null\necho "no points" >&2\nexit 1\n')
rc, txt = ls.run_pdal([{}], 5)
assert rc == 1 and "no points" in txt
time.sleep = _sl
assert (ls.PDAL_CAP_PC_S, ls.PDAL_CAP_NOAA_S, ls.PDAL_CAP_LAS_S) == (600, 900, 1800)
print("run_pdal: ok")

# the hydrology lock from Python: one holder at a time, a dead owner's lock taken over, the shell's directories
import hydropylock as H
H.DATA = f"{tmp}/data"
os.makedirs(H.DATA)
env = dict(os.environ, HYDRO_POLL_S="0.2")
code = f'''
import sys, time, os
sys.path.insert(0, {os.path.join(HERE, "..", "scripts")!r})
import hydropylock as H
H.DATA = {H.DATA!r}
H.POLL_S = 0.2
time.sleep(float(sys.argv[2]))
with H.exclusive():
    open({tmp!r} + "/times", "a").write(f"start {{sys.argv[1]}} {{time.time():.2f}}\\n")
    time.sleep(2)
    open({tmp!r} + "/times", "a").write(f"end {{sys.argv[1]}} {{time.time():.2f}}\\n")
'''
ps = [subprocess.Popen([sys.executable, "-c", code, n, d], env=env) for n, d in (("a", "0"), ("b", "0.3"))]
for p in ps:
    assert p.wait(timeout=60) == 0
ev = [l.split() for l in open(f"{tmp}/times")]
print("lock events:", [(e[0], e[1]) for e in ev])
assert [e[0] for e in ev] == ["start", "end", "start", "end"] and ev[0][1] != ev[2][1], ev
assert float(ev[2][2]) >= float(ev[1][2]) - 0.05, "two holders at once"
assert not [f for f in os.listdir(H.DATA) if f.startswith(".hydro")], os.listdir(H.DATA)
# a lock left by a killed process (nobody alive in pid or step) is taken over; a live owner's is not
d = H._dir(1)
os.mkdir(d)
dead = subprocess.Popen(["true"]); dead.wait()
open(f"{d}/pid", "w").write(str(dead.pid))
assert H._try(d) and open(f"{d}/pid").read() == str(os.getpid())
os.remove(f"{d}/pid"); os.rmdir(d)
os.mkdir(d)
open(f"{d}/pid", "w").write(str(os.getppid()))        # a live process
assert not H._try(d)
os.remove(f"{d}/pid"); os.rmdir(d)
# two slots: both taken
os.environ["HYDRO_SLOTS"] = "2"
with H.exclusive():
    assert os.path.isdir(H._dir(1)) and os.path.isdir(H._dir(2))
assert not os.path.exists(H._dir(1)) and not os.path.exists(H._dir(2))
# a TERM while holding lets the lock go
code2 = code.replace("time.sleep(2)", "time.sleep(60)")
p = subprocess.Popen([sys.executable, "-c", code2, "c", "0"], env=env)
for _ in range(50):
    if os.path.isdir(H._dir(1)) and os.path.exists(f"{H._dir(1)}/pid"):
        break
    time.sleep(0.1)
p.terminate(); p.wait(timeout=10)
assert not os.path.exists(H._dir(1)), "a terminated step left the lock behind"
print("hydropylock: ok")
# newest(): a river survey's narrow strip holds a bent reach's midpoint but not its box's centre (or_cascades 2026-12-21)
import geopandas as gpd
from shapely.geometry import box as _box, LineString
strip, wide = _box(-122.50, 44.5, -122.49, 44.7), _box(-122.6, 44.4, -122.3, 44.8)
class _Cat: pass
cat = _Cat()
cat.tiles = gpd.GeoDataFrame(dict(project=["NEW", "OLD"]), geometry=[strip, wide], crs=4326)
cat.units = gpd.GeoDataFrame(dict(workunit=["NEW", "OLD"], tiles_as=["NEW", "OLD"], src=["opr", "dogami"]),
                             geometry=[strip, wide], crs=4326)       # (newest survey first, as the catalogue is)
line = LineString([(-122.495, 44.5), (-122.495, 44.7), (-122.45, 44.7)])   # runs up the strip, bends out of it
bb = [line.buffer(0.0005).bounds]
mid = [line.interpolate(0.5, normalized=True)]
assert strip.contains(mid[0]) and not strip.contains(_box(*bb[0]).centroid)
assert ls.newest(cat, 4326, bb)[0][0] == "OLD"                     # the centre alone: the older survey
assert ls.newest(cat, 4326, bb, mid)[0][0] == "NEW"                # with the midpoint: the survey the check counts
print("newest(points): ok")
print("test_lidarstore_robust: ok")
