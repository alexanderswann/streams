# a map's table for the page, start to end: fill, then the big-water warnings made anew. argv: map, output folder of the build, folder with the page's table (its marks w, r, g, q, m, f, x), folder of the page to be replaced, list of stretches below dams. PROD=prod6 (default): the model of the blind test, for the sixth version; prod: the one being improved
cd /Users/mac/Fishing/local/work.noindex/flow-model || exit 1; export OMP_NUM_THREADS=1; V="nice /Users/mac/Fishing/.venv/bin/python -W ignore"; m=$1
PR=${PROD:-prod6}; mkdir -p out/page; cp $3/${m}_flow.* out/page/ || exit 1
HIDE=$(python3 prod/closed.py hide $m) || { echo "STOP: the list of closed gauges can't be read"; exit 1; }
${=V} $PR/train.py $m ${=HIDE} --built $2 --out out/page --before $3 --cards --below "$5" --keep raw/keep --prism raw/prism.npz | tail -3 || exit 1
${=V} $PR/words.py $m --page $4 --old $4 --built $4 --out out/page --keep raw/keep --gauges /Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/F.csv --theirs theirs --scripts theirs/scripts --work out/words
