# m3all.sh in another folder with a state of its own (prod/, out/), on the hidden groups of the state here. argv: the folder
W=/Users/mac/Fishing/local/work.noindex/flow-model; cd $W/$1 || exit 1; export OMP_NUM_THREADS=1 NUMBA_NUM_THREADS=1 PYTHONWARNINGS=ignore FOLDS=$W/out
for s in 3 11 12; do for a in 0 1 2 3; do SEED=$s nice /Users/mac/Fishing/.venv/bin/python -W ignore code/m3_hidden.py $a 4 > out/m3_$a.txt 2>&1 & done; wait; echo split $s $(TZ=America/Los_Angeles date +%H:%M) $(cat out/m3_[0-3].txt | grep -c Error); done
