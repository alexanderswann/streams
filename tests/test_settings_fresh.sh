#!/bin/zsh
# run_mid.sh and run_late.sh work a map's settings out again before its first step (scripts/settings.sh), also when the
# build starts at a later one, so a source added to sources.py since the last whole build is read; not when only the
# drawing steps run. Stand-in steps in a throw-away root. Run:  zsh tests/test_settings_fresh.sh
R=${0:a:h:h}; T=$(mktemp -d); trap 'rm -rf $T' EXIT
PY=$R/.venv/bin/python; [[ -x $PY ]] || PY=/Users/mac/Fishing/.venv/bin/python
fail=0
chk() { if eval "$2"; then print -r -- "ok    $1"; else print -r -- "FAIL  $1 (ran: $ran)"; fail=1; fi }
M=$T/root; mkdir -p $M/scripts $M/data $M/output/m1 $M/output/m2 $M/.venv/bin; ln -sf $PY $M/.venv/bin/python
cp $R/scripts/{run_mid.sh,run_late.sh,run_refresh_late.sh,buildslot.sh,hydrolock.sh,netretry.sh,settings.sh,oscompat.sh,lidarshare.py} $M/scripts/
print -r -- 'import sys' > $M/scripts/build_stamp.py; : > $M/scripts/profiles.html
printf '%s\n' 'import os' 'REGIONS = {"r1": {}}' 'LONG_TRAIL = None' > $M/scripts/config.py
steps=($(grep -hoE '(^|[ ;&|])run \$a (""|\$r) [0-9a-z_]+' $R/scripts/run_{mid,late,refresh_late}.sh | awk '{print $NF}' | sort -u))
for s_ in 00_area $steps; do print -r -- "import os; open('$T/ran', 'a').write(os.environ['AREA'] + ':$s_ ')" > $M/scripts/$s_.py; done
go() {   # go <driver> <from> <map ...>
  local d=$1; : > $T/ran; rm -f $T/reached
  FROM=$2 FROM_REACHED=$T/reached BUILDSLOT_DIR=$T/slots BUILDSLOT_POLL=1 NET_PAUSE=0 zsh $M/scripts/$d ${@:3} > /dev/null 2>&1; rc=$?
  ran=$(<$T/ran)
}
go run_mid.sh "" m1;              chk "a whole run_mid.sh: first the settings, once" '[[ $ran == "m1:00_area m1:"* && ${#${(M)${=ran}:#m1:00_area}} == 1 ]]'
go run_mid.sh 05e_trace_lines m1; chk "from 05e_trace_lines: the settings, then it" '[[ $ran == "m1:00_area m1:05e_trace_lines "* ]]'
go run_late.sh "" m1 m2;          chk "run_late.sh for two maps: each map's own, before its first step" '[[ $ran == "m1:00_area m1:07"*" m2:00_area m2:07"* && ${#${(M)${=ran}:#*:00_area}} == 2 ]]'
go run_late.sh 11_context m1;     chk "from 11_context: the settings, then it" '[[ $ran == "m1:00_area m1:11_context "* ]]'
for s_ in 06_map 06p_pages 11g_stored; do
  go run_late.sh $s_ m1;          chk "from $s_: the settings stay as they are" '[[ $ran == "m1:$s_"* && $ran != *00_area* ]]'
done
go run_refresh_late.sh "" $M 11 m1
chk "run_refresh_late.sh too" '[[ $ran == "m1:00_area m1:11_context "* ]]'
print -r -- 'raise SystemExit("no network")' > $M/scripts/00_area.py
go run_late.sh "" m1;             chk "settings that can't be worked out: a NOTE, and the build goes on" '(( rc == 0 )) && [[ $ran == "m1:07"* ]] && grep -q "NOTE m1: settings not worked out again" $M/data/late_m1.log'
(( fail )) && { echo "test_settings_fresh: FAIL"; exit 1; }
echo "test_settings_fresh: ok"
