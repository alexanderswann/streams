cd /Users/mac/Fishing/local/work.noindex/flow-model || exit 1; h=$(TZ=America/Los_Angeles date +%H%M); if [ "$h" -ge 2150 ] || [ "$h" -lt 0700 ]; then echo "night: not started"; exit 1; fi
export NUMBA_NUM_THREADS=1 OMP_NUM_THREADS=1
for s in 3 11 12; do for a in 0 1 2 3; do SEED=$s nice /Users/mac/Fishing/.venv/bin/python -W ignore code/y19_hidden.py $a 4 > out/card/$s-$a.txt 2>&1 & done; wait; done; ls out/card/*.npz | wc -l
