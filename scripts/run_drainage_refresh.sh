#!/bin/zsh
# Redo the drainages, the flows and everything drawn from them for one or more areas, after a change to
# 05c_drainages.py, 05b_flow.py, flowlib.py, crossbox.py or 06_map.py: 05c for every range, then 05b for every range
# (05b follows creeks into the next box and reads that box's area_streams.csv), then the area's map and creek profiles.
# 05b reads the lakes layer as 05d_lakes.py last wrote it (its outlines don't depend on 05c or 05b; run_mid.sh runs it
# between them, so the lakes' drainage labels follow 05c).
#   ./run_drainage_refresh.sh lexington_va ne_ct      (logs to data/drainage_<area>.log)
# The reaches and their ids stay; scores change only where a reach's flow does. Stops an area at its first failure and goes on.
# Afterwards: 13_overview.py, 14_portable.py, phone_sync.sh (and publish_site.sh for the website copy).
cd ${0:a:h}          # the scripts folder this driver is in (a scratch copy's own, when it is run from one)
PY=../.venv/bin/python
source ./buildslot.sh      # at most 2 heavy builds at once on this Mac, project builds first; the slot goes when the driver ends
buildslot_acquire "${0:t} $*"
for a in "$@"; do
  LOG=../data/drainage_$a.log
  echo "== START $a $(date '+%m-%d %H:%M:%S')" >> $LOG
  ok=1
  ranges=($(AREA=$a $PY -c "import config; print(' '.join(config.REGIONS))"))
  for r in $ranges; do
    echo "== $a/$r 05c_drainages $(date +%H:%M:%S)" >> $LOG
    AREA=$a REGION=$r $PY 05c_drainages.py >> $LOG 2>&1 || { echo "FAILED $a/$r 05c $(date +%H:%M:%S)" >> $LOG; ok=0; break; }
  done
  if (( ok )); then
    for r in $ranges; do
      echo "== $a/$r 05b_flow $(date +%H:%M:%S)" >> $LOG
      AREA=$a REGION=$r $PY 05b_flow.py >> $LOG 2>&1 || { echo "FAILED $a/$r 05b $(date +%H:%M:%S)" >> $LOG; ok=0; break; }
    done
  fi
  if (( ok )); then
    for s in 06_map 12_profiles 06p_pages; do
      echo "== $a $s $(date +%H:%M:%S)" >> $LOG
      AREA=$a $PY $s.py >> $LOG 2>&1 || { echo "FAILED $a $s $(date +%H:%M:%S)" >> $LOG; ok=0; break; }
    done
  fi
  (( ok )) && echo "== DONE $a $(date '+%m-%d %H:%M:%S')" >> $LOG
done
