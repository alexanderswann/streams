#!/bin/zsh
# Middle steps for one or more areas, after run_base.sh: reach scoring, flow, drainages, trails and access roads.
#   ./run_mid.sh ne_ct lexington_va        (logs to data/mid_<area>.log)
# Stops an area at its first failure (later steps need the earlier ones) and goes on to the next area; exits 1 if any
# area stopped (run_rebuild_a.sh then skips that area's late steps).
cd ${0:a:h}          # the scripts folder this driver is in (a scratch copy's own, when it is run from one)
PY=../.venv/bin/python
source ./hydrolock.sh      # locked(): one memory-heavy step at a time on this machine (03, 03b, and 05e below)
source ./buildslot.sh      # at most 2 heavy builds at once on this Mac, project builds first; the slot goes when the driver ends
source ./netretry.sh       # net_failed, why_failed: a download step is tried again only after a network failure
source ./settings.sh       # fresh_settings: the map's states and sources, worked out again before its first step
buildslot_acquire "${0:t} $*"
# Steps that download (netfetch.py): one that fails with a network failure in its output (netretry.sh) is run once
# more after NET_PAUSE s (a network drop, a server down for a minute) before it counts as failed; any other failure
# counts at once, with its last line under the FAILED line ("  why: ..."). With the network down they finish on their last good copies, so a
# failure here means a source with no copy at all (or a fault in the step).
NET_STEPS=(01_download_dem 02_download_vectors 02b_download_flow 02c_pct 02d_trails 02e_access 02f_known_falls
           02g_greenness 02h_buried_inputs 02i_gnis_names 05_score 05d_lakes lake_bathymetry 07_road_closures 08_hike 09_drive 11_context watertemp
           05e_trace_lines)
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

step() { run $a "$1" "$2" }    # step <range or ""> <script>: what hydrolock.sh's locked() runs (area $a, as run_base.sh's)

run() {   # run <area> <range or ""> <script>
  local try=1 n0 rc
  skipped $1 "$2" $3 && return 0
  fresh_settings $1 $3
  while true; do
    echo "== $1/${2:-all} $3 $(date +%H:%M:%S)" >> $LOG
    n0=$(wc -l < $LOG)
    if [[ -n $2 ]]; then AREA=$1 REGION=$2 $PY $3.py >> $LOG 2>&1; else AREA=$1 $PY $3.py >> $LOG 2>&1; fi && return 0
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
  # the federal register's names of today on NHD's lines, which the falls, the reaches and the profiles read (a map whose
  # lines are old gets them here without a new routing; the box's file is rewritten only when a name changes)
  for r in $ranges; do run $a $r 02i_gnis_names || return 1; done
  run $a "" 02f_known_falls || return 1      # known waterfalls from every source, for 05_score's drop names
  # the flow data first: 05_score.py's size floor reads crossbox.py's links past dams, which need the reservoir list
  # and NHDPlus's lines (2026-11-21; it ran after 05_score before, which a new area's first build would trip over)
  run $a "" 02b_download_flow || return 1
  # lakes, for the areas 05d_lakes.py is built for (it says so and does nothing elsewhere), before the reaches: 05_score.py
  # cuts the stream links at the shores of the lakes a reach can lie in, and 05b_flow.py reads the same outlines for
  # the reaches lying in a lake (flowlib.lake_water; 2026-11-21). 05d_lakes.py needs nothing of the reaches' (each
  # lake's drainage label is looked up when the map is drawn, maplakes.py); 08_hike.py reads the outlines too.
  # It downloads (agency lake lists, GBIF, PAD-US, OSM, lidar): if that fails, the last lakes.gpkg stays
  # then the surveyed depths and contours (lake_bathymetry.py), which 05d_lakes.py leaves out
  if run $a "" 05d_lakes; then
    run $a "" lake_bathymetry || echo "NOTE $a: lake depth surveys not read; lakes.gpkg has no surveyed depths" >> $LOG
  else
    echo "NOTE $a: lakes not rebuilt; the last lakes.gpkg stays" >> $LOG
  fi
  # what 05_score.py reads to leave out the reaches a city has buried (buried.py): NLCD impervious cover and
  # OpenStreetMap's waterway lines with their tags, per range (02h_buried_inputs.py; 2026-11-24)
  for r in $ranges; do run $a $r 02h_buried_inputs || return 1; done
  for r in $ranges; do run $a $r 05_score || return 1; done
  # late-summer greenness of the channels (Sentinel-2), which 05b_flow.py reads for creeks the flow model rates flowing
  # that are dry; only for areas with the late_summer_green source (it says so and does nothing elsewhere); kept once made
  run $a "" 02g_greenness || return 1
  # every range's drainages before any range's flow: 05b_flow.py follows a creek whose way leaves its box into the
  # box it runs into and matches it there with that box's area_streams.csv (05c), so a neighbour whose 05c hadn't
  # rerun yet was read on its own box's areas (05b prints a NOTE then)
  for r in $ranges; do run $a $r 05c_drainages || return 1; done
  for r in $ranges; do run $a $r 05b_flow || return 1; done
  # creek lines traced on lidar (05e_trace_lines.py: the line the maps draw, on the channel; the user chose it
  # 2026-12-01): it downloads lidar to the external drive; without it the maps draw 05_score.py's lines
  # Its trace holds several GB (feather_yuba's on the laptop, 2026-12-02: ~10 GB), so the step takes the hydrology lock
  # (hydrolock.sh's, from Python: hydropylock.py) for the trace alone, not its downloads (2026-12-21): two builds side
  # by side never run two of 03_hydrology, 03b_stitch and a trace at once
  # a run that stopped because the creeks' lidar share fell below the map's last build (lidarshare.py: this machine's
  # lidar store lacks the map's tiles) stops the map's build: drawing today's lines would hide it
  local t5=$(date +%s)
  skipped $a "" 05e_trace_lines || run $a "" 05e_trace_lines || {
    $PY lidarshare.py stopped $a 05e_trace_lines $t5 >> $LOG && return 1
    echo "NOTE $a: creek lines not traced on lidar this build; the maps draw today's lines" >> $LOG; }
  run $a "" 02d_trails || return 1
  run $a "" 02e_access || return 1
  # the area's long-distance trail, where config.py lists one (the script stops by itself where there is none)
  AREA=$a $PY -c "import config, sys; sys.exit(0 if config.LONG_TRAIL else 1)" && { run $a "" 02c_pct || return 1; }
  return 0
}

failed=0
for a in "$@"; do
  LOG=../data/mid_$a.log; reached=""
  echo "== START $a $(date '+%m-%d %H:%M:%S')" >> $LOG
  if steps $a; then echo "== DONE $a $(date '+%m-%d %H:%M:%S')" >> $LOG; else failed=1; fi
done
exit $failed
