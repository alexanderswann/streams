#!/bin/zsh
# build.sh <map>...: the two pages of a map again with the worktree's code, in root_<map> (a clone of the finished map)
H=/Users/mac/Fishing/local/work.noindex/live-score-gaps; W=/Users/mac/Fishing/.claude/worktrees/live-score-gaps-da149c
for m in $@; do ( R=$H/root_$m; rm -rf $R/scripts $R/data/today; cp -R $W/scripts $R/scripts; cp -R $W/data/today $R/data/today; cd $R || exit 1
  AREA=$m NET_FAIL=1 /Users/mac/Fishing/.venv/bin/python scripts/06p_pages.py > $H/out/build_$m.log 2>&1; echo "$m exit $? $(tail -1 $H/out/build_$m.log | cut -c1-200)" ) & done; wait
for m in $@; do cp $H/root_$m/output/$m/{stream_map.html,stream_map_3d.html,today_data.js} $H/site/$m/; done; cp -R $W/scripts/web/lib/streams/. $H/site/lib/streams/
