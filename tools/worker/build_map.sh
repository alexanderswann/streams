#!/bin/zsh
# Build one whole map on the Linux build machine (the laptop's WSL2 Ubuntu; README.md), with the same check a hand-in
# gets (run_area.sh runs audit/scripts/check_build.sh), on main's code exactly (2026-12-01).
#   zsh ~/Fishing/tools/worker/build_map.sh <area> [from-step]    start it; it runs on in the background (an SSH call
#                                                                 may end) and prints where its log is
#   zsh ~/Fishing/tools/worker/build_map.sh status [<area>]       how a build is doing, or all builds' last state: the
#                                                                 step now, and the logs' newest NOTE/RETRY/FAILED/why lines
#   FOREGROUND=1 ... build_map.sh <area>                           run it here instead (a terminal you keep open)
# WORKER_BRANCH (worker.env; default main): the branch built instead of main, e.g. worker-setup while these scripts are
# tested before they are on main. Everything below that says main means that branch then.
# Before it starts: the project is on main and has no local changes in scripts/, tools/, audit/ or tests/; it is brought
# up to origin/main (fast-forward only); the area is one of config.py's AREAS or NEW_AREAS, or a test place in
# tests/new_areas.json (then AREAS_FILE is set as new_area_test.sh does); never an archived map (config.py refuses);
# the key files are there (existence only).
# The build: scripts/run_area.sh <area> [from-step]: run_base, run_mid, run_late in one build slot, then the build check
# into audit/tables/build_<area>/ (PREHANDOFF.md, run_all_status.json). CHECKS=quick or CHECKS=0 pass through.
# While it runs, Windows is kept from sleeping (powershell.exe, WSL's way to the Windows side), like caffeinate on the Mac.
# At the end: data/worker_<area>.json (area, from, commit, times, exit status, run_area's summary lines), which
# tools/worker/pull_map.sh on the Mac reads before it copies anything. Logs: data/{base,mid,late,checks}_<area>.log and
# ~/fishing-logs/build_<area>_<time>.log.
emulate -L zsh
WORKER_ENV=${WORKER_ENV:-$HOME/.config/fishing/worker.env}     # another checkout beside a running build: its own settings file
[[ -f $WORKER_ENV ]] && source $WORKER_ENV
source ${0:a:h:h:h}/scripts/oscompat.sh       # FISHING_ROOT (default ~/Fishing here)
R=${0:a:h:h:h}
PY=$R/.venv/bin/python
LOGS=~/fishing-logs

