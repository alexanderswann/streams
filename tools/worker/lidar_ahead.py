"""A second pair of hands for a running 05e_trace_lines.py: downloads the lidar tiles it still needs, from the END of its
list, into the same store, while the step itself works from the start. The step asks lidarstore.held() before each tile, so
a tile that is there already costs it nothing; where the two meet both may write one tile, whole each time (temporary name,
then renamed). Nothing of the running build is touched: only the store is written (and, by the catalogue it reads as the
step does, the area's kept lists of lidar surveys in data/raw/<area>/_shared/cache, when those are missing or old).
Start it once the step's log says "point clouds, round 1": the ground grids from point clouds are the long part.

    python lidar_ahead.py <pid of the running 05e_trace_lines.py> [--floor GB] [--most N] [--test N]

Run it from anywhere with the build's own python: folder, area, store and PDAL come from that process (/proc/<pid>).
It starts with 4 downloads at once and adds 4 every 2 minutes for as long as the whole line gets at least 10 % faster by it
(most: 24); when 4 more bring less than that, they go again. It ends by itself: list done, the step ended, or under --floor
GB free on the store's disk (62). Under 10 GB of free memory it goes down to 2 downloads.

Written 2026-12-25 for Kenai: 6 point-cloud reads at once brought 4.9 MB/s with the processor 88 % idle; 13 h of downloads.
Tried on 63 tiles of AK_Kenai_2008, two of it at once on one store: 0 failed, each tile fetched where it was missing only.
Its first run there found that the step had begun without NOAA's surveys (974 reaches): a dropped request.
"""
import os, sys, time, threading

args = sys.argv[1:]
pid = int(args[0])
opt = lambda k, d: type(d)(args[args.index(k) + 1]) if k in args else d
FLOOR, MOST, TEST = opt("--floor", 62.0), opt("--most", 24), opt("--test", 0)
STEP = 4


def alive():
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


if os.path.isdir(f"/proc/{pid}") and "LIDAR_AHEAD" not in os.environ:
    # the running step's own settings (never printed), then this file again under them
    cmd = open(f"/proc/{pid}/cmdline").read().split("\0")
    if not any("05e_trace_lines.py" in c for c in cmd):
        sys.exit(f"process {pid} is not 05e_trace_lines.py: {' '.join(cmd)[:120]}")
    env = dict(e.split("=", 1) for e in open(f"/proc/{pid}/environ").read().split("\0") if "=" in e)
    env["LIDAR_AHEAD"] = "1"
    me, cwd = os.path.abspath(__file__), os.readlink(f"/proc/{pid}/cwd")
    os.chdir(cwd)
    os.execve(sys.executable, [sys.executable, "-u", me] + args, env)

os.environ.setdefault("MALLOC_ARENA_MAX", "2")          # (05e's first lines would start this process again without it)
HERE = os.getcwd()
sys.path.insert(0, HERE)
SRC = open(f"{HERE}/05e_trace_lines.py").read()
END = "# ---- lidar: the blocks the reaches to trace need"
if SRC.count(END) != 1:
    sys.exit("05e_trace_lines.py is not the version this was written for")
g = {"__name__": "lidar_ahead_plan", "__file__": f"{HERE}/05e_trace_lines.py"}
exec(compile(SRC[:SRC.index(END)], "05e_trace_lines.py", "exec"), g)       # its own choice of reaches, read only
import numpy as np, shapely                             # noqa: E402
import lidarstore                                       # noqa: E402
L, P, cat, EPSG, todo = (g[k] for k in ("L", "P", "cat", "EPSG", "todo"))
if TEST:
    todo = g["need_lidar"][:TEST]
if cat is None or g["store"] is None:
    sys.exit("no lidar catalogue or no store: nothing to do")


def windows(i):                                         # as 05e_trace_lines.py's
    n_ch = max(1, int(np.ceil((L[i].length - P["OVERLAP"]) / (P["CHUNK"] - P["OVERLAP"]))))
    s_ = np.linspace(0, L[i].length, n_ch + 1)
    for k in range(n_ch):
        a = max(0.0, s_[k] - (P["OVERLAP"] / 2 if k else 0))
        b = min(L[i].length, s_[k + 1] + (P["OVERLAP"] / 2 if k < n_ch - 1 else 0))
        c = shapely.ops.substring(L[i], a, b).buffer(P["W"] + 2).bounds
        yield (np.floor(c[0]), np.floor(c[1]), np.ceil(c[2]), np.ceil(c[3]))


