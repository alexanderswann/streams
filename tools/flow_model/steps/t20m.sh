# no heavy work from 9:50 pm to 7 am Pacific time
h=$(TZ=America/Los_Angeles date +%H%M); if [ "$h" -ge 2150 ] || [ "$h" -lt 0700 ]; then echo "night: not started"; exit 1; fi
export NUMBA_NUM_THREADS=1 OMP_NUM_THREADS=1; PY=/Users/mac/Fishing/.venv/bin/python
for m in central_vt jackson lexington_va; do B=/Users/mac/Fishing/output/$m; [ $m = central_vt -o $m = jackson ] && B=/Users/mac/Fishing/local/test3-$m/output/$m; [ $m = lexington_va ] && B=/Users/mac/Fishing/local/test4-$m/output/$m; $PY -W ignore code/t20_sum.py $m $B > out/t20_$m.txt 2>&1 & done; wait