if [[ ${1:-} == status ]]; then
  for j in $R/data/worker_${2:-*}.json(N); do
    $PY -c "import json, sys; d = json.load(open(sys.argv[1])); print(f\"{d['area']}: {d['state']}, from {d.get('from') or 'the start'}, code {d['commit'][:9]}, started {d['started']}\" + (f\", ended {d['ended']}, exit {d['exit']}\" if d.get('ended') else '')); [print('  ' + l) for l in d.get('summary', [])]" $j
    a=${${j:t:r}#worker_}
    # the drivers' own logs: the step running now (or the last one run), and their newest NOTE, RETRY, FAILED and
    # "why:" lines (2026-12-01: w_nc's 00_area refusal looked like a stall from the header alone)
    lg=($R/data/(base|mid|late)_$a.log(N.Om))      # oldest first; of each, its latest run only (after its last START)
    if (( ${#lg} )); then
      echo "  step: $(grep -h '^== [a-z]' $lg[-1] | tail -1)   ($lg[-1]:t)"
      for l in $lg; do awk '/^== START/ { n = 0; next } { b[++n] = $0 } END { for (i = 1; i <= n; i++) print b[i] }' $l; done |
        grep -E '^(NOTE|RETRY|FAILED|  why:|== STOPPED)' | tail -${STATUS_LINES:-6} | sed 's/^/  /'
    fi
    [[ -n ${2:-} ]] && { l=$($PY -c "import json, sys; print(json.load(open(sys.argv[1])).get('log', ''))" $j); [[ -f $l ]] && { echo "  last lines of $l:"; tail -5 $l | sed 's/^/    /'; }; }
  done
  exit 0
fi
area=${1:-}; from=${2:-}
[[ -n $area && $# -le 2 ]] || { sed -n '2,8p' ${0:a}; exit 2; }
[[ $area == adk_* ]] && { echo "STOP: the Adirondack maps are archived: never built"; exit 2; }

if [[ -z ${_BUILD_MAP_CHILD:-} && -z ${FOREGROUND:-} ]]; then     # start it in the background and say where it is
  mkdir -p $LOGS
  log=$LOGS/build_${area}_$(date +%Y%m%d_%H%M).log
  detach=(nohup); command -v setsid > /dev/null && detach=(setsid nohup)     # its own session: an ended SSH call or
  _BUILD_MAP_CHILD=$log $detach zsh ${0:a} "$@" > $log 2>&1 < /dev/null &     # closed window does not stop it
  pid=$!
  sleep 3
  if kill -0 $pid 2>/dev/null; then
    echo "started: $area${from:+ from $from}, pid $pid, log $log"
    echo "follow:  tail -f $log      state: zsh ${0:a} status $area"
  else
    wait $pid; rc=$?
    (( rc == 0 )) && echo "it finished already:" || echo "it stopped at once (exit $rc):"
    cat $log; exit $rc
  fi
  exit 0
fi
log=${_BUILD_MAP_CHILD:-}

cd $R || exit 1
# the code: main (or WORKER_BRANCH), clean, up to origin's
B=${WORKER_BRANCH:-main}
[[ $(git rev-parse --abbrev-ref HEAD) == $B ]] || { echo "STOP: $R is not on $B"; exit 1; }
dirty=$(git status --porcelain --untracked-files=no -- scripts tools audit tests requirements.txt)
[[ -z $dirty ]] || { echo "STOP: local changes (a worker builds main's code only):"; echo $dirty; exit 1; }
git fetch -q origin "${B}:refs/remotes/origin/${B}" || echo "NOTE: could not reach GitHub: building the $B here, $(git rev-parse --short HEAD)"
git merge -q --ff-only origin/$B 2>/dev/null || { echo "STOP: $B here can't be brought up to origin/$B"; exit 1; }
[[ $(git rev-parse HEAD) == $(git rev-parse origin/$B) ]] ||
  { echo "STOP: $B here has commits origin/$B lacks (a worker builds GitHub's $B only)"; exit 1; }
commit=$(git rev-parse HEAD)
# the area
if ! AREA=$area AREA_SETUP=1 $PY -c "import sys; sys.path.insert(0, 'scripts'); import config" > /dev/null 2>&1; then
  if $PY -c "import json, sys; sys.exit(0 if sys.argv[2] in json.load(open(sys.argv[1])) else 1)" tests/new_areas.json $area; then
    export AREAS_FILE=$R/tests/new_areas.json
    echo "$area: a test place (tests/new_areas.json)"
  fi
fi
AREA=$area AREA_SETUP=1 $PY -c "import sys; sys.path.insert(0, 'scripts'); import config" || exit 2
for k in ~/.config/usgs/api_key ~/.config/fcc/bdc_api; do
  [[ -s $k ]] || echo "NOTE: no $k: the steps that need it run without it (slower USGS limits, or no cell coverage)"
done
[[ -n ${LIDAR_STORE:-} ]] && echo "lidar store $LIDAR_STORE" || echo "NOTE: LIDAR_STORE is unset (setup_worker.sh sets it)"
# stored layers read from a file saved on the Mac's drive (stored.py DRIVE_FILES): here, the copy sync_inputs.sh makes
[[ $OSTYPE == linux* ]] && export STORED_FILES=${STORED_FILES:-$HOME/fishing-stored-files}
# the inputs no step downloads (inputs.txt), as the build is about to read them: their sha256 go with the map
# (push_map.sh) and the Mac refuses it when its own differ (receive_map.sh); sync_inputs.sh copies them from the Mac
$PY $R/tools/worker/inputs.py hash $R/tools/worker/inputs.txt $area > $R/data/worker_inputs_$area.json.tmp &&
  mv $R/data/worker_inputs_$area.json.tmp $R/data/worker_inputs_$area.json || { echo "STOP: could not hash the inputs"; exit 1; }
# git-tracked files under data/ must be this commit's (2026-12-22: worktrees whose data/ was linked to another checkout
# read its older data/stored_layers.csv); receive_map.sh refuses such a map anyway: stop before hours of building
$PY -c "import json, sys; v = json.load(open(sys.argv[1])).get('git/data-not-its-commit'); sys.exit(0 if v == [] else print('STOP: git-tracked data/ files are not this commit\'s:', 'git cannot tell' if v is None else ', '.join(v)) or 1)" \
  $R/data/worker_inputs_$area.json || exit 1
if [[ -f ~/.config/fishing/inputs_synced.json ]]; then
  $PY - $R/data/worker_inputs_$area.json ~/.config/fishing/inputs_synced.json <<'PY'
import json, sys
now, syn = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
d = [k for k in now if k not in syn["files"] or syn["files"][k] != now[k]]
print(f"inputs: verified equal to the Mac's at {syn['when']}" if not d else
      f"NOTE: {len(d)} input(s) changed since sync_inputs.sh verified them ({syn['when']}), e.g. {d[0]}: the Mac will refuse this map unless they equal its own")
PY
else
  echo "NOTE: the inputs were never verified against the Mac's here (sync_inputs.sh): the Mac refuses the map if they differ"
fi

state() {   # state <running|done|failed> [exit] [summary lines...]
  $PY - $R/data/worker_$area.json "$area" "$from" $commit "$t0s" "$1" "${2:-}" "$log" "${@:3}" <<'PY'
import json, os, sys, time
p, area, frm, commit, started, st, rc, log, *summary = sys.argv[1:]
t0 = time.mktime(time.strptime(started, "%Y-%m-%d %H:%M:%S"))       # push_map.sh: national files newer than this
d = dict(area=area, **{"from": frm}, commit=commit, started_epoch=t0, branch=os.environ.get("WORKER_BRANCH", "main"), started=started,
         state=st, log=log, host=os.uname().nodename,
         areas_file=os.environ.get("AREAS_FILE", ""), summary=summary)
if st != "running":
    d.update(ended=time.strftime("%Y-%m-%d %H:%M:%S"), exit=int(rc))
with open(p + ".tmp", "w") as f:
    json.dump(d, f, indent=1)
os.replace(p + ".tmp", p)
PY
}
t0s=$(date '+%Y-%m-%d %H:%M:%S')
state running

# keep Windows awake while the build runs (WSL2: powershell.exe reaches the Windows side); gone when the build ends
awake=""
if command -v powershell.exe > /dev/null; then
  powershell.exe -NoProfile -NonInteractive -Command '$s = Add-Type -Name P -Namespace W -PassThru -MemberDefinition "[DllImport(\"kernel32.dll\")] public static extern uint SetThreadExecutionState(uint f);"; [void]$s::SetThreadExecutionState([uint32]"0x80000001"); while ($true) { Start-Sleep 60 }' \
    > /dev/null 2>&1 < /dev/null &
  awake=$!
  echo "Windows kept awake while this runs (powershell pid $awake)"
fi
trap '[[ -n $awake ]] && kill $awake 2>/dev/null' EXIT INT TERM HUP

echo "== build_map $area${from:+ from $from} on $(hostname), code ${commit[1,9]} ($B), $(date '+%Y-%m-%d %H:%M:%S')"
out=$(mktemp)
cd $R/scripts || exit 1
# its exit status goes through a file: a signal to this script runs the trap above as soon as the pipeline ends, and the
# trap leaves its own status in pipestatus (Kenai, 2026-12-25: a stopped build read as exit 0). No status written: stopped
{ ./run_area.sh $area $from 2>&1; print -r -- $? > $out.rc } | tee $out
rc=$(cat $out.rc 2>/dev/null); rc=${rc:-143}
summary=("${(@f)$(grep -E '^(steps|checks|stamp):' $out)}")
rm -f $out $out.rc
# a build that was stopped (Kenai, 2026-12-25: by the memory guard) can leave exit 0: only run_area.sh's own "steps: OK"
# line, its last word after every step, says that it is whole
(( rc == 0 )) && [[ ${summary[(r)steps: OK*]} != "steps: OK"* ]] && { rc=1; summary=("steps: STOPPED before the end (exit 0, but no 'steps: OK' line)"); }
cd $R
state $( (( rc == 0 )) && echo done || echo failed ) $rc $summary
echo "== build_map $area ended $(date '+%Y-%m-%d %H:%M:%S'), exit $rc: data/worker_$area.json"
(( rc == 0 )) && echo "next: zsh $R/tools/worker/push_map.sh <the Mac's ssh host> $area   (then, on the Mac, receive_map.sh)"
exit $rc
