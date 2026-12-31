export NUMBA_NUM_THREADS=1 OMP_NUM_THREADS=1; PY=/Users/mac/Fishing/.venv/bin/python
for a in 0 1 2 3; do $PY -W ignore code/m5_gauge.py $a 4 > out/m5g_$a.txt 2>&1 & done; wait
