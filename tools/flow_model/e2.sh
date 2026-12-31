export WIN=1 OMP_NUM_THREADS=2 PYTHONWARNINGS=ignore
/Users/mac/miniconda3/bin/python code/e2_news.py 2>&1 | grep -v arn > out/e2.txt &
/Users/mac/miniconda3/bin/python code/e2_news.py rain 2>&1 | grep -v arn > out/e2r.txt; wait
