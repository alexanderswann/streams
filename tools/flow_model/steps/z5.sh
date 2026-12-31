cd /Users/mac/Fishing/local/work.noindex/flow-model || exit 1; h=$(TZ=America/Los_Angeles date +%H%M); if [ "$h" -ge 2150 ] || [ "$h" -lt 0700 ]; then echo "night: not started"; exit 1; fi
export NUMBA_NUM_THREADS=1 OMP_NUM_THREADS=1; for a in 0 1 2 3; do nice /Users/mac/Fishing/.venv/bin/python -W ignore code/z5_ask.py $a > out/z5_$a.txt 2>&1 & done; wait; ls out/z5_*.npz | wc -l
