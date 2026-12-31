#!/bin/zsh
# Last steps for one or more areas, after run_mid.sh: current road closures, approach times, sun, drive times, the
# water-temperature fit, context layers, the maps (06_map: data and tiles), the creek profiles and the map pages
# (06p_pages, seconds: `run_area.sh <area> 06p_pages` or `batch.sh 06p_pages` after a change to the page code only);
# then what no map shows, the stored layers (11g_stored) and the stored-only sources (store).
#   ./run_late.sh ne_ct        (logs to data/late_<area>.log)
# Road closures (07): California's feeds in LA; a keyless feed in four of the other areas (none for NE Connecticut).
# Stops an area at its first failure and goes on to the next area; exits 1 if any area stopped.
cd ${0:a:h}          # the scripts folder this driver is in (a scratch copy's own, when it is run from one)
PY=../.venv/bin/python
source ./buildslot.sh      # at most 2 heavy builds at once on this Mac, project builds first; the slot goes when the driver ends
source ./netretry.sh       # net_failed, why_failed: a download step is tried again only after a network failure
source ./settings.sh       # fresh_settings: the map's states and sources, worked out again before its first step
buildslot_acquire "${0:t} $*"
# Steps that download (netfetch.py): one that fails with a network failure in its output (netretry.sh) is run once
# more after NET_PAUSE s (a network drop, a server down for a minute) before it counts as failed; any other failure
# counts at once, with its last line under the FAILED line ("  why: ..."). With the network down they finish on their last good copies, so a
# failure here means a source with no copy at all (or a fault in the step).
NET_STEPS=(01_download_dem 02_download_vectors 02b_download_flow 02c_pct 02d_trails 02e_access 02f_known_falls
           02g_greenness 02h_buried_inputs 02i_gnis_names 05_score 05d_lakes lake_bathymetry 07_road_closures 08_hike 09_drive 11_context 11c_land 11d_parcels watertemp 11f_bedrock 05f_falls
           11e_coverage 11g_barriers 11g_stored 11g_soils 11h_public 11i_streets 12b_facts store)
NET_PAUSE=${NET_PAUSE:-120}

# FROM=<step> (run_area.sh's second word): the build starts at that step and leaves the steps before it as they are,
# with a line in the log for each; FROM_REACHED names a file that tells a later driver of the same build it was reached.
want() {   # want <step>: true for a step to run
  [[ -z $FROM || -n $reached ]] && return 0
  [[ -n $FROM_REACHED && -e $FROM_REACHED ]] && { reached=1; return 0; }
  [[ $1 == $FROM ]] || return 1
  reached=1; [[ -n $FROM_REACHED ]] && : > $FROM_REACHED
  return 0
}
skipped() {   # skipped <area> <range or ""> <step>: true, with a line in the log, for a step before FROM
  want $3 && return 1
  echo "== $1/${2:-all} $3 skipped (FROM=$FROM)" >> $LOG
}

# UNTIL=<step> (2026-12-29): the build ends before that step, one of this driver's; `run_area.sh <map> <step>` goes on from there
# later. For a map whose last steps wait for a choice, as the water's summers (watertemp): the hours before them are the same
# either way. Run it with CHECKS=0: the map drawn is still the one of before
if [[ -n ${UNTIL:-} ]] && ! grep -qE "^ *run .a \"\" $UNTIL( |$)" ./run_late.sh; then
  echo "run_late.sh: UNTIL=$UNTIL is none of its steps"; exit 2
fi

run() {   # run <area> <range or ""> <script> [args]
  local try=1 n0 rc
  [[ -n ${UNTIL:-} && $3 == $UNTIL ]] && ended=1
  [[ -n $ended ]] && { echo "== $1/${2:-all} $3 skipped (UNTIL=$UNTIL)" >> $LOG; return 0; }
  skipped $1 "$2" $3 && return 0
  fresh_settings $1 $3
  while true; do
    echo "== $1/${2:-all} $3 $(date +%H:%M:%S)" >> $LOG
    n0=$(wc -l < $LOG)
    if [[ -n $2 ]]; then AREA=$1 REGION=$2 $PY $3.py ${@:4} >> $LOG 2>&1; else AREA=$1 $PY $3.py ${@:4} >> $LOG 2>&1; fi \
      && return 0
    rc=$?
    if (( try == 1 && ${NET_STEPS[(Ie)$3]} )) && net_failed $LOG $n0; then
      echo "RETRY $1/${2:-all} $3 $(date +%H:%M:%S): it downloads; once more in $NET_PAUSE s" >> $LOG
      sleep $NET_PAUSE; try=2
    else
      echo "FAILED $1/${2:-all} $3 $(date +%H:%M:%S)" >> $LOG; echo "  why: $(why_failed $LOG $n0 $rc)" >> $LOG
      $PY build_stamp.py failed $1 ${2:-all} $3 >> $LOG 2>&1     # the stamp says so (the publish gate reads it)
      return 1
    fi
  done
}

