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
