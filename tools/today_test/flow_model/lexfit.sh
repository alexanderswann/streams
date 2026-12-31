#!/bin/zsh
# the usual flow of every stretch for fitted features: lexfit.sh <map> <folder with ftx_<map>.csv and F.csv> ...  -> use_<map>.npz there
W=/Users/mac/Fishing/local/work.noindex/live-score; FM=$W/flow2/fm; export OMP_NUM_THREADS=2 PYTHONWARNINGS=ignore PYTHONDONTWRITEBYTECODE=1; m=$1; shift
for d in $@; do cd $d || exit 1; for f in uf.py lexuse.py usual.npy hand.csv cv.pkl cv_same.pkl sc.csv sc_$m.csv; do cp -c $FM/$f . || exit 1; done; date; nice /Users/mac/miniconda3/bin/python3 lexuse.py $m > lexuse.txt 2>&1; r=$?; echo "rc $r $d"; [[ $r == 0 ]] || { tail -1 lexuse.txt | cut -c1-300; exit 1; }; done; date
