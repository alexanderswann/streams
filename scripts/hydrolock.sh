# The hydrology lock, sourced by the drivers that run conditioning steps (run_base.sh, run_rebuild_a.sh): one 03_hydrology
# or 03b_stitch at a time across all chains (HYDRO_SLOTS of them, below), since pysheds needs several GB on a big box.
#   source ./hydrolock.sh          at the driver's top level (not inside a function: the traps belong to the script)
#   locked <range or ""> <script>  runs the driver's own `step <range> <script>` with the lock held; its exit status
# The lock is the directory data/.hydro.lock, holding the pid of the driver (`pid`) and of the step it runs (`step`).
# Before 2026-11-23 a killed driver left it behind and every later conditioning step waited on it for ever. Now:
# - the lock is let go when the step ends, and when the driver ends in any other way: on exit, and on INT, TERM and HUP
#   (Ctrl-C, kill, a closed terminal), which first stop the step it was running (a step left running would be a second
#   conditioning step once the lock is free);
# - a driver killed with -9 (or a crash, a restart) can't let go: the next chain takes the lock over once neither the
#   driver nor its step is running any more (a step still running keeps the lock held). The pid file is claimed by
#   renaming it, which only one waiting chain can do; one that finds a live owner in it puts it back.
HYDRO_LOCK=../data/.hydro.lock          # slot 1; slot n is $HYDRO_LOCK.n
# Slots (2026-12-17): HYDRO_SLOTS conditioning steps at once (default 1; the laptop, 26 GB for its builds, runs 2: one
# 03_hydrology box peaked at 4.9 GB there). A slot past the first is taken only while the machine has HYDRO_MIN_FREE_GB
# free (/proc/meminfo's MemAvailable; where there is none, as on the Mac, it counts as free). A step in HYDRO_EXCLUSIVE
# (05e_trace_lines, ~10 GB) takes every slot, in order, so it still runs alone. A chain that has just let a slot go
# waits its turn behind a chain already waiting (before, the driver of a map with many boxes took the lock back at
# once after each box, and another map's 03 waited for all of them: the laptop's feather_yuba, 2026-12-17).
export HYDRO_SLOTS=${HYDRO_SLOTS:-1}      # (exported: hydropylock.py reads it)
HYDRO_MIN_FREE_GB=${HYDRO_MIN_FREE_GB:-14}
# (05e_trace_lines took every slot for its whole run until 2026-12-21; it now takes them itself, for its trace only:
# hydropylock.py. A script listed here still runs alone for all of it.)
HYDRO_EXCLUSIVE=()
_hl_dirs=()
_hl_job=
_hl_gave=0
_hl_wait=../data/.hydro.wait.$$

_hl_alive() {   # _hl_alive <file>...: is any pid written in these files a running process?
  local p
  for p in $(cat "$@" 2>/dev/null); do kill -0 $p 2>/dev/null && return 0; done
  return 1
}

_hl_dir() { (( $1 == 1 )) && print -r -- $HYDRO_LOCK || print -r -- $HYDRO_LOCK.$1 }

_hl_free_gb() {   # MemAvailable in whole GB; 999 where the system has no /proc/meminfo
  local k
  k=$(awk '/^MemAvailable:/ {print $2; exit}' /proc/meminfo 2>/dev/null)
  [[ -n $k ]] && print -r -- $(( k / 1048576 )) || print -r -- 999
}

_hl_try() {   # _hl_try <dir>: take that slot now, or take it over from an owner that is gone; 0 when held
  local d=$1
  if mkdir $d 2>/dev/null; then
    echo $$ > $d/pid
    return 0
  fi
  if [[ -f $d/pid ]] && ! _hl_alive $d/pid $d/step && mv $d/pid $d/pid.$$ 2>/dev/null; then
    if _hl_alive $d/pid.$$ $d/step; then      # a live owner after all: give it back
      mv $d/pid.$$ $d/pid
      return 1
    fi
    echo "== hydro lock: ${d:t}'s owner (pid $(cat $d/pid.$$)) and its step are gone; taken over $(date +%H:%M:%S)" >> $LOG
    rm -f $d/pid.$$ $d/step
    echo $$ > $d/pid
    return 0
  fi
  return 1
}

_hl_others_waiting() {   # another chain, still running, waits for a slot
  local f
  for f in ../data/.hydro.wait.*(N); do
    [[ $f == $_hl_wait ]] && continue
    _hl_alive $f && return 0
    rm -f $f
  done
  return 1
}

hydro_lock_take() {   # hydro_lock_take [all]: one slot, or (all) every slot in order
  local i d
  echo $$ > $_hl_wait
  if (( _hl_gave )) && _hl_others_waiting; then
    sleep 7                                      # longer than a waiting chain's 5 s poll: it gets in first
  fi
  _hl_gave=0
  if [[ ${1:-} == all ]]; then
    for i in {1..$HYDRO_SLOTS}; do
      d=$(_hl_dir $i)
      until _hl_try $d; do sleep 5; done
      _hl_dirs+=($d)
    done
  else
    while :; do
      for i in {1..$HYDRO_SLOTS}; do
        (( i > 1 && $(_hl_free_gb) < HYDRO_MIN_FREE_GB )) && break
        d=$(_hl_dir $i)
        if _hl_try $d; then
          _hl_dirs+=($d)
          break 2
        fi
      done
      sleep 5
    done
  fi
  rm -f $_hl_wait
}

hydro_lock_release() {
  rm -f $_hl_wait
  (( ${#_hl_dirs} )) || return 0
  local d
  for d in $_hl_dirs; do
    rm -f $d/pid $d/step
    rmdir $d 2>/dev/null
  done
  _hl_dirs=()
  _hl_gave=1
}

locked() {   # locked <range or ""> <script>
  local ok d
  if (( ${HYDRO_EXCLUSIVE[(Ie)$2]} )); then hydro_lock_take all; else hydro_lock_take; fi
  step "$1" "$2" &          # in the background, so a signal reaches the driver at once (a foreground step would hold
  _hl_job=$!                # the trap back until it ended)
  for d in $_hl_dirs; do echo $_hl_job > $d/step; done
  wait $_hl_job; ok=$?
  _hl_job=
  hydro_lock_release
  return $ok
}

_hl_stop() {   # on INT, TERM, HUP: stop the step under the lock, let the lock go, end with 128 + the signal's number
  if [[ -n $_hl_job ]]; then
    pkill -TERM -P $_hl_job 2>/dev/null     # the step's python (background jobs ignore Ctrl-C's INT)
    kill -TERM $_hl_job 2>/dev/null
    wait $_hl_job 2>/dev/null
  fi
  hydro_lock_release
  exit $1
}
trap 'hydro_lock_release' EXIT
trap '_hl_stop 130' INT
trap '_hl_stop 143' TERM
trap '_hl_stop 129' HUP
