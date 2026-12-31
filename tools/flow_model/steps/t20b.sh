export NUMBA_NUM_THREADS=1 OMP_NUM_THREADS=1; PY=/Users/mac/Fishing/.venv/bin/python
for m in la s_sierra shasta_lassen se_pa; do B=/Users/mac/Fishing/output/$m; [ $m = central_vt -o $m = jackson ] && B=/Users/mac/Fishing/local/test5-$m/output/$m; [ $m = lexington_va ] && B=/Users/mac/Fishing/local/test5-$m/output/$m; $PY -W ignore code/t20_sum.py $m $B > out/t20_$m.txt 2>&1 & done; wait
