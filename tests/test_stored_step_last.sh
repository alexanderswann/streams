#!/bin/zsh
# The stored layers (11g_stored) are the last step the drivers run that the build stamp knows (the user, 2026-12-24:
# "Move it last"): after the map and its pages, so a stored run by itself leaves the publish gate's answer as it was.
# That holds only while no other step reads what it writes, which is checked here too. A build started from a step after
# the context layers (a redraw, a page change) must not read them again: that is hours a map. Run:
#   zsh tests/test_stored_step_last.sh
R=${0:a:h:h}; T=$(mktemp -d); trap 'rm -rf $T' EXIT
PY=$R/.venv/bin/python; [[ -x $PY ]] || PY=/Users/mac/Fishing/.venv/bin/python
fail=0
chk() { if eval "$2"; then print -r -- "ok    $1"; else print -r -- "FAIL  $1"; fail=1; fi }

order=($(cd $R/scripts && $PY build_stamp.py steps))
chk "11g_stored is the drivers' last stamped step (last: ${order[-1]})" '[[ ${order[-1]} == 11g_stored ]]'
readers=($(cd $R/scripts && grep -lE 'stored_reach|stored_manifest|context/stored' *.py *.sh *.html web/*(N) 2>/dev/null))
chk "only 11g_stored.py and stored.py name its files ($readers)" '[[ ${(o)readers} == "11g_stored.py stored.py" ]]'
f=$R/scripts/run_refresh_late.sh
chk "run_refresh_late.sh runs it after the pages too" \
  '(( $(grep -n "run \$a \"\" 11g_stored" $f | cut -d: -f1) > $(grep -n "run \$a \"\" 06p_pages" $f | cut -d: -f1) ))'

M=$T/root; mkdir -p $M/scripts $M/data $M/output/m1 $M/.venv/bin; ln -sf $PY $M/.venv/bin/python
cp $R/scripts/{run_late.sh,buildslot.sh,hydrolock.sh,netretry.sh,settings.sh,lidarshare.py} $M/scripts/
[[ -f $R/scripts/oscompat.sh ]] && cp $R/scripts/oscompat.sh $M/scripts/
print -r -- 'import sys' > $M/scripts/build_stamp.py; : > $M/scripts/profiles.html
printf '%s\n' 'import os' 'REGIONS = {"r1": {}}' > $M/scripts/config.py
for s_ in $order store; do print -r -- "open('$T/ran', 'a').write('$s_ ')" > $M/scripts/$s_.py; done
build() {   # build <from-step or ""> [reached]: the steps run_late.sh ran, in order; "reached": an earlier driver began it
  : > $T/ran; rm -f $T/reached; [[ -n ${2:-} ]] && : > $T/reached
  FROM=$1 FROM_REACHED=$T/reached BUILDSLOT_DIR=$T/slots BUILDSLOT_POLL=1 NET_PAUSE=0 zsh $M/scripts/run_late.sh m1 > /dev/null 2>&1
  ran=(${$(<$T/ran):#00_area})      # (the settings worked out again first: test_settings_fresh.sh)
}
build "";              chk "a whole build reads them once, after the pages" '[[ "$ran" == *"06p_pages 11g_stored store" && ${#${(M)ran:#11g_stored}} == 1 ]]'
build 05_score reached; chk "so does one begun in an earlier driver" '[[ "$ran" == 07_road_closures*"06p_pages 11g_stored store" ]]'
build 11_context;      chk "and one from the context layers" '[[ "$ran" == 11_context*"06p_pages 11g_stored store" ]]'
for s_ in watertemp 11e_coverage 06_map; do
  build $s_;           chk "from $s_: the map is redrawn, the stored layers left alone" '[[ "$ran" == $s_*"06p_pages store" ]]'
done
build 06p_pages;       chk "from 06p_pages: the pages alone, and the log says so" '[[ "$ran" == "06p_pages store" ]] && grep -q "11g_stored skipped (FROM=06p_pages" $M/data/late_m1.log'
build 11g_stored;      chk "from 11g_stored: the stored layers, no map step" '[[ "$ran" == "11g_stored store" ]]'
# STORED_LATER=1: the build ends with the map; the stored layers are read afterwards, by themselves
export STORED_LATER=1
build "";              chk "STORED_LATER: a whole build ends with the pages, and the log says so" '[[ "$ran" == *"06p_pages" && "$ran" != *11g_stored* && "$ran" != *store* ]] && grep -q "11g_stored skipped, store skipped (STORED_LATER" $M/data/late_m1.log'
build 05_score reached; chk "STORED_LATER: so does one begun in an earlier driver" '[[ "$ran" == 07_road_closures*"06p_pages" ]]'
build 06_map;          chk "STORED_LATER: and a redraw" '[[ "$ran" == 06_map*"06p_pages" ]]'
build 11g_stored;      chk "STORED_LATER: asked for by name, they are read" '[[ "$ran" == "11g_stored store" ]]'
# UNTIL=watertemp: the build ends before the steps that wait for a choice, and goes on from there later
export UNTIL=watertemp
build 05b_flow reached; chk "UNTIL: a build ends before that step, and the log says so" '[[ "$ran" == 07_road_closures*"11g_barriers 11g_soils" ]] && grep -q "06_map skipped (UNTIL=watertemp" $M/data/late_m1.log'
UNTIL=nosuchstep build ""; chk "UNTIL: a step it doesn't have stops it at once" '[[ -z "$ran" ]]'
unset UNTIL
build watertemp;       chk "UNTIL: and the rest runs from there" '[[ "$ran" == watertemp*"06p_pages" ]]'
unset STORED_LATER
(( fail )) && { echo "test_stored_step_last: FAIL"; exit 1; }
echo "test_stored_step_last: ok"
