#!/bin/zsh
# The drivers stop a map's build when 05e or 05f stopped on a lidar share below the map's last build
# (scripts/lidarshare.py), and go on with a NOTE, as before, when the step failed for any other reason. Stand-in steps
# in a throw-away root, as tools/worker/selftest.sh does for run_mid.sh. Run:
#   zsh tests/test_lidarshare_drivers.sh
R=${0:a:h:h}; T=$(mktemp -d); trap 'rm -rf $T' EXIT
PY=$R/.venv/bin/python; [[ -x $PY ]] || PY=/Users/mac/Fishing/.venv/bin/python
fail=0
chk() { if eval "$2"; then print -r -- "ok    $1"; else print -r -- "FAIL  $1"; fail=1; fi }

mk() {   # mk <root> <driver>: the driver, its helpers, the real lidarshare.py and stand-in steps
  mkdir -p $1/scripts $1/data $1/output $1/.venv/bin; ln -sf $PY $1/.venv/bin/python
  cp $R/scripts/{$2,buildslot.sh,hydrolock.sh,netretry.sh,settings.sh,lidarshare.py,baselines.py} $1/scripts/
  print -r -- 'import sys' > $1/scripts/build_stamp.py
  printf '%s\n' 'import os' 'AREA = os.environ.get("AREA", "m1")' 'REGIONS = {"r1": {}}' 'LONG_TRAIL = None' \
    'MAP_OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output", AREA)' > $1/scripts/config.py
  for s_ in 00_area 02f_known_falls 02b_download_flow 05d_lakes lake_bathymetry 02h_buried_inputs 02i_gnis_names 05_score 02g_greenness \
            05c_drainages 05b_flow 02d_trails 02e_access 07_road_closures 08_hike 10_sun 09_drive 11_context 11c_land \
            11d_parcels 11f_bedrock 11g_barriers 11g_stored 11g_soils watertemp 11b_calendar 11e_coverage 06_map 12_profiles 12b_facts 11h_public 11i_streets fish_score_diagram 06p_pages store; do
    print -r -- 'pass' > $1/scripts/$s_.py; done
}
lidar_step() {   # lidar_step <root> <step> <share read now>: a stand-in that reads that share, as 05e and 05f call the check
  printf '%s\n' 'import lidarshare' "lidarshare.check(\"$2\", $3 * 1000.0, 1000.0)" > $1/scripts/$2.py
}
run_d() { BUILDSLOT_DIR=$T/slots BUILDSLOT_POLL=1 NET_PAUSE=0 zsh $1/scripts/$2 m1 > /dev/null 2>&1 }

for d in run_late.sh:05f_falls:late run_mid.sh:05e_trace_lines:mid; do
  drv=${d%%:*}; st=${${d#*:}%%:*}; lg=${d##*:}
  M=$T/$lg; mk $M $drv
  lidar_step $M $st 0.89; run_d $M $drv; rc=$?
  chk "$st: a first build records its share and the build goes on" '(( rc == 0 )) && grep -q "^== DONE m1" $M/data/${lg}_m1.log'
  lidar_step $M $st 0.15; run_d $M $drv; rc=$?
  chk "$st: a drop of 74 points stops the map's build" '(( rc == 1 )) && grep -q "^STOP m1 $st: lidar along 15%" $M/data/${lg}_m1.log && ! grep -q "NOTE m1" $M/data/${lg}_m1.log'
  chk "$st: the record keeps the good build's share" '[[ $($PY -c "import json,sys; print(json.load(open(sys.argv[1]))[\"$st\"][\"share\"])" $M/output/m1/lidar_share.json) == 0.89 ]]'
  : > $M/data/${lg}_m1.log
  sleep 2      # the drivers tell this run's stop from an older one by the second: the stop above was just now
  print -r -- 'raise SystemExit("some other fault")' > $M/scripts/$st.py
  run_d $M $drv; rc=$?
  chk "$st: another failure: a NOTE and the build goes on, as before" '(( rc == 0 )) && grep -q "NOTE m1" $M/data/${lg}_m1.log && grep -q "^== DONE m1" $M/data/${lg}_m1.log'
done
(( fail )) && { echo "test_lidarshare_drivers: FAIL"; exit 1; }
echo "test_lidarshare_drivers: ok"
