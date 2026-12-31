# everything after new records: tables, hidden-river estimates, ranges, tests. One heavy step at a time, through the build slot
cd /Users/mac/Fishing/local/work.noindex/flow-model; export OMP_NUM_THREADS=1 PYTHONWARNINGS=ignore; V=/Users/mac/Fishing/.venv/bin/python; C=/Users/mac/miniconda3/bin/python; SLOT="zsh /Users/mac/Fishing/scripts/buildslot.sh run"
[ "$1" = tables ] && { $V code/b6_usgs.py $2; $V code/b7_usual.py; $V code/c1_places.py; $V code/c4_apply.py; $V code/m1_pack.py; }
rm -f out/m3_[0-3].npz; zsh /Users/mac/Fishing/scripts/buildslot.sh run zsh code/m3.sh
$C code/m32_choose.py; $C code/m23_ratio.py | head -8; $C code/m4_range.py; $C code/m4_fit.py
zsh /Users/mac/Fishing/scripts/buildslot.sh run zsh code/t20m.sh
$C code/m10_all.py; $C code/m16_inside.py; $C code/m15_testblock.py; cp out/tests.json prod/tests.json; $C code/m7_table.py
