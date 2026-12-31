# tables.sh from the places on (the gauges' own tables as they are)
cd /Users/mac/Fishing/local/work.noindex/flow-model || exit 1; export OMP_NUM_THREADS=2 PYTHONWARNINGS=ignore; V=/Users/mac/Fishing/.venv/bin/python; t() { echo "== $1 $(TZ=America/Los_Angeles date +%H:%M:%S)"; nice $V -W ignore code/$1.py 2>&1 || { echo "stopped at $1"; exit 1; }; }
t c1_places; t c4_apply; t c5_opened; t c7_onmap; t c6_cold; t m1_pack; echo done $(TZ=America/Los_Angeles date +%H:%M:%S)
