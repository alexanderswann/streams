# everything from the raw records to prod/places.npz, in order. Through the build slot
cd /Users/mac/Fishing/local/work.noindex/flow-model || exit 1; export OMP_NUM_THREADS=2 PYTHONWARNINGS=ignore; V=/Users/mac/Fishing/.venv/bin/python; t() { echo "== $2 $(TZ=America/Los_Angeles date +%H:%M:%S)"; nice $1 -W ignore code/$2.py 2>&1 || { echo "stopped at $2"; exit 1; }; }
t $V b6_usgs; t $V b7_usual; t $V c1_places; t $V c4_apply; t $V c5_opened; t $V c7_onmap; t $V c6_cold; t $V m1_pack; echo done $(TZ=America/Los_Angeles date +%H:%M:%S)
