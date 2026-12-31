export NUMBA_NUM_THREADS=1 OMP_NUM_THREADS=1; PY=/Users/mac/Fishing/.venv/bin/python
$PY -W ignore code/m3_hidden.py 9 10 > out/m3_warm.txt
for a in 0 1 2 3; do $PY -W ignore code/m3_hidden.py $a 4 > out/m3_$a.txt 2>&1 & done; wait
