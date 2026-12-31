# the sixth version's last step, after its 06_map: the table put on the new build's low flows, all checks, checksums. Virginia (new news, old usual flow and range) and Vermont, by the model of the blind test (prod6). About a minute a map.
#   zsh /Users/mac/Fishing/scripts/buildslot.sh run zsh code/last6.sh <map> <the new build's output/map folder>      -> out/six/<map>/, notes folder maps/sixth/
# Jackson: the page's own table, moved by place by the gaps session (a3914b48), put on the new low flows by its tocard.py. Nothing of mine in it.
cd /Users/mac/Fishing/local/work.noindex/flow-model || exit 1; setopt null_glob; export OMP_NUM_THREADS=1; m=$1; B=$2; R=raw/before6/$m; O=out/six_rehearsal/$m; V="nice /Users/mac/Fishing/.venv/bin/python -W ignore"; N="/Users/mac/Library/Application Support/Claude/side-session-notes/local_e3cdfffb-0b65-41f5-9ffa-1ded44d9d362/flow-model/maps/rehearsal-dec31"
[ -f $B/stream_reaches_ranked.csv ] && [ -d $R ] || { echo "no build in $B, or no table before for $m"; exit 1; }
${=V} code/samebuild.py $m $R/page $B || exit 1
if [ $m = jackson ]; then
  rm -rf $O; mkdir -p $O/table "$N"; cp $R/table/${m}_flow.* $O/table/; chmod u+w $O/table/*; (cd raw/before6/tocard && ${=V} tocard.py $m $B ../../../$O/table) || exit 1; ${=V} theirs/fitcheck.py $m $B $O/table || exit 1
  ${=V} code/m41_page_words.py $m theirs/scripts $B $O/table $R/table | head -7; cp $O/table/${m}_flow.* "$N/"; (cd "$N" && shasum -a 256 ${m}_flow.* | tee SHA256-$m.txt); exit 0; fi
rm -rf $O; mkdir -p $O/built $O/table; for f in stream_reaches_ranked.csv streams_drawn.gpkg today_data.js; do cp -c $B/$f $O/built/ 2>/dev/null || cp -c $R/page/$f $O/built/ || exit 1; done; chmod -R u+w $O      # (today_data.js of the new build is made after this: the gauges' own middles are the ones before)
for d in $B/*/flow_streams.csv; do r=${d:h:t}; mkdir -p $O/built/$r; cp -c $d $O/built/$r/; done
cp $R/table/${m}_flow.* $O/table/; chmod u+w $O/table/*
${=V} prod6/train.py $m --built $O/built --out $O/table --before $R/table --cards --below raw/before6/dams.csv --keep raw/keep --prism raw/prism.npz | tail -4 || exit 1
${=V} prod6/words.py $m --page $R/page --old $R/page --built $O/built --out $O/table --keep raw/keep --gauges /Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/F.csv --theirs theirs --scripts theirs/scripts --work out/words || exit 1
${=V} theirs/fitcheck.py $m $O/built $O/table || exit 1
${=V} code/m41_page_words.py $m theirs/scripts $O/built $O/table | head -9; ${=V} code/m42_milder.py $m $O/built $R/table $O/table
mkdir -p "$N"; cp $O/table/${m}_flow.* "$N/"; (cd "$N" && shasum -a 256 ${m}_flow.* | tee SHA256-$m.txt)
