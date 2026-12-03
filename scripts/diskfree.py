"""Free space on a disk, as the build's guards should read it.

The user, 2026-12-02: "keep building like we have 200gb free, trust that apple will purge". On a Mac, plain free space
(shutil.disk_usage, df) leaves out what macOS calls purgeable: iCloud Drive files kept on the Mac (copies it can remove,
the files staying in iCloud), caches. That day the Mac had 16.8 GB plainly free and 174 GB "available" in Finder, most
of the gap the user's iCloud Desktop and Documents. macOS frees purgeable space when space is asked for "important
usage", so on a Mac the guards read that figure (NSURLVolumeAvailableCapacityForImportantUsageKey, through osascript's
ObjC bridge); asking for it is also what tells macOS to make the room. Elsewhere (Linux, the laptop worker), or where
the figure can't be read, plain free space as before.

    free_gb(path) -> float
"""
import os
import shutil
import subprocess
import sys
import time

_cache = {}   # path -> (time read, GB): the osascript call takes ~0.2 s, a guard may ask per tile


def _important_gb(path):
    js = ('ObjC.import("Foundation");'
          f'var u=$.NSURL.fileURLWithPath({path!r});'
          'var r=u.resourceValuesForKeysError($(["NSURLVolumeAvailableCapacityForImportantUsageKey"]), null);'
          'ObjC.unwrap(r.objectForKey("NSURLVolumeAvailableCapacityForImportantUsageKey"))')
    out = subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=20)
    v = float(out.stdout.strip())
    if v <= 0:
        raise ValueError("no figure")
    return v / 1e9


def free_gb(path="/"):
    """GB free on path's disk: on macOS what macOS can make available (purgeable included), else plain free."""
    path = os.path.abspath(path)
    while not os.path.exists(path):
        path = os.path.dirname(path)
    now = time.time()
    hit = _cache.get(path)
    if hit and now - hit[0] < 60:
        return hit[1]
    plain = shutil.disk_usage(path).free / 1e9
    gb = plain
    if sys.platform == "darwin":
        try:
            gb = max(plain, _important_gb(path))
        except Exception:   # noqa: BLE001  no osascript, an odd volume: plain free space
            pass
    _cache[path] = (now, gb)
    return gb


if __name__ == "__main__":
    for p in sys.argv[1:] or ["/"]:
        print(f"{p}: {free_gb(p):.1f} GB (plain {shutil.disk_usage(p).free / 1e9:.1f} GB)")
