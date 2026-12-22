"""05e_trace_lines.py's trace workers, self-contained: started with multiprocessing's "spawn", never "fork".

A forked worker inherits the parent's locks as they were at the fork: after the downloads (threads, GDAL, curl) one
could be held by a thread that no longer exists in the child, and the worker waits on it forever (ne_ct on the
laptop, Linux, 2026-12-02: 4 workers asleep at 0 % CPU for 50 min after "0/83 traced"). A spawned worker starts a
fresh interpreter: it imports only this module (and what it imports) and gets the lidar catalogue once, from
init(); each task carries everything its reaches need (the line, the other lines, roads and lakes around it).

pool(n, tiles, units, crs, P) makes the pool; work(task) traces one task's reaches.
"""
import sys

_li, _P = None, None


def init(tiles, units, crs, P):
    global _li, _P
    import lidarstore

    class _Cat:
        pass
    c = _Cat()
    c.tiles, c.units = tiles, units
    _li, _P = lidarstore.Lidar(c, crs), P


def work(task):
    """task: (chunk id, [(i, line, other lines, roads, lakes)]) -> (chunk id, [(i, kept, wkb, raw wkb or None, survey read from or None)]).
    raw: lidar's whole lowest path along the reach, lightly smoothed, before any stretch is judged (kept so a drawing
    change never needs a new trace)."""
    import shapely, tracelines
    cid, rows = task
    out = []
    for i, line, oth, rd, wt in rows:
        try:
            r = tracelines.trace(line, _li.read, oth, shapely.union_all(rd) if len(rd) else None,
                                 shapely.union_all(wt) if len(wt) else None, _P)
            raw = None
            if r.get("raw") is not None and len(r["raw"]) > 1:
                xy = tracelines._smooth_path(tracelines._densify(r["raw"], 1.0), _P["SMOOTH"])
                raw = shapely.to_wkb(shapely.LineString(xy).simplify(0.3))
            out.append((i, r["kept"], shapely.to_wkb(r["geom"]), raw, r.get("read_wu")))
        except Exception as ex:               # noqa: BLE001  a reach that can't be traced keeps its line
            out.append((i, f"error:{type(ex).__name__}", shapely.to_wkb(line), None, None))
    _li.close()                               # the tile files a task opened, closed after it
    return cid, out


class pool:
    """with pool(n, tiles, units, crs, P) as p: p.imap_unordered(work, tasks). A spawned worker would run the
    parent's script again before starting (multiprocessing imports __main__ from its file), and 05e is a script
    with no __main__ guard: its __file__ is hidden while the pool lives, so a worker imports only this module."""

    def __init__(self, n, tiles, units, crs, P):
        self.args = (n, (tiles, units, crs, P))

    def __enter__(self):
        import multiprocessing as mp
        self.main = sys.modules["__main__"]
        self.file = self.main.__dict__.pop("__file__", None)
        n, initargs = self.args
        self.p = mp.get_context("spawn").Pool(n, initializer=init, initargs=initargs)
        return self.p

    def __exit__(self, *exc):
        try:
            self.p.__exit__(*exc)
        finally:
            if self.file is not None:
                self.main.__file__ = self.file
        return False
