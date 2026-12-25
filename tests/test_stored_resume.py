"""11g_stored: a whole run that is stopped picks up where it was (2026-12-23: or_cascades killed at row 265 of 266 after
9 hours with nothing written). Finished rows are kept per key, of the same reaches only, and not for a --merge."""
import os, ast, gc, time, pickle, tempfile
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "11g_stored.py")).read()
want = ("kept_row", "keep_row", "_trim", "_run")
fns = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name in want]
assert len(fns) == len(want)
d = tempfile.mkdtemp()
ran = []


def run1(r):
    ran.append(r["key"])
    return {r["key"] + "_n": [1, 2]}, dict(key=r["key"], features=2, note=""), f"{r['key']}: 2 features"


ns = dict(os=os, gc=gc, time=time, pickle=pickle, PARTIAL=d + "/.partial", SIG="aaaa", RESUME=True, _run1=run1)
exec(compile(ast.Module(fns, []), "resume", "exec"), ns)
rows = [dict(key=k) for k in ("a", "b", "c")]
first = [ns["_run"](r) for r in rows[:2]]                      # the run is stopped after two rows
assert ran == ["a", "b"] and sorted(os.listdir(d + "/.partial")) == ["a.pkl", "b.pkl"]
again = [ns["_run"](r) for r in rows]                          # the next run reads only the third
assert ran == ["a", "b", "c"], ran
assert [x[:2] for x in again[:2]] == [x[:2] for x in first] and "kept from the run that was stopped" in again[0][2]
ns["SIG"] = "bbbb"                                             # the map's reaches changed: nothing kept counts
ran.clear(); [ns["_run"](r) for r in rows]
assert ran == ["a", "b", "c"]
os.environ["STORED_RESUME"] = "0"                              # asked to start from nothing
ran.clear(); [ns["_run"](r) for r in rows]
assert ran == ["a", "b", "c"]
del os.environ["STORED_RESUME"]
old = time.time() - 8 * 86400                                  # kept rows over a week old are read again
os.utime(d + "/.partial/a.pkl", (old, old))
ran.clear(); [ns["_run"](r) for r in rows]
assert ran == ["a"], ran
open(d + "/.partial/b.pkl", "wb").write(b"cut short")          # a damaged file is no result
ran.clear(); [ns["_run"](r) for r in rows]
assert ran == ["b"], ran
ns["RESUME"] = False                                           # a --merge or a run of some keys: reads, keeps nothing
ran.clear(); os.remove(d + "/.partial/c.pkl"); [ns["_run"](r) for r in rows]
assert ran == ["a", "b", "c"] and not os.path.exists(d + "/.partial/c.pkl")
print("test_stored_resume OK")
