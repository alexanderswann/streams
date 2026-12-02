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
