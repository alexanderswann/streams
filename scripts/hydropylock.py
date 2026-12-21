"""The hydrology lock (scripts/hydrolock.sh) taken from Python, for a step that needs the machine to itself for part of
its run only (2026-12-21: 05e_trace_lines held it through its whole download phase, ~10 h on the laptop's or_cascades,
and every other map's 03_hydrology and 03b_stitch waited; the trace phase is the one that holds ~10 GB).

    import hydropylock
    with hydropylock.exclusive():       # every slot, as the shell's `locked` took them for a HYDRO_EXCLUSIVE step
        ... the memory-heavy part ...

The same directories as the shell's (data/.hydro.lock, .hydro.lock.2 ...), each holding this process's pid in `pid`, and
a wait file data/.hydro.wait.<pid> while waiting, so the shell chains see this step as they see each other: they wait
for it, and a lock left by a killed process is taken over once no process in `pid` or `step` runs. HYDRO_SLOTS (hydrolock.sh
exports it) says how many slots there are. SIGTERM / SIGHUP / SIGINT while the lock is held let it go before the process ends."""
import atexit, contextlib, os, signal, time

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "data")
POLL_S = float(os.environ.get("HYDRO_POLL_S", "5"))
_held = []


def _slots():
    return max(1, int(os.environ.get("HYDRO_SLOTS", "1") or 1))


def _dir(i):
    d = os.path.join(DATA, ".hydro.lock")
    return d if i == 1 else f"{d}.{i}"


def _alive(*files):
    for f in files:
        try:
            pids = open(f).read().split()
        except OSError:
            continue
        for p in pids:
            try:
                os.kill(int(p), 0)
                return True
            except PermissionError:
                return True
            except (OSError, ValueError):
                pass
    return False


def _try(d):
    """Take the slot now, or take it over from an owner that is gone; True when held."""
    try:
        os.mkdir(d)
    except FileExistsError:
        pid, step = os.path.join(d, "pid"), os.path.join(d, "step")
        mine = f"{pid}.{os.getpid()}"
        if not os.path.exists(pid) or _alive(pid, step):
            return False
        try:
            os.rename(pid, mine)                    # claimed by renaming: one waiting chain wins
        except OSError:
            return False
        if _alive(mine, step):                      # a live owner after all: given back
            os.rename(mine, pid)
            return False
        print(f"== hydro lock: {os.path.basename(d)}'s owner and its step are gone; taken over", flush=True)
        for f in (mine, step):
            try:
                os.remove(f)
            except OSError:
                pass
    with open(os.path.join(d, "pid"), "w") as f:
        f.write(str(os.getpid()))
    return True


def release():
    while _held:
        d = _held.pop()
        for f in ("pid", "step"):
            try:
                os.remove(os.path.join(d, f))
            except OSError:
                pass
        try:
            os.rmdir(d)
        except OSError:
            pass


atexit.register(release)


@contextlib.contextmanager
def exclusive(what="05e's trace"):
    """Every slot, in order (so it runs alone, as a HYDRO_EXCLUSIVE step did), let go on leaving the block."""
    os.makedirs(DATA, exist_ok=True)
    wait = os.path.join(DATA, f".hydro.wait.{os.getpid()}")
    t0 = time.time()
    with open(wait, "w") as f:
        f.write(str(os.getpid()))
    old = {}

    def bye(sig, frm):
        release()
        signal.signal(sig, old.get(sig, signal.SIG_DFL))
        os.kill(os.getpid(), sig)
    try:
        for s_ in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            try:
                old[s_] = signal.signal(s_, bye)
            except ValueError:                      # not the main thread
                break
        for i in range(1, _slots() + 1):
            d = _dir(i)
            while not _try(d):
                time.sleep(POLL_S)
            _held.append(d)
    finally:
        try:
            os.remove(wait)
        except OSError:
            pass
    if time.time() - t0 > 2:
        print(f"hydro lock for {what}: waited {time.time() - t0:.0f} s", flush=True)
    try:
        yield
    finally:
        release()
        for s_, h in old.items():
            signal.signal(s_, h)