need = lidarstore.plan(cat, EPSG, [w for i in todo for w in windows(i)], False)
# and the long part: the ground grids from point clouds, for the reaches under no DEM survey (the step's "point clouds, round 1")
bare = [i for i in todo if g["sv_src"][i] in ("", "none")]
if bare and lidarstore.pdal_ok():
    _, pc = lidarstore.add_point_clouds(cat, EPSG, [w for i in bare for w in windows(i)], f"{g['SHARED']}/cache")
    print(f"{time.strftime('%H:%M:%S')} {len(need)} DEM tiles; {len(pc)} point-cloud tiles over {len(bare)} reaches without a DEM", flush=True)
    for u, b in pc.items():
        need.setdefault(u, set()).update(b)
miss = {u: b - lidarstore.held(u) for u, b in need.items()}
miss = {u: b for u, b in miss.items() if b}
left = sorted(miss)                                     # the step's own order: taken here from its end
n_tiles, n_blocks = len(left), sum(len(b) for b in miss.values())
print(f"{time.strftime('%H:%M:%S')} {len(need)} tiles needed, {n_tiles} with {n_blocks} blocks still to download", flush=True)

lock, want, busy, got, bad = threading.Lock(), [STEP], [0], [0], []
stop = [""]


def worker(k):
    while not stop[0]:
        with lock:
            u = left.pop() if left and k < want[0] else None
            busy[0] += u is not None
            if u is None and not left:
                return
        if u is None:
            time.sleep(3)
            continue
        try:
            n = lidarstore.fetch(u, miss[u])
            with lock:
                got[0] += n
        except Exception as ex:                         # noqa: BLE001  the step itself asks for this tile again
            bad.append(f"{u[-60:]}: {str(ex)[:80]}")
            if len(bad) >= 20 and not got[0]:
                stop[0] = "no tile could be downloaded"
        finally:
            with lock:
                busy[0] -= 1


def line_bytes():
    try:
        return sum(int(x.split(":")[1].split()[0]) for x in open("/proc/net/dev") if ":" in x and "lo:" not in x)
    except OSError:
        return None


def mem_gb():
    try:
        return next(int(x.split()[1]) for x in open("/proc/meminfo") if x.startswith("MemAvailable")) / 1048576
    except (OSError, StopIteration):
        return 99.0


ts = [threading.Thread(target=worker, args=(k,), daemon=True) for k in range(MOST)]
for t in ts:
    t.start()
best, settled, every = 0.0, False, 5 if TEST else 120
t0, b0, g0 = time.time(), line_bytes(), 0
while any(t.is_alive() for t in ts):
    for _ in range(every):
        time.sleep(1)
        if not any(t.is_alive() for t in ts):
            break
    now, b1, mem = time.time(), line_bytes(), mem_gb()
    mbs = (b1 - b0) / (now - t0) / 1e6 if b1 is not None else 0.0
    rate, n_now = (got[0] - g0) / (now - t0), want[0]
    if not alive():
        stop[0] = "the step has ended"
    elif lidarstore.free_gb() < FLOOR:
        stop[0] = f"under {FLOOR} GB free"
    elif mem < 10:
        want[0], settled = 2, True
    elif not settled:
        if mbs >= best * 1.10 and n_now + STEP <= MOST and mem > 14:
            best, want[0] = mbs, n_now + STEP
        else:
            want[0], settled = (n_now if mbs >= best * 1.10 else max(STEP, n_now - STEP)), True
    print(f"{time.strftime('%H:%M:%S')} line {mbs:.1f} MB/s in all; here {n_now} at once, {rate:.1f} blocks/s, {got[0]} blocks so far, "
          f"{len(left)} of {n_tiles} tiles left on this list, {len(bad)} failed; next {want[0]} at once; memory {mem:.0f} GB", flush=True)
    t0, b0, g0 = now, b1, got[0]
    if stop[0]:
        for t in ts:
            t.join(900)
        break
print(f"{time.strftime('%H:%M:%S')} END ({stop[0] or 'list done'}): {got[0]} blocks downloaded, {len(bad)} tiles failed"
      + (f" ({'; '.join(bad[:3])})" if bad else ""), flush=True)
