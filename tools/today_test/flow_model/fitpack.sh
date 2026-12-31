#!/bin/zsh
# the page's flow files for one build of a map: fitpack.sh <map> <fit folder> <map's root (…/output/<map>)> <scripts folder> <out folder>
W=/Users/mac/Fishing/local/work.noindex/live-score; FM=$W/flow2/fm; m=$1; D=$2; R=$3; SC=$4; OUT=$5; T=$W/wt11/tools/today_test/flow_model; P=/Users/mac/miniconda3/bin/python3; V=$W/rootM/.venv/bin/python; export OMP_NUM_THREADS=2 PYTHONWARNINGS=ignore PYTHONDONTWRITEBYTECODE=1; cd $D || exit 1; mkdir -p $OUT
for f in lexflow2.py pack3.py usual.npy range_$m.json test_$m.json; do cp -c $FM/$f . || exit 1; done
$V $FM/sideof.py $R side_$m.csv | tail -1 || exit 1
$V $FM/sidekeep.py $W/flow2/old/$m $W/flow2/old/$m/side.csv $R side_$m.csv || exit 1      # (old/<map>: streams_drawn.gpkg and stream_reaches_ranked.csv of the build before, side.csv: sideof.py on it)
$V $FM/own2.py $m $R $SC own_$m.json || exit 1
$P lexflow2.py $m $R/stream_reaches_ranked.csv flow_$m.csv > lexflow2.txt || { tail -3 lexflow2.txt; exit 1; }; grep "stretches \|on the card's low\|at the map's gauges" lexflow2.txt | cut -c1-200
sed "s/open(\"range3.json\")/open(f\"range_{m}.json\")/; s/open(\"test3.json\")/open(f\"test_{m}.json\")/" pack3.py > pack3m.py; $P pack3m.py $m $OUT flow_$m.csv || exit 1
$P $T/rivergauge.py $m own_$m.json $R/stream_reaches_ranked.csv rg_$m.csv || exit 1; $P $T/pack4.py $m $OUT flow_$m.csv flow_$m.csv rg_$m.csv || exit 1
$P $FM/claypack.py $m $OUT clay_$m.csv $FM/claytest_$m.json $FM/big_$m.json
