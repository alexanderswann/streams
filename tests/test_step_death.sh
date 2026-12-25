#!/bin/zsh
# A step that is killed says so in the driver's "why:" line, and 11g_stored writes a layer whole or not at all
# (2026-12-24: 11g_stored died without a word on central_vt; the log blamed the last layer it had read).
# Run: zsh tests/test_step_death.sh  (no network, no map touched)
cd ${0:a:h}/.. || exit 1
P=${PY:-.venv/bin/python}; [[ -x $P ]] || P=/Users/mac/Fishing/.venv/bin/python
source scripts/netretry.sh
D=$(mktemp -d); LOG=$D/log; print "before" > $LOG
run1() { "$@" >> $LOG 2>&1 && return 0; rc=$?; why_failed $LOG 1 $rc; return 1 }
w=$(run1 $P -c "import os,signal; print('last layer read', flush=True); os.kill(os.getpid(), signal.SIGSEGV)")
[[ $w == "killed or crashed (signal 11, SIGSEGV); last line: last layer read" ]] || { echo "FAIL: $w"; exit 1 }
w=$(run1 $P -c "print('x', flush=True); raise SystemExit('STOP: no table')")
[[ $w == "STOP: no table" ]] || { echo "FAIL: $w"; exit 1 }
for f in run_base run_late run_mid run_rebuild_a run_refresh_late; do    # every driver hands the code on, taken right after the step
  grep -A1 -e "&& return 0$" scripts/$f.sh | grep -q '^    rc=\$?$' && grep -q 'why_failed $LOG $n0 $rc' scripts/$f.sh || { echo "FAIL: $f.sh"; exit 1 }
done
$P - $D <<'PY' || exit 1
import ast, os, sys, threading, geopandas as gpd, pyogrio
from shapely.geometry import Point
src = open("scripts/11g_stored.py").read()
ns = dict(os=os, _save_lock=threading.Lock())
exec(compile(ast.Module([n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "save"], []), "save", "exec"), ns)
g = lambda k: gpd.GeoDataFrame({"Name": range(k), "NAME": range(k)}, geometry=[Point(i, i) for i in range(k)], crs=4326)
p = f"{sys.argv[1]}/vt_x.gpkg"
ns["save"](g(3), p)
assert len(gpd.read_file(p)) == 3 and pyogrio.list_layers(p)[0][0] == "vt_x", "the layer keeps its key as its name"
class Dies:                                    # a write that dies half way
    columns = ["a"]
    def to_file(self, path, **k): open(path, "wb").write(b"half"); raise KeyboardInterrupt
try: ns["save"](Dies(), p)
except KeyboardInterrupt: pass
assert len(gpd.read_file(p)) == 3, "the last run's file is still whole"
ns["save"](g(5), p)
assert len(gpd.read_file(p)) == 5 and os.listdir(sys.argv[1]).count("vt_x.part.gpkg") == 0
ts = [threading.Thread(target=ns["save"], args=(g(50 + i), f"{sys.argv[1]}/k{i}.gpkg")) for i in range(16)]
[t.start() for t in ts]; [t.join() for t in ts]
assert all(len(gpd.read_file(f"{sys.argv[1]}/k{i}.gpkg")) == 50 + i for i in range(16))
PY
rm -rf $D; echo "test_step_death: OK"
