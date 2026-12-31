# the light steps after the hidden rivers are grown: choice, ranges, tests, tables
cd /Users/mac/Fishing/local/work.noindex/flow-model; export OMP_NUM_THREADS=1 PYTHONWARNINGS=ignore; C=/Users/mac/miniconda3/bin/python
$C code/m32_choose.py | cut -c1-60; $C code/m23_ratio.py | tail -1; $C code/m4_range.py; $C code/m4_fit.py; $C code/m10_all.py; $C code/m16_inside.py; $C code/m15_testblock.py; cp out/tests.json prod/tests.json; $C code/m7_table.py
