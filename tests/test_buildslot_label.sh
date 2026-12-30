#!/bin/zsh
# A run whose command line is longer than a symbolic link can hold still gets its build slot (2026-12-30: one such
# ticket stood first in line and kept both free slots from everybody).
cd ${0:A:h}/.. || exit 1
d=$(mktemp -d) || exit 1
trap 'rm -rf "$d"' EXIT
print -r -- 'print -r -- "ran $#"' > $d/job.sh
names=(test_a_rather_long_name_for_a_test_{1..60})
out=$(unset BUILDSLOT_HELD; BUILDSLOT_DIR=$d/slots BUILDSLOT_KIND=scratch BUILDSLOT_POLL=1 perl -e 'alarm 20; exec @ARGV' zsh scripts/buildslot.sh run zsh $d/job.sh $names 2>&1)
[[ $out == *"ran 60"* ]] || { print -r -- "FAIL: a long command line never got a slot: $out"; exit 1; }
grep -q "take slot.1: .*\.\.\. (scratch" $d/slots/buildslot.log || { print -r -- "FAIL: the label isn't cut"; cat $d/slots/buildslot.log; exit 1; }
[[ -z $(ls $d/slots | grep -E "^(slot|wait)\.") ]] || { print -r -- "FAIL: a slot or ticket is left"; exit 1; }
print OK
