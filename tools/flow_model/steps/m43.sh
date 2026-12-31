# no heavy work from 9:50 pm to 7 am Pacific time
h=$(TZ=America/Los_Angeles date +%H%M); if [ "$h" -ge 2145 ] || [ "$h" -lt 0700 ]; then echo "night: not started"; exit 1; fi
cd /Users/mac/Fishing/local/work.noindex/flow-model; export NUMBA_NUM_THREADS=1 OMP_NUM_THREADS=1; PY=/Users/mac/Fishing/.venv/bin/python
for s in 3 11 12; do for t in base own; do for a in 0 1 2 3; do SET=$t SEED=$s nice $PY -W ignore code/m43_pieces.py $a 4 > out/m43_$a.txt 2>&1 & done; wait; echo $t $s $(TZ=America/Los_Angeles date +%H:%M) $(cat out/m43_*.txt | grep -c Error); done; done
