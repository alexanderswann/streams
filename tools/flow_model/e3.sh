export WIN=1 OMP_NUM_THREADS=2 PYTHONWARNINGS=ignore
[ $(TZ=America/Los_Angeles date +%H) -ge 21 ] && exit 0
/Users/mac/miniconda3/bin/python code/e3_lstm.py news weather > out/e3.txt 2>&1
