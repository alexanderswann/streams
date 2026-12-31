# from the raw records to the tested model: tables, every open river hidden in three splits, the choice per map, ranges, tests.json. Through the build slot, some 12 minutes
cd /Users/mac/Fishing/local/work.noindex/flow-model || exit 1; C=/Users/mac/miniconda3/bin/python
zsh code/tables.sh > out/tables.txt 2>&1; grep -q "^stopped" out/tables.txt && { tail -3 out/tables.txt; exit 1; }
zsh code/m3all.sh; zsh code/m3sq.sh; /Users/mac/Fishing/.venv/bin/python -W ignore code/h15_hidden.py; OMP_NUM_THREADS=1 PYTHONWARNINGS=ignore $C code/m32_choose.py && zsh code/light1.sh; cp out/tests.json prod/tests.json; echo all done $(TZ=America/Los_Angeles date +%H:%M)
