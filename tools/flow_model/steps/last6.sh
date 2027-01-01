# a map's final table for the sixth version, after its build: everything from the table and page before to files with checksums, one command, about a minute. The model of the blind test (prod6)
#   zsh /Users/mac/Fishing/scripts/buildslot.sh run zsh code/last6.sh <map> <the new build's output/map folder>      -> out/six/<map>/, notes folder maps/sixth/
# Vermont: its new usual flow (half), range and news. Virginia: the usual flow and range it had, the new news of the day. Jackson: the page's own table, only moved (moved6.py). The table before is carried over by place where the build numbers its stretches otherwise (carry.py; it stops under 95 of 100 miles).
# LOW=own: the table is set on the card's low said in the table's own quantity (the middle flow of the lowest half-month, not the driest month's mean: / 1.16 in the East; middle6.py).
# LOW=middle: the table is set on the middle of its own low and the card's, both the same quantity (middle6.py), instead of on the card's figure as it stands.
# Jackson: where a creek loses its water on the way down, the lower flow counts only from early July to early October (season.py); SEASON=off: all year.
# DAMS=<list>: a longer list of stretches below dams than raw/before6/dams.csv (out/dams6_<map>.csv is taken where it is there: for Virginia x11_dams.py found 40 more with the page's own step)
# For a rehearsal: BEFORE=<folder with table/ and page/> TAG=<name>
cd /Users/mac/Fishing/local/work.noindex/flow-model || exit 1; setopt null_glob; export OMP_NUM_THREADS=1; m=$1; B=$2; TAG=${TAG:-sixth}; R=${BEFORE:-raw/before6/$m}; O=out/six/$TAG/$m; V="nice /Users/mac/Fishing/.venv/bin/python -W ignore"; N="/Users/mac/Library/Application Support/Claude/side-session-notes/local_e3cdfffb-0b65-41f5-9ffa-1ded44d9d362/flow-model/maps/$TAG"
for f in $B/stream_reaches_ranked.csv $B/streams_drawn.gpkg $R/table/${m}_flow.json $R/page/stream_map.html $R/page/streams_drawn.gpkg; do [ -f $f ] || { echo "STOP: missing $f"; exit 1; }; done
[ -n "$DAMS" ] || { [ -f out/dams6_$m.csv ] && DAMS=out/dams6_$m.csv; }; DAMS=${DAMS:-raw/before6/dams.csv}; [ -f $DAMS ] || { echo "STOP: no list of dams $DAMS"; exit 1; }
HIDE=$(python3 prod/closed.py hide $m) || { echo "STOP: the list of closed gauges can't be read"; exit 1; }
rm -rf $O; mkdir -p $O/built $O/table $O/before
for f in stream_reaches_ranked.csv streams_drawn.gpkg today_data.js; do cp -c $B/$f $O/built/ 2>/dev/null || cp -c $R/page/$f $O/built/ || exit 1; done; chmod -R u+w $O      # (today_data.js of the new build may be made after this: the gauges' own middles are the ones before)
for d in $B/*/flow_streams.csv; do r=${d:h:t}; mkdir -p $O/built/$r; cp -c $d $O/built/$r/; done
if ${=V} code/samebuild.py $m $R/page $B; then cp $R/table/${m}_flow.* $O/before/; else ${=V} prod6/carry.py $m --table $R/table --old $R/page --new $B --out $O/before || { echo "STOP: the table before can't be carried over"; exit 1; }; fi
chmod u+w $O/before/*; cp $O/before/${m}_flow.* $O/table/
K=raw/keep; if [ $m = jackson ]; then      # nothing of the new model has shown itself better there on hidden gauges: the page's own table, moved (the overview, Dec 31)
  K=out/keep6${SEASON:+-$SEASON}; mkdir -p $K; ${=V} code/moved6.py $m $O/built $O/table $K $B/../../data/raw/$m/_shared/flow || { echo "STOP: not moved"; exit 1; }
else BT=$O/built
  if [ "${LOW:-card}" = own ]; then BT=$O/built2; cp -cR $O/built $BT; chmod -R u+w $BT; ${=V} code/middle6.py $m $BT - || { echo "STOP: not translated"; exit 1; }
  elif [ "${LOW:-card}" = middle ]; then      # (the overview decides: LOW=card, as planned, or LOW=middle, middle6.py)
    BT=$O/built2; cp -cR $O/built $BT; chmod -R u+w $BT; mkdir -p $O/alone; cp $O/before/${m}_flow.* $O/alone/; ${=V} prod6/train.py $m ${=HIDE} --built $BT --out $O/alone --before $O/before --below ${DAMS:-raw/before6/dams.csv} --keep raw/keep --prism raw/prism.npz > $O/train0.txt 2>&1 || { tail -5 $O/train0.txt; echo "STOP: not filled"; exit 1; }
    ${=V} code/middle6.py $m $BT raw/keep/filled_$m.npz || { echo "STOP: no middle"; exit 1; }
  fi
  ${=V} prod6/train.py $m ${=HIDE} --built $BT --out $O/table --before $O/before --cards --below ${DAMS:-raw/before6/dams.csv} --keep raw/keep --prism raw/prism.npz > $O/train.txt 2>&1 || { tail -5 $O/train.txt; echo "STOP: not filled"; exit 1; }; tail -4 $O/train.txt; fi
${=V} prod6/words.py $m --page $R/page --old $R/page --built $O/built --out $O/table --keep $K --gauges /Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/F.csv --theirs theirs --scripts theirs/scripts --work out/words || { echo "STOP: the earlier warnings aren't kept"; exit 1; }
[ $m = jackson ] || ${=V} code/known6.py $m $O/table || exit 1
${=V} theirs/fitcheck.py $m $O/built $O/table || [ "${LOW:-card}" != card ] || { echo "STOP: table and map don't fit"; exit 1; }
OLDBUILD=$R/page ${=V} code/m41_page_words.py $m theirs/scripts $O/built $O/table | head -9; ${=V} code/m42_milder.py $m $O/built $O/before $O/table $([ $m = jackson ] && echo plain)
python3 prod/closed.py check $m $O/table || exit 1      # (one list of the gauges kept closed for a test: prod/closed.py)
mkdir -p "$N"; cp $O/table/${m}_flow.* "$N/"; OLDBUILD=$R/page ${=V} code/x8_lost.py $m theirs/scripts $O/built $O/table $O/before > "$N/lost-warnings-$m.txt" || { echo "STOP: the lost warnings have no list"; exit 1; }; head -1 "$N/lost-warnings-$m.txt"
[ $m = jackson ] || ${=V} code/m14_parity.py "$N" $O/table $m || { echo "STOP: no worked examples"; exit 1; }; (cd "$N" && shasum -a 256 ${m}_flow.* parity_$m.json(N) | tee SHA256-$m.txt)      # (the page's own table has no news of its own in it: no worked days)
