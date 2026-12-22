"""11g_stored.run_all: at most PER_HOST rows of one host at once, results in the rows' order, and a slow host never
holds a worker another host's row could use (2026-12-22: central_pa's workers all waited on gis.dcnr.pa.gov)."""
import os, ast, time, threading, concurrent.futures as cf
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "11g_stored.py")).read()
fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "run_all")
ns = {"cf": cf, "WORKERS": 4, "PER_HOST": 2, "_host_of": lambda r: r[0]}
exec(compile(ast.Module([fn], []), "run_all", "exec"), ns)
run_all = ns["run_all"]
lock = threading.Lock(); cur = {}; peak = {}; order = []
def run(r):
    h, i, d = r
    with lock:
        cur[h] = cur.get(h, 0) + 1; peak[h] = max(peak.get(h, 0), cur[h])
    time.sleep(d)
    with lock:
        cur[h] -= 1; order.append((h, i))
    return (h, i)
rows = [("slow", i, 3.0) for i in range(6)] + [(f"fast{k}", i, 0.05) for k in range(3) for i in range(5)]
t0 = time.time()
res = run_all(rows, run, workers=4, per_host=2)
assert res == [(h, i) for h, i, _ in rows], "order"
assert max(peak.values()) <= 2, peak
fast_done = max(n for n, (h, _) in enumerate(order) if h.startswith("fast"))
first_slow = min(n for n, (h, _) in enumerate(order) if h == "slow")
print("peak per host", peak, "| all fast rows finished before the first slow one:", fast_done < first_slow, f"| {time.time()-t0:.1f} s")
assert fast_done < first_slow
print("OK")
# the case that stalled central_pa: one host's rows first in line; another host's rows must not wait behind them
order.clear()
rows = [("slow", i, 2.0) for i in range(4)] + [("other", i, 0.05) for i in range(2)]
run_all(rows, run, workers=4, per_host=2)
assert [h for h, _ in order[:2]] == ["other", "other"], order
print("OK: another host's rows ran while the slow host's waited")
