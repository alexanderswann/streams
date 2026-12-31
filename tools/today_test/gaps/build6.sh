#!/bin/zsh
# build6.sh <code folder> <site folder> <map=root folder>...: a map's two pages with the code of a clean export (code_h2, code_six), in a clone of the root's folder, into a site folder of their own.
# FLOW=<folder>: another flow table for them
H=/Users/mac/Fishing/local/work.noindex/live-score-gaps; C=$1; S=$2; shift 2
for x in $@; do m=${x%%=*}; r=${x#*=}; ( cd $H; R=$H/try_${S}_$m; rm -rf $R; mkdir -p $R/output; cp -c -R $r/data $R/; cp -c -R $r/output/$m $R/output/; rm -rf $R/data/today; cp -R $C/scripts $R/scripts; cp -R $C/data/today $R/data/today; [ -n "$FLOW" ] && cp "$FLOW"/${m}_flow.* $R/data/today/
  mkdir -p $S; [ -d $S/lib ] || cp -c -R site/{lib,icons,credits.html,index.html,manifest.webmanifest,offline.js,offline.json,overview.pmtiles,sw.js,test.html} $S/; rm -rf $S/$m; mkdir -p $S/$m
  cd $R || exit 1; AREA=$m NET_FAIL=1 /Users/mac/Fishing/.venv/bin/python scripts/06p_pages.py > $H/out/build6_$m.log 2>&1; echo "$m exit $? $(tail -1 $H/out/build6_$m.log | cut -c1-200)"
  for f in $H/site/$m/*; do b=${f:t}; [ -f output/$m/$b ] && cp -c output/$m/$b $H/$S/$m/ || cp -c -R $f $H/$S/$m/; done; cp -R $H/$C/scripts/web/lib/streams/. $H/$S/lib/streams/ ) & done; wait
