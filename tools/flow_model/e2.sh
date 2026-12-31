export WIN=1 OMP_NUM_THREADS=4 PYTHONWARNINGS=ignore
/Users/mac/miniconda3/bin/python code/e2_news.py > out/e2.txt 2>&1
/Users/mac/miniconda3/bin/python code/e2_news.py rain > out/e2r.txt 2>&1
