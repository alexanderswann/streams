#!/bin/zsh
# Self-test of the shell pieces the builds lean on, on this machine (macOS or Linux; 2026-12-01): oscompat.sh's
# commands, the build slots, the hydrology lock, run_area.sh's argument check and check_build.sh's hard checks. It needs
# no map data and builds nothing; about a minute. Run it after setup_worker.sh, or on the Mac after changing these files.
#   zsh tools/worker/selftest.sh
# Prints one line per check (ok / FAIL) and exits 1 if any failed. Temporary files only; the slots it uses are its own
# (BUILDSLOT_DIR in a temporary folder), so it never takes or waits for a real build slot.
emulate -L zsh
R=${0:a:h:h:h}
source $R/scripts/oscompat.sh
fails=0
ok() { print -r -- "ok    $*" }
no() { print -r -- "FAIL  $*"; fails=$((fails + 1)) }
chk() { local what=$1; shift; if "$@"; then ok $what; else no $what; fi }
T=$(os_mktemp_d selftest) || { no "os_mktemp_d"; exit 1; }
trap 'rm -rf $T' EXIT
[[ -d $T ]] && ok "os_mktemp_d -> $T" || no "os_mktemp_d"
print -n abc > $T/f
chk "os_md5" test "$(os_md5 $T/f)" = 900150983cd24fb0d6963f7d28e17f72
chk "os_date_at" test "$(TZ=UTC os_date_at 86400 +%Y-%m-%d)" = 1970-01-02
os_cp_clone $T/f $T/g && chk "os_cp_clone" cmp -s $T/f $T/g || no "os_cp_clone"
chk "os_dev" test -n "$(os_dev $T)" -a "$(os_dev $T)" = "$(os_dev $T/f)"
(cd $T && sleep 2) & p=$!; sleep 0.5
chk "os_cwd" test "$(os_cwd $p)" = "${T:A}"
wait $p
if [[ $OSTYPE == darwin* ]]; then      # taskpolicy -b: background work waits for idle cores, so a busy Mac may hold it
  chk "os_bg (macOS: defined; not run)" test -n "${functions[os_bg]}"
else
  chk "os_bg" os_bg true
fi
chk "FISHING_ROOT is a folder ($FISHING_ROOT)" test -d $FISHING_ROOT
chk "OS_TMP ($OS_TMP)" test -d $OS_TMP

