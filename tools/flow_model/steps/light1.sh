cd /Users/mac/Fishing/local/work.noindex/flow-model; export OMP_NUM_THREADS=1 PYTHONWARNINGS=ignore; C=/Users/mac/miniconda3/bin/python; t() { echo "== $1 $(TZ=America/Los_Angeles date +%H:%M:%S)"; nice $C code/$1.py 2>&1 | grep -v arn; }
for x in m23_ratio m4_range m4_fit m10_all m16_inside m15_testblock; do t $x; done; t m7_table; echo done $(TZ=America/Los_Angeles date +%H:%M:%S)
