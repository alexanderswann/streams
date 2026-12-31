# no heavy work from 9:50 pm to 7 am Pacific time
h=$(TZ=America/Los_Angeles date +%H%M); if [ "$h" -ge 2140 ] || [ "$h" -lt 0700 ]; then echo "night: not started"; exit 1; fi
export NUMBA_NUM_THREADS=1 OMP_NUM_THREADS=1; PY=/Users/mac/Fishing/.venv/bin/python
for t in base xown xall coreown; do for s in 3 11; do for a in 0 1 2 3; do SET=$t SEED=$s $PY -W ignore code/m26_sets.py $a 4 > out/m26_$a.txt 2>&1 & done; wait; echo $t $s; tail -qn1 out/m26_[0-3].txt; done; done
