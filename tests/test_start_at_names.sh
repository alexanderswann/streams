#!/bin/zsh
# A map whose downloads stand is routed again from today's names on: run_base.sh with FROM=02i_gnis_names names every box's lines, then
# routes them, and downloads nothing again, for no box; a whole build runs the names after the downloads and before the routing. Stand-in
# steps in a throw-away root, as tests/test_lidarshare_drivers.sh has them. Run:
#   zsh tests/test_start_at_names.sh
R=${0:a:h:h}; T=$(mktemp -d); trap 'rm -rf $T' EXIT
PY=$R/.venv/bin/python; [[ -x $PY ]] || PY=/Users/mac/Fishing/.venv/bin/python
fail=0
chk() { if [[ $2 == $3 ]]; then print -r -- "ok    $1"; else print -r -- "FAIL  $1"; print -r -- "  got:  $2"; print -r -- "  want: $3"; fail=1; fi }
mkdir -p $T/scripts $T/data $T/.venv/bin; ln -sf $PY $T/.venv/bin/python
cp $R/scripts/{run_base.sh,buildslot.sh,hydrolock.sh,netretry.sh} $T/scripts/
print -r -- 'import sys' > $T/scripts/build_stamp.py
print -r -- 'REGIONS = {"r1": {}, "r2": {}, "r3": {}}' > $T/scripts/config.py
steps=(00_area 01_download_dem 02_download_vectors 02i_gnis_names 03_hydrology 02b_download_flow 03b_stitch 04_knickpoints 04b_bigcreek_steps)
for s_ in $steps; do
  print -r -- "import os; open('$T/ran', 'a').write('${s_%%_*}' + os.environ.get('REGION', '')[1:] + ' ')" > $T/scripts/$s_.py; done
ran() {   # ran <from-step or "">: the steps that ran, in order, each with its box's number
  : > $T/ran
  FROM=$1 BUILDSLOT_DIR=$T/slots BUILDSLOT_POLL=1 NET_PAUSE=0 zsh $T/scripts/run_base.sh m1 > /dev/null 2>&1
  print -r -- ${$(<$T/ran)}
}
rest="031 032 033 02b 03b 041 04b1 042 04b2 043 04b3"
chk "a whole build" "$(ran '')" "00 011 021 012 022 013 023 02i1 02i2 02i3 $rest"
chk "from the names" "$(ran 02i_gnis_names)" "02i1 02i2 02i3 $rest"
chk "from the routing" "$(ran 03_hydrology)" "$rest"
(( fail )) && { echo "test_start_at_names: FAIL"; exit 1; }
echo "test_start_at_names: ok"
