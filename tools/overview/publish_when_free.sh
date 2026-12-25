#!/bin/zsh
# Publish the checked build as soon as publish_site.sh's own build guard lets it, never around the guard. Stops if any
# file that will be published changed since it was checked; then checks the live site (wait_live_changed.sh).
#   zsh tools/overview/publish_when_free.sh [<checked state>]
# Without an argument it takes the state as it is now and prints it: run it once when the checks end, or pass the
# state printed then. Gives up after 3 hours of a blocked guard. Logs: audit/tables/overview/ (OVERVIEW_LOGS).
T=${0:a:h:h:h}; S=${0:a:h}
cd $T || exit 1
LOGS=${OVERVIEW_LOGS:-$T/audit/tables/overview}; mkdir -p $LOGS
AREAS=($($T/.venv/bin/python $S/areas.py)) || exit 1
# the files of each map that are published, as the site holds them (<name>.gz for the packed ones) read from output/
# under their plain names (2026-12-01: a .gz name read output/<name>.gz, which isn't there, so a packed file that changed
# after the check went unnoticed)
snap() { for a in $AREAS; do for f in $(cd publish/streams-site/docs/$a 2>/dev/null && find . -maxdepth 1 -type f | sed 's|^\./||' | sort); do
  [[ $f == export_data.json.gz ]] && { shasum output/$a/map3d_data.js output/$a/map3d_layers.js; continue; }   # made of these
  g=$f; [[ $f == *.gz && ! -e output/$a/$f ]] && g=${f%.gz}
  shasum output/$a/$g 2>/dev/null || echo "missing output/$a/$g"; done; done | shasum | cut -c1-16; }
want=${1:-$(snap)}; echo "$(date +%T) checked state $want"
# the publish freeze (scripts/buildslot.sh freeze): sessions' new test runs wait in the build-slot queue until this ends
zsh $T/scripts/buildslot.sh freeze $$ "publish (overview)"; trap 'zsh $T/scripts/buildslot.sh thaw "publish (overview)"' EXIT
t0=$(date +%s)
while true; do
  [[ $(snap) == $want ]] || { echo "$(date +%T) output/ changed since it was checked: NOT publishing"; exit 2; }
  ./scripts/publish_site.sh push now > $LOGS/publish.log 2>&1; rc=$?
  if [[ $rc == 0 ]]; then
    echo "$(date +%T) published: $(git -C publish/streams-site log --oneline -1)"
    files=(index.html); for a in $AREAS; do files+=($a/stream_map.html $a/stream_map_3d.html); done
    zsh $S/wait_live_changed.sh $files 2>&1 | tail -6
    exit 0
  fi
  grep -q '^STOP: a build is running' $LOGS/publish.log || { echo "$(date +%T) publish failed (exit $rc):"; tail -5 $LOGS/publish.log; exit 1; }
  (( $(date +%s) - t0 > 10800 )) && { echo "$(date +%T) still blocked after 3 hours: $(grep STOP $LOGS/publish.log | cut -c1-160)"; exit 3; }
  sleep 60
done