# the files the user fetched by hand: every reader takes userfiles.ROOT (USER_FETCHED), never a folder of the Mac's
# own, which isn't there on the laptop (2026-12-16: five readers named /Users/mac/fishing-inbox/... outright)
bad=$(grep -n -E "/Users/mac/fishing-inbox|~/fishing-inbox" $R/scripts/*.py | grep -v "^$R/scripts/userfiles.py:" | grep -v -E ":[0-9]+:\s*#" | head -3)
chk "no script names the Mac's own inbox folder (userfiles.ROOT)${bad:+: ${bad//$R\//}}" test -z "$bad"
# zsh reads "$name:t..." as $name with the :t modifier ("$want:tools/..." lost its "t"; "$BRANCH:refs/..." its "r"):
# a variable before a colon is braced, ${name}:... (or ${name:h} for a modifier meant)
bad=$(grep -n -E '\$[A-Za-z_][A-Za-z_0-9]*:[a-zA-Z]' $R/scripts/*.sh $R/tools/*.sh $R/tools/worker/*.sh $R/tools/worker/mac/*.sh $R/audit/scripts/*.sh 2>/dev/null | grep -v -E '^[^:]+:[0-9]+:[[:space:]]*#' | head -3)
chk "no unbraced \$name: before a letter in the zsh scripts${bad:+: ${bad//$R\//}}" test -z "$bad"
# the inputs list parses, and every line of it names a folder or file the steps read
out=$($R/.venv/bin/python $R/tools/worker/inputs.py paths $R/tools/worker/inputs.txt la 2>&1)
chk "tools/worker/inputs.txt parses (inputs.py paths)" test $? = 0 -a -n "$out"
# git-tracked data/ files are this commit's, also through a data/ that links elsewhere (2026-12-22)
td=$($R/.venv/bin/python -c "import sys; sys.path.insert(0, '$R/tools/worker'); import inputs; print(inputs.tracked_differs('$R'))" 2>&1)
chk "git-tracked data/ files are this commit's ($td)" test "$td" = "[]"

# build slots, in a folder of their own
export BUILDSLOT_DIR=$T/slots BUILDSLOT_POLL=1
out=$(zsh -c "source $R/scripts/buildslot.sh; buildslot_acquire selftest; zsh $R/scripts/buildslot.sh status; buildslot_release; zsh $R/scripts/buildslot.sh status" 2>&1)
chk "buildslot take, status, free" eval '[[ $out == *"slot.1: selftest ("*"since "[0-9][0-9]:[0-9][0-9]")"* && $out == *"holders: none"* ]]'
out=$(zsh $R/scripts/buildslot.sh run zsh -c 'zsh '$R'/scripts/buildslot.sh status' 2>&1)
chk "buildslot run" eval '[[ $out == *"holders: slot.1: zsh -c"* ]]'
(zsh -c "source $R/scripts/buildslot.sh; buildslot_acquire hold1; sleep 12" > /dev/null 2>&1 &)
(zsh -c "source $R/scripts/buildslot.sh; buildslot_acquire hold2; sleep 12" > /dev/null 2>&1 &)
until [[ -L $BUILDSLOT_DIR/slot.1 && -L $BUILDSLOT_DIR/slot.2 ]]; do sleep 0.5; done
out=$(zsh -c "source $R/scripts/buildslot.sh; buildslot_acquire third; echo got" 2>&1)
chk "buildslot waits when both are held, then takes one" eval '[[ $out == "== waiting for a build slot"*"hold1"*"== build slot "*" taken "*"got" ]]'
unset BUILDSLOT_DIR BUILDSLOT_POLL

# the hydrology lock
mkdir -p $T/h/data $T/h/scripts
out=$(cd $T/h/scripts && LOG=$T/h/log zsh -c "source $R/scripts/hydrolock.sh; step() { [[ -d ../data/.hydro.lock ]] && echo held; }; locked '' x; [[ -d ../data/.hydro.lock ]] && echo left || echo freed")
chk "hydrolock holds while the step runs, frees after" test "$out" = $'held\nfreed'

# the download retry (netretry.sh): run_base.sh with stand-in steps, in a folder and build slots of its own. A refusal
# that can only repeat fails at once, with its message under FAILED; a network failure is tried once more.
if [[ -x $R/.venv/bin/python ]]; then
  D=$T/drv; mkdir -p $D/scripts $D/data $D/.venv/bin
  ln -s ${R}/.venv/bin/python $D/.venv/bin/python
  cp $R/scripts/{run_base.sh,buildslot.sh,hydrolock.sh,netretry.sh} $D/scripts/
  print -r -- 'import sys' > $D/scripts/build_stamp.py
  cat > $D/scripts/00_area.py <<'PY'
import os, sys
if os.environ["STUB"] == "refuse":
    sys.exit("the outline needs a box of 35,136 km2, more than one box can hold: split it into ranges")
class FetchError(RuntimeError):      # as netfetch.FetchError: what geomatch.py raises when a server gives up (2026-12-02)
    pass
if os.environ["STUB"] == "giveup":
    raise FetchError("https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_MVUM_02/MapServer/1: no usable answer after 4 tries ({})")
if os.environ["STUB"] == "giveup_plain":
    raise RuntimeError("no usable answer from https://example.invalid/layer")
print("Traceback (most recent call last):\nnetfetch.NetworkDown: tnmaccess.nationalmap.gov: no answer (selftest)")
sys.exit(1)
PY
  for stub in refuse net giveup giveup_plain; do
    rm -f $D/data/base_t_$stub.log
    STUB=$stub NET_PAUSE=1 BUILDSLOT_DIR=$T/slots2 zsh $D/scripts/run_base.sh t_$stub > /dev/null 2>&1
  done
  l1=$(<$D/data/base_t_refuse.log); l2=$(<$D/data/base_t_net.log)
  chk "a refusal fails at once, its message under FAILED" eval '[[ $l1 != *RETRY* && $l1 == *"FAILED t_refuse/all 00_area"*"  why: the outline needs a box"* ]]'
  chk "a network failure is tried once more" eval '[[ $l2 == *"RETRY t_net/all 00_area"*"FAILED t_net/all 00_area"*"  why: netfetch.NetworkDown"* ]]'
  l3=$(<$D/data/base_t_giveup.log); l4=$(<$D/data/base_t_giveup_plain.log)
  chk "a server that gives up after its tries (FetchError) is tried once more" eval '[[ $l3 == *"RETRY t_giveup/all 00_area"*"FAILED t_giveup/all 00_area"*"  why: "*"FetchError: "*"no usable answer"* ]]'
  chk "\"no usable answer\" in a plain error is tried once more" eval '[[ $l4 == *"RETRY t_giveup_plain/all 00_area"* ]]'
else
  print -r -- "skip  the download retry (no .venv)"
fi

# one memory-heavy step at a time: two run_mid.sh side by side, with stand-in steps; their 05e_trace_lines must not overlap
# (05e takes the hydrology lock itself for its trace, hydropylock.py, as 03 and 03b take it from the driver; 2026-12-21)
if [[ -x $R/.venv/bin/python ]]; then
  M=$T/mid; mkdir -p $M/scripts $M/data $M/.venv/bin
  ln -s ${R}/.venv/bin/python $M/.venv/bin/python
  cp $R/scripts/{run_mid.sh,buildslot.sh,hydrolock.sh,netretry.sh,settings.sh} $M/scripts/
  print -r -- 'import sys' > $M/scripts/build_stamp.py
  printf '%s\n' 'import os' 'REGIONS = {"r1": {}}' 'LONG_TRAIL = None' > $M/scripts/config.py
  for s_ in 02f_known_falls 02b_download_flow 05d_lakes lake_bathymetry 02h_buried_inputs 02i_gnis_names 05_score 02g_greenness \
            05c_drainages 05b_flow 02d_trails 02e_access; do print -r -- 'pass' > $M/scripts/$s_.py; done
  cp $R/scripts/hydropylock.py $M/scripts/
  cat > $M/scripts/05e_trace_lines.py <<'PY'
import os, time, hydropylock
time.sleep(3)                                  # (a download phase: no lock)
with hydropylock.exclusive():
    with open(os.path.join("..", "data", "trace_times"), "a") as f:
        f.write(f"start {time.time():.3f}\n")
    time.sleep(8)
    with open(os.path.join("..", "data", "trace_times"), "a") as f:
        f.write(f"end {time.time():.3f}\n")
PY
  BUILDSLOT_DIR=$T/slots3 BUILDSLOT_POLL=1 zsh $M/scripts/run_mid.sh m1 > /dev/null 2>&1 & p1=$!
  BUILDSLOT_DIR=$T/slots3 BUILDSLOT_POLL=1 zsh $M/scripts/run_mid.sh m2 > /dev/null 2>&1 & p2=$!
  wait $p1 $p2
  out=$(<$M/data/trace_times)
  chk "05e runs one at a time across two builds" eval '[[ $out == "start "*$'"'"'\n'"'"'"end "*$'"'"'\n'"'"'"start "*$'"'"'\n'"'"'"end "* ]]'
  chk "both builds finished their mid steps" eval '[[ $(grep -c "^== DONE" $M/data/mid_m1.log $M/data/mid_m2.log | grep -c ":1$") == 2 ]]'
else
  print -r -- "skip  05e one at a time (no .venv)"
fi

# run_area.sh's argument check; check_build.sh's hard checks on this checkout's committed code
out=$(cd $R/scripts && ./run_area.sh 2>&1); rc=$?
chk "run_area.sh usage" eval '(( rc == 2 )) && [[ $out == usage:* ]]'
if [[ -z $(git -C $R status --porcelain --untracked-files=no -- scripts) && -x $R/.venv/bin/python ]]; then
  mkdir -p $T/root/output; git -C $R archive HEAD scripts | tar -x -C $T/root
  mkdir -p $T/a $T/b; cp $R/README.md $T/a/; { echo selftest; tail -n +2 $R/README.md; } > $T/b/README.md
  (cd $T && diff -u a/README.md b/README.md > p.patch)
  lbl=selftest_$$
  out=$(QUICK=1 AREAS=none BASE=HEAD zsh $R/audit/scripts/check_build.sh $lbl $T/root 2>&1)
  chk "check_build.sh hard checks pass on the committed tree" eval '[[ $out == *"all scripts compile"* && $out == *"are exactly the committed tree"* ]]'
  out=$(QUICK=1 AREAS=none BASE=HEAD zsh $R/audit/scripts/check_build.sh $lbl $T/root $T/p.patch 2>&1)
  want="applies: p.patch (md5 $(os_md5 $T/p.patch | cut -c1-8))"
  chk "check_build.sh reads a patch's md5" eval '[[ $out == *"$want"* ]]'
  rm -rf $R/audit/tables/$lbl
else
  print -r -- "skip  check_build.sh (scripts/ has local changes, or no .venv)"
fi
print
(( fails )) && { print -r -- "$fails check(s) FAILED"; exit 1; }
print -r -- "all checks ok on $(uname -s) ($OSTYPE)"
