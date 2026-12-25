#!/bin/zsh
# Wait until GitHub Pages serves the files this publish changed (given as arguments, relative to streams/), then check
# the main files of every active map against the live site (check_live_all.sh), then the pushed copy against the local
# builds (every published file; a packed <name>.gz against output/'s plain <name>, unpacked).
#   zsh tools/overview/wait_live_changed.sh index.html la/stream_map.html ...
T=${0:a:h:h:h}; S=${0:a:h}
LOGS=${OVERVIEW_LOGS:-$T/audit/tables/overview}; mkdir -p $LOGS
AREAS=($($T/.venv/bin/python $S/areas.py)) || exit 1
cd $T/publish/streams-site/docs || exit 1
t0=$(date +%s)
for f in "$@"; do
  want=$(shasum -a 256 $f | cut -c1-16)
  until [[ $(curl -s --compressed --max-time 120 "https://alexanderswann.github.io/streams/$f?nocache=$RANDOM$RANDOM" | shasum -a 256 | cut -c1-16) == $want ]]; do
    (( $(date +%s) - t0 > 900 )) && { echo "NOT deployed after 15 minutes ($f still differs)"; break 2; }
    sleep 15
  done
  echo "live = pushed: $f ($(date +%H:%M:%S))"
done
echo "deployed after ~$(( $(date +%s) - t0 ))s ($(date +%H:%M:%S))"
out=$LOGS/check_live_all.out
zsh $S/check_live_all.sh > $out 2>&1
echo "live files matching the pushed copy: $(grep -c '^OK' $out), differing: $(grep -c '^DIFFERS' $out); $(grep 'home page' $out)"
grep '^DIFFERS' $out
ok=$(grep -c '^OK' $out); bad=$(grep -c '^DIFFERS' $out)
(( ok + bad > 0 )) || { echo "LIVE CHECK BROKEN: it compared no files"; head -3 $out; }
(( bad > 0 )) && echo "NOTE: $bad live files differ right after deploy (pages may still be rolling out, or a download was cut): recheck by size and hash before trusting this"
cd $T
same=0; diff=0
for a in $AREAS; do
  for f in $(cd publish/streams-site/docs/$a && find . -type f | sed 's|^\./||'); do
    p=publish/streams-site/docs/$a/$f
    if [[ $f == export_data.json.gz ]]; then             # made at publish of the build's two whole data files, which it names
      .venv/bin/python scripts/exportdata.py made-of $p output/$a
    elif [[ $f == *.gz && ! -e output/$a/$f && -e output/$a/${f%.gz} ]]; then
      cmp -s output/$a/${f%.gz} <(gunzip -c $p)          # packed by publish_site.sh (weblib.pack)
    else
      cmp -s output/$a/$f $p
    fi && same=$((same+1)) || { diff=$((diff+1)); echo "pushed copy differs from the local build: $a/$f"; }
  done
done
echo "pushed copy against local builds (every published file): $same same, $diff differ"
