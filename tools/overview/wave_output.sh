#!/bin/zsh
# Put a received map's output into the project's output/ for a wave publish (the laptop builds, the Mac publishes:
# the user's "In waves", 2026-12-18). Kept here since 2026-12-23: it lived in a session scratchpad, which was wiped.
#   zsh tools/overview/wave_output.sh <label> [keep:<area> ...] <wave area>=<clone root> ...
# Each wave area's output/<area> comes from <clone root>/output/<area> (cp -c -R -p: an APFS clone, exact times kept,
# which the publish gate matches); a map the laptop built brings the files its steps made as well (below). keep:<area> leaves that map as it is. Any other map goes back to the baseline copy
# (BASELINE, default the newest baselines/pub_*). Replaced trees move to baselines/.promote_undo/<label>/, never deleted.
set -u
P=${0:a:h:h:h}; label=${1:?label}; shift
B=${BASELINE:-$P/baselines/$(python3 $P/scripts/baselines.py $P/baselines)}
U=$P/baselines/.promote_undo/$label; mkdir -p $U || exit 1
typeset -A wave keep
for w in "$@"; do if [[ $w == keep:* ]]; then keep[${w#keep:}]=1; else wave[${w%%=*}]=${w#*=}; fi; done
for a in $($P/.venv/bin/python $P/tools/overview/areas.py); do
  [[ -n ${keep[$a]:-} ]] && { echo "$a: kept as it is (published)"; continue; }
  if [[ -n ${wave[$a]:-} ]]; then src=${wave[$a]}/output/$a; else src=$B/output/$a; fi
  [[ -d $src ]] || { echo "STOP: no $src"; exit 1; }
  if [[ -z ${wave[$a]:-} ]] && diff -rq $src $P/output/$a > /dev/null 2>&1; then echo "$a: already the live copy"; continue; fi
  [[ -e $U/$a ]] && { echo "STOP: $U/$a exists"; exit 1; }
  mv $P/output/$a $U/$a && cp -c -R -p $src $P/output/$a || { echo "FAILED at $a"; exit 1; }
  # the settings the map was built with (area.json: its states and sources) come with it, or the project's steps go on
  # with those of an older build (2026-12-25: this Mac's were weeks behind the live maps', and a rebuild from them lost
  # South Carolina's trout data); the replaced one is kept beside the replaced output
  js=data/derived/$a/_shared/area.json
  if [[ -n ${wave[$a]:-} && -f ${wave[$a]}/$js ]] && ! cmp -s ${wave[$a]}/$js $P/$js; then
    [[ -f $P/$js ]] && cp -p $P/$js $U/$a.area.json
    mkdir -p $P/${js:h} && cp -p ${wave[$a]}/$js $P/$js || { echo "FAILED at $a: its area.json"; exit 1; }
    echo "$a: its settings (area.json) too"
  fi
  # a map the laptop built (receive_map.sh left its manifest) brings the files its steps made too: data/derived/<area>
  # whole, and data/raw/<area>/_shared but for the download cache. Without them this Mac kept those of its own older
  # builds, and a late step run again here gave other creeks, trails and trailheads than the live map's (2026-12-25:
  # N Georgia's 05_score here differs from the live map's in length, height and distance to the road). Clones: no disk
  # used. What they replace is kept in <undo>/<area>.data/; a file only this Mac has stays; of the stocking histories
  # the builds add to, only the weeks missing here come over
  if [[ -n ${wave[$a]:-} && -f ${wave[$a]}/worker_checks/MANIFEST_$a.json ]]; then
    C=${wave[$a]}; K=$U/$a.data; came=0
    take() {   # take <path under the root>: the clone's in place of the project's, unless they are the same
      [[ -e $C/$1 ]] || return 0
      if [[ -e $P/$1 ]]; then
        diff -rq $C/$1 $P/$1 > /dev/null 2>&1 && return 0
        mkdir -p $K/${1:h} && mv $P/$1 $K/$1 || return 1
      fi
      mkdir -p $P/${1:h} && cp -c -R -p $C/$1 $P/$1 && (( ++came ))
    }
    take data/derived/$a || { echo "FAILED at $a: data/derived"; exit 1; }
    for f in $C/data/raw/$a/_shared/*(N); do
      [[ ${f:t} == netcache ]] || take data/raw/$a/_shared/${f:t} || { echo "FAILED at $a: ${f:t}"; exit 1; }
    done
    for f in $C/data/raw/$a/_shared/netcache/(*-weekly-stocking-*|pfbc-schedule-*)(N.); do
      q=$P/data/raw/$a/_shared/netcache/${f:t}
      [[ -e $q ]] || { mkdir -p ${q:h} && cp -c -p $f $q; } || { echo "FAILED at $a: ${f:t}"; exit 1; }
    done
    echo "$a: $came of its build files from the laptop too (the replaced ones in $K)"
    # a build with STORED_LATER=1 leaves the stored layers' tables of the build before, which name that build's reaches
    $P/.venv/bin/python - $P/output/$a/build_stamp.json $a <<'PY'
import json, os, sys
r = json.load(open(sys.argv[1]))["runs"] if os.path.exists(sys.argv[1]) else {}
t = lambda s: max((v.get("started_at") or "" for k, v in r.items() if k.split("/")[0] == s), default="")
if t("11g_stored") and t("11g_stored") < t("05_score"):
    print(f"{sys.argv[2]}: NOTE its stored layers were read before its creeks were scored again: read them (run_area.sh {sys.argv[2]} 11g_stored)")
PY
  fi
  echo "$a: output from ${wave[$a]:-the baseline $B} (old one in $U/$a)"
done
