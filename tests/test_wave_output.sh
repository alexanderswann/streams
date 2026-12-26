#!/bin/zsh
# tools/overview/wave_output.sh: a wave map's output goes into the project, and with a map the laptop built the files its
# steps made (data/derived, data/raw/<map>/_shared), so that a late step run here again starts from the live map's own.
#   zsh tests/test_wave_output.sh
R=${0:a:h:h}; T=$(mktemp -d); trap 'rm -rf $T' EXIT; fail=0
chk() { if eval "$2"; then print -r -- "ok    $1"; else print -r -- "FAIL  $1"; fail=1; fi }
put() { mkdir -p ${1:h}; print -r -- "$2" > $1; }
P=$T/p; mkdir -p $P/tools/overview $P/scripts $P/.venv/bin
cp $R/tools/overview/wave_output.sh $P/tools/overview/
print -r -- 'print("aa\nbb\ncc")' > $P/tools/overview/areas.py
ln -s $(command -v python3) $P/.venv/bin/python
B=$P/baselines/pub_x
for a in aa bb cc; do
  for r in $P $B $T/lap $T/mac; do
    put $r/output/$a/map.html "$a of ${r:t}"; put $r/data/derived/$a/_shared/area.json "settings ${r:t}"
    put $r/data/derived/$a/box/dem.gpkg "terrain ${r:t}"
    put $r/data/raw/$a/_shared/trails.gpkg "trails ${r:t}"; put $r/data/raw/$a/_shared/same.csv same
    put $r/data/raw/$a/_shared/netcache/page.json "page ${r:t}"
    put $r/data/raw/$a/_shared/netcache/sc-weekly-stocking-1.json.gz "week1 ${r:t}"
  done
  put $P/data/raw/$a/_shared/only_here.csv mine
  put $T/lap/data/raw/$a/_shared/netcache/sc-weekly-stocking-2.json.gz "week2 lap"
  put $T/lap/data/raw/$a/_shared/layers/x.gpkg "layer lap"
done
put $T/lap/worker_checks/MANIFEST_aa.json '{}'
put $T/lap/output/aa/build_stamp.json '{"runs": {"05_score/b1": {"started_at": "2026-12-26 09:00:00"}, "11g_stored/all": {"started_at": "2026-12-24 09:00:00"}}}'
BASELINE=$B zsh $P/tools/overview/wave_output.sh w1 aa=$T/lap bb=$T/mac keep:cc > $T/log 2>&1; rc=$?
is() { [[ $(<$1) == $2 ]] }
U=$P/baselines/.promote_undo/w1; S=data/raw/aa/_shared
chk "it ends well" '(( rc == 0 ))'
chk "the outputs of both wave maps are in" 'is $P/output/aa/map.html "aa of lap" && is $P/output/bb/map.html "bb of mac"'
chk "the laptop's map brings its terrain, trails, layers and settings" 'is $P/data/derived/aa/box/dem.gpkg "terrain lap" && is $P/$S/trails.gpkg "trails lap" && is $P/$S/layers/x.gpkg "layer lap" && is $P/data/derived/aa/_shared/area.json "settings lap"'
chk "what they replaced is kept" 'is $U/aa.data/data/derived/aa/box/dem.gpkg "terrain p" && is $U/aa.data/$S/trails.gpkg "trails p" && is $U/aa.area.json "settings p"'
chk "a file only the project has stays, one that is the same is left alone" 'is $P/$S/only_here.csv mine && [[ ! -e $U/aa.data/$S/same.csv ]]'
chk "the download cache stays this Mac's, but a stocking week it lacks comes" 'is $P/$S/netcache/page.json "page p" && is $P/$S/netcache/sc-weekly-stocking-1.json.gz "week1 p" && is $P/$S/netcache/sc-weekly-stocking-2.json.gz "week2 lap"'
chk "stored layers older than the creeks are named" 'grep -q "aa: NOTE its stored layers were read before" $T/log'
chk "a map made on this Mac brings its output and settings only" 'is $P/data/derived/bb/box/dem.gpkg "terrain p" && is $P/data/raw/bb/_shared/trails.gpkg "trails p" && is $P/data/derived/bb/_shared/area.json "settings mac"'
chk "a kept map is untouched" 'is $P/output/cc/map.html "cc of p" && is $P/data/derived/cc/box/dem.gpkg "terrain p"'
(( fail )) && { cat $T/log; echo "test_wave_output: FAIL"; exit 1; }
echo "test_wave_output: ok"
