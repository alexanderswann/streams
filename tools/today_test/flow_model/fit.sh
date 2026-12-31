#!/bin/zsh
# the flow table fitted to a build of a map, one command: fit.sh <map> <folder that holds output/<map>> <name>  -> flow2/fit/<name>/out/<map>_flow.*  (then: copy both into data/today/ of the branch). Stops where they don't fit
W=/Users/mac/Fishing/local/work.noindex/live-score; FM=$W/flow2/fm; m=$1; R=${2:A}/output/$m; D=$W/flow2/fit/$3; V=$W/rootM/.venv/bin/python; export PYTHONWARNINGS=ignore PYTHONDONTWRITEBYTECODE=1; cd $FM || exit 1
[[ -s $R/stream_reaches_ranked.csv && -s $R/streams_drawn.gpkg && -s $R/today_data.js && -s $R/map3d_data.js ]] || { echo "STOP: no whole map in $R"; exit 1; }
$V fitmap.py $m $W/flow2/old/$m ftx_$m.csv $R F.csv $D || { echo "STOP: not fitted"; exit 1; }
# the spring map's two files, where the map has them (old/<map>: the ones that belong to the build before)
if [[ -s $W/flow2/old/$m/${m}_springs.csv.gz.b64 ]]; then mkdir -p $D/out; $V springfit.py $m $R $D/match_$m.csv $W/flow2/old/$m $D/out $W/flow2/old/$m || { echo "STOP: the springs' files"; exit 1; }; fi
$V claymap.py $m $D/ftx_$m.csv $R/stream_reaches_ranked.csv $D/clay_$m.csv || exit 1
zsh /Users/mac/Fishing/scripts/buildslot.sh run zsh $FM/lexfit.sh $m $D || exit 1
zsh fitpack.sh $m $D $R $W/wt11/scripts $D/out || { echo "STOP: not packed"; exit 1; }
$V damgap.py $m $R $D/out || { echo "STOP: the reaches below dams"; exit 1; }
# a warning that stands on the site now goes only where a measurement backs the lower figure (words/<map>.json: savewords.py, from the pages online and the map they were built from)
[[ -s $W/flow2/words/$m.json ]] || { echo "STOP: no words/$m.json (savewords.py)"; exit 1; }
$V keepwords.py $m $W/flow2/words/$m.json $W/flow2/old/$m $R $D/out || { echo "STOP: the earlier warnings aren't kept"; exit 1; }
$V fitcheck.py $m $R $D/out || { echo "STOP: table and map don't fit"; exit 1; }