steps() {
  local a=$1 r
  local ranges=($(AREA=$a $PY -c "import config; print(' '.join(config.REGIONS))"))
  run $a "" 07_road_closures || echo "NOTE $a: road closures not fetched; continuing without fresh ones" >> $LOG
  for r in $ranges; do run $a $r 08_hike || return 1; run $a $r 10_sun || return 1; done
  run $a "" 09_drive || return 1
  run $a "" 11_context || return 1
  run $a "" 11c_land || echo "NOTE $a: no land-ownership layer this build (11c_land.py failed; it left no old one)" >> $LOG
  run $a "" 11d_parcels || echo "NOTE $a: no parcel owners this build (11d_parcels.py failed; it left no old file)" >> $LOG
  run $a "" 11f_bedrock || echo "NOTE $a: no bedrock layer or lines this build (11f_bedrock.py failed; it left no old ones)" >> $LOG
  run $a "" 11g_barriers || return 1     # the fish score reads its tables (scoring.barrier_factor, 2026-12-28)
  run $a "" 11g_soils || echo "NOTE $a: no soil lines this build (11g_soils.py failed; it left no old ones)" >> $LOG
  # the stored layers (hours a map) are read at the very end, below. A build that starts after this point (FROM: a map
  # redrawn, its pages) leaves them as they are, as it did when the step ran here
  local stored=""; [[ -z $FROM || -n $reached || $FROM == 11g_stored ]] && stored=1
  [[ -n ${STORED_LATER:-} && $FROM != (11g_stored|store) ]] && stored=later
  run $a "" watertemp || echo "NOTE $a: no water-temperature fit; the thermal term stays neutral" >> $LOG
  run $a "" 11b_calendar || echo "NOTE $a: no trout calendar; the popups show none" >> $LOG
  run $a "" 11e_coverage || echo "NOTE $a: no cell coverage layer this build (11e_coverage.py failed; it left no old one)" >> $LOG
  # the unmapped falls checked again on the creeks' lidar (05f_falls.py, falls-finder-v2, 2026-12-02): it reads the
  # store 05e_trace_lines filled; without it the map shows 05_score's 10 m finds as before
  # (a run that stopped on a lidar share below the map's last build stops the map's build: lidarshare.py, 2026-12-10)
  local t5=$(date +%s)
  run $a "" 05f_falls || { $PY lidarshare.py stopped $a 05f_falls $t5 >> $LOG && return 1
    echo "NOTE $a: falls not checked on lidar this build (05f_falls.py failed); the map shows the 10 m finds" >> $LOG; }
  run $a "" 06_map || return 1
  [[ -f ../output/$a/profiles.html ]] || cp profiles.html ../output/$a/profiles.html     # the page; 12_profiles.py writes its data
  run $a "" 12_profiles || return 1
  # the agencies' names, stream type and fish history for the cards and the search (outside every score, 2026-12-28)
  run $a "" 12b_facts || echo "NOTE $a: no agency names, stream types or fish history this build (12b_facts.py failed; it left no old file)" >> $LOG
  # where the public can fish: tried out on one map so far (the user, 2026-12-28); PUBLIC_MAPS="<maps>" names others
  if [[ " ${PUBLIC_MAPS-lexington_va} " == *" $a "* ]]; then
    run $a "" 11h_public || echo "NOTE $a: no \"Where you can fish\" layer this build (11h_public.py failed; it left no old one)" >> $LOG
  fi
  # streets, road names and road numbers for the background (2026-12-30): tried out on the three test maps; STREET_MAPS="<maps>" names others
  if [[ " ${STREET_MAPS-central_vt lexington_va jackson} " == *" $a "* ]]; then
    run $a "" 11i_streets || echo "NOTE $a: no street names and road numbers this build (11i_streets.py failed; it left no old file)" >> $LOG
  fi
  run $a "" fish_score_diagram ../output/$a/fish_score_diagram.png
  # the two map pages from the page code and the map as built (pages.py), the map's last step: a page-only change rebuilds from here
  run $a "" 06p_pages || return 1
  # the stored layers along the reaches: no step reads them and nothing draws them, so they come after the map (the
  # user, 2026-12-24). Read by themselves later, they no longer make the publish gate refuse a map that is as it was
  # STORED_LATER=1 (2026-12-25): the build ends with the map, and `run_area.sh <map> 11g_stored` reads both afterwards:
  # hours a map, which six rebuilt maps would have waited for before they could be sent and published
  if [[ $stored == later ]]; then
    echo "== $a/all 11g_stored skipped, store skipped (STORED_LATER: read them after the map, from 11g_stored)" >> $LOG
    return 0
  elif [[ -n $stored ]]; then
    run $a "" 11g_stored || echo "NOTE $a: no stored context layers this build (11g_stored.py failed; it left no old ones)" >> $LOG
  else
    echo "== $a/all 11g_stored skipped (FROM=$FROM: the stored layers stay as they are)" >> $LOG
  fi
  # every inventoried source no map draws, read and kept for this map (store.py; last, so the map never waits for it)
  run $a "" store || echo "NOTE $a: the stored-only sources were not read this build (store.py failed)" >> $LOG
}

failed=0
for a in "$@"; do
  LOG=../data/late_$a.log; reached=""; ended=""
  echo "== START $a $(date '+%m-%d %H:%M:%S')" >> $LOG
  if steps $a; then echo "== DONE $a $(date '+%m-%d %H:%M:%S')" >> $LOG; else failed=1; fi
done
exit $failed
